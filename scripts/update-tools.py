#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""update-tools — контур сам забирает свежие инструменты из общего репозитория.

    python <контур>/.mezosync/scripts/update-tools.py            # что изменилось (ничего не пишет)
    python <контур>/.mezosync/scripts/update-tools.py --apply     # забрать
    python <контур>/.mezosync/scripts/update-tools.py --source <путь или URL>   # разово иначе
    python <контур>/.mezosync/scripts/update-tools.py --source <...> --rev <коммит>  # РОВНО эта версия
    python <контур>/.mezosync/scripts/update-tools.py --source <...> --record-source  # ЗАПОМНИТЬ этот источник
    python <контур>/.mezosync/scripts/update-tools.py --merge <файл>                  # свести опору/вашу правку/пакет
    python <контур>/.mezosync/scripts/update-tools.py --accept-merge <файл> --apply   # принять черновик сведения
    python <контур>/.mezosync/scripts/update-tools.py --release <файл> --apply        # отдать правленый файл пакету
    python <контур>/.mezosync/scripts/update-tools.py --back                          # вернуть версию, стоявшую раньше
    python <контур>/.mezosync/scripts/update-tools.py --restore-hooks --apply         # вернуть снятые строки hook

ЗАЧЕМ. Вопрос владельца 2026-08-19 09:22 UTC: «откуда tapas берёт инструментарий? он ведь
не скачал себе независимый репозиторий, чтобы не зависеть от твоих апгрейдов и чтобы мог
сам скачивать обновления». Ответ на тот момент был: НИОТКУДА — контур получал разовую копию
файлов с рабочего каталога соседа, не хранил ни источника, ни версии, и обновиться мог только
чужой рукой. Это делает контур не самостоятельной командой, а придатком чужой машины.

⚖️ ГРАНИЦЫ, названные заранее:
  · источник берётся ИЗ ЗАПИСИ КОНТУРА (meta.template_source), а не вписан сюда: вписанный
    путь протухает молча и тянет контур к чужой машине;
  · 🪤 --source НА ОДИН РАЗ НЕ СТАНОВИТСЯ ЗАПИСЬЮ МОЛЧА (карточка #604 ②). До этой правки
    любой --source, даже разовый, тут же перезаписывал meta.template_source — сосед (tapas)
    один раз дал --source локальной папки, чтобы взять ПРОВЕРЕННУЮ версию, и запись контура
    молча стала указывать на чужую машину. Теперь meta.template_source трогается только
    когда он ещё пуст (первая запись) ИЛИ по явному --record-source; --rev так же не
    записывается в источник — только в template_commit, тем коммитом, который реально взят;
  · КОНТУР ИЗ ВЫГРУЗКИ ПАКЕТА (карточка #668). Сборка из каталога без адреса origin кладёт
    в meta.template_source подпись «локальный каталог <путь> (не репозиторий)» — это не адрес
    и не путь. Без --source по такой записи забирать нечего: инструмент отказывает кодом 2 и
    называет --source, а не зовёт по подписи git clone (прежде выходило «НЕ ЗАБРАЛОСЬ», слова
    о недоступном источнике там, где забирать нечего по построению);
  · СЛИЧАЕТСЯ СОДЕРЖИМОЕ, а не байты (правило `bytes-are-not-content`): у файлов, переехавших
    между машинами, разные окончания строк, и побайтовая сверка объявила бы правленым всё;
  · ФАЙЛ, ПРАВЛЕННЫЙ У СЕБЯ, НЕ ЗАТИРАЕТСЯ — и теперь это ПРАВДА, а не обещание.
    🪤 До 19.08 эта строка стояла здесь при коде, который её не исполнял: список правленых
    собирался безусловно, а рядом печаталось честное «свои правки НЕ различает». Правда была
    в предупреждении, ложь — в шапке, а шапку роль читает ПЕРВОЙ. Нашёл сосед (контур tapas,
    ответ 19.08 10:46 UTC) и отказался брать инструменты, пока противоречие не снято, —
    справедливо: без честной цены решение принять нельзя.
    КАК РАЗЛИЧАЕТСЯ: при установке и при каждом обновлении записываются отпечатки положенных
    файлов. Свой правленый = отличается И от источника, И от отпечатка установки.
  · ⛔ ОТПЕЧАТКОВ НЕТ (контур собран раньше, чем их стали писать) — различить нечем, и это
    ГОВОРИТСЯ ВСЛУХ. Такие файлы не обновляются молча: нужен явный --overwrite-unknown.
    Кроме одного случая (карточка #677): текст файла НАЙДЕН в истории пакета — значит, это
    старая версия пакета без своей правки; такой файл обновляется как «≠» и получает отпечаток;
  · ФАЙЛ, ПРАВЛЕННЫЙ У СЕБЯ, ПОЛУЧАЕТ ИСПРАВЛЕНИЯ ПАКЕТА ЧЕРЕЗ СВЕДЕНИЕ (карточка #609).
    Отпечаток установки (meta.template_files_sha) — это и есть ОПОРА: версия пакета, от
    которой контур когда-то пошёл. --merge находит ЕЁ ТЕКСТ в истории пакета (по отпечатку,
    а не по содержимому — см. find_version_by_fingerprint) и сводит три текста (опора · ваш ·
    пакет) инструментом `git merge-file`. Черновик кладётся РЯДОМ со скриптами, а не поверх
    живого файла; --accept-merge кладёт его в контур, только если отметок пересечения не
    осталось, и переносит опору на версию пакета, с которой сводили. Без этого шага список
    «✋ правлен у тебя» только НАЗЫВАЛ беду («перенеси свою правку сам»), а решить её было
    нечем — правка пакета, случившаяся ПОСЛЕ отпечатка установки, до контура не доходила
    никогда.
  · МЕСТНОЕ — В <каталог базы>/local/, И ОБНОВЛЕНИЕ ТУДА НЕ ПИШЕТ (карточка #679, этап Э5).
    Свои проверки общего прогона, их скрипты, настройки и файл путей контур держит там, а не
    правкой файлов пакета: правленый файл пакета каждое обновление встаёт на «✋» и требует
    сведения. План и --apply печатают строку о каталоге местного.
  · --release <файл> ОТДАЁТ ПРАВЛЕНЫЙ ФАЙЛ ПАКЕТУ (карточка #679, этап Э5) — для «✋» и «❓»,
    чья правка перенесена в local/ или взята пакетом. Текст контура уходит копией в
    <каталог базы>/released/<дата-время UTC>/, на место встаёт версия пакета и её отпечаток. Это не
    сведение (тексты не смешиваются) и не --overwrite-unknown (касается только названных файлов,
    и прежний текст сохранён). Перенесла ли роль правку — инструмент проверить не может и
    говорит это вслух.
  · --back СТАВИТ ВЕРСИЮ, КОТОРАЯ СТОЯЛА ДО ПОСЛЕДНЕГО ОБНОВЛЕНИЯ. Её commit берётся из meta.template_previous — туда
    его пишет --apply, когда меняет версию; дальше всё как у --rev. Служба берётся только та самая, что стояла: её сборка
    лежит в <каталог базы>/wall; сборки нет или она не та — отказ, а не новая сборка. Назад НЕ идут: шаги схемы, правила
    свода и навыки, а также файлы, которых в прежней версии не было. Кроме обработчиков hook: файл в scripts/hooks работает,
    пока лежит там, поэтому он переносится в <каталог базы>/released/<дата-время UTC>/hooks/. В конце прежний set-rule.py
    читает свод правил: не прочитал — код 1 и команда, возвращающая новую версию.
  · ⛔ без --apply не пишется ничего.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_hooks  # noqa: E402
import mezo_paths  # noqa: E402

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

HERE = pathlib.Path(__file__).resolve().parent
HERE_NAME = pathlib.Path(__file__).name
# ВОЗВРАТ PROTO (тот же приём, что у rules-from-pack.py, SET_RULE_PY/GORDI_ISSUE_PY): путь —
# от СВОЕГО расположения, а не впечатан, — иначе подсказка годилась бы только автору файла.
GORDI_ISSUE_PY = HERE / "gordi-issue.py"

NEWLINE = chr(10)
UNKNOWN_VERSION = "версия неизвестна"   # заглушка fetch(), когда у источника нет HEAD вовсе
# meta: {"commit": …, "wall_digest": …, "replaced_by": …, "replaced_at": …} — версия, стоявшая до последнего обновления, и
# отпечаток её службы; её ставит --back
PREVIOUS_KEY = "template_previous"
# Ключи meta, которые пишет эта программа: сведения о версиях пишет она, а не служба, — установка работает и тогда, когда службы
# ещё нет или она сломана. Тот же список — в vnext/tools/guard-wall-writers.py, расхождение — находка
MANIFEST_KEYS = ("template_commit", "template_source", "template_recorded_at", "template_files_sha", "template_closure",
                 PREVIOUS_KEY, "wall_digest", "template_hooks")

# Файлы scripts/ пакета, которые сборка НЕ кладёт в контур: сборщик живёт в шаблоне, а не в контуре.
# ⚖️ БЛИЗНЕЦ init-group.py, шаг 7 (BUILDER_ONLY там же) — меняешь список в одном месте, правь
# и другой. Без этого план свежего контура предлагал «+ init-group.py … появится» (находка тестов
# PR #44). Где файл уже стоит (контур-эталон, собранный не сборщиком), он обновляется как прежде.
BUILDER_ONLY = ("init-group.py",)

# ВОЗВРАТ PROTO (третий возврат, карточка #609): именованные байт-константы для стиля
# концов строк — та же причина, что у MERGE_LABEL_*: одна константа вместо байт-литерала,
# повторённого в нескольких местах (line_ending_style/to_lf/from_lf/cmd_merge ниже).
CRLF = b"\r\n"
LF = b"\n"

# ВОЗВРАТ PROTO (карточка #609): подписи git merge-file — ОДНА пара констант, а не
# литералы, разведённые по двум местам (сама команда git merge-file и разбор её вывода).
# Разведённые литералы уже разошлись бы однажды незаметно — правка одного места не тронула
# бы другое, и разбор искал бы подпись, которую сама команда больше не печатает.
MERGE_LABEL_OURS = "ваш текст"
MERGE_LABEL_THEIRS = "пакет сейчас"


def connect(db) -> sqlite3.Connection:
    """Соединение с базой контура. Установщик открывает файл сам: он ставит и меняет саму службу и работает без неё."""
    return sqlite3.connect(str(mezo_paths.real_db(db)))


def conflict_marker_lines(data: bytes) -> list[bytes]:
    """Строки данных, у которых пересечение НАЧИНАЕТСЯ или ЗАКАНЧИВАЕТСЯ — то есть строка
    начинается РОВНО с нашей подписи git merge-file (`<<<<<<< ваш текст` / `>>>>>>> пакет
    сейчас`), а не где угодно внутри строки.

    ВОЗВРАТ PROTO (карточка #609, главная правка): было `draft_bytes.count(b"<<<<<<< ")`
    и поиск подстрок `b"<<<<<<< "`/`b"=======\n"`/`b">>>>>>> "` — поиск ПОДСТРОКИ где угодно
    в тексте. У update-tools.py (и у его же приёмки) эти самые байты стоят в печатаемых
    строках КАК ТЕКСТ ДЛЯ ЧЕЛОВЕКА («отметки пересечения (<<<<<<< / ======= / >>>>>>>)») —
    контур, у которого правлен update-tools.py, получил бы от --merge ложные «пересечений: N»
    и вечный отказ --accept-merge на файле, где пересечений нет вовсе. «=======» отдельно
    НЕ ищем — частый разделитель обычного текста (границу пересечения метят обе НАШИ подписи,
    не одинокий разделитель). Обе формы конца строки (CRLF и LF) приводятся ПЕРЕД разбором —
    та же нормализация, что у same_text/digest везде в инструменте.
    """
    ours = f"<<<<<<< {MERGE_LABEL_OURS}".encode("utf-8")
    theirs = f">>>>>>> {MERGE_LABEL_THEIRS}".encode("utf-8")
    return [line for line in data.replace(b"\r\n", b"\n").split(b"\n")
           if line.startswith(ours) or line.startswith(theirs)]


def count_conflicts(data: bytes) -> int:
    """Число пересечений — по строкам НАЧАЛА (у каждого пересечения РОВНО одна строка
    «<<<<<<< ваш текст»); строка конца («>>>>>>> пакет сейчас») тем же пересечением не
    считается ещё раз — иначе число выходило бы вдвое больше настоящего."""
    ours = f"<<<<<<< {MERGE_LABEL_OURS}".encode("utf-8")
    return sum(1 for line in data.replace(b"\r\n", b"\n").split(b"\n") if line.startswith(ours))


def same_text(a: bytes, b: bytes) -> bool:
    """Содержимое, а не байты: окончания строк приводятся (правило bytes-are-not-content)."""
    return a.replace(b"\r\n", b"\n").rstrip() == b.replace(b"\r\n", b"\n").rstrip()


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n").rstrip()).hexdigest()[:12]


# ═══ ВТОРОЙ КАТАЛОГ УСТАНОВКИ (карточка #678, этап Э4, шаг Ш1, пункт «г»; решение COORD Т3) ═══
# Раньше обновление ставило файлы только в каталог рабочих скриптов контура. У контура Atlas
# есть ещё один каталог — vnext-tools: копия файлов vnext/prototype пакета (около 250 файлов), и
# обновления он не получал вовсе: файлы там старели молча.
# ⚖️ Каталог НЕОБЯЗАТЕЛЕН и объявляется ключом файла путей контура (.mezosync/local/paths.json),
# а не впечатан в код: у других контуров такого каталога нет, и их поведение не меняется ни на байт.
PROTOTYPE_DIR_KEY = "prototype_install_dir"
# 🪤 КЛЮЧ ОТПЕЧАТКА ВТОРОГО КАТАЛОГА НЕ ДОЛЖЕН СОВПАДАТЬ С КЛЮЧОМ ПЕРВОГО. Одни и те же имена
# бывают в обоих каталогах (mezo_paths.py, mezo_stand.py и другие лежат и в scripts/, и в
# vnext/prototype/), а ключ первого каталога — просто «имя.py» или «migrations/имя.py». Файл
# второго каталога поэтому получает ключ «prototype-dir::/имя.py»: двоеточие в имени каталога на
# Windows невозможно, а у настоящих каталогов контура его не бывает нигде, — значит пересечения
# с ключами первого каталога нет по построению. Этой же приставкой файл второго каталога
# помечается и внутри разбора ниже (поле rel у src_index), чтобы одно и то же имя из двух
# каталогов не слилось в одну запись.
SECOND_DIR_PSEUDO = "prototype-dir::"


def second_rel(name: str) -> pathlib.Path:
    """Запись файла второго каталога: «приставка/имя». Это НЕ путь на диске, а ярлык —
    путь на диске всегда берётся через dest_of() в main()."""
    return pathlib.Path(SECOND_DIR_PSEUDO) / name


def is_second_rel(rel) -> bool:
    return pathlib.Path(rel).parts[:1] == (SECOND_DIR_PSEUDO,)


def fingerprint_key(rel) -> str:
    """Ключ отпечатка установки (meta.template_files_sha) — ЕДИНСТВЕННОЕ место, где он строится
    для разбора и записи: путь относительно scripts/ в прямых косых («migrations/x.py»); у файла
    второго каталога — с приставкой SECOND_DIR_PSEUDO."""
    return pathlib.Path(rel).as_posix()


def second_install_dir(db: pathlib.Path) -> tuple[pathlib.Path | None, str | None]:
    """Второй каталог установки по ключу PROTOTYPE_DIR_KEY файла путей ЭТОЙ базы.

    Возвращает (каталог, None) — ключ есть и каталог на диске есть;
    (None, None) — ключа нет (или файла путей нет): всё как раньше, говорить не о чем;
    (None, слова) — ключ есть, но с ним беда (каталога нет, файл не читается): слова ДЛЯ ЧЕЛОВЕКА,
    их печатает вызывающий, — иначе файлы второго каталога старели бы молча, а печать читалась
    бы как «обновлено».
    Файл путей ищется рядом с базой (mezo_dir), а не от расположения инструмента: обновление
    идёт за базой, отпечатки которой пишет, — так же, как ключи annex_dir и mirror_repo."""
    lookup = getattr(mezo_paths, "local_path", None)
    if lookup is None:        # mezo_paths старше файла путей: ключа у такого контура быть не может
        return None, None
    res = lookup(PROTOTYPE_DIR_KEY, mezo_dir=pathlib.Path(db).resolve().parent)
    if res.outcome == mezo_paths.LOCAL_DECLARED:
        if res.path is not None and res.path.is_dir():
            return res.path, None
        return None, (f"в файле путей объявлен второй каталог установки ({PROTOTYPE_DIR_KEY}="
                      f"{res.path}), но такого каталога нет — файлы vnext/prototype в нём НЕ "
                      f"обслуживаются")
    if res.outcome == mezo_paths.LOCAL_UNREADABLE:
        return None, (f"файл путей не читается — есть ли у контура второй каталог установки, "
                      f"узнать нечем, он НЕ обслуживается ({res.words})")
    return None, None


def install_path(rel, tools: pathlib.Path, second_dir: pathlib.Path | None) -> pathlib.Path:
    """Где файл записи лежит (или ляжет) у контура: у файла второго каталога — там, у остальных —
    среди рабочих скриптов. Единственное место, где запись разбора превращается в путь на диске.
    Вынесено из main() (карточка #819), чтобы команда verify-install.py брала путь тем же кодом;
    поведение установщика прежнее. Файл второго каталога при second_dir=None — ошибка вызывающего:
    такие записи вызывающий отсеивает раньше."""
    return second_dir / rel.name if is_second_rel(rel) else tools / rel


# ═══ КАТАЛОГ МЕСТНОГО И --release (карточка #679, этап Э5) ═══════════════════════════════════
# Каталог местного (<каталог базы>/local) обновление НЕ пишет — ни --apply, ни --release.
# Копии отданных пакету файлов поэтому лежат РЯДОМ, в <каталог базы>/released/: положи их в
# local/, и утверждение «обновление в local/ не пишет» стало бы неправдой ради удобства.
RELEASED_DIR_NAME = "released"
RELEASE_FIRST_PREFIX = "scripts/"             # --release scripts/<имя> — только рабочие скрипты
RELEASE_SECOND_PREFIX = "vnext/prototype/"    # --release vnext/prototype/<имя> — только второй каталог


def local_dir_of(db: pathlib.Path) -> pathlib.Path:
    """Каталог местного этой базы — через mezo_paths.local_dir; у модуля старее Э5 функции нет,
    тогда тот же путь считается здесь (каталог идёт за базой)."""
    fn = getattr(mezo_paths, "local_dir", None)
    return fn(db) if fn else pathlib.Path(db).resolve().parent / "local"


def local_summary(local: pathlib.Path) -> str:
    """Одна строка о каталоге местного — для плана и для --apply."""
    if not local.is_dir():
        return (f"🏠 местное ... каталога нет ({local.as_posix()}) — свои проверки и настройки "
                f"кладут туда, обновление его не трогает")
    files = [p for p in local.rglob("*") if p.is_file()]
    top = sorted(p.name + ("/" if p.is_dir() else "") for p in local.iterdir())
    shown = " · ".join(top[:6]) + (f" · …ещё {len(top) - 6}" if len(top) > 6 else "")
    return (f"🏠 местное ... {local.as_posix()}: файлов {len(files)} ({shown or 'пусто'}) — "
            f"обновление сюда не пишет")


def inside(path: pathlib.Path, root: pathlib.Path) -> bool:
    """Лежит ли path внутри root (или совпадает с ним) — по разрешённым путям."""
    try:
        pathlib.Path(path).resolve().relative_to(pathlib.Path(root).resolve())
        return True
    except ValueError:
        return False


# 🪤 КАРТОЧКА #637 (находка COORD, записка #5275): guard-all.py пакета зовёт новое звено
# (check-acceptance-env.py) из vnext/prototype, а обновлятор клал в «вне обновления» ЛЮБОЕ
# звено источника, которого у контура ещё нет, — даже то самое, которое зовут свежие scripts/.
# Итог: обновившийся контур получает общий прогон, немой на «гард не найден», а прогон
# читается как готовый. ⚖️ БЛИЗНЕЦ init-group.py 7б — меняешь правило в одном месте, правь
# во втором: то же замыкание (что зовут scripts/*.py и scripts/migrations/*.py транзитивно
# через тела звеньев vnext/prototype), но здесь оно СЧИТАЕТСЯ по scripts/ ИСТОЧНИКА
# (src_dir), а не по каталогу контура, — и не пишет файлы сама, только называет множество
# имён: класть их (и снимать отпечаток) решает уже общий ход main().
def closure_of_prototype_links(scripts_dir: pathlib.Path, proto_dir: pathlib.Path) -> set[str]:
    """Имена файлов `proto_dir` (vnext/prototype источника), которые транзитивно зовут
    `scripts_dir`/*.py и `scripts_dir`/migrations/*.py — ровно то же правило замыкания, что
    кладёт звенья свежему контуру (init-group.py, шаг 7б): сперва котировки `"имя.py"` в телах
    скриптов, затем — по телам самих звеньев вглубь, котировки `"имя.py"` И строчные `import x`.
    Звено, которого нет в `proto_dir`, закрывает свою ветку (сборке нечем его продолжить).

    🪤 КАРТОЧКА #678 (Э4 Ш1 «б»): ИМЯ ШАГА СХЕМЫ ЗВЕНОМ НЕ СЧИТАЕТСЯ. Имя шага («20260907-phoenix-
    records-fts.py») стоит в кавычках в find-phoenix.py — это путь к шагу схемы в migrations/ — и
    прежний разбор принимал его за звено. А одноимённый файл из vnext/prototype существует, и его
    клали ПЛОСКО в каталог скриптов: рядом с настоящим шагом схемы появлялся его двойник. Теперь
    имя, которое есть среди scripts/migrations/*.py источника, в замыкание не входит."""
    schema_steps = {p.name for p in scripts_dir.glob("migrations/*.py")}
    want: set[str] = set()
    for s in [*scripts_dir.glob("*.py"), *scripts_dir.glob("migrations/*.py")]:
        want |= set(re.findall(r'"([a-z0-9_.-]+\.py)"',
                               s.read_text(encoding="utf-8", errors="replace")))
    seen: set[str] = set()
    closure: set[str] = set()
    while want:
        name = want.pop()
        if name in seen:
            continue
        seen.add(name)
        if name in schema_steps:
            continue                    # имя шага схемы, а не звено (см. выше)
        src = proto_dir / name
        if not src.exists():
            continue
        closure.add(name)
        body = src.read_text(encoding="utf-8", errors="replace")
        want |= set(re.findall(r'"([a-z0-9_.-]+\.py)"', body))
        want |= {m + ".py" for m in re.findall(r"^\s*import\s+([a-z_][a-z0-9_]*)",
                                               body, re.M)}
    return closure


def imported_modules(path: pathlib.Path) -> set[str]:
    """Модули, которые файл зовёт настоящим `import` — на любой глубине, внутри функций тоже. Разбор, а не поиск
    по строкам: слово import в описании файла соседом не считается. Файл не разбирается — звать ему нечего."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and not n.level}
    return {name.split(".")[0] for name in names}


# ВОЗВРАТ PROTO (третий возврат, карточка #609, находка COORD, записка #5232): на Windows
# (core.autocrlf=true) файл контура и файл пакета НА ДИСКЕ — CRLF, а опора, пришедшая из
# истории пакета (`git show`), — LF: git сам приводит объекты к LF внутри истории и не
# трогает рабочее дерево при извлечении текста через `show`. cmd_merge раньше подавал
# git merge-file СЫРЫЕ байты всех трёх текстов — на CRLF-контуре опора расходилась с ОБЕИМИ
# сторонами на КАЖДОЙ строке, и «пересечений: 0» превращалось в «пересечений: 3» даже там,
# где обе правки не пересекались вовсе. same_text/digest выше эту беду не ловят — они только
# СРАВНИВАЮТ содержимое, а git merge-file сводит СТРОКИ, и ему нужны на входе одинаковые
# концы строк у всех трёх текстов, а не только равенство пары.
def line_ending_style(data: bytes) -> bytes:
    """Стиль концов строк файла — CRLF или LF, большинством голосов по строкам: голого \\r
    без следующего \\n git не оставляет, поэтому считаем долю CRLF среди ВСЕХ \\n. Файл без
    единого \\n (или пустой) — LF по умолчанию, менять в нём нечего."""
    total_lf = data.count(LF)
    if total_lf == 0:
        return LF
    crlf = data.count(CRLF)
    return CRLF if crlf * 2 >= total_lf else LF


def to_lf(data: bytes) -> bytes:
    """Привести к LF ПЕРЕД git merge-file — тот же приём, что у same_text/digest, но здесь
    результат идёт НА ВХОД внешней команде, а не в сравнение, поэтому оформлен отдельно."""
    return data.replace(CRLF, LF)


def from_lf(data: bytes, style: bytes) -> bytes:
    """Обратный ход to_lf: перевести LF-текст (выход git merge-file) в СТИЛЬ ФАЙЛА КОНТУРА —
    черновик обязан выглядеть так, будто его сохранили тем же редактором, что и весь файл."""
    return data if style == LF else data.replace(LF, style)


def git_history_root(path: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    """Есть ли у `path` полноценная git-история — спрошено у git, а не угадано по файлам.

    🩸 ВОЗВРАТ OPSSRE №1 (карточка #604 ③-1): прежняя проверка смотрела `(path / ".git").is_dir()`.
    Она ошибается в ДВЕ стороны разом:
      · выгрузка БЕЗ .git (архив, копия диска) — верно говорит «истории нет»;
      · git WORKTREE — у него `.git` это ФАЙЛ (`gitdir: .../worktrees/<имя>`), не каталог,
        и `.is_dir()` отвечает «не git» ОШИБОЧНО, хотя история там полная и доступна.
    Замер OPSSRE: на выгрузке без .git — 38 ложных находок из 45; на worktree — 44 из 45.
    `git rev-parse --git-dir` понимает ОБЕ формы — он и есть источник правды, не имя файла.

    🩸 ВОЗВРАТ OPSSRE №2 (карточка #604 ③-1в): `git rev-parse --git-dir` идёт ВВЕРХ по дереву
    каталогов, если у `path` нет своего `.git`, и находит .git ЧУЖОГО репозитория — например,
    `path` лежит подкаталогом внутри ДРУГОГО git-проекта (свой пакет скопирован в подпапку
    чужого репо). Прежняя редакция принимала такой найденный git ЗА ИСТОРИЮ ПАКЕТА и искала
    в НЕЙ — то есть не в той истории. Замер OPSSRE: 46 ложных «нет в истории» из 47 (и для
    закоммиченной, и для незакоммиченной внутри чужого репо копии — коммит тут ни при чём,
    беда в том, ЧЕЙ это .git). Различитель — `git rev-parse --show-prefix`: пусто ⇒ `path`
    САМ является корнем рабочего дерева найденного репозитория (историю берём); не пусто ⇒
    `path` — подкаталог ЧУЖОГО репозитория, историю не берём и называем корень чужого явно.

    🩸 ГРАНИЦА OPSSRE (повтор карточки #604 ③-1, записка #5116): репозиторий без единого
    коммита — `--git-dir` и `--show-prefix` отвечают как у настоящего, а история ПУСТА, и
    прежде это печаталось «в истории пакета такого содержимого нет», будто искали и не нашли.
    Различитель — `git rev-parse --verify -q HEAD`: отказ ⇒ коммитов нет, так и говорим.

    Возвращает (path, "") — история есть, опрашивай `path` как обычно;
    (None, причина) — истории нет, причина ДЛЯ ЧЕЛОВЕКА, а не код ошибки.
    """
    r = subprocess.run(["git", "-C", str(path), "rev-parse", "--git-dir"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        err = (r.stderr or "").strip()
        reason = ("источник не git-репозиторий" if "not a git repository" in err.lower()
                 else (err[:200] or "git rev-parse --git-dir отказал без сообщения"))
        return None, reason
    prefix = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-prefix"],
                            capture_output=True, text=True)
    if (prefix.stdout or "").strip():
        top = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
        outer_root = (top.stdout or "").strip() or "корень не определился"
        return None, f"каталог внутри другого репозитория ({outer_root})"
    head = subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "-q", "HEAD"],
                          capture_output=True, text=True)
    if head.returncode != 0:
        return None, "в репозитории-источнике нет ни одного коммита"
    return path, ""


def is_shallow_clone(repo: pathlib.Path) -> bool:
    """Спрошено у git (`--is-shallow-repository`), а не угадано по файлу `.git/shallow` —
    тот же класс ошибки, что и у git_history_root: у worktree `.git` не каталог, и путь
    `.git/shallow` там не существует НЕЗАВИСИМО от того, мелкий репозиторий или полный."""
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--is-shallow-repository"],
                       capture_output=True, text=True)
    return (r.stdout or "").strip() == "true"


def history_repo_for(source: str, src_dir: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    """Где искать историю пакета — общее место для ОБОИХ потребителей истории (карточка #609):
    отчёта по «❓» (find_version_span) и поиска опоры для --merge (find_version_by_fingerprint).

    Было раньше только внутри main() и звалось лишь когда есть хоть один «❓»; вынесено сюда
    без смены поведения — тот же выбор probe_dir (сам --source, если это папка, иначе
    скачанная копия) и та же дотяжка `--fetch --unshallow`, если клон был мелким (--depth 1).
    """
    source_as_dir = pathlib.Path(source)
    probe_dir = source_as_dir if source_as_dir.is_dir() else src_dir
    history_repo, reason = git_history_root(probe_dir)
    if history_repo is not None and is_shallow_clone(history_repo):
        subprocess.run(["git", "-C", str(history_repo), "fetch", "--unshallow"],
                       capture_output=True, text=True)
    return history_repo, reason


def find_version_span(repo: pathlib.Path, git_rel: str, target: bytes,
                      anchor_rev: str | None = None) -> dict:
    """Карточка #604 ③-2 (возврат OPSSRE): подпись несёт ДВЕ даты — появления версии И
    следующей смены, а не одну.

    ⚖️ ЧТО БЫЛО НЕ ТАК — НАЗВАНО ТОЧНО, а не пересказано наоборот. ДЕНЬ прежний код УЖЕ
    печатал верный — коммит, где версия ПОЯВИЛАСЬ (это и есть первое newest-first совпадение
    при обходе истории пути: `git log -- path` перечисляет только коммиты, менявшие путь,
    и одиночное совпадение — всегда коммит появления, второго такого не бывает, пока
    содержимое не встретится ПОВТОРНО после промежуточных правок). НЕВЕРНОЙ была ПОДПИСЬ —
    «последний раз совпадал с пакетом» звучит как «недавно», хотя дата могла быть месячной
    давности, а сколько версия провисела ПОСЛЕ появления, подпись не говорила вовсе. Живой
    пример OPSSRE: mention.py появился в этом виде 09.08 — ЭТУ дату прежний код и печатал
    верно — а пакет держал его так до 05.09; отсутствие второй даты («держали почти месяц»)
    и было находкой. Починка — не смена вычисляемой даты, а ДОБАВЛЕНИЕ второй.

    `anchor_rev`, если дан, ОГРАНИЧИВАЕТ историю ИМ И СТАРШЕ (при --rev не заглядываем ПОСЛЕ
    взятой версии — иначе «пакет сменил её» назвала бы смену, которую этот вызов сознательно
    не брал). Сравнение — ТО ЖЕ same_text, что и везде в инструменте.

    ⚖️ ВОЗВРАТ OPSSRE №2: `anchor_rev` может прийти ЗАГЛУШКОЙ (`UNKNOWN_VERSION` из fetch(),
    когда источник не сумел назвать свой HEAD) — отданная в `git log` как есть, она ломает
    сам вызов (git не понимает такую «версию», история для ВСЕХ файлов молча превращается
    в пустую, и правда «в истории нет» подменяется НЕПРАВДОЙ по той же форме). ВЫБОР — искать
    БЕЗ ГРАНИЦЫ (по всей истории источника), а не отказываться от дат: если версия и правда
    неизвестна, «не заглядывать в будущее после неё» бессмысленно само по себе — там нет
    ничего, после чего заглядывать. Отказ от дат в этом случае убрал бы то немногое верное,
    что мы всё ещё можем сказать (появление и смена внутри ВСЕЙ истории источника), не решив
    ничего взамен. Проверка — на вызывающей стороне (главный ход), не здесь: сюда обязаны
    приходить уже НАСТОЯЩИЙ коммит или None.

    Возвращает {"found": False} — в истории такого содержимого нет вовсе, ЭТО ОТДЕЛЬНЫЙ
    ответ от «истории нет» (git_history_root) — здесь история ЕСТЬ и была просмотрена.
    {"found": True, "date", "commit", "changed_date", "changed_commit"} — появление версии
    и следующая смена; changed_* пусты, если версия держится и сейчас (в границах anchor_rev).
    """
    args = ["git", "-C", str(repo), "log"]
    if anchor_rev:
        args.append(anchor_rev)
    args += ["--format=%H|%as", "--", git_rel]
    log = subprocess.run(args, capture_output=True, text=True)
    commits = [tuple(line.split("|", 1)) for line in (log.stdout or "").splitlines()
              if "|" in line]
    for i, (commit_hash, date) in enumerate(commits):
        show = subprocess.run(["git", "-C", str(repo), "show", f"{commit_hash}:{git_rel}"],
                              capture_output=True)
        if show.returncode == 0 and same_text(target, show.stdout):
            changed = commits[i - 1] if i > 0 else None
            return {"found": True, "date": date, "commit": commit_hash[:12],
                    "changed_date": changed[1] if changed else None,
                    "changed_commit": changed[0][:12] if changed else None}
    return {"found": False}


def find_version_by_fingerprint(repo: pathlib.Path, git_rel: str, fingerprint: str,
                                anchor_rev: str | None = None) -> dict:
    """ОПОРА файла (карточка #609): версия пакета в истории, чей отпечаток (digest()) равен
    `fingerprint` — ровно тому, что записан при установке или прошлом сведении
    (meta.template_files_sha). Найти её ТЕКСТОМ нужно для --merge: опору хранят отпечатком
    (числом), не байтами, а сводить нужно текст.

    Тот же обход истории пути, что у find_version_span (`git log -- git_rel`, новее→старше,
    `anchor_rev` не даёт заглянуть ПОСЛЕ взятой версии — тот же смысл, что там), но сравнение
    ДРУГОЕ: не same_text(target, ...) содержимого целиком, а digest(...) == fingerprint —
    опору ищем по отпечатку, а не по байтам (их с собой не носим).

    Возвращает {"found": False} — версии с таким отпечатком в просмотренной истории нет
    (клон может быть неполным, либо отпечаток — вовсе от другого источника);
    {"found": True, "date", "commit", "text": bytes, "changed": [(commit12, date), ...]} —
    сама версия (ТЕКСТ, нужен для git merge-file) и коммиты пакета, тронувшие путь ПОСЛЕ
    неё (новее→старше, в пределах anchor_rev; пустой список = пакет её держит и сейчас).
    """
    args = ["git", "-C", str(repo), "log"]
    if anchor_rev:
        args.append(anchor_rev)
    args += ["--format=%H|%as", "--", git_rel]
    log = subprocess.run(args, capture_output=True, text=True)
    commits = [tuple(line.split("|", 1)) for line in (log.stdout or "").splitlines()
              if "|" in line]
    for i, (commit_hash, date) in enumerate(commits):
        show = subprocess.run(["git", "-C", str(repo), "show", f"{commit_hash}:{git_rel}"],
                              capture_output=True)
        if show.returncode == 0 and digest(show.stdout) == fingerprint:
            changed = [(h[:12], d) for h, d in commits[:i]]   # новее найденной — их i штук
            return {"found": True, "date": date, "commit": commit_hash[:12],
                    "text": show.stdout, "changed": changed}
    return {"found": False}


# Подпись, которую сборка контура (init-group.py) кладёт в meta.template_source, когда у каталога
# пакета нет адреса origin. Это не адрес и не путь: забирать по ней нечего (карточка #668).
# Текст подписи живёт в init-group.py; что две стороны сходятся, держит приёмка
# bite-export-source.py — её контур собирает настоящая сборка из выгрузки пакета.
EXPORT_LABEL = re.compile(r"^локальный каталог (?P<dir>.+) \(не репозиторий\)$")


def export_label_dir(recorded: str | None) -> str | None:
    """→ каталог из подписи сборки, если запись источника — подпись выгрузки; иначе None."""
    found = EXPORT_LABEL.match((recorded or "").strip())
    return found.group("dir") if found else None


FULL_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def exact_commit(repo, ref: str) -> str | None:
    """Полный commit (40 знаков), на который указывает ref в репозитории repo; не разобрался — None."""
    done = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"],
                          capture_output=True, text=True)
    full = (done.stdout or "").strip().lower()
    return full if done.returncode == 0 and FULL_COMMIT.match(full) else None


def fetch(source: str, rev: str | None = None) -> tuple[pathlib.Path, str, bool, str | None]:
    """Возвращает каталог с шаблоном, его версию, признак «это временная копия» и ПОЛНЫЙ commit.

    Четвёртое значение — полный commit (40 знаков) только там, где забранное дерево равно ему в точности:
    git archive названной версии из локальной папки и клон по адресу (HEAD клона). Локальная папка как есть
    (без --rev) — None: рабочая копия может отличаться от HEAD, называть её commit значило бы назвать неправду.

    🩸 УБОРКА ЗДЕСЬ БЫЛА — И МОЛЧА НЕ РАБОТАЛА (замер PROTO 2026-08-24 16:39 UTC).
    Стояло `shutil.rmtree(..., ignore_errors=True)` в двух блоках finally, то есть
    на всех путях выхода. И всё равно во временном каталоге машины лежало 245 копий
    репозитория образца.
    ```
    опыт на КОПИИ одного из остатков:
      rmtree(ignore_errors=True) .............. каталог ОСТАЛСЯ
      rmtree со снятием метки только-чтения ... каталог удалён
    ```
    ⇒ `git clone` помечает файлы внутри `.git` только для чтения; Windows не даёт их
    удалить, а `ignore_errors=True` ГЛОТАЕТ этот отказ. Уборка выполнялась, ничего
    не убирала и ни разу об этом не сказала.
    🎯 Класс наш же и записанный: **молчащий отказ читается как успех.** Здесь он
    прожил дольше обычного именно потому, что уборка была НАПИСАНА — её наличие
    закрывало вопрос, а проверял ли кто-нибудь её действие, никто не спрашивал.
    ⚖️ И заявка называла причину иначе — «уборка стои́т не на всех путях выхода».
    Пути были все; ложным было не место, а действие.
    """
    local = pathlib.Path(source)
    if local.is_dir():
        if rev:
            # 🪤 --rev У ЛОКАЛЬНОЙ ПАПКИ (карточка #604 ②а): рабочую копию источника НЕ
            # трогаем — ни checkout, ни ветку. Нужную версию достаём git archive во
            # ВРЕМЕННЫЙ каталог; local остаётся ровно тем, чем был до вызова.
            resolved = subprocess.run(["git", "-C", str(local), "rev-parse", rev],
                                      capture_output=True, text=True)
            if resolved.returncode != 0:
                sys.exit(f"⛔ НЕ ЗАБРАЛОСЬ: версии {rev} нет в {source} "
                         f"(рабочая копия источника НЕ ТРОНУТА):{NEWLINE}   "
                         + (resolved.stderr or "").strip()[:400])
            commit = (resolved.stdout or "").strip()
            archive = subprocess.run(["git", "-C", str(local), "archive", "--format=tar", commit],
                                     capture_output=True)
            if archive.returncode != 0:
                sys.exit(f"⛔ НЕ ЗАБРАЛОСЬ: git archive версии {rev} из {source} не удался:"
                         f"{NEWLINE}   "
                         + (archive.stderr or b"").decode("utf-8", "replace").strip()[:400])
            tmp = mezo_stand.new("gordi-src-")
            untar = subprocess.run(["tar", "-x", "-C", str(tmp)], input=archive.stdout)
            if untar.returncode != 0:
                mezo_stand.release(tmp)  # уборка отложена до исхода прогона
                sys.exit(f"⛔ НЕ ЗАБРАЛОСЬ: распаковка версии {rev} из {source} не удалась.")
            # В распаковке git нет, и сборка службы не узнала бы адрес своего исходника: origin папки кладём рядом с
            # исходниками. Файлом, а не аргументом install: модуль установки берётся из источника, и версия, которая
            # файла не знает, его просто не прочтёт. Логин и пароль убираются ДО записи: при отказе папка остаётся на диске.
            origin = subprocess.run(["git", "-C", str(local), "remote", "get-url", "origin"], capture_output=True)
            service = tmp / "vnext" / "service"
            if origin.returncode == 0 and service.is_dir():
                url = re.sub(r"^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/]*@", r"\1", origin.stdout.decode("utf-8", "replace").strip())
                (service / "build-source-url.txt").write_text(url + "\n", encoding="utf-8", newline="\n")
            return tmp, commit[:12], True, exact_commit(local, commit)
        rev_out = subprocess.run(["git", "-C", str(local), "rev-parse", "HEAD"],
                             capture_output=True, text=True)
        return local, (rev_out.stdout or "").strip()[:12] or UNKNOWN_VERSION, False, None
    tmp = mezo_stand.new("gordi-src-")
    # 🪤 --rev У URL-ИСТОЧНИКА (карточка #604 ②а): --depth 1 везёт только последний коммит,
    # а нужный может быть в истории. Клонируем ПОЛНОСТЬЮ и берём коммит из неё, а не гадаем.
    clone_cmd = (["git", "clone", source, str(tmp)] if rev else
                ["git", "clone", "--depth", "1", source, str(tmp)])
    r = subprocess.run(clone_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона
        sys.exit(f"⛔ НЕ ЗАБРАЛОСЬ из {source}:{NEWLINE}   "
                 + (r.stderr or "").strip()[:400]
                 + f"{NEWLINE}   Это НЕ «обновлений нет» — источник недоступен.")
    if rev:
        co = subprocess.run(["git", "-C", str(tmp), "checkout", "--detach", rev],
                            capture_output=True, text=True)
        if co.returncode != 0:
            mezo_stand.release(tmp)
            sys.exit(f"⛔ НЕ ЗАБРАЛОСЬ: версии {rev} нет в {source}:{NEWLINE}   "
                     + (co.stderr or "").strip()[:400])
    rev_out = subprocess.run(["git", "-C", str(tmp), "rev-parse", "HEAD"],
                         capture_output=True, text=True)
    return tmp, (rev_out.stdout or "").strip()[:12], True, exact_commit(tmp, "HEAD")


FETCH_REFUSAL_HEAD = "⛔ НЕ ЗАБРАЛОСЬ"


def fetch_noting_refusal(db, source: str, rev: str | None = None):
    """fetch(), а при его отказе «⛔ НЕ ЗАБРАЛОСЬ…» — событие об этом (класс tool:update-tools:fetch-failed) первой
    строкой отказа, МОЛЧА, через scripts/mezo_improve.py; затем тот же отказ дальше — текст и код прежние.
    Пишется и в запуске-плане (без --apply): план обещает не трогать УСТАНОВКУ, а не базу координации, и отказ
    получения пакета случается именно в плане. Событие пишется, только когда программа работает с живой базой
    контура; работая с копией, не пишет никуда."""
    try:
        return fetch(source, rev=rev)
    except SystemExit as e:
        if isinstance(e.code, str) and e.code.startswith(FETCH_REFUSAL_HEAD):
            try:
                import mezo_improve
                mezo_improve.record_refusal(__file__, db, "fetch-failed", e.code.split(NEWLINE, 1)[0], 1)
            except Exception:  # noqa: BLE001 — запись события не вправе заслонить отказ
                pass
        raise


def print_pack_rules_summary(db_path: pathlib.Path, tools_dir: pathlib.Path,
                             src_dir: pathlib.Path) -> None:
    """Строка о правилах пакета в конце прогона (карточка #608, шаг 3) — печатается и в
    плане (без --apply), и после --apply, тем же rules-from-pack.py --summary, которым
    контур сверяется сам. --source — СКАЧАННЫЙ источник, который update-tools уже держит
    (src_dir), а не meta.template_checkout: тот ключ update-tools не пишет и не читает.

    ⛔ НЕ МЕНЯЕТ КОД ВЫХОДА ОБНОВЛЕНИЯ: что бы rules-from-pack.py ни ответил, исход самого
    update-tools этим не сдвигается — здесь только печать, коды выхода не пробрасываются.
    """
    rfp = tools_dir / "rules-from-pack.py"
    if not rfp.exists():
        # ⚖️ ВОЗВРАТ PROTO: «приедет этим обновлением» — правда, только если источник его
        # ДЕЙСТВИТЕЛЬНО несёт. Источник без него — правды в «приедет» нет, и молчать об
        # этом тоже нельзя: назвать оба места, где инструмента нет, а не одно из двух.
        if (src_dir / "scripts" / "rules-from-pack.py").exists():
            print("сверка правил пакета: инструмента rules-from-pack.py у контура нет — он "
                  "приедет этим обновлением")
        else:
            print("сверка правил пакета: инструмента rules-from-pack.py нет ни у контура, "
                  "ни в источнике")
        return
    env = dict(os.environ)
    env.pop("MEZO_CONTAINER", None)   # своя среда — живой контур вызывающего сюда не путаем
    r = subprocess.run(
        [sys.executable, str(rfp), "--summary", "--db", str(db_path), "--source", str(src_dir)],
        capture_output=True, text=True, timeout=120, env=env)
    if r.returncode == 0:
        print((r.stdout or "").strip())
        return
    # ⛔ КОД 2 (И ЛЮБОЙ ДРУГОЙ) — ПЕЧАТАЕМ ЕГО ПРИЧИНУ, НЕ МОЛЧИМ (требование карточки #608).
    reason_lines = [ln for ln in ((r.stderr or "") + (r.stdout or "")).splitlines() if ln.strip()]
    reason = reason_lines[-1] if reason_lines else "(без сообщения)"
    print(f"сверка правил пакета: rules-from-pack.py отказал (код {r.returncode}) — {reason}")


def print_words_summary(db_path: pathlib.Path, tools_dir: pathlib.Path, src_dir: pathlib.Path,
                        *, record: bool) -> None:
    """Счёт внутренних слов в базе контура и готовый вопрос владельцу — в конце плана и после --apply.
    record — запомнить счёт и роль, которая спросит (только после --apply: план в базу не пишет).
    Как и у сверки правил выше, код выхода обновления от этой печати не зависит."""
    counter = tools_dir / "clean-words.py"
    if not (src_dir / "scripts" / counter.name).exists():
        # В этой версии пакета программы нет, а у контура она осталась от более новой (возврат --back, --rev): звать её
        # нельзя — модули, на которых она стоит, уже прежние.
        if counter.exists():
            print(f"🔤 внутренние слова в базе не посчитаны: в этой версии пакета программы {counter.name} нет")
        return
    if not counter.exists():
        print("🔤 внутренние слова в базе: их считает clean-words.py — он приедет этим обновлением")
        return
    env = dict(os.environ)
    env.pop("MEZO_CONTAINER", None)   # своя среда — живой контур вызывающего сюда не путаем
    r = subprocess.run([sys.executable, str(counter), "check", "--summary", "--db", str(db_path), "--source", str(src_dir),
                        *(["--record"] if record else [])],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    said = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    if r.returncode == 0:
        print("\n".join(said))
    else:
        print(f"🔤 внутренние слова в базе не посчитаны: {counter.name} отказал (код {r.returncode}) — "
              f"{said[0] if said else '(без сообщения)'}")


# ── СВЕДЕНИЕ (карточка #609): --merge / --accept-merge ─────────────────────────────────
# ЗАМЫСЕЛ (тот же, что у правил в карточке #608, rules-from-pack.py --merge/--adopt): три
# текста, не два. Сравнить «ваш текст» с «текстом пакета» напрямую нельзя — не видно, кто
# менял. Третья точка — ОПОРА: версия пакета, от которой контур когда-то пошёл. У правил
# опору хранит отдельный ключ meta (pack_rules_base); у скриптов она УЖЕ есть — это
# meta.template_files_sha, отпечаток, который update-tools пишет при каждой установке и
# каждом взятии свежего. Не нужно заводить второе хранилище — нужно только уметь по этому
# отпечатку найти ТЕКСТ версии в истории пакета (find_version_by_fingerprint выше).
#
# ⚖️ ЧЕГО ЭТО НЕ ДЕЛАЕТ, названо прямо (то же «Не входит», что в карточке): --merge не
# сводит АВТОМАТИЧЕСКИ без роли — при пересечениях черновик несёт отметки, и --accept-merge
# отказывает, пока они не убраны. Файлам без отпечатка установки («❓») сводить нечем: опору
# найти нечем, и это говорится прямо, а не молчится (граница названа в самой командной строке).

def merge_work_root(tools: pathlib.Path) -> pathlib.Path:
    """Где лежат черновики сведения — РЯДОМ со скриптами контура, а не в общем временном
    месте (mezo_stand.new()): тот каталог убирается по исходу ОДНОГО запуска процесса, а
    черновик обязан пережить его — между --merge и его разбором ролью и --accept-merge
    обычно проходит ОТДЕЛЬНЫЙ запуск. Живой файл при этом не трогается — черновик лежит
    в СВОЕЙ папке, не поверх tools/<rel>."""
    return tools.parent / "merge-work"


def draft_slug(rel: pathlib.Path) -> str:
    return str(rel).replace(chr(92), "/").replace("/", "__")


def draft_paths(tools: pathlib.Path, rel: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    d = merge_work_root(tools) / draft_slug(rel)
    return d / rel.name, d / "meta.json"


def cmd_merge(tools: pathlib.Path, src_index: dict, git_rel_of: dict, fingerprints: dict,
             history_repo: pathlib.Path | None, history_unavailable: str | None,
             rel_arg: str, rev: str) -> int:
    """Свести опору · ваш текст · пакет для ОДНОГО файла контура. Живой файл НЕ трогается —
    только черновик рядом (draft_paths). git merge-file сам сводит непересекающиеся правки;
    пересечения помечает отметками — их разбирает роль (языковая модель), не этот код."""
    rel = pathlib.Path(rel_arg)
    mine = tools / rel
    if not mine.exists():
        sys.exit(f"⛔ файла «{rel_arg}» у контура нет — сводить нечего")
    if rel not in src_index:
        sys.exit(f"⛔ файла «{rel_arg}» нет в источнике — сводить не с чем")
    pack_bytes = src_index[rel].read_bytes()
    mine_bytes = mine.read_bytes()
    if same_text(mine_bytes, pack_bytes):
        sys.exit(f"⛔ «{rel_arg}»: ваш текст и текст пакета уже совпадают дословно — "
                 f"сводить нечего")
    fp = fingerprints.get(str(rel).replace(chr(92), "/"))
    if fp is None:
        sys.exit(f"⛔ опору найти нечем: у «{rel_arg}» нет отпечатка установки — различить, "
                 f"с какой версии пакета он пошёл, нечем (см. «❓» в обычном прогоне)")
    if history_repo is None:
        sys.exit(f"⛔ опору найти нечем: истории пакета нет — {history_unavailable}")
    git_rel = git_rel_of.get(rel)
    if not git_rel:
        sys.exit(f"⛔ опору найти нечем: путь «{rel_arg}» не встретился внутри истории пакета")
    # 🪤 ВОЗВРАТ OPSSRE №2 — та же граница, что и у bound в main() (см. комментарий там):
    # rev может прийти ЗАГЛУШКОЙ UNKNOWN_VERSION, и в git log её нельзя отдавать как есть.
    bound = rev if rev != UNKNOWN_VERSION else None
    found = find_version_by_fingerprint(history_repo, git_rel, fp, anchor_rev=bound)
    if not found.get("found"):
        sys.exit(f"⛔ опору найти нечем: версия с отпечатком установки «{fp}» в истории "
                 f"пакета не встретилась (клон может быть неполным)")
    opora_bytes = found["text"]

    draft_path, meta_path = draft_paths(tools, rel)
    draft_path.parent.mkdir(parents=True, exist_ok=True)
    # ВОЗВРАТ PROTO (третий возврат, карточка #609): стиль концов строк — у ФАЙЛА КОНТУРА,
    # а не у опоры и не у пакета (тот, кто будет читать черновик глазами и редактором,
    # правит именно файл контура). Все три текста, что видит git merge-file, приводятся
    # к LF — иначе на CRLF-контуре опора (из истории, LF) расходится с обеими сторонами на
    # КАЖДОЙ строке, и честные непересекающиеся правки превращаются в ложные пересечения
    # (находка COORD, записка #5232). Черновик на выходе переводится ОБРАТНО в стиль файла
    # контура — иначе роль получит черновик, у которого концы строк внезапно сменились без
    # единой её правки, и следующий git diff будет шуметь по всему файлу.
    circuit_style = line_ending_style(mine_bytes)
    circuit_style_name = "CRLF" if circuit_style == CRLF else "LF"
    print(f"концы строк файла контура: {circuit_style_name} — "
          "опора/ваш текст/пакет перед сведением приведены к LF, черновик — обратно в этот стиль")
    # ⚡ ИМЕНА ВРЕМЕННЫХ ФАЙЛОВ — ПО-АНГЛИЙСКИ (слово владельца: код и имена — по-английски;
    # печатаемый человеку текст — по-русски). Подписи -L у git merge-file ниже ОСТАЮТСЯ
    # русскими — их читает человек, разбирая черновик, это не имя, а показываемый текст.
    ours_f = draft_path.parent / "_ours.tmp"
    base_f = draft_path.parent / "_base.tmp"
    theirs_f = draft_path.parent / "_theirs.tmp"
    ours_f.write_bytes(to_lf(mine_bytes))
    base_f.write_bytes(to_lf(opora_bytes))
    theirs_f.write_bytes(to_lf(pack_bytes))
    r = subprocess.run(
        ["git", "merge-file", "-p",
         "-L", MERGE_LABEL_OURS,
         "-L", f"опора (пакет от {found['date']}, коммит {found['commit']})",
         "-L", MERGE_LABEL_THEIRS, str(ours_f), str(base_f), str(theirs_f)],
        capture_output=True)
    for f in (ours_f, base_f, theirs_f):
        f.unlink(missing_ok=True)
    if r.returncode < 0:
        sys.exit(f"⛔ git merge-file не сумел сравнить тексты (код {r.returncode}): "
                 + (r.stderr or b"").decode("utf-8", "replace").strip()[:400])
    draft_bytes = from_lf(r.stdout, circuit_style)
    draft_path.write_bytes(draft_bytes)
    conflicts = count_conflicts(draft_bytes)
    meta = {"rel": str(rel).replace(chr(92), "/"), "pack_fingerprint": digest(pack_bytes),
            "pack_rev_at_merge": rev, "opora_fingerprint": fp,
            "opora_commit": found["commit"], "opora_date": found["date"]}
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"опора: версия пакета от {found['date']} (коммит {found['commit']})")
    print(f"черновик: {draft_path}")
    print(f"пересечений: {conflicts}")
    if conflicts:
        print("⚖️ в черновике остались отметки пересечения (<<<<<<< / ======= / >>>>>>>) — "
              "их обязана разобрать роль (прогони свои проверки после), затем повтори тем "
              f"же именем: --accept-merge {rel_arg} --apply")
    else:
        print(f"пересечений нет — черновик несёт ОБЕ правки; живой файл НЕ тронут. Принять: "
              f"--accept-merge {rel_arg} --apply")
    return 0


def cmd_accept_merge(db_path: pathlib.Path, tools: pathlib.Path, rel_arg: str,
                     apply: bool) -> int:
    """Принять черновик, оставленный --merge: отказ, если в нём ещё есть отметки
    пересечения; иначе — живой файл получает черновик, а опора (meta.template_files_sha)
    переходит на версию пакета, с КОТОРОЙ сводили (сохранена в meta.json рядом с черновиком
    при самом --merge — не пересчитывается заново, чтобы --accept-merge не зависел от
    источника и не звал сеть повторно)."""
    rel = pathlib.Path(rel_arg)
    draft_path, meta_path = draft_paths(tools, rel)
    if not draft_path.exists() or not meta_path.exists():
        sys.exit(f"⛔ черновика для «{rel_arg}» нет — сначала --merge {rel_arg}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    draft_bytes = draft_path.read_bytes()
    if conflict_marker_lines(draft_bytes):
        sys.exit(f"⛔ в черновике «{draft_path}» остались отметки пересечения — разбери их "
                 f"и сохрани файл, затем повтори --accept-merge {rel_arg} --apply")
    if not apply:
        print(f"[ХОЛОСТОЙ ПРОГОН] принял бы «{rel_arg}»: живой файл получит черновик, опорой "
              f"станет версия пакета, с которой сводили (отпечаток {meta['pack_fingerprint']}, "
              f"ревизия пакета при сведении {meta.get('pack_rev_at_merge', '?')}). "
              f"Для записи — флаг --apply.")
        return 0
    mine = tools / rel
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_bytes(draft_bytes)

    conn = connect(db_path)
    got = {k: v for k, v in conn.execute("SELECT key, value FROM meta")}
    fingerprints = json.loads(got.get("template_files_sha") or "{}")
    fingerprints[meta["rel"]] = meta["pack_fingerprint"]
    put_manifest(conn, [("template_files_sha", json.dumps(fingerprints, ensure_ascii=False))])
    conn.commit()
    conn.close()

    for p in (draft_path, meta_path):
        p.unlink(missing_ok=True)
    try:
        draft_path.parent.rmdir()
    except OSError:
        pass   # не пусто (чужой мусор) или занято — не повод падать на уборке черновика

    print(f"✅ принято: {rel_arg} — опора файла теперь версия пакета, с которой сводили "
          f"(отпечаток {meta['pack_fingerprint']})")
    print("   файл по-прежнему отличается от пакета (в нём ваша правка) — следующий обычный "
          "прогон снова покажет «✋ ПРАВЛЕН У ТЕБЯ», но с отметкой «пакет после опоры не "
          "менял»; прежняя опора в выводе не встретится.")
    print(f"👉 если правка контура полезна не только вам — предложи её в пакет: "
          f"python {GORDI_ISSUE_PY} create --role <координатор> --title \"...\" "
          f"--body-file <файл с ## ЗАМЕР / ## КЛАСС / ## ПРЕДЛОЖЕНИЕ> --dry-run "
          f"(форма — как у rules-from-pack.py --propose)")
    return 0


HELP_SECOND_DIR = """ВТОРОЙ КАТАЛОГ УСТАНОВКИ (необязательно; карточка #678).
  Файл путей контура (.mezosync/local/paths.json) может нести ключ prototype_install_dir — каталог,
  куда поставлены файлы vnext/prototype пакета (например, <контейнер>/vnext-tools;
  относительный путь считается от контейнера).
  · Ключа нет — поведение прежнее, потребителей это не касается.
  · Ключ есть — файл vnext/prototype/*.py, который УЖЕ лежит в этом каталоге, сравнивается и
    ставится ТУДА: те же разряды «+ ≠ ✋ ❓», та же история пакета. Звено, которое уже лежит во
    втором каталоге, в каталог рабочих скриптов не кладётся. План называет каталог каждого файла.
  · Отпечатки установки файлов второго каталога пишутся с приставкой «prototype-dir::/» (одни и те
    же имена бывают в обоих каталогах); --record-only снимает отпечатки и со второго каталога.
  · Ничего не удаляется, ставятся только файлы .py. Сведение (--merge) для файлов второго
    каталога не работает — их правку сводят руками.
ШАГИ СХЕМЫ (scripts/migrations/*.py) получают отпечатки установки тем же ключом «migrations/<имя>»
  и при --apply, и при --record-only; имя шага схемы звеном vnext/prototype не считается.
"""


def load_wall_module(src_dir: pathlib.Path):
    """mezo_wall ИЗ ИСТОЧНИКА выпуска (загрузка по пути), а не установленная копия: установленной может
    не быть вовсе или она старее выпуска. Модуля в источнике нет — None."""
    path = src_dir / "scripts" / "mezo_wall.py"
    if not path.is_file():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("mezo_wall_from_source", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def same_version(a: str | None, b: str | None) -> bool:
    """Один ли это commit: сокращения бывают разной длины."""
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def previous_version(recorded: str | None, installed: str | None) -> dict:
    """Запись о версии, стоявшей до установленной. Записи нет, она испорчена, commit в ней не назван или говорит она не
    об установленной версии — {}. Последнее бывает, когда версию после записи сменил установщик, который её не ведёт."""
    try:
        found = json.loads(recorded or "{}")
    except ValueError:
        return {}
    known = isinstance(found, dict) and found.get("commit") and same_version(found.get("replaced_by"), installed)
    return found if known else {}


def refusal_against_version(db: pathlib.Path, src_dir: pathlib.Path) -> tuple[list[str], str]:
    """Таблицы, где база отказывает записи мимо службы так, что ставимая версия осталась бы без записи, и почему. Причин две:
    триггер передаёт функции отказа имя таблицы, а служба этой версии знает её только без имени, — откажет и служба; либо
    версия об отказе на таблице не знает (нет в GUARD_TABLES её mezo_wall.py), а её программы пишут туда сами. Запись
    ищется поиском по тексту: таблицу, чьё имя подставлено из переменной, он не видит."""
    wall_mod = load_wall_module(src_dir)
    prefix = getattr(wall_mod, "GUARD_PREFIX", "gordi_wall_guard_")
    conn = connect(db)
    try:
        triggers = conn.execute(
            "SELECT tbl_name, sql FROM sqlite_master WHERE type='trigger' AND name GLOB ?", (prefix + "*",)).fetchall()
    finally:
        conn.close()
    refusing = {table for table, _ in triggers}
    by_name = {table for table, sql in triggers if f"('{table}')" in sql}
    expected = getattr(wall_mod, "guard_expected", dict)().values()
    if by_name and not any(re.search(r"\('\w+'\)", sql) for sql in expected):
        return sorted(by_name), "служба этой версии имени таблицы не понимает: база отказала бы и ей"
    unknown = refusing - set(getattr(wall_mod, "GUARD_TABLES", ()))
    if not unknown:
        return [], ""
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in sorted((src_dir / "scripts").rglob("*.py"))]
    return sorted(table for table in unknown
                  if any(re.search(rf"\b(?:INTO|UPDATE|DELETE\s+FROM)\s+{re.escape(table)}\b", text) for text in texts)), \
        "инструменты этой версии пишут в них сами и остановились бы на первой записи"


def knows_pointer(src_dir: pathlib.Path) -> bool:
    """Умеет ли версия пакета работать при включённом отказе чтения мимо службы: находит ли она базу за указателем."""
    paths = src_dir / "scripts" / "mezo_paths.py"
    return paths.is_file() and "def real_db(" in paths.read_text(encoding="utf-8", errors="replace")


def put_manifest(conn, pairs) -> None:
    """Записать пары «ключ, значение» в meta. Ключ не из MANIFEST_KEYS — ошибка программы, такая пара не пишется."""
    for key, value in pairs:
        if key not in MANIFEST_KEYS:
            raise KeyError(f"ключ {key} не объявлен в MANIFEST_KEYS этой программы")
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def hooks_module(src_dir: pathlib.Path):
    """mezo_hooks.py версии, которую ставят. В версии пакета без него — свой: он и снимет строки, которым некуда вести."""
    path = src_dir / "scripts" / "mezo_hooks.py"
    if not path.is_file():
        return mezo_hooks
    import importlib.util
    spec = importlib.util.spec_from_file_location("mezo_hooks_of_version", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cmd_hooks(db: pathlib.Path, tools: pathlib.Path, record: dict, a) -> int:
    """--restore-hooks, --hook-off, --hook-on: строки hook по файлам, которые уже стоят. Источник не нужен, версия не меняется."""
    record["off"] = sorted((set(record.get("off", mezo_hooks.OFF_AT_BIRTH)) | set(a.hook_off)) - set(a.hook_on))
    known = mezo_hooks.shipped(tools / "hooks").handlers
    strangers = [name for name in (*a.hook_off, *a.hook_on) if name not in known]
    if strangers:
        print(f"⛔ нет такого обработчика: {', '.join(strangers)}. Есть: {', '.join(known)}. Ничего не записано.")
        return 2
    try:
        planned = mezo_hooks.plan(tools, tools / "hooks", record, a.restore_hooks)
    except mezo_hooks.SettingsRefused as e:
        print(f"⛔ hook контура не изменены: {e}")
        return 1
    print(f"hook контура ({planned.path.as_posix()}): " + (f"{NEWLINE}   ".join(planned.words) or "менять нечего"))
    held = mezo_hooks.held_by_hand(planned, tools / "hooks", a.hook_off, a.hook_on)
    if held:
        keys = " ".join([*(f"--hook-off {name}" for name in a.hook_off), *(f"--hook-on {name}" for name in a.hook_on)])
        print(f"⛔ ничего не записано: строку в настройках меняли руками ({', '.join(held)}), и обработчик остался бы как был. "
              f"Заменить её строкой пакета: update-tools.py --restore-hooks {keys} --apply")
        return 1
    if not a.apply:
        print("[ПЛАН] Ничего не записано. Записать: тот же вызов с --apply")
        return 0
    if not write_hooks(mezo_hooks, planned, db):
        return 1
    conn = connect(db)
    put_manifest(conn, [(mezo_hooks.RECORD_KEY, json.dumps(planned.record, ensure_ascii=False))])
    conn.commit()
    conn.close()
    print("✅ Записано. Проверить: verify-install.py; работают ли строки в уже открытом чате, скажет там час последнего запуска")
    return 0


def write_hooks(hooks, planned, db: pathlib.Path) -> bool:
    """Записать настройки, прежний файл — копией рядом с отданными по --release. False — не вышло, причина напечатана."""
    keep = (pathlib.Path(db).resolve().parent / RELEASED_DIR_NAME / time.strftime("%Y%m%d-%H%M%SZ", time.gmtime())
            / "settings.json")
    try:
        if planned.changed and hooks.write(planned, keep):
            print(f"   прежний файл настроек сохранён: {keep.as_posix()}")
    except OSError as e:
        print(f"⚠️ hook контура НЕ поставлены: {e}")
        return False
    return True


def damaged_refusal(db: pathlib.Path, tools: pathlib.Path) -> str | None:
    """Слова о повреждённом отказе записи мимо службы: у части таблиц триггеров нет или их текст чужой. Обычно их унёс шаг схемы,
    пересобравший таблицу. None — отказ цел или не включён."""
    wall_mod = load_wall_module(tools.parent) if (tools / "mezo_wall.py").is_file() and tools.name == "scripts" else None
    if not hasattr(wall_mod, "guard_state"):
        return None
    conn = connect(db)
    try:
        state, _found, words = wall_mod.guard_state(conn)
    finally:
        conn.close()
    step = (tools / "migrations" / "20261203-wall-write-guard.py").as_posix()
    return f"{words}. Починить: python {step}" if state == "broken" else None


def reads_the_base(tools: pathlib.Path, db: pathlib.Path) -> str | None:
    """Работают ли поставленные инструменты с этой базой: set-rule.py --list — чтение, и у версий со службой идёт через
    неё. None — работают; иначе причина. Шаги схемы назад не идут, поэтому прежние инструменты встречают новую базу."""
    client = tools / "set-rule.py"
    env = dict(os.environ)
    env.pop("MEZO_CONTAINER", None)   # своя среда — живой контур вызывающего сюда не путаем
    r = subprocess.run([sys.executable, str(client), "--list", "--db", str(db)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    said = [ln.strip() for ln in (r.stderr + NEWLINE + r.stdout).splitlines() if ln.strip()]
    return None if r.returncode == 0 else f"{client.name} --list: код {r.returncode} — {said[0] if said else 'вывода нет'}"


def applied_steps(db: pathlib.Path) -> set[str]:
    """Имена шагов схемы, записанных в журнале базы. Журнала нет — пусто."""
    conn = connect(db)
    try:
        return {str(row[0]) for row in conn.execute("SELECT version FROM schema_migrations")}
    except sqlite3.OperationalError:
        return set()
    finally:
        conn.close()


def wall_plan(src_dir: pathlib.Path, wall_dir: pathlib.Path, commit: str | None = None) -> dict:
    """Что будет со службой при обновлении. Ничего не собирает и не пишет.
    kind: skip (в источнике службы нет) · stands (уже стоит) · kept (не действует, но её сборка лежит у контура) ·
    will (будет поставлена) · refuse (поставить нечем).
    Ключи: line (строка плана), mod, service, digest.
    commit — тот же полный commit, который будет назван установке: готовую сборку из источника план судит
    ТЕМ ЖЕ условием, что install (commit не назван или равен вшитому в сборку), иначе план обещал бы сборку,
    которую установка не возьмёт."""
    service = src_dir / "vnext" / "service"
    mod = load_wall_module(src_dir)
    if mod is None or not (service / "GordiWall" / "GordiWall.csproj").is_file():
        return {"kind": "skip", "line": "служба: в источнике её нет — пропущено"}
    digest = mod.source_digest(service)
    name = digest[:mod.DIGEST_SHORT]
    out = {"mod": mod, "service": service, "digest": digest}
    try:
        current = (wall_dir / mod.CURRENT_NAME).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        current = ""
    if current == name:
        try:
            mod.verify_folder(wall_dir / name, digest)
            return {**out, "kind": "stands", "line": f"служба: отпечаток {name} — стоит"}
        except mod.WallError:
            pass                        # current.txt называет каталог, но он не цел — ставить заново
    else:
        try:                            # прежние сборки остаются рядом с действующей, и install берёт такую первой
            mod.verify_folder(wall_dir / name, digest)
            return {**out, "kind": "kept",
                    "line": f"служба: отпечаток {name} — будет поставлена при --apply (сборка уже лежит у контура)"}
        except mod.WallError:
            pass
    how, ready_note = None, "готовой сборки в источнике нет"
    try:
        ready = mod.verify_folder(service / "wall-build" / name, digest)
        if commit is None or ready.get("commit") == commit:
            how = "готовая сборка из источника"
        else:
            ready_note = "готовая сборка в источнике собрана с другим commit и не годится"
    except mod.WallError:
        pass
    if how is None:
        try:
            _dotnet, sdk = mod.find_dotnet_sdk()
        except mod.WallError as e:
            return {**out, "kind": "refuse",
                    "line": f"⛔ служба: отпечаток {name} — поставить нечем: {e}; {ready_note}"}
        how = f"dotnet SDK {sdk}"
    return {**out, "kind": "will", "line": f"служба: отпечаток {name} — будет поставлена при --apply ({how})"}


def main() -> int:
    ap = argparse.ArgumentParser(description="забрать свежие инструменты из общего репозитория",
                                 epilog=HELP_SECOND_DIR,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", help="путь или URL; по умолчанию — записанный при сборке контура")
    ap.add_argument("--apply", action="store_true", help="записать (без него — только план)")
    # 🪤 КОНТУР-АВТОР ШАБЛОНА НЕ МОЖЕТ ЗАБИРАТЬ ИЗ НЕГО ФАЙЛЫ: его живые инструменты — ИСТОЧНИК
    # правок, а не отставшая копия, и «обновление» затёрло бы работу в обратную сторону.
    # Но происхождение записать ему всё равно нужно: 19.08 выяснилось, что мы сами не можем
    # ответить, на какой версии шаблона живём. ⇒ отдельный режим: записать и ничего не трогать.
    ap.add_argument("--record-only", action="store_true",
                    help="только записать источник и версию в контур, файлы НЕ трогать")
    ap.add_argument("--overwrite-unknown", action="store_true",
                    help="перезаписать и те файлы, у которых нет отпечатка установки "
                         "(различить свою правку нечем — согласие называется явно)")
    ap.add_argument("--rev", default=None,
                    help="взять из источника РОВНО этот коммит, а не HEAD/latest "
                         "(карточка #604 ②а)")
    ap.add_argument("--back", action="store_true",
                    help="вернуть инструменты и службу версии, которая стояла до последнего обновления: "
                         "commit берётся из записи контура. Без --apply — план. Повторный --back "
                         "возвращает на новую. Шаги схемы, правила свода и файлы, которых в той "
                         "версии не было, остаются; обработчики hook уходят в <каталог базы>/released/")
    ap.add_argument("--record-source", action="store_true",
                    help="ЗАПИСАТЬ meta.template_source этим --source, даже если источник "
                         "уже записан. Без флага источник в meta трогается только при первой "
                         "записи (карточка #604 ②б) — разовый --source в постоянную запись "
                         "не превращается")
    ap.add_argument("--merge", metavar="ФАЙЛ", default=None,
                    help="свести опору · ваш текст · текст пакета для файла контура, "
                         "правленого у себя (карточка #609); черновик — В СТОРОНУ, живой "
                         "файл не трогается")
    ap.add_argument("--accept-merge", dest="accept_merge", metavar="ФАЙЛ", default=None,
                    help="принять черновик --merge (нужен --apply): положить в контур и "
                         "перенести опору на версию пакета, с которой сводили; отказ, пока "
                         "в черновике остаются отметки пересечения")
    ap.add_argument("--release", metavar="ФАЙЛ", action="append", default=[],
                    help="отдать пакету файл «✋» или «❓», чья правка перенесена в каталог "
                         "местного (.mezosync/local/) или взята пакетом (карточка #679): прежний "
                         "текст — копией в <каталог базы>/released/<дата-время UTC>/, на место — версия "
                         "пакета и её отпечаток. Флаг можно повторять; без --apply — только план. "
                         "Имя, лежащее и в рабочих скриптах, и во втором каталоге, называют с "
                         "каталогом: scripts/<имя> или vnext/prototype/<имя>")
    ap.add_argument("--restore-hooks", action="store_true",
                    help="вернуть в .claude/settings.json строки hook, снятые или правленые руками; файлы и версия "
                         "не меняются. Без --apply — план")
    ap.add_argument("--hook-off", metavar="ОБРАБОТЧИК", action="append", default=[],
                    help="выключить обработчик в этом контуре: он не запускается, обновление его не включит (нужен --apply)")
    ap.add_argument("--hook-on", metavar="ОБРАБОТЧИК", action="append", default=[],
                    help="включить выключенный обработчик (нужен --apply)")
    ap.add_argument("--db", default=None)
    a = ap.parse_args()

    modes = sum(bool(x) for x in (a.record_only, a.merge, a.accept_merge))
    if modes > 1:
        sys.exit("⛔ --record-only / --merge / --accept-merge — разные режимы; за один "
                 "вызов можно попросить только один")
    if a.release and modes:
        sys.exit("⛔ --release работает в обычном обновлении (план или --apply), а не вместе с "
                 "--record-only / --merge / --accept-merge")
    if a.back and (a.rev or modes):
        sys.exit("⛔ --back сам берёт версию из записи контура: вместе с --rev / --record-only / --merge / "
                 "--accept-merge его не зовут. Другую версию ставит --rev <commit>")

    db = a.db or mezo_paths.live_db()
    conn = connect(db)
    got = {k: v for k, v in conn.execute("SELECT key, value FROM meta")}
    conn.close()

    # Второй каталог установки (карточка #678 «г»): None — ключа нет, и всё идёт как раньше.
    second_dir, second_note = second_install_dir(db)

    previous = previous_version(got.get(PREVIOUS_KEY), got.get("template_commit"))
    if a.back:
        if not previous:
            print("⛔ НЕ ВОЗВРАЩАЮ: контур не записал, какая версия стояла до последнего обновления.")
            print("   Запись делает --apply, когда меняет версию; более старые установщики её не ведут. Если commit прежней "
                  "версии известен: update-tools.py --rev <commit>, затем с --apply.")
            print("   Контур не тронут.")
            return 2
        a.rev = previous["commit"]

    if a.accept_merge:
        # ⚖️ БЕЗ источника и БЕЗ сети: всё нужное (черновик, отпечаток версии пакета,
        # с которой сводили) уже лежит рядом с черновиком — так --accept-merge не зависит
        # от доступности источника и не звонит наружу повторно.
        tools = pathlib.Path(mezo_paths.live_scripts())
        return cmd_accept_merge(db, tools, a.accept_merge, a.apply)

    hooks_record = json.loads(got.get("template_hooks") or "{}")
    if a.restore_hooks or a.hook_off or a.hook_on:
        return cmd_hooks(db, pathlib.Path(mezo_paths.live_scripts()), hooks_record, a)

    source = a.source or got.get("template_source")
    if not source:
        sys.exit("⛔ КОНТУР НЕ ЗНАЕТ СВОЕГО ИСТОЧНИКА (meta.template_source пусто). "
                 "Значит он собран до того, как происхождение стали записывать: назови источник "
                 "разово через --source, и он запишется.")

    # Карточка #668: контур, собранный из выгрузки пакета (каталог без адреса origin), несёт в
    # записи источника подпись сборки, а не адрес. Прежде по подписи звался git clone и выходило
    # «НЕ ЗАБРАЛОСЬ из локальный каталог … (не репозиторий)». Отказ — только когда источник взят
    # ИЗ ЗАПИСИ: названный --source идёт прежним путём, каким бы он ни был.
    export_dir = None if a.source else export_label_dir(source)
    if export_dir is not None:
        on_disk = "на диске есть" if pathlib.Path(export_dir).is_dir() else "на диске его уже нет"
        me = pathlib.Path(__file__).resolve().as_posix()
        print("⛔ НЕ ЗАБИРАЮ: источник — выгрузка пакета (каталог без адреса общего репозитория), "
              "по записи контура забирать нечего; назови --source <адрес или путь репозитория "
              "пакета>.")
        print(f"   В записи контура (meta.template_source) стоит подпись сборки, а не адрес: "
              f"«{source}» — каталог из подписи {on_disk}.")
        print(f"   Посмотреть план:      python {me} --source <адрес или путь>")
        print(f"   Забрать и запомнить:  python {me} --source <адрес или путь> --record-source --apply")
        print(f"   Только запомнить:     python {me} --source <адрес или путь> --record-only")
        print("   Контур не тронут: ни файлы, ни запись источника.")
        return 2

    if a.record_only:
        # ⚖️ --record-only ЯВНО ОЗНАЧАЕТ «записать источник» — это его единственный смысл,
        # поэтому охрана ②б (писать источник только по --record-source/первой записи) сюда
        # не распространяется: слово уже дано самим выбором этого режима.
        src_dir, rev, temporary, exact = fetch_noting_refusal(db, source, rev=a.rev)
        try:
            # ⚖️ ОТПЕЧАТКИ ПИШУТСЯ И ЗДЕСЬ — иначе контур, собранный до появления этой записи,
            # так и остался бы без «до чего он был правлен», и первое же обновление не смогло бы
            # отличить его правку от свежести источника. Отпечаток снимается с ТОГО, ЧТО ЛЕЖИТ
            # СЕЙЧАС: он говорит «вот с чем сравнивать дальше», а не «это пришло из источника».
            tools_now = pathlib.Path(mezo_paths.live_scripts())
            # 🪤 КАРТОЧКА #678 «в»: отпечатки снимаются ТЕМ ЖЕ набором ключей, что кладёт --apply:
            # весь scripts/ источника, шаги схемы тоже — ключ «migrations/<имя>». Раньше брался
            # только верхний уровень, и у контура, записанного этим режимом, шаги схемы были без
            # отпечатка: любое их изменение в пакете читалось как «❓ различить нечем».
            src_scripts = src_dir / "scripts"
            names = {f.relative_to(src_scripts).as_posix() for f in src_scripts.rglob("*.py")}
            linked_dir = src_dir / "vnext" / "prototype"
            linked_names = {f.name for f in linked_dir.glob("*.py")} if linked_dir.is_dir() else set()
            names |= linked_names
            fingerprints = {f.relative_to(tools_now).as_posix(): digest(f.read_bytes())
                      for f in sorted(tools_now.rglob("*.py"))
                      if f.relative_to(tools_now).as_posix() in names}
            second_taken = 0
            if second_dir is not None:
                # Второй каталог (карточка #678 «г»): файлы vnext/prototype, что уже лежат там, —
                # с приставкой в ключе, чтобы не затереть ключ одноимённого файла первого каталога.
                for f in sorted(second_dir.glob("*.py")):
                    if f.name in linked_names:
                        fingerprints[fingerprint_key(second_rel(f.name))] = digest(f.read_bytes())
                        second_taken += 1
            conn = connect(db)
            put_manifest(conn, [("template_source", source), ("template_commit", rev),
                                ("template_files_sha", json.dumps(fingerprints, ensure_ascii=False)),
                                ("template_recorded_at",
                                 conn.execute("SELECT strftime('%Y-%m-%d %H:%M', 'now')")
                                 .fetchone()[0] + " UTC")])
            conn.commit()
            conn.close()
            print(f"✅ Записано происхождение: {source} · версия {rev} · "
                  f"отпечатков установки {len(fingerprints)}"
                  + (f" (из них у файлов второго каталога: {second_taken})"
                     if second_dir is not None else ""))
            if second_note:
                print(f"⚠️ {second_note}")
            print("   Файлы НЕ тронуты: это режим записи, а не обновления.")
        finally:
            if temporary:
                mezo_stand.release(src_dir)   # 🩸 было `rmtree(ignore_errors=True)`
        return 0

    tools = pathlib.Path(mezo_paths.live_scripts())
    if second_dir is not None and second_dir.resolve() == tools.resolve():
        # ключ указывает на сам каталог рабочих скриптов: один файл попал бы в разбор дважды
        second_note = (f"ключ {PROTOTYPE_DIR_KEY} указывает на каталог рабочих скриптов ({tools}) — "
                       f"второго каталога нет, ключ не используется")
        second_dir = None
    local = local_dir_of(db)
    if second_dir is not None and inside(second_dir, local):
        # Карточка #679: в каталог местного обновление не пишет НИКОГДА — и через второй каталог тоже
        second_note = (f"ключ {PROTOTYPE_DIR_KEY} указывает внутрь каталога местного ({local}) — "
                       f"туда обновление не пишет, второй каталог не обслуживается")
        second_dir = None
    src_dir, rev, temporary, exact = fetch_noting_refusal(db, source, rev=a.rev)
    try:
        src_tools = src_dir / "scripts"
        if not src_tools.is_dir():
            sys.exit(f"⛔ в источнике нет каталога scripts: {src_dir}")

        def dest_of(rel: pathlib.Path) -> pathlib.Path:
            """Где файл лежит (или ляжет) у контура: у файла второго каталога — там, у остальных —
            среди рабочих скриптов. Тонкий вызов install_path() — тот же код у verify-install.py."""
            return install_path(rel, tools, second_dir)

        def show_name(rel: pathlib.Path) -> str:
            """Имя файла в плане: у файла второго каталога — без служебной приставки.
            ⚠️ Имя НЕ `shown`: ниже в main() есть обычная переменная `shown` (строка коммитов у «✋») —
            одноимённая функция ею затиралась, и вывод плана падал на файле с «✋» и историей пакета."""
            return rel.name if is_second_rel(rel) else str(rel)

        def where(rel: pathlib.Path) -> str:
            """Куда идёт файл — печатается только когда объявлен второй каталог: без ключа план
            ровно прежний, потребителей он не касается."""
            if second_dir is None:
                return ""
            return "  → второй каталог" if is_second_rel(rel) else "  → скрипты"

        # 🪤 ИСТОЧНИК — ДВА КАТАЛОГА, А НЕ ОДИН. Обновлятор обходил только scripts/, а семь
        # звеньев, которые зовёт общий прогон, лежат в источнике в vnext/prototype/ и при
        # сборке кладутся потребителю РЯДОМ со скриптами. Они не обновлялись НИКОГДА, и
        # инструмент об этом молчал: частичный охват, читаемый как полный. Нашёл сосед
        # (контур tapas, 19.08 10:46 UTC) — у него два таких звена уже разошлись.
        src_index = {}          # rel -> абсолютный путь у источника (что копировать)
        git_rel_of = {}         # rel -> путь ВНУТРИ git-репозитория источника (для истории, ③)
        for f in sorted(src_tools.rglob("*.py")):
            rel = f.relative_to(src_tools)
            if rel.as_posix() in BUILDER_ONLY and not (tools / rel).exists():
                continue                        # сборщик: у кого его нет, тому не предлагаем
            src_index[rel] = f
            git_rel_of[rel] = "scripts/" + rel.as_posix()
        schema_step_names = {p.name for p in src_tools.glob("migrations/*.py")}
        linked_dir = src_dir / "vnext" / "prototype"
        out_of_scope = []
        closure = None          # карточка #641 ①: посчитано ли замыкание — его пишет --apply (ниже)
        if linked_dir.is_dir():
            # 🪤 КАРТОЧКА #637: «звена у нас нет» раньше значило ОДНО — «сборка его не клала»,
            # и не различало «сборка положила бы его СЕЙЧАС, зови мы сборку заново» (звено из
            # замыкания новых scripts/) от «сборка его не зовёт вовсе» (правда не звана никем).
            # Первое — не «вне обновления», это ДОЛГ обновления: контур, собранный ДО того как
            # звено стало зваться, без него не соберётся заново сам. Замыкание см. выше.
            closure = closure_of_prototype_links(src_tools, linked_dir)
            for f in sorted(linked_dir.glob("*.py")):
                rel = pathlib.Path(f.name)
                # 🪤 КАРТОЧКА #678 «г»: файл vnext/prototype, который УЖЕ лежит во втором каталоге,
                # сравнивается и ставится ТУДА — под своей записью (с приставкой), независимо от
                # того, что стоит среди рабочих скриптов под тем же именем. Нет ключа — ветка не
                # срабатывает вовсе, и разбор ниже тот же, что был.
                in_second = second_dir is not None and (second_dir / f.name).is_file()
                if in_second:
                    src_index[second_rel(f.name)] = f
                    git_rel_of[second_rel(f.name)] = "vnext/prototype/" + f.name
                if rel in src_index:
                    continue
                if (tools / rel).exists():
                    src_index[rel] = f          # звено уже стои́т у нас — обновляем его
                    git_rel_of[rel] = "vnext/prototype/" + f.name
                elif f.name in closure:
                    if not in_second:           # уже лежит во втором каталоге — в скрипты не кладём
                        src_index[rel] = f      # звено из замыкания источника — появится (+)
                        git_rel_of[rel] = "vnext/prototype/" + f.name
                elif f.name in schema_step_names:
                    pass                        # это имя шага схемы, а не звено (карточка #678 «б»)
                elif not in_second:
                    out_of_scope.append(rel)    # звена у нас нет, и звено его не зовёт вовсе

        # СОСЕДИ ВТОРОГО КАТАЛОГА: файл, лежащий там, зовёт модуль пакета обычным import (owner-word.py — mezo_wall,
        # memory-archive.py — mezo_memory), и ни одна котировка "имя.py" его не выдаёт. Модуля там нет — он
        # приезжает строкой «+» вместе с теми, кого зовёт сам: иначе клиент там не подключит модуль. ⚠️ Судим по
        # тексту ИСТОЧНИКА, а не установленного файла: установленный ещё прежний, и по нему модуль приехал бы
        # только со второго запуска — на один запуск позже самого клиента.
        if second_dir is not None and linked_dir.is_dir():
            shipped = {p.name for p in linked_dir.glob("*.py")}
            asking = [name for name in sorted(shipped) if (second_dir / name).is_file()]
            settled = set(asking)
            for name in asking:                 # перечень растёт по ходу: приехавший модуль тоже зовёт соседей
                for module in sorted(imported_modules(linked_dir / name)):
                    if module + ".py" in shipped and module + ".py" not in settled:
                        settled.add(module + ".py")
                        asking.append(module + ".py")
                        src_index[second_rel(module + ".py")] = linked_dir / (module + ".py")
                        git_rel_of[second_rel(module + ".py")] = f"vnext/prototype/{module}.py"

        fingerprints = json.loads(got.get("template_files_sha") or "{}")

        if a.merge:
            history_repo, history_unavailable = history_repo_for(source, src_dir)
            return cmd_merge(tools, src_index, git_rel_of, fingerprints,
                             history_repo, history_unavailable, a.merge, rev)

        previous_commit = got.get("template_commit", "неизвестна")
        print(f"источник ... {source}" + (f"  (--back: версия, стоявшая до {previous['replaced_at']})" if a.back
                                          else f"  (--rev {a.rev})" if a.rev else ""))
        print(f"версия ..... было {previous_commit} · стало {rev}")
        if second_dir is not None:
            print(f"каталоги ... скрипты — {tools}")
            print(f"             второй (файлы vnext/prototype, которые УЖЕ лежат там) — {second_dir}")
        if second_note:
            print(f"⚠️ {second_note}")
        print(local_summary(local))
        print()

        fresh, own_edits, new_files, unknown = [], [], [], []
        # Карточка #685 (находка AIA ④-8): файл совпадает с пакетом, а отпечаток установки у него
        # старый или его нет. Сегодня это не видно, но когда пакет сменит файл, текст разойдётся
        # и с пакетом, и с отпечатком — и файл ложно встанет в «✋ правлен у тебя». Текст равен
        # версии пакета — значит своей правки в нём нет, и --apply переписывает ему отпечаток.
        stale_fp = []
        for rel, f in sorted(src_index.items()):
            mine = dest_of(rel)
            if not mine.exists():
                new_files.append(rel)
                continue
            mine_bytes = mine.read_bytes()
            if same_text(mine_bytes, f.read_bytes()):
                if fingerprints.get(fingerprint_key(rel)) != digest(mine_bytes):
                    stale_fp.append(rel)
                continue
            installed_fp = fingerprints.get(fingerprint_key(rel))
            if installed_fp is None:
                unknown.append(rel)
            elif digest(mine_bytes) != installed_fp:
                own_edits.append(rel)          # правлен У СЕБЯ — не трогаем
            else:
                fresh.append(rel)

        # 🪤 КАРТОЧКА #604 ③: у «❓» называем, КОГДА эта версия появилась и когда пакет её
        # сменил — иначе «❓» читается как «не смотрели», а не «застряли месяц назад» (шесть
        # таких файлов у tapas стояли на пакете 20.08 почти месяц, никто не заметил).
        # История нужна только когда есть хоть один «❓» ИЛИ «✋» — иначе это лишний git-вызов
        # впустую. Карточка #609 расширила условие («✋» тоже нужна опора по отпечатку), но
        # САМ ПОИСК истории (git_history_root) оставлен ИНЛАЙНОМ, на том же месте и тем же
        # вызовом, что и был, — не вынесен в history_repo_for(). Причина: прежние приёмки
        # правят этот код нарочной поломкой ПО ТЕКСТУ (ищут строку дословно) — вынеси её в
        # отдельную функцию, и их поломка перестала бы находить свою строку, а «не нашлась
        # строка для поломки» — это отказ приёмки, не число различающих случаев. history_repo_for
        # ниже используется ТОЛЬКО у --merge — там прежнего текста для сравнения нет.
        # ⚖️ ТРИ РАЗНЫХ ОТВЕТА, и путать их нельзя (возврат OPSSRE ③-1): история НЕ СМОТРЕЛАСЬ
        # (источник не git или worktree распознан неверно) ≠ история ПРОСМОТРЕНА и такого
        # содержимого в ней нет ≠ содержимое найдено — с датой появления и датой смены.
        history: dict = {}
        history_repo = None
        history_unavailable = None
        # 🪤 ВОЗВРАТ OPSSRE №2: rev может быть ЗАГЛУШКОЙ UNKNOWN_VERSION (у
        # источника нет HEAD вовсе — см. fetch()). Отданная в git log как есть,
        # она ломает вызов и подменяет правду «в истории нет» неправдой той же
        # формы. Выбор — искать БЕЗ ГРАНИЦЫ (anchor_rev=None), а не
        # отказываться от дат: разбор выбора — в докстроке find_version_span.
        # Карточка #609: граница ТА ЖЕ САМАЯ, и теперь она общая для «❓» (find_version_span)
        # и «✋» (find_version_by_fingerprint) — один bound на обоих потребителей истории.
        bound = rev if rev != UNKNOWN_VERSION else None
        if unknown or own_edits:
            source_as_dir = pathlib.Path(source)
            probe_dir = source_as_dir if source_as_dir.is_dir() else src_dir
            history_repo, reason = git_history_root(probe_dir)
            if history_repo is not None:
                if is_shallow_clone(history_repo):
                    # клон был --depth 1 — истории в нём нет, догружаем ПОЛНОСТЬЮ
                    subprocess.run(["git", "-C", str(history_repo), "fetch", "--unshallow"],
                                   capture_output=True, text=True)
                for rel in unknown:
                    git_rel = git_rel_of.get(rel)
                    history[rel] = (find_version_span(history_repo, git_rel,
                                                       dest_of(rel).read_bytes(),
                                                       anchor_rev=bound)
                                    if git_rel else {"found": False})
            else:
                history_unavailable = reason

        # ═══ КАРТОЧКА #677 (Э3, находка контура AIA 2026-10-05 21:30 UTC): «❓», чей текст
        # НАЙДЕН в истории пакета, своей правки не несёт — это просто старая версия пакета.
        # 🪤 До этой правки инструмент сам печатал «версия пакета от <дата> (коммит …)» и всё равно
        # держал файл в «❓» с требованием --overwrite-unknown: потребитель стоял на шаге
        # обновления, мерил руками то, что инструмент уже знал, и получал письмо-поправку.
        # ⇒ такой файл обновляется как «≠» и получает отпечаток. В «❓» остаётся только текст,
        # которого в просмотренной истории нет, и случаи, когда истории нет вовсе.
        # ⚖️ ГРАНИЦА, названная вслух: роль, НАРОЧНО вернувшая файл к старой версии пакета без
        # отпечатка, отличима от «не трогала» ничем — такой файл обновится. С отпечатком та же
        # роль видна как «✋» (текст разошёлся с отпечатком) — этот путь правка не трогает.
        old_pack = [rel for rel in unknown if (history.get(rel) or {}).get("found")]
        unknown = [rel for rel in unknown if rel not in old_pack]

        # ═══ КАРТОЧКА #609: для «✋» — менял ли пакет файл ПОСЛЕ опоры (отпечатка установки).
        # Опора уже есть — её ТЕКСТ ищется в истории пакета по отпечатку (не по содержимому,
        # как у «❓»: у own_edits текущее содержимое НЕ РАВНО ни опоре, ни пакету — это и
        # значит «правлен у себя», искать нечего им самим).
        base_status: dict = {}
        for rel in own_edits:
            fp = fingerprints.get(fingerprint_key(rel))
            git_rel = git_rel_of.get(rel)
            if history_repo is None:
                base_status[rel] = f"опору найти нечем: истории пакета нет — {history_unavailable}"
                continue
            if not git_rel:
                base_status[rel] = "опору найти нечем: путь не встретился внутри истории пакета"
                continue
            found = find_version_by_fingerprint(history_repo, git_rel, fp, anchor_rev=bound)
            if not found.get("found"):
                base_status[rel] = ("опору найти нечем: версия с отпечатком установки в "
                                    "истории пакета не встретилась")
                continue
            changed = found["changed"]
            if changed:
                shown = ", ".join(f"{h} ({d})" for h, d in changed[:5])
                more = f" и ещё {len(changed) - 5}" if len(changed) > 5 else ""
                base_status[rel] = (f"пакет менял этот файл после опоры (от {found['date']}, "
                                    f"коммит {found['commit']}): да — коммиты {shown}{more}")
            else:
                base_status[rel] = (f"пакет после опоры (от {found['date']}, коммит "
                                    f"{found['commit']}) не менял")

        # ═══ --release (карточка #679, Э5): названные «✋» и «❓» отдаются пакету. Имя — как в
        # плане (guard-all.py · migrations/<имя>.py · имя файла второго каталога). Файл без своей
        # правки не отдаётся — говорится, что он обновится и так или уже равен пакету.
        # Имя с каталогом выбирает ОДИН из двух: scripts/<имя> — рабочие скрипты, vnext/prototype/<имя>
        # — второй каталог установки. Голое имя, лежащее в обоих, — отказ: отдать оба разом значило
        # бы заменить и тот, чья правка ещё не перенесена (находка приёмки чужой рукой Н3).
        released, release_notes = [], []
        for name in a.release:
            want = name.replace("\\", "/").strip()
            if want.startswith(RELEASE_FIRST_PREFIX):
                bare = want[len(RELEASE_FIRST_PREFIX):]
                matches = [r for r in src_index
                           if not is_second_rel(r) and pathlib.PurePath(r).as_posix() == bare]
            elif want.startswith(RELEASE_SECOND_PREFIX):
                bare = want[len(RELEASE_SECOND_PREFIX):]
                matches = [r for r in src_index if is_second_rel(r) and r.name == bare]
            else:
                bare = want
                matches = [r for r in src_index if pathlib.PurePath(show_name(r)).as_posix() == want]
            if not matches:
                sys.exit(f"⛔ --release {name}: среди инструментов пакета такого файла нет — "
                         f"отдавать пакету нечего. Файл, которого нет в пакете, обновление не "
                         f"трогает и так; имя пишется как в плане (guard-all.py, "
                         f"migrations/<имя>.py)")
            if len(matches) > 1:
                sys.exit(f"⛔ --release {name}: файл с таким именем есть и среди рабочих скриптов, и "
                         f"во втором каталоге установки — назови, какой отдать: --release "
                         f"{RELEASE_FIRST_PREFIX}{bare} или --release {RELEASE_SECOND_PREFIX}{bare}. "
                         f"Ничего не тронуто")
            for r in matches:
                if r in own_edits or r in unknown:
                    if r not in released:
                        released.append(r)
                elif r in fresh or r in old_pack or r in new_files:
                    release_notes.append(f"{show_name(r)} — своей правки в нём нет, обновится "
                                         f"и без --release")
                else:
                    release_notes.append(f"{show_name(r)} — уже равен пакету, отдавать нечего")
        own_edits = [r for r in own_edits if r not in released]
        unknown = [r for r in unknown if r not in released]
        keep_hint = (pathlib.Path(db).resolve().parent / RELEASED_DIR_NAME).as_posix()

        for rel in new_files:
            print(f"   + {show_name(rel):40} нет у нас — появится{where(rel)}")
        for rel in fresh:
            print(f"   ≠ {show_name(rel):40} отличается — обновится{where(rel)}")
        for rel in old_pack:
            span = history[rel]
            tail = (f"; пакет сменил её {span['changed_date']} (коммит {span['changed_commit']})"
                    if span.get("changed_commit") else "")
            print(f"   ≠ {show_name(rel):40} отличается — обновится: отпечатка установки нет, текст — "
                  f"версия пакета от {span['date']} (коммит {span['commit']}){tail} — своей правки нет"
                  f"{where(rel)}")
        for rel in own_edits:
            print(f"   ✋ {show_name(rel):40} ПРАВЛЕН У ТЕБЯ — НЕ трогаем{where(rel)}")
            print(f"      {base_status.get(rel, 'опору найти нечем: не проверено')}")
        for rel in released:
            print(f"   ⇄ {show_name(rel):40} по --release отдаётся пакету: прежний текст — копией в "
                  f"{keep_hint}/<дата-время UTC>/, на место — версия пакета{where(rel)}")
        for note in release_notes:
            print(f"   ℹ️ --release {note}")
        for rel in unknown:
            if history_unavailable is not None:
                tail = f" — истории у источника нет — дату назвать нечем ({history_unavailable})"
            else:
                span = history.get(rel) or {"found": False}
                if span.get("found"):
                    tail = f" — версия пакета от {span['date']} (коммит {span['commit']})"
                    tail += (f"; пакет сменил её {span['changed_date']} (коммит "
                            f"{span['changed_commit']})" if span.get("changed_commit")
                            else "; пакет держит её и сейчас")
                else:
                    tail = " — в истории пакета такого содержимого нет"
            print(f"   ❓ {show_name(rel):40} отличается, но отпечатка установки нет{tail}{where(rel)}")
        # Файлы, которые клало обновление, а в ставимой версии их нет: при возврате это файлы более новой версии.
        # Удаляет их только человек — программа называет, чтобы они не выглядели частью поставленной версии.
        shipped = {fingerprint_key(rel) for rel in src_index}
        left_behind = [rel for rel in map(pathlib.Path, sorted(set(fingerprints) - shipped))
                       if (second_dir is not None or not is_second_rel(rel)) and dest_of(rel).exists()]
        # Обработчик hook работает, пока лежит в папке: оставленный, он отказывал бы командам и после возврата
        leaving = [rel for rel in left_behind if rel.parts[0] == "hooks"]
        for rel in left_behind:
            fate = f"уйдёт в {keep_hint}/<дата-время UTC>/" if rel in leaving else "остаётся как есть"
            print(f"   · {show_name(rel):40} в этой версии пакета его нет — {fate}{where(rel)}")
        steps_ahead = sorted({rel.stem for rel in left_behind if rel.parts[0] == "migrations"} & applied_steps(db))
        if steps_ahead:
            print(f"⚠️ Шаги схемы, которых в этой версии нет, а в базе они применены: {', '.join(steps_ahead)}. Назад они не "
                  f"идут: инструменты этой версии будут работать с более новой базой.")
        if not (fresh or new_files or own_edits or unknown or old_pack or released):
            print("   инструменты совпадают с источником — забирать нечего")
        if stale_fp:
            print(f"   ≈ совпадают с пакетом, но отпечаток установки старый или его нет: {len(stale_fp)}"
                  f" — --apply перепишет отпечаток, сами файлы не меняются")
        print()
        print("⚖️ Сличалось СОДЕРЖИМОЕ, а не байты: окончания строк приведены, иначе "
              "переехавший файл выглядит переписанным целиком.")
        if own_edits:
            print(f"✋ Своих правок: {len(own_edits)} — они НЕ будут затёрты. Хочешь взять свежее — "
                  f"перенеси свою правку сам или удали файл.")
            print("   Или сведи автоматически непересекающиеся места: --merge <файл> положит "
                  "черновик РЯДОМ (живой файл не тронут); без пересечений — сразу "
                  "--accept-merge <файл> --apply.")
            print(f"   Правка уже перенесена в каталог местного ({local.as_posix()}) или взята "
                  f"пакетом — --release <файл> --apply: прежний текст уйдёт копией в "
                  f"{keep_hint}/, на место встанет версия пакета.")
            if any(is_second_rel(r) for r in own_edits):
                print("   Для файлов второго каталога сведение (--merge) не работает — свою правку "
                      "в них сводят руками.")
        if released:
            print(f"⇄ Отдаётся пакету по --release: {len(released)} — правка из этих файлов должна "
                  f"жить в каталоге местного ({local.as_posix()}) или уже быть в пакете: перенесена "
                  f"ли она, инструмент проверить не может. Прежний текст не пропадёт — копия в "
                  f"{keep_hint}/<дата-время UTC>/.")
        if old_pack:
            print(f"≠ Без отпечатка установки, но текст — версия пакета из его истории: "
                  f"{len(old_pack)} — своей правки в них нет, обновятся и получат отпечаток.")
        if unknown:
            print(f"❓ Отпечатков установки нет у {len(unknown)} файлов: контур собран "
                  f"раньше, чем их стали писать.{NEWLINE}   Различить «правил ты» и «правил "
                  f"источник» НЕЧЕМ. Молча они не обновятся — нужен --overwrite-unknown, "
                  f"и тогда{NEWLINE}   свои правки в этих файлах будут потеряны. Это цена, "
                  f"названная ДО действия. По одному и с копией прежнего текста — "
                  f"--release <файл>.")
        if out_of_scope:
            print(f"ℹ️ Вне обновления: {len(out_of_scope)} звеньев источника, которых у тебя нет "
                  f"({', '.join(str(x) for x in out_of_scope[:4])}"
                  f"{'…' if len(out_of_scope) > 4 else ''}).{NEWLINE}   Их не зовёт ни один скрипт "
                  f"источника — сборка их не кладёт, обновление не приносит и не выдумывает "
                  f"(звенья, которые скрипты зовут, приезжают строкой «+»).")

        # 🪤 КАРТОЧКА #604 ②б: --source НА ОДИН РАЗ НЕ СТАНОВИТСЯ ЗАПИСЬЮ МОЛЧА. Источник
        # в meta трогается только когда он ещё пуст (первая запись) или по явному
        # --record-source; иначе он остаётся тем, что уже записано. template_commit
        # пишется ВСЕГДА — тем коммитом, который реально взят (a.rev или HEAD).
        recorded_source = got.get("template_source")
        write_source = bool(a.record_source) or not recorded_source

        # СЛУЖБА (шаг 7б). Строка о ней печатается всегда. Ставится она при --apply и тогда, когда забирать
        # нечего: контур, обновлённый прежним установщиком, получил тонкие клиенты без службы (переход).
        wall_dir = pathlib.Path(db).resolve().parent / "wall"
        wall = wall_plan(src_dir, wall_dir, exact)
        print(f"{NEWLINE}{wall['line']}")

        if a.back:
            print("Назад не идут: шаги схемы, правила свода и собранные из них навыки — остаются нынешние.")
            same_build = wall["kind"] in ("stands", "kept") and wall["digest"] == previous.get("wall_digest")
            if wall["kind"] != "skip" and not same_build:
                print(f"⛔ НЕ ВОЗВРАЩАЮ: сборки службы, стоявшей с версией {rev}, в {wall_dir.as_posix()} нет, или она не та "
                      f"(по записи — {str(previous.get('wall_digest') or 'службы не было')[:16]}).")
                print(f"   Поставить ту же версию с новой сборкой службы: update-tools.py --rev {previous['commit']}, затем с "
                      f"--apply. Контур не тронут.")
                return 1

        refusing, why = refusal_against_version(db, src_dir)
        if refusing:
            step = "migrations/20261203-wall-write-guard.py"
            print(f"⛔ НЕ СТАВЛЮ {rev}: база отказывает записи мимо службы в таблицах {', '.join(refusing)}, а {why}.")
            print(f"   Сначала снять отказ: python {(tools / step).as_posix()} --remove")
            print("   Он снимается со всех таблиц разом. Контур не тронут.")
            return 1
        if mezo_paths.is_pointer(db) and not knows_pointer(src_dir):
            print(f"⛔ НЕ СТАВЛЮ {rev}: отказ чтения мимо службы включён, а эта версия не знает, где тогда лежит база, — контур "
                  f"остался бы без неё.")
            print(f'   Сначала вернуть базу на место: python "{(tools / "read-guard.py").as_posix()}" --remove --db "{pathlib.Path(db).as_posix()}"')
            print("   Контур не тронут.")
            return 1

        # HOOK КОНТУРА. Строка о них печатается всегда, а ставятся они при --apply и тогда, когда забирать нечего:
        # прежний установщик, привёзший обработчики впервые, о строках настроек ещё не знал.
        hooks, hooks_plan = hooks_module(src_dir), None
        try:
            hooks_plan = hooks.plan(tools, src_dir / "scripts" / "hooks", hooks_record)
            print("hook контура: " + (f"{NEWLINE}   ".join(hooks_plan.words)
                                        or f"строк настроек на месте: {len(hooks_plan.record['put'])}"))
        except hooks.SettingsRefused as e:
            print(f"⚠️ hook контура останутся как есть: {e}")

        if not a.apply:
            # находка AIA 05.10: «Ничего не записано» и через три строки «🧹 убрано временных
            # каталогов» читались как противоречие — называем, ЧТО убирается и что это не контур
            copy_note = (" Временную копию источника, взятую для сличения, инструмент убирает при "
                         "выходе — о ней строка «🧹 убрано временных каталогов»." if temporary else "")
            print(f"{NEWLINE}[ПЛАН] В контур ничего не записано.{copy_note} Забрать: тот же вызов "
                  f"с --apply")
            print_pack_rules_summary(db, tools, src_dir)
            print_words_summary(db, tools, src_dir, record=False)
            return 1 if wall["kind"] == "refuse" else 0

        # ⚖️ --release: прежний текст копируется и СВЕРЯЕТСЯ ДО того, как встанет хоть один файл
        # пакета. Копия не совпала — выход, контур не тронут (кроме уже сделанных копий).
        keep_dir = (pathlib.Path(db).resolve().parent / RELEASED_DIR_NAME
                    / time.strftime("%Y%m%d-%H%M%SZ", time.gmtime()))
        if released:
            for rel in released:
                was = dest_of(rel)
                kept = keep_dir / "second-dir" / rel.name if is_second_rel(rel) else keep_dir / rel
                kept.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(was, kept)
                if kept.read_bytes() != was.read_bytes():
                    sys.exit(f"⛔ --release: копия {kept} не совпала с {was} — файлы пакета НЕ "
                             f"поставлены, контур не тронут")

        # СЛУЖБА СТАВИТСЯ ПОСЛЕ ПОСЛЕДНЕЙ ПРОВЕРКИ, СПОСОБНОЙ ОСТАНОВИТЬ ОБНОВЛЕНИЕ, И ДО ПЕРВОГО ФАЙЛА ПАКЕТА:
        # поставить не вышло — ни один файл не скопирован; остановила проверка выше — служба не тронута.
        # Иначе у контура оказались бы скрипты одного выпуска и служба другого.
        wall_digest = None
        if wall["kind"] != "skip":
            wmod = wall["mod"]
            wall_exe = None
            try:
                # Полный commit службе называем, только когда fetch знает его точно (git archive названной версии
                # или клон): дерево равно этому commit, и описание сборки называет его по правде. Локальная папка
                # как есть — exact None: рабочая копия может отличаться от HEAD, commit не называется.
                wall_exe = wmod.install(wall["service"], wall_dir, commit=exact)
            except wmod.WallError as e:
                print(f"⛔ служба не поставлена: {e}; файлы пакета НЕ поставлены, контур остался на прежнем "
                      f"выпуске. Нужен dotnet SDK {wmod.SDK_MAJOR} или готовая сборка службы в источнике.")
                return 1
            if wall_exe is not None:
                # спрашиваем так, как спросит клиент: из каталога скриптов и — если модуль службы лежит или
                # ляжет во второй каталог — из него тоже. Поставленное не туда, где ищут, для клиента отсутствует.
                asking = [tools]
                if second_dir is not None and ((second_dir / "mezo_wall.py").exists()
                                               or second_rel("mezo_wall.py") in src_index):
                    asking.append(second_dir)
                try:
                    for folder in asking:
                        wmod.client_sees(folder, wall_exe)
                except wmod.WallError as e:
                    print(f"⛔ {e}. Файлы пакета НЕ поставлены, контур остался на прежнем выпуске.")
                    return 1
            wall_digest = wall["digest"]
            print(f"✅ служба {'на месте' if wall['kind'] == 'stands' else 'поставлена'}: отпечаток "
                  f"{wall_digest[:wmod.DIGEST_SHORT]} → {wall_dir.as_posix()}")

        taking = fresh + new_files + old_pack + released + (unknown if a.overwrite_unknown else [])
        for rel in taking:
            dest_of(rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_index[rel], dest_of(rel))
        for rel in leaving:
            (keep_dir / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(dest_of(rel), keep_dir / rel)
        # 🪤 ОТПЕЧАТОК ОБНОВЛЯЕТСЯ ТОЛЬКО У ТОГО, ЧТО МЫ ПОЛОЖИЛИ САМИ. Первая редакция
        # переписывала отпечатки ВСЕХ файлов подряд — в том числе тех, что роль правила
        # у себя и которые мы честно не тронули. Их правка становилась «тем, что мы
        # установили», и следующее обновление затёрло бы её МОЛЧА, считая неправленой.
        # ⇒ Обещание сохранности держалось бы ровно один заход. Поймано приёмкой (⑧),
        # а не рассуждением: контроль без отпечатков проходил, потому что отпечатки
        # тут же появлялись заново.
        # Файла нет ни в ставимой версии, ни у контура: он ушёл из пакета, и контур его убрал. Строка снимается —
        # иначе verify-install.py вечно отвечал бы о нём «тела нет на диске».
        removed = [rel for rel in map(pathlib.Path, sorted(set(fingerprints) - shipped))
                   if rel not in leaving and (second_dir is not None or not is_second_rel(rel)) and not dest_of(rel).exists()]
        updated_fingerprints = {key: value for key, value in fingerprints.items()
                                if pathlib.Path(key) not in leaving and pathlib.Path(key) not in removed}
        for rel in taking:
            mine = dest_of(rel)
            if mine.exists():
                updated_fingerprints[fingerprint_key(rel)] = digest(mine.read_bytes())
        # Карточка #685 (④-8): совпадающим с пакетом — отпечаток их нынешнего текста. Предупреждение
        # выше («только у того, что положили сами») про файлы со своей правкой; здесь правки нет —
        # текст равен версии пакета, сличён тем же same_text.
        for rel in stale_fp:
            updated_fingerprints[fingerprint_key(rel)] = digest(dest_of(rel).read_bytes())
        # После файлов, до базы: строка не должна вести в файл, которого нет, а поставленное, но не записанное следующий
        # запуск признает своим.
        hooks_updates = []
        if hooks_plan and write_hooks(hooks, hooks_plan, db):
            hooks_updates = [(hooks.RECORD_KEY, json.dumps(hooks_plan.record, ensure_ascii=False))]
        meta_updates = [*hooks_updates, ("template_commit", rev),
                        ("template_files_sha", json.dumps(updated_fingerprints, ensure_ascii=False))]
        if write_source:
            meta_updates.append(("template_source", source))
        if wall_digest is not None:
            meta_updates.append(("wall_digest", wall_digest))
        # 🪤 КАРТОЧКА #641 ① (заметка COORD, записка #5280): записанное замыкание — срок годности
        # предупреждения guard-all.py «звено не приехало с обновлением». Пока записи нет, звено,
        # которого у контура не стояло, — ⚠️ и команда докладки; после первого --apply, посчитавшего
        # замыкание, его отсутствие — провал «ПРОПАЛО». ⚖️ Пишет только --apply: --record-only
        # ничего не привозит, и «обновление, обязанное привезти звено, уже было» про него неправда.
        if closure is not None:
            meta_updates.append(("template_closure", json.dumps(sorted(closure), ensure_ascii=False)))
        conn = connect(db)
        now = conn.execute("SELECT strftime('%Y-%m-%d %H:%M', 'now')").fetchone()[0] + " UTC"
        meta_updates.append(("template_recorded_at", now))
        replaced = got.get("template_commit")
        version_changed = not same_version(replaced, rev)
        if version_changed:
            known = replaced if replaced != UNKNOWN_VERSION else None
            meta_updates.append((PREVIOUS_KEY, json.dumps({"commit": known, "wall_digest": got.get("wall_digest"),
                                                           "replaced_by": rev, "replaced_at": now}, ensure_ascii=False)))
        put_manifest(conn, meta_updates)
        conn.commit()
        conn.close()
        print(f"{NEWLINE}✅ Забрано файлов: {len(taking)} · записана версия {rev} · "
              f"отпечатков установки записано {len(updated_fingerprints)}"
              + (f" · из забранных — во второй каталог: {sum(1 for r in taking if is_second_rel(r))}"
                 if second_dir is not None else ""))
        print("источник в meta: " + (f"записан {source}" if write_source
                                     else f"оставлен {recorded_source}"))
        if stale_fp:
            print(f"≈ отпечаток переписан у совпадающих с пакетом: {len(stale_fp)}")
        if removed:
            print(f"➖ сняты с учёта: {len(removed)} — в этой версии их нет, и у контура тоже: "
                  + " · ".join(show_name(rel) + (" (второй каталог)" if is_second_rel(rel) else "") for rel in removed))
        if released:
            print(f"⇄ отдано пакету по --release: {len(released)} — "
                  + " · ".join(show_name(x) for x in released))
            print(f"   прежний текст сохранён: {keep_dir.as_posix()}")
        if leaving:
            print(f"⇄ обработчики hook, которых в версии {rev} нет, перенесены в {(keep_dir / 'hooks').as_posix()}: "
                  + " · ".join(rel.name for rel in leaving))
        if own_edits:
            print(f"✋ НЕ тронуто твоих правок: {len(own_edits)} — "
                  + " · ".join(show_name(x) + ("  (второй каталог)" if is_second_rel(x) else "")
                               for x in own_edits))
        if unknown and not a.overwrite_unknown:
            # 🪤 ВОЗВРАТ OPSSRE (карточка #604 ③-3): здесь стояло ложное обещание — «теперь
            # отпечатки есть, и следующий прогон скажет про них определённо». Неправда:
            # отпечаток пишется ТОЛЬКО взятым файлам (и так и должно быть — см. комментарий
            # у updated_fingerprints выше: отпечаток у НЕвзятого файла сделал бы его правку
            # невидимой). Значит эти файлы отпечатка не получат и на СЛЕДУЮЩЕМ прогоне снова
            # придут «❓» — обещание «скажет определённо» никогда не сбывается само.
            print(f"❓ НЕ тронуто без отпечатка: {len(unknown)} — они останутся «❓» и в "
                  f"следующих прогонах: без отпечатка инструмент не отличит твою правку от "
                  f"старой версии пакета. Взять версию пакета — тот же вызов с "
                  f"--overwrite-unknown; оставить свои — ничего не делать.")
        if version_changed and replaced and replaced != UNKNOWN_VERSION:
            # установщик теперь той версии, что поставлена, и --back может не знать — тогда команда называет версию сама
            again = "--back" if '"--back"' in (tools / HERE_NAME).read_text(encoding="utf-8") else f"--rev {replaced}"
            from_where = "" if write_source or source == recorded_source else f' --source "{source}"'
            print(f"↩️ Вернуть версию {replaced}, стоявшую до этой: update-tools.py {again}{from_where} --apply")
        mirror = mezo_paths.local_path("mirror_repo", mezo_dir=pathlib.Path(db).resolve().parent)
        if taking and mirror.path is not None:
            print(f"🪞 Зеркало скриптов ({mirror.path.as_posix()}) теперь отстаёт: guard-scripts-drift.py --sync")
        damaged = damaged_refusal(db, tools)
        if damaged:
            print(f"⛔ ФАЙЛЫ ПОСТАВЛЕНЫ, НО {damaged}")
            return 1
        trouble = reads_the_base(tools, db) if a.back else None
        if trouble:
            print(f"⛔ ВЕРСИЯ {rev} ПОСТАВЛЕНА, НО С ЭТОЙ БАЗОЙ НЕ РАБОТАЕТ. {trouble}")
            print("   Верни новую версию командой из строки «↩️» выше.")
            return 1
        print("👉 ОБЯЗАТЕЛЬНО СЛЕДОМ: прогони свои проверки (guard-all.py). Инструмент, "
              "приехавший и не прогнанный, — это не обновление, а надежда.")
        print_pack_rules_summary(db, tools, src_dir)
        print_words_summary(db, tools, src_dir, record=True)
        return 0
    finally:
        if temporary:
            mezo_stand.release(src_dir)   # 🩸 было `rmtree(ignore_errors=True)` — см. шапку fetch()


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
