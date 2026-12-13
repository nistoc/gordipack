r"""
guard-all.py — ВСЕ гарды контура одним вызовом. exit 0 — чисто, exit 1 — есть красное.

ЗАЧЕМ (П4, слово владельца 16.07 18:07 UTC). До этого каждый гард запускался ДИСЦИПЛИНОЙ:
guard-utc, guard-scripts-drift, гард хронологии — работали, только если кто-то вспомнил.
Ровно так sync.rules.md пять часов лгал отозванным правилом, шапка read-phoenix.py 47 минут
отрицала объявленную Фазу 4, а 8 призрачных отметок прочитанного в нижнем регистре прожили 5 суток: расхождение
не прятали — на него просто никто не смотрел. «Дисциплина не масштабируется — механизм
масштабируется» работает, только если сам механизм не заперт за дисциплиной его запуска.
⇒ ОДИН вызов в протоколе: COORD гоняет его каждый all sync, роль — при пробуждении.

ЧТО ПРОВЕРЯЕТ (каждая проверка — оплаченный урок 16.07):
  ① guard-utc            — локальное время в коде тулкита (subprocess, returncode)
  ② guard-scripts-drift  — рантайм тулкита ≠ версионированное зеркало (subprocess)
  ③ хронология id        — «id растёт ⇒ время растёт», иначе отметка прочитанного прыгает (ретро-импорт)
  ④ гигиена отметок прочитанного     — lowercase/призраки (EYE #2063) и отметка прочитанного без сохранённой памяти phoenix:
                           мёртвая роль воскресла или опечатка завела фантома (EYE #2149)
  ⑤ фантомные .db        — sqlite3.connect с опечаткой пути создавал пустую БД молча
  ⑥ фаза в шапке CANON   — read-phoenix.py обязан называть ТУ ЖЕ фазу, что правило
                           md-to-sqlite-phased-cutover (шапка уже лгала раз — EYE #2134)
  ⑦ замороженные md      — ни один не тронут после объявления Ф4 (16:58 UTC 16.07)

ВЫВОД — БЕЗ ПАЙПОВ ЧИТАТЬ: печатает мало строк нарочно, чтобы не резать head'ом
(ловушка PIPESTATUS/head уже била и COORD, и CORE — итог гарда смотри по exit-коду).

ЗАПУСК:
    python <КОНТУР>/.mezosync/scripts/guard-all.py                  # все проверки
    python <КОНТУР>/.mezosync/scripts/guard-all.py --skip drift     # пропустить медленную/несрочную (через запятую)
    # имена — как их печатает прогон (--full печатает каждую); снятая печатает «⏭️ … пропущен по --skip»,
    # незнакомое имя — строкой «⚠️ --skip «…»» с ближайшими именами (карточка #691)
"""

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# ⚡ ПУТИ ВЫВОДЯТСЯ ОТ РАСПОЛОЖЕНИЯ ЭТОГО ФАЙЛА, А НЕ ВПЕЧАТАНЫ (#145, донесено #157).
# 🪤 Найдено ЗАПУСКОМ проверок на свежесобранном контуре: с впечатанными путями они
# судили базу АВТОРА шаблона, стоя в чужом контуре, — зелёное про чужие данные.
# **Починка, не доехавшая до образца, лечит одного и учит неправде всех** — этот донос
# закрывает обратную половину: починка образца доезжает до живой копии.
import mezo_paths  # noqa: E402
import bridge_letter  # noqa: E402 — шапка письма между контурами (Э7, карточка #681)

SCRIPTS = Path(__file__).resolve().parent
DB = mezo_paths.default_db(__file__)
# ⚡ КАТАЛОГ КООРДИНАЦИИ ИЩЕТСЯ ПРИЗНАКОМ (ГДЕ ОН ЛЕЖИТ), А НЕ ПЕРЕЧНЕМ НАШИХ ИМЁН.
# 🩸 Оплачено соседним контуром (карточка #248, их замер 23.08): прежняя редакция перебирала
# два кандидата, и ОБА были наши — `atlas.archs/.mezosync/coordination` и корень контейнера.
# У них репозиторий зовётся иначе ⇒ путь несуществующий ⇒ проверка «замороженные md» брала
# оттуда НОЛЬ файлов и печатала ✅. Молчало ПЯТЬ СУТОК, всю жизнь их контура.
# ⛔ Их формулировка, забираю дословно: **это хуже ложной тревоги. Ложная учит не верить
# красному; эта учит ВЕРИТЬ ЗЕЛЁНОМУ.** Пустой набор проходит любую проверку.
# ⛔ Дописать сюда `tapas.archs` рядом с `atlas.archs` — ровно тот класс, за который контур
# платил трижды: перечень имён неполон на то имя, которым ещё не обожглись.
# ⚖️ Признак: каталог `coordination` внутри `.mezosync` ЛЮБОГО репозитория контейнера, либо
# прямо в корне (раскладка контура, собранного из образца). Имена репозиториев берутся
# С ДИСКА. Возвращаем ВСЕ найденные, а не первый: два каталога координации — это тоже факт,
# и лучше увидеть оба, чем судить по одному.
def _by_marker(root, name):
    found = []
    own = root / name
    if own.is_dir():
        found.append(own)
    try:
        siblings = sorted(d for d in root.iterdir() if d.is_dir())
    except OSError:
        siblings = []
    for repo in siblings:
        candidate = repo / ".mezosync" / name
        if candidate.is_dir():
            found.append(candidate)
    return found


def _coordination_dirs(root):
    return _by_marker(root, "coordination")


def _bridge_dirs(root):
    """Мост ищется ОТДЕЛЬНО, а не отсчитывается от каталога координации.

    🩸 Первая редакция починки #248 брала `COORDINATION.parent / "bridges"` — и когда
    каталога координации не находилось, мост переставал проверяться ВООБЩЕ. Поймано
    приёмкой моста через минуту: пять её случаев покраснели разом.
    🎯 Они соседи по месту, но существуют ПОРОЗНЬ: мост бывает без координации (контур
    только начал переписку) и наоборот. Выводить один из другого — та же ошибка «нашли
    по соседству», ради которой вся эта карточка и заведена.
    """
    return _by_marker(root, "bridges")


def _old_name_by(second: str, group: str) -> bool:
    """Старое имя «вид.<автор>-<тема>.md»: автор — это group (имя и дефис, а не просто начало
    строки: иначе контур «at» оказался бы автором писем «atlas-…»)."""
    return bool(group) and (second == group or second.startswith(group + "-"))


def _is_shared_old_box(box_name: str, group: str, our_group: str) -> bool:
    """Папка соседа — ОБЩАЯ папка старого обмена: наше имя — отдельное слово в имени папки,
    и имя папки НЕ начинается с «<сосед>-» (карточка #673, доработка 04.10 22:21 UTC по слову владельца).

    Папка «<сосед>-…» — его исходящая по тому же соглашению, по которому наша — «<мы>-…»
    (случаи ⑭ ⑮ приёмки bite-bridge-own-letters.py). Только в общей папке второе слово имени
    с двумя точками — АВТОР; в исходящей соседа письмо судится по прежнему правилу.
    🪤 Без этой границы вопрос, по ошибке названный соседом с дефисом в его новой исходящей
    («atlas-aia/ask.aia-тема.md» у контура «aia»), стал бы нашим письмом и ушёл из-под суда,
    а до #673 он судился. Таких имён пока нет (все вопросы в atlas-aia и atlas-tapas — с тремя
    точками и больше), но строка «вопросов без ответа нет» не должна держаться на везении."""
    if not our_group or our_group not in box_name.split("-"):
        return False
    return not (group and box_name.startswith(group + "-"))


def _neighbor_ask_kind(name: str, box_name: str, group: str, our_group: str) -> str:
    """Чей вопрос «ask.*.md» лежит в папке СОСЕДА и кому он — по виду имени (карточка #673).

    «to_us» — вопрос к нам, судится · «ours» — НАШЕ письмо старого вида, вопросом к нам не
    считается · «history» — вопрос соседа старого вида в общей с нами папке · «not_ours» —
    не к нам.

    🪤 НАШЛИ AIA (их карточка 147, письмо 27.09). Цикл по папкам соседа брал второе слово имени
    за АДРЕСАТА у всех имён. У старого имени второе слово — АВТОР, поэтому два письма AIA
    в общей папке старого обмена «aia-stud-exchange» (она лежит у нас) числились у них
    вопросами к ним самим. С 27.09 их же ответы на те же темы гасили признак — проверка
    проходила по неверной причине: «отвечен НАШИМ ответом ЕМУ ЖЕ».
    ⚖️ Почему не та же функция, что в ветке «у соседа своих папок нет» (`_is_neighbor_question`),
    как предлагали AIA: там общая папка — НАША, и старый вопрос соседа в ней — живой вопрос,
    ответ на него мы кладём рядом. Здесь общая папка — ЕГО, у соседа уже есть исходящая
    нового вида, и старый обмен — история: ответы на него лежат в той же общей папке, а не
    в нашей. Та же функция сделала бы у AIA все 11 старых вопросов Atlas из общей папки
    вопросами к ним, а ответы на них искала бы только в их папке: «без ответа» 11 из 11
    (замер 04.10 21:47 UTC по именам файлов обеих папок) — провал, который нельзя погасить
    ничем своим. Поэтому такие
    вопросы называются числом, но не судятся. Граница вида — та же, что у `_topic`: число точек.
    ⚖️ Старые правила имён действуют ТОЛЬКО в общей папке старого обмена (`_is_shared_old_box`);
    в исходящей соседа и в чужих папках — прежнее правило, как до #673.
    ⚖️ Без своего имени группы различать нечего — прежнее правило, все вопросы судятся."""
    dots = name.count(".")
    second = name.split(".")[1] if dots >= 2 else ""
    if dots != 2 or not _is_shared_old_box(box_name, group, our_group):
        # новое имя «ask.<кому>.<тема>.md», любое имя вне общей папки старого обмена и всё,
        # что видом не различить, — прежнее правило
        return "to_us" if not our_group or second.startswith(our_group) else "not_ours"
    if _old_name_by(second, our_group):
        return "ours"
    if _old_name_by(second, group):
        return "history"
    return "not_ours"


def _neighbor_answers_to_our_old(ask_name: str, boxes, group: str, our_group: str) -> list:
    """Ответы соседа на НАШЕ письмо старого вида, найденные У НЕГО (карточка #673, критерий
    AIA «наше письмо — ответ соседа найден у него»): новое имя «answer.<мы>.<тема>.md» в любой
    его папке либо старое «answer.<сосед>-<тема>.md» в общей с нами папке. Сверяются ИМЕНА тем,
    как и везде в этой проверке: полон ли ответ, машина не знает."""
    topic = ask_name[len("ask."):-len(".md")]
    for nm in (our_group, group):
        if nm and topic.startswith(nm + "-"):
            topic = topic[len(nm) + 1:]
    hits = []
    for box in boxes:
        for f in sorted(box.glob("answer.*.md")):
            parts = f.name.split(".")
            if len(parts) > 3:                                   # новое имя: второе слово — КОМУ
                if not parts[1].startswith(our_group):
                    continue
                theirs = ".".join(parts[2:-1])
            elif len(parts) == 3 and _is_shared_old_box(box.name, group, our_group):  # старое: второе — АВТОР
                if not _old_name_by(parts[1], group):
                    continue
                theirs = parts[1][len(group):].lstrip("-")
                if theirs.startswith(our_group + "-"):
                    theirs = theirs[len(our_group) + 1:]
            else:
                continue
            if theirs and topic and (theirs in topic or topic in theirs):
                hits.append(f"{box.name}/{f.name}")
    return hits


WHERE_SEARCHED = ("<корень контура>/coordination либо "
              "<корень контура>/<любой репозиторий>/.mezosync/coordination")
COORDINATIONS = _coordination_dirs(mezo_paths.container_root(__file__))
# ⚠️ None, а НЕ первый кандидат: «не нашли» обязано отличаться от «нашли». Прежняя редакция
# отдавала несуществующий путь, и дальше он вёл себя как пустой каталог — то есть как чистый.
COORDINATION = COORDINATIONS[0] if COORDINATIONS else None
# Законный контур без каталога координации: гасит ОТКАЗ в жёлтое одним явным словом.
# ⚖️ Без такого выхода отказ стал бы вечно-красным-без-вины у того, кто каталогом
# не пользуется, — а вечно-красный учит не верить красному (надгробие FREEZE_UTC ниже).
def _coordination_opt_out_declared():
    """→ (объявлено ли, ЧЕМ именно). Два носителя, и это названо вслух.

    🩸 ЗАЯВКА СОСЕДЕЙ (через @COORD, записка #3766), и она про наш же класс. Объявление
    жило ТОЛЬКО в переменной окружения, а переменная живёт ОДИН ВЫЗОВ:
    ```
    следующий прогон снова красный ⇒ роль должна ПОМНИТЬ приписывать объявление
    ⇒ держится это памятью — ровно тем, вместо чего мы строим механизмы
    ```
    У них оплачено: их роль положила уровень строгости в переменную и нарушила
    собственную защиту через десять минут — объявление не пережило вызов.
    ⇒ Добавлен долгий носитель: файл `.mezo-no-coordination` в корне контура
    (важно НАЛИЧИЕ, не содержимое). Переменная осталась для разового случая.

    ⚠️ ОБОРОТНАЯ СТОРОНА, названная @COORD и без которой починка заводит вторую беду:
    **долгий носитель переживает свою ПРИЧИНУ.** Переменная умирает вместе с вызовом —
    это её недостаток и её же защита; файл останется лежать и после того, как надобность
    исчезнет. Сегодня каталога нет — объявление честно; через месяц каталог появился,
    файл лежит — вечно-жёлтая проверка при живом предмете.
    🎯 Это не ложная тревога, а ЛОЖНАЯ ТИШИНА: вечно-красное учит не верить красному,
    вечно-жёлтое учит не смотреть вовсе. Поэтому объявление обязано ЛОМАТЬСЯ об
    исчезновение причины — см. ниже «объявление спорит с находкой».
    ⚖️ И третье, их же ход, повёрнутый сюда: печатаем, ЧЕМ объявлено. Иначе доля
    носителя растёт молча, и в день расхождения двух мест никто не узнает момента.
    """
    from_env = (os.environ.get("MEZO_NO_COORDINATION") or "").strip().lower() == "yes"
    file = mezo_paths.container_root(__file__) / ".mezo-no-coordination"
    from_file = file.is_file()
    if from_env and from_file:
        return True, f"переменной окружения И файлом {file.name}"
    if from_file:
        return True, f"файлом {file}"
    if from_env:
        return True, "переменной окружения MEZO_NO_COORDINATION (живёт один вызов)"
    return False, ""


NO_COORDINATION, DECLARED_BY = _coordination_opt_out_declared()
# ⚰️ FREEZE_UTC (отсечка по mtime) УБРАНА 2026-07-26: проверка ⑦ теперь по СОДЕРЖИМОМУ (git),
# а не по времени файла — см. блок «замороженные md» ниже. mtime двигало любое копирование
# (git checkout @opssre #2793, восстановление из бэкапа) без правки содержимого → вечно-красный
# без вины. Не возвращать отсечку по времени: критерий неприкосновенности — расхождение с коммитом.


# ═══ ЧТО ЗНАЕТ GIT О ЗАМОРОЖЕННЫХ md (карточка #687) ═══════════════════════════════════════════
# Признак неприкосновенности — РАСХОЖДЕНИЕ С КОММИТОМ, значит и вопрос «а были ли такие файлы»
# задаётся тому же судье. Прежний различитель смотрел на ленту («в контуре нет ни одной записки»)
# и отвечал не на тот вопрос: у контура из пакета замороженных md нет никогда, а первая записка
# включала «⚠️ … НОЛЬ» навсегда. Вопрос к git различает ТРИ разных пустоты: «git таких файлов не
# знает» · «знает, а на диске их нет» · «спросить нечем».
def _git_say(repo, args):
    """Ответ git строкой либо None, если спросить не удалось. Возврата «пусто вместо ошибки» нет
    намеренно: пустой вывод и неотвеченный вопрос — разные исходы, и путать их нельзя."""
    try:
        r = subprocess.run(["git", "-C", str(repo)] + list(args),
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _git_repo_of(path):
    """Репозиторий, который ДЕЙСТВИТЕЛЬНО содержит каталог, — ВОПРОСОМ к git, а не отсчётом уровней.

    ⚰️ Здесь стоял отсчёт `COORDINATION.parents[1]`: он верен для раскладки Atlas
    (coordination → .mezosync → atlas.archs) и неверен для раскладки пакета, где каталог
    согласования лежит в корне контура — отсчёт указывал ВЫШЕ контура, на посторонний каталог.
    → (корень репозитория, "") либо (None, причина).
    """
    out = _git_say(path, ["rev-parse", "--show-toplevel"])
    if out is None:
        return None, "каталог не под git"
    top = out.strip()
    if not top:
        return None, "git не назвал корень репозитория"
    return Path(top), ""


def _dir_key(path):
    """ОДИН ключ сравнения каталогов — разрешённый путь в едином регистре.

    🩸 Оплачено замером 13.11 21:27 UTC (карточка #687): сравнение путей ОБЪЕКТАМИ Path
    считало разными каталогами один и тот же. git называет корень репозитория длинным именем
    пользователя и прямыми косыми, перечисление на диске — коротким («N1F27~1.TEM») и
    обратными. Признак не пропускал НИ ОДНОГО ответа git, и положение «файл унесён с диска»
    печатало зелёное: пустой ответ неотличим от чистоты.
    """
    try:
        return os.path.normcase(os.path.realpath(str(path)))
    except OSError:
        return os.path.normcase(str(path))


def _is_frozen_file(coord_keys, path):
    """ТОТ ЖЕ признак замороженного файла, что у перечисления на диске, — одной функцией на обе
    стороны. Два отдельных признака сошлись бы в день написания и разошлись молча.

    coord_keys — (ключ каталога согласования, ключ его подкаталога phoenix) из _dir_key().
    ⚠️ Признак нужен именно здесь, а не в образце пути для git: подстановочный знак в образце
    пути git покрывает и косую черту (wildmatch без WM_PATHNAME), то есть «phoenix/*.md» у git
    поймал бы и «phoenix/вложенный/x.md», которого перечисление на диске не видит.
    """
    if path.name == "sync.rules.md":
        return False
    parent = _dir_key(path.parent)
    if parent == coord_keys[0]:
        return path.name.startswith("sync.") and path.name.endswith(".md")
    return parent == coord_keys[1] and path.name.endswith(".md")


def _frozen_git_view(coord_dirs):
    """Взгляд git на замороженные md по ВСЕМ каталогам согласования разом.

    → {"state": "ответ" | "не-репозиторий" | "молчит", "known": [...], "missing": [имена],
       "changed": [имена], "untracked": [имена], "why": строка, "partial": строка}
    ⛔ ГРАНИЦА: каталог, по которому git не ответил, в счёт известных НЕ попадает и в «partial»
    назван вслух — иначе частичный охват читался бы как полный.
    """
    known, missing, changed, untracked = [], [], [], []
    unanswered, no_repo, answered = [], [], 0
    for coord_dir in coord_dirs:
        repo, why = _git_repo_of(coord_dir)
        if repo is None:
            (no_repo if why == "каталог не под git" else unanswered).append(
                f"{coord_dir.as_posix()}: {why}")
            continue
        specs = [f"{coord_dir.as_posix()}/sync.*.md", f"{coord_dir.as_posix()}/phoenix/*.md"]
        keys = (_dir_key(coord_dir), _dir_key(coord_dir / "phoenix"))
        ls = _git_say(repo, ["ls-files", "--"] + specs)
        st = _git_say(repo, ["status", "--porcelain", "--"] + specs)
        if ls is None or st is None:
            unanswered.append(f"{coord_dir.as_posix()}: git не ответил "
                              f"({'ls-files' if ls is None else 'status'})")
            continue
        answered += 1
        for line in ls.splitlines():
            rel = line.strip().strip('"')
            if rel and _is_frozen_file(keys, repo / rel):
                known.append(repo / rel)
        for line in st.splitlines():
            if len(line) < 4:
                continue
            code, rel = line[:2], line[3:].strip().strip('"')
            if not rel or not _is_frozen_file(keys, repo / rel):
                continue
            name = Path(rel).name
            if "D" in code:
                missing.append(name)          # git знает файл, а на диске его нет
            elif code == "??":
                untracked.append(name)        # на диске есть, под охраной НЕ стои́т
            else:
                changed.append(name)          # содержимое расходится с коммитом
    if answered:
        state, why = "ответ", ""
    elif unanswered:
        state, why = "молчит", "; ".join(unanswered)
    elif no_repo:
        state, why = "не-репозиторий", "; ".join(no_repo)
    else:
        state, why = "молчит", "каталогов согласования не названо"
    partial = "; ".join(unanswered + no_repo) if answered and (unanswered or no_repo) else ""
    return {"state": state, "known": known, "missing": sorted(set(missing)),
            "changed": sorted(set(changed)), "untracked": sorted(set(untracked)),
            "why": why, "partial": partial}


RESULTS = []
# ⚡ КРАТКИЙ ВЫВОД ПО УМОЛЧАНИЮ (карточка #593). FULL включается флагом --full в main().
# ЗЕЛЁНЫЕ копит имена проверок, прошедших без слова — печатаются ОДНОЙ строкой перед итогом
# вместо отдельной строки на каждую: полный текст остаётся доступен флагом --full.
FULL = False
GREENS = []
# ⚡ --skip ОДИН ДЛЯ ВСЕХ ПРОВЕРОК (карточка #691). 🪤 БЫЛО: имя сверяли с --skip только
# sub_guard() и три блока с явным условием; восемь встроенных проверок звали check() напрямую
# и --skip не видели вовсе — снятая проверка выполнялась, её провал входил в код выхода, а вывод
# молчал. Незнакомое имя (опечатка) тоже проходило молча — неотличимо от удачного пропуска.
# Нашла приёмка Э5 (bite-local-dir.py, Г11б): «замороженные md» пережила --skip.
# ⇒ Сверку делают сами check() и counted() — для любой проверки, нынешней и будущей; блоки,
# которые печатают свои строки, ещё и не выполняются (skipped() перед блоком). Каждое имя,
# встреченное прогоном, записывается — по ним в конце называются имена из --skip, которых
# в прогоне не было.
SKIP = set()           # имена из --skip; заполняет main()
KNOWN = []             # имена проверок, встреченные прогоном, по порядку
_SKIP_SAID = set()     # о каком пропуске уже сказано — одна строка на имя


def _known(name):
    if name not in KNOWN:
        KNOWN.append(name)


def skipped(*names):
    """Снята ли проверка по --skip. names — её имя и другие имена, которыми её можно снять
    (общее «память», имена соседних проверок моста). Пропуск печатается один раз — первым именем."""
    for n in names:
        _known(n)
    hit = next((n for n in names if n in SKIP), None)
    if hit is None:
        return False
    if names[0] not in _SKIP_SAID:
        _SKIP_SAID.add(names[0])
        print(f"⏭️ {names[0]} — пропущен по --skip" + (f" (имя «{hit}»)" if hit != names[0] else ""))
    return True


def report_unknown_skips():
    """Имена из --skip, которых в прогоне не было: опечатка или проверка, не дошедшая до вызова
    (например, вопроса соседа старше окна нет). Код выхода не меняется — это сказано вслух."""
    import difflib
    for name in sorted(SKIP):
        if name in KNOWN:
            continue
        close = difflib.get_close_matches(name, KNOWN, n=3, cutoff=0.5)
        print(f"⚠️ --skip «{name}»: проверки с таким именем в этом прогоне не было — пропускать "
              "было нечего" + (f" · ближайшие: {' · '.join(close)}" if close else "")
              + " · имена — как печатает прогон (--full печатает каждую)")


def tool(name):
    """Путь к звену-инструменту в ЛЮБОЙ раскладке (#145, донесено #157).

    🪤 Жёсткое `SCRIPTS.parent.parent / "vnext-tools" / name` — раскладка ОДНОГО контура
    (нашего). На свежесобранном контуре проверки честно краснели «гард не найден» —
    каталога с таким именем у потребителя нет и не будет. Чинится не заглушкой, а поиском:
    не нашли — отдаём первый кандидат, чтобы отказ называл ОЖИДАЕМОЕ место, а не пустоту.
    """
    candidates = [
        SCRIPTS / name,                                   # собранный контур: звенья рядом
        SCRIPTS.parent.parent / "vnext-tools" / name,     # наш контейнер (зона PROTO)
        SCRIPTS.parent / "vnext" / "prototype" / name,    # шаблон: scripts/ и vnext/ — соседи
        SCRIPTS.parent.parent / "vnext" / "prototype" / name,
    ]
    return next((c for c in candidates if c.exists()), candidates[0])


def check(name, ok, detail="", force_print=False, skippable=True, skip_as=()):
    """force_print — печатать сразу даже при ok и не FULL: нужна, когда предупреждению
    рядом (⚠️/ℹ️) требуется привязка к имени проверки (см. sub_guard) — иначе оно
    повисло бы без подписи, что печаталось зелёным.
    skippable=False — проверку --skip не снимает нарочно («местная · перечень»): об этом строка.
    skip_as — другие имена, которыми её можно снять (имя с числом снимается и постоянным)."""
    if not skippable:
        _known(name)
        if name in SKIP and name not in _SKIP_SAID:
            _SKIP_SAID.add(name)
            print(f"⚠️ --skip «{name}»: эта проверка по --skip не снимается нарочно")
    elif skipped(name, *skip_as):
        return
    RESULTS.append((name, ok, detail))
    if ok and not FULL and not force_print:
        GREENS.append(name)
        return
    mark = "✅" if ok else "⛔"
    print(f"{mark} {name}" + (f" — {detail}" if detail and not ok else ""))


def counted(name):
    """Регистрация ЖЁЛТОЙ проверки в счёте (замер @opssre #3072).

    Жёлтые печатают свои сообщения сами и в RESULTS не попадали ⇒ итог называл «13 проверок»
    при 17 фактически выполненных. Четыре работали и не существовали для счёта.
    🔴 НЕВЕРНОЕ ЧИСЛО ДОВЕРЧИВЕЕ ОТСУТСТВУЮЩЕГО: отсутствие заставляет пересчитать, наличие
    закрывает вопрос. И «сколько у нас проверок» нельзя было узнать иначе, чем чтением кода, —
    ровно та копия знания, за которую контур платил сегодня четырежды.
    Кладётся всегда как ok=True: жёлтое видимо в выводе, но exit-код не трогает (решение 25.07).
    → True, если засчитано; False — снято по --skip (тогда и свои строки блок не печатает).
    """
    if skipped(name):
        return False
    RESULTS.append((name, True, ""))
    return True


_FINGERPRINTS_CACHE: dict | None = None


def installed_fingerprints() -> dict:
    """Отпечатки положенного (meta.template_files_sha) — их пишут init-group.py (шаг 7б′) и
    update-tools.py при каждой установке/каждом взятии свежего: имя файла → отпечаток его
    СОДЕРЖИМОГО (не байтов). Читается лениво и кэшируется — за один прогон отпечатки не
    меняются (сам гард только читает, БД открыта mode=ro), а подпроверок без цели не одна.
    Любая беда чтения (ключа нет, значение не разбирается) отвечает ПУСТЫМ словарём — тем же
    самым «различить нечем», что печатается вслух у вызывающего, а не трассировкой.
    """
    global _FINGERPRINTS_CACHE
    if _FINGERPRINTS_CACHE is None:
        try:
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            row = c.execute("SELECT value FROM meta WHERE key = 'template_files_sha'").fetchone()
            c.close()
            _FINGERPRINTS_CACHE = json.loads(row[0]) if row and row[0] else {}
        except Exception:                                       # noqa: BLE001
            _FINGERPRINTS_CACHE = {}
    return _FINGERPRINTS_CACHE


_CLOSURE_CACHE: tuple | None = None    # (имена или None,) — None самого кэша: ещё не читали


def installed_closure() -> set | None:
    """Замыкание звеньев (meta.template_closure) — имена файлов vnext/prototype, которые
    update-tools.py --apply ПОСЧИТАЛ нужными контуру и привёз (карточка #641 ①). Ключ пишет
    только обновление, умеющее замыкание; его наличие и значит «такое обновление уже проходило».
    None — ключа нет (или он не разбирается): такого обновления не было, срок «не приехало»
    ещё не истёк. Читается лениво и кэшируется, как отпечатки выше."""
    global _CLOSURE_CACHE
    if _CLOSURE_CACHE is None:
        names = None
        try:
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            row = c.execute("SELECT value FROM meta WHERE key = 'template_closure'").fetchone()
            c.close()
            if row and row[0]:
                names = set(json.loads(row[0]))
        except Exception:                                       # noqa: BLE001
            names = None
        _CLOSURE_CACHE = (names,)
    return _CLOSURE_CACHE[0]


def sub_guard(name, script, skip, *extra, script_path=None):
    """Прогон отдельного гарда подпроцессом.

    script_path — абсолютный путь, если гард живёт ВНЕ scripts/ (напр. vnext-tools, зона PROTO).
    extra       — аргументы гарда (напр. --since-hours 24).
    """
    _known(name)
    if name in skip:
        if name not in _SKIP_SAID:
            _SKIP_SAID.add(name)
            print(f"⏭️ {name} — пропущен по --skip")
        return
    # returncode напрямую, НИКАКИХ пайпов: `guard | head; echo $?` возвращает код head —
    # на этой ловушке гард UTC уже один раз отрапортовал «чисто» сквозь красное.
    target = Path(script_path) if script_path else SCRIPTS / script
    if not target.exists():                      # чужой инструмент мог переехать
        # 🪤 КАРТОЧКА #638 (слово владельца «B + a»): «гард не найден» одной строкой не
        # различало «звена у контура НИКОГДА не было — обновление его просто ещё не привезло»
        # от «звено СТОЯЛО и пропало» — настоящую порчу. Первое известно и чинится своим же
        # ходом (update-tools.py), второе — провал, как раньше.
        # ⚖️ РАЗЛИЧИТЕЛЬ — отпечаток установки по ИМЕНИ ФАЙЛА (installed_fingerprints() выше):
        # имя в отпечатках ⇒ звено когда-то стояло, сейчас его нет ⇒ ПРОПАЛО (провал, код как
        # был); имени нет, но отпечатки у контура вообще ЕСТЬ ⇒ звено НЕ ПРИЕХАЛО НИКОГДА
        # (⚠️ предупреждение, код 0, готовая команда докладки). ⛔ ГРАНИЦА, названа не угадана:
        # у контура нет НИ ОДНОГО отпечатка (собран раньше, чем их стали писать) — различить
        # нечем, и это провал по-прежнему, а не тихое «не приехало» без основания.
        # 🪤 КАРТОЧКА #641 ① (заметка COORD, записка #5280): «не приехало» жило без срока — не случись
        # второго обновления или сломайся замыкание, общий прогон так и проходил бы с ⚠️. Срок —
        # meta.template_closure: его пишет update-tools.py --apply, посчитавший замыкание. Есть
        # запись ⇒ обновление, обязанное привезти звено, уже проходило ⇒ отсутствие звена — провал.
        # ② (там же): команда докладки стояла внутри фразы рядом с «<клон пакета>», и строка,
        # скопированная целиком, падала (оболочка приняла «<» за перенаправление, код 1). Теперь
        # команда — отдельной строкой, путь в прямых косых (обратные косые оболочка Bash съедает).
        fp = installed_fingerprints()
        closure = installed_closure()
        key = target.name
        if key in fp:
            check(name, False, f"звено ПРОПАЛО: {target} — отпечаток установки у него есть, "
                                f"на месте его нет")
        elif closure is not None:
            seen = ("в записанном замыкании оно есть — обновление обязано было его привезти"
                    if key in closure else
                    "в записанном замыкании его НЕТ — гард зовёт звено, о котором обновление не знает "
                    "(замыкание его не видит, либо гард правлен позже обновления)")
            check(name, False, f"звено ПРОПАЛО: {target} — обновление с записью замыкания уже "
                                f"проходило (meta.template_closure, имён {len(closure)}), а звена нет; {seen}")
        elif fp:
            check(name, True, "", force_print=True)
            print(f"   ⚠️ звено не приехало с обновлением: {target} — отпечатка установки "
                  f"нет, у контура оно не стояло.")
            print("   ⏳ срок: до ближайшего обновления, которое запишет замыкание (meta.template_closure); "
                  "после него отсутствие звена — провал, а не это предупреждение.")
            print("   👉 докладка (строка ниже копируется целиком; звено приедет, если пакет его зовёт):")
            updater = (SCRIPTS / "update-tools.py").as_posix()
            if " " in updater:
                updater = f'"{updater}"'    # путь с пробелом — в кавычках, иначе строка распадётся
            print(f"      python {updater} --apply")
            print(f"   либо разово скопируй {key} из каталога vnext/prototype клона пакета "
                  f"в {target.parent.as_posix()}, когда адрес пакета известен.")
        else:
            check(name, False, f"гард не найден: {target} (отпечатков установки у контура "
                                f"нет ВООБЩЕ — «не приехало» от «пропало» различить нечем)")
        return
    r = subprocess.run([sys.executable, str(target), *extra],
                       capture_output=True, text=True)
    lines = [l.rstrip() for l in (r.stdout or r.stderr).strip().splitlines() if l.strip()]

    if r.returncode == 0:
        # ⚖️ Строки-проброс считаем ДО check(): если они есть, «✅ имя» обязано печататься
        # СРАЗУ (force_print) — предупреждению нужна подпись рядом, иначе оно повиснет без
        # привязки в кратком выводе (карточка #593). Нечего пробрасывать — имя копится в
        # ЗЕЛЁНЫЕ молча, как любая другая тихая проверка.
        forward = [l for l in lines if l.lstrip().startswith(("⚠️", "ℹ️"))]
        check(name, True, lines[-1] if lines else "", force_print=bool(forward))
        # ⚡ ЖЁЛТЫЕ СТРОКИ ЗЕЛЁНОГО ПРОГОНА ДОЕЗЖАЮТ ДО ОБЩЕГО ВЫВОДА (карточка от записки
        # @COORD #3767). 🩸 Найдено при проверке СВОЕЙ ЖЕ починки: я научила проверку чтения
        # ленты говорить «вне окна 8 ролей, их долг НЕ ПРОВЕРЯЛСЯ: 1257 непрочитанных»,
        # прогнала её отдельно — строка есть; прогнала общий прогон — строки НЕТ. Общий
        # прогон при коде 0 печатал одну галочку, и всё сказанное подпроверкой пропадало.
        # 🎯 То есть починка закрыла ровно половину: заявка была о том, что в ОБЩЕМ прогоне
        # долг невидим, а я сделала его видимым только при прямом вызове.
        # ⚖️ Берём строки, начатые знаком предупреждения: они по договору контура означают
        # «сказано вслух, но прогон не красный». Красные сюда не попадают — код 0.
        for l in lines:
            if l.lstrip().startswith(("⚠️", "ℹ️")):
                print(f"   {l.strip()}")
        return

    # 🪤 БЫЛО: брали ПОСЛЕДНЮЮ строку вывода. У guard-phoenix-time последняя строка —
    # общий совет («правь ПРИВЫЧКУ, не прошлое»), и красное выглядело как разговор
    # об истории. Цена замерена 07.08 (@ING #3189): гард ЛОВИЛ его свежие метки поимённо,
    # а он девять раз подряд списал строку как «известное, чужое, историческое» — и назвал
    # это классом «красный гард с чужим именем усыпляет сильнее зелёного».
    # 🎯 Диагноз он поставил механизму («гард не смотрит в тело») — и тот был неверен:
    #    гард смотрел и нашёл. Неверной была СВОДКА, то есть моя строка, а не его чтение.
    # ⇒ Выбирать строку по ПОЗИЦИИ — предположение о чужом формате. Ищем по СМЫСЛУ:
    #    сперва итог, потом первую красную; и печатаем несколько красных строк, чтобы
    #    свежий экземпляр нельзя было спутать с историческим.
    # 🪤 ВТОРАЯ ПРАВКА ТОГО ЖЕ МЕСТА (07.08 16:28 UTC): прежняя искала только «🔴» и при
    # его отсутствии падала на lines[-1]. У guard-write-without-read вердикт помечен «⛔»,
    # а последняя строка — придаточное из совета, и сводка печатала обрывок фразы
    # («⛔ чтение ленты — значит зовущие её ноты не дойдут…») вместо числа «2 из 6 активных».
    # ⇒ Ищем ЛЮБОЙ знак вердикта, а последним средством берём ПЕРВУЮ строку, не последнюю:
    # оба проверенных гарда печатают вердикт сверху, совет снизу. Это замер, а не вкус.
    totals_line = next((l for l in reversed(lines) if "ИТОГО" in l), None)
    red_lines = [l for l in lines if "🔴" in l]
    verdict_line = next((l for l in lines if "🔴" in l or "⛔" in l), None)
    check(name, False, totals_line or verdict_line or (lines[0] if lines else ""))
    for l in red_lines[:6]:
        if l is not totals_line:
            print(f"      {l.strip()}")
    if len(red_lines) > 6:
        # 🔴 ПЕЧАТАЕМ СПОСОБ ПОЗВАТЬ, А НЕ ИМЯ ФАЙЛА (замер @STUD #3394, 08.08 11:07 UTC).
        # Здесь стояло `target.name` — голое имя. Роль читает вывод инструмента и действует
        # по нему НЕМЕДЛЕННО: @STUD прочла «полный вывод: guard-phoenix-time.py», пошла звать
        # его из .mezosync/scripts, а он живёт в vnext-tools — три вызова вслепую.
        # 🎯 Класс: подсказка в выводе — это ПРИКАЗ, даже если рядом нет слова «python».
        # ⚠️ И полный путь всё это время лежал в `target`, в той же строке: не хватало не
        # данных, а понимания, что печатаем мы не имя, а команду.
        print(f"      … ещё {len(red_lines) - 6} красных строк — полный вывод: "
              f"python {target}")


# ═══ МЕСТНЫЕ ПРОВЕРКИ КОНТУРА (карточка #679, этап Э5) ═══════════════════════════════════════
# 🪤 ЗАЧЕМ. Контур, которому нужна своя проверка в общем прогоне, вписывал её прямо в этот файл
# (у AIA — «два включённых раздела», их сведение 81a556d). Файл переставал быть равен пакету,
# каждое обновление вставало на «✋ ПРАВЛЕН У ТЕБЯ» и шло через --merge — ручное сведение.
# ⇒ Своя проверка теперь объявляется перечнем в <каталог базы>/local/checks.json, а этот файл
# остаётся равным пакету. Обновление в local/ не пишет.
# Форма перечня:
#     {"checks": [{"name": "чтение свода", "script": "checks/guard-rules-read.py",
#                  "args": ["--db", "{db}"]}]}
#   script — путь к скрипту; относительный считается от local/ (скрипты кладут в local/checks/);
#   args   — необязателен; «{db}» заменяется путём базы, по которой идёт прогон (так местная
#            проверка идёт за --db, как и проверки пакета).
# Каждая проверка идёт через sub_guard: тот же код выхода и тот же разбор вывода, что у
# проверок пакета; --skip принимает имя и с приставкой «местная · », и без неё.
# ⚖️ Перечень не читается или запись в нём негодна — ПРОВАЛ словами, а не тишина: молча
# пропавшая местная проверка неотличима от прошедшей. Неизвестное поле записи — тоже провал:
# опечатка «arg» вместо «args» иначе выбросила бы аргументы молча.
# ⚖️ ГРАНИЦЫ, названные приёмкой чужой рукой (Н2): имя местной проверки, совпавшее с именем
# проверки пакета, --skip без приставки пропустит ВМЕСТЕ с ней — называйте местные по-своему.
# «местная · перечень» по --skip НЕ пропускается нарочно: кривой перечень чинят, а не прячут.
LOCAL_CHECK_KEYS = ("name", "script", "args")
LOCAL_CHECK_PREFIX = "местная · "


def local_checks(db) -> tuple:
    """Перечень местных проверок → (записи, беда, путь перечня, есть ли файл).

    записи — [(имя, путь скрипта, аргументы)]; беда — строка для человека или None.
    Файла нет — ([], None, путь, False): у контура местных проверок нет, это норма.
    """
    local = getattr(mezo_paths, "local_dir", lambda d: Path(d).resolve().parent / "local")(db)
    path = local / getattr(mezo_paths, "LOCAL_CHECKS_FILE", "checks.json")
    if not path.exists():
        return [], None, path, False
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return [], (f"перечень не читается: {path.as_posix()} — "
                    f"{e.__class__.__name__}: {e}"), path, True
    if not isinstance(data, dict) or not isinstance(data.get("checks"), list):
        return [], (f"перечень не читается: {path.as_posix()} — нужен объект "
                    f"{{\"checks\": [...]}}"), path, True
    rows, names = [], set()
    for i, item in enumerate(data["checks"], 1):
        where = f"перечень {path.as_posix()}, запись {i}"
        if not isinstance(item, dict):
            return [], f"{where}: не объект", path, True
        extra = sorted(set(item) - set(LOCAL_CHECK_KEYS))
        if extra:
            return [], (f"{where}: неизвестные поля {', '.join(extra)} "
                        f"(бывают: {', '.join(LOCAL_CHECK_KEYS)})"), path, True
        name, script, args = item.get("name"), item.get("script"), item.get("args", [])
        if not isinstance(name, str) or not name.strip():
            return [], f"{where}: нет имени (name)", path, True
        if not isinstance(script, str) or not script.strip():
            return [], f"{where} («{name}»): нет пути скрипта (script)", path, True
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            return [], f"{where} («{name}»): args — не список строк", path, True
        name = name.strip()
        if name in names:
            return [], f"{where}: имя «{name}» уже есть в перечне выше", path, True
        names.add(name)
        target = Path(script.strip())
        if not target.is_absolute():
            target = local / target
        rows.append((name, target, [a.replace("{db}", str(db)) for a in args]))
    return rows, None, path, True


def run_local_checks(skip) -> None:
    """Прогон местных проверок из перечня local/checks.json (см. разбор выше)."""
    rows, trouble, path, exists = local_checks(DB)
    if trouble:
        check(LOCAL_CHECK_PREFIX + "перечень", False, trouble, skippable=False)
        return
    if not rows:
        if FULL:
            # Знак не «ℹ️»: строка печатается только с --full, а строки «⚠️»/«ℹ️» обязаны совпадать
            # в кратком и полном виде (приёмка bite-brief-views.py, случай ⑧; карточка #691).
            print("🗂 местных проверок нет: " + (f"перечень {path.as_posix()} пуст" if exists
                                                  else f"файла {path.as_posix()} нет"))
        return
    print(f"ℹ️ местных проверок: {len(rows)} — перечень {path.as_posix()}")
    for name, target, args in rows:
        full_name = LOCAL_CHECK_PREFIX + name
        _known(full_name)
        _known(name)
        if name in skip or full_name in skip:
            _SKIP_SAID.add(full_name)
            print(f"⏭️ {full_name} — пропущен по --skip")
            continue
        # ⚖️ Пропажу скрипта судим ЗДЕСЬ, а не в sub_guard: там «не найден» разбирается по
        # отпечаткам установки пакета («пропало» / «не приехало с обновлением»), а местный
        # скрипт обновление не возит вовсе — для него это просто провал с адресом.
        if not target.is_file():
            check(full_name, False, f"скрипт местной проверки не найден: {target.as_posix()} "
                                    f"(перечень {path.as_posix()})")
            continue
        sub_guard(full_name, None, set(), *args, script_path=str(target))


def main():
    global DB, FULL
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", default="",
                    help="имена проверок через запятую — как их печатает прогон (utc,drift,"
                         "«замороженные md»); «память» снимает три замера памяти, по одному — «память: кандидаты на "
                         "устаревание», «память: прежние слова», «память: объём»; любое имя "
                         "проверки моста снимает все три (они читают одни папки); имя, которого "
                         "в прогоне не было, называется строкой «⚠️ --skip»")
    # --full заведён 2026-09 (карточка #593). ПО УМОЛЧАНИЮ прогон печатает кратко: каждая
    # зелёная проверка и каждый отвеченный вопрос соседа сворачиваются в одну сводную
    # строку — итог (последняя строка, «(N проверок)») и КРАСНЫЕ/⚠️/ℹ️ строки не трогаются.
    ap.add_argument("--full", action="store_true",
                    help="печатать каждую зелёную проверку и каждый отвеченный вопрос соседа отдельной строкой")
    # --db заведён 08.08 14:39 UTC, карточка #50. ЗАЧЕМ: гард ходил ТОЛЬКО в живую базу ⇒
    # проверить его самого было нечем — подложить образец сохранённой памяти можно было лишь испортив
    # живую. Проверка, которую нельзя запустить по копии, нельзя и удостоверить: её «зелёное»
    # приходится принимать на веру, а это ровно то, чего проверки и должны избавлять.
    # ⚠️ Открывается mode=ro: даже по копии гард ничего не пишет.
    ap.add_argument("--db", default=None,
                    help="путь к БД (по умолчанию живая) — для прогона проверок по копии")
    args = ap.parse_args()
    FULL = args.full
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    SKIP.update(skip)
    if args.db:
        DB = Path(args.db)
        print(f"⚠️ БД НЕ ЖИВАЯ: {DB} — числа относятся к ней, а не к контуру")

    if not DB.exists():
        print(f"⛔ БД не найдена: {DB}")
        sys.exit(1)
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

    # ① ② подпроцессные гарды
    sub_guard("utc", "guard-utc.py", skip)
    sub_guard("drift", "guard-scripts-drift.py", skip)
    # ⑩ пишет-но-не-читает — подпись невзведённого таймера синка (оплачено 23.07: ING стоял
    # три цикла, STUD #2488 и CORE #2490 независимо признались в одном и том же).
    # ⚠️ --db ЯВНО (карточка #168): признак ходит в базу, и без аргумента он читал бы СВОЮ
    # (впечатанную), а не ту, на которую натравлен прогон. Приёмка новорождённого контура
    # запускает эту проверку НА КОПИИ — и получала красное из живого контура.
    sub_guard("чтение ленты", "guard-write-without-read.py", skip, "--db", str(DB))
    # ⑪ заглушка, обещающая действие — включён 23.07 15:40 UTC, когда STUD расставил подписи
    # (до этого держался вне набора: привычное красное хуже отсутствующего).
    sub_guard("заглушки", "guard-stub-expectations.py", skip)
    # ⑪½ служба (шаг 7б): есть ли сборка, цела ли она, записан ли её отпечаток. Контур без mezo_wall.py — не провал.
    sub_guard("служба", "guard-wall.py", skip, "--db", str(DB))
    sub_guard("посторонний файл базы", "guard-stray-db.py", skip, "--db", str(DB))   # карточка #799: копия базы у корня временной папки
    # ⑪½ ПРИЁМКИ ЗОВУТ ИНСТРУМЕНТЫ КОНТУРА СО СРЕДОЙ ВЫЗЫВАЮЩЕГО — карточка #613, замер
    #    2026-09-14 (разбор дерева: 210 вызовов subprocess с sys.executable в приёмках обоих
    #    каталогов). ⚠️ БЕЗ env= испытуемый инструмент стенда наследует MEZO_CONTAINER
    #    ВЫЗЫВАЮЩЕГО — у кого он указывает на живой контур, у того `--db` направляет только
    #    базу, а соседи/зеркало/meta испытуемого едут в живое. Прецедент 13.09 (записки
    #    #5093/#5096): копия приёмки с MEZO_CONTAINER живого записала meta Atlas.
    # 🎯 Инструмент — vnext-tools/check-acceptance-env.py (зона @PROTO, зовём по пути, как
    #    метку-под-UTC). Известный долг — реестр acceptance-env-debt.txt рядом с проверкой:
    #    провал только на НОВОМ вызове без закреплённой среды, долг печатается числом.
    #    Законный случай у самого вызова прощается комментарием `# env: caller — <причина>`.
    #    Приёмка проверки: bite-acceptance-env.py.
    # ⚠️ --db ЯВНО (заявка 29 пакета): проверка судит, нулевой ли день у контура, по ЛЕНТЕ базы —
    #    и обязана читать ту, на которую натравлен прогон, а не свою (тот же урок, что у шага ⑩).
    sub_guard("приёмки: env закреплённого стенда", None, skip,
              "--db", str(DB), script_path=tool("check-acceptance-env.py"))
    # ⑬ метка-под-UTC — локальное время, подписанное словом «UTC», в сохранённой памяти и ЗАПИСКАХ.
    # Включён 2026-08-06 14:08 UTC. Инструмент в зоне @PROTO (vnext-tools), зову по пути.
    # 🪤 ЗАЧЕМ ЗДЕСЬ, А НЕ «когда вспомнят»: проверка существовала с 26.07 и ловила только тех, кто
    #    помнил его позвать. @TAXO 05.08 закрыла класс у себя ДИСЦИПЛИНОЙ (вписала шаг в сохранённую память),
    #    @OPSSRE не знал, что должен, — и 06.08 повторил дефект дважды в одной ноте (#2958).
    #    Формула, которой это оплачено: СТОРОЖ ВНЕ ОБЩЕГО ПРОГОНА — НЕ ПРОВЕРКА, А ПАМЯТКА.
    # ⏱ ОКНО 24 ч — не вкус, а замер @PROTO (#2975) по всем девяти ролям:
    #    без окна 🔴19 у 4 ролей (история неустранима, ноты не переписываются) ⇒ прогон красный ВЕЧНО
    #    с окном  🔴 2 у 1 роли  (ровно свежий дефект)                        ⇒ отношение 1 : 18
    #    История не потеряна: тот же гард БЕЗ --since-hours отдаёт все 19.
    # ✅ Признак верности порога (назван @opssre, подтверждён числом @PROTO): общий прогон обязан
    #    быть ЗЕЛЁНЫМ у роли, которая СЕГОДНЯ ничего не нарушала. Станет красным у чистой — порог неверен.
    sub_guard("метка-под-UTC", None, skip, "--since-hours", "24", "--db", str(DB),
              script_path=tool("guard-phoenix-time.py"))
    # ⑬⅜ ЖИВОСТЬ САМОПРОВЕРКИ метки-под-UTC — включён 2026-08-30 (карточка #450, заявка
    # @TAXO). 🎯 Самопроверка уже УМИРАЛА МОЛЧА: колонку тегов добавили в живую схему
    # и боевой разбор, стенды самопроверки не догнали — она падала трассировкой, боевой
    # прогон был жив, и смерть проверки-проверки не видел никто (звали только руками,
    # и только кто помнил). СТОРОЖ ВНЕ ОБЩЕГО ПРОГОНА — НЕ ПРОВЕРКА, А ПАМЯТКА — та же
    # формула, которой оплачено включение боевого шага выше.
    # 📏 Цена замерена @TAXO до включения: selftest 0.26с (втрое дешевле боевого 0.74с),
    #    13 случаев на стендах, живая база не открывается вовсе.
    # ⚖️ Красное здесь значит «проверка-проверка МЕРТВА или лжёт» — чинить стенды
    #    самопроверки, не выключать шаг: выключенный, он вернёт молчаливую смерть.
    sub_guard("самопроверка метки-под-UTC", None, skip, "--selftest", "--db", str(DB),
              script_path=tool("guard-phoenix-time.py"))
    # ⑬½ ПАМЯТЬ: ПРАВКА МИМО ИНСТРУМЕНТА — включён 2026-08-26 13:12 UTC (карточка #252).
    # 🎯 Защита памяти (24.08) держится на условии «новейшая версия в истории равна телу
    #    раздела» — а печаталось оно РОВНО ОДИН РАЗ, шагом схемы. Путей записи три,
    #    и третий (прямой SQL) не закрывается ничем — его можно только замечать.
    # 📏 Замер перед включением (26.08 13:09 UTC): 63 раздела, 88 версий, расхождений 0
    #    ⇒ включается зелёным, а не вечно-красным. Приёмка: 6 случаев, все различающие,
    #    с обратным ходом (bite-phoenix-invariant.py, зона @PROTO).
    # ⚖️ Красное здесь — предмет РАЗБОРА, не отката: молчаливый откат уничтожил бы
    #    именно ту правку, которую надо разглядеть.
    sub_guard("память: правка мимо инструмента", None, skip,
              "--db", str(DB), script_path=tool("check-phoenix-invariant.py"))
    # ⑬¾ СРОКИ ГОДНОСТИ ЗНАНИЯ — включён 2026-08-28 (заход 2.3 пула, карточка #347).
    # 🎯 Поле условий у правил есть с 08.08, а НАСТУПЛЕНИЕ не спрашивал никто: проверка
    #    оснований зелёная, проверки наступления не было вовсе. «Предупреждение обязано
    #    нести срок годности» — и кто-то обязан этот срок спрашивать.
    # 📏 Замер перед включением (28.08 00:29 UTC): 🔴 0 · 🟡 0 из 57 active ⇒ включается
    #    зелёным. Первая редакция судила ГОЛУЮ дату и дала 4 ложных из 4 — судим
    #    по происхождению («до <дата>» — срок; «на <дата>» — возраст замера).
    # Приёмка: bite-rule-expiry.py, 9 случаев с обратным ходом (зона @PROTO).
    sub_guard("сроки годности правил", None, skip,
              "--db", str(DB), script_path=tool("guard-rule-expiry.py"))
    # ⑨-а РАЗДЕЛ ПАМЯТИ ОТСТАЛ ОТ РАБОТЫ РОЛИ — включён 2026-08-28 (заход 4 ⑨, карточка #347).
    # 🎯 Секция, отставшая на смену работы, воскрешает роль в состояние, которого нет.
    #    Замер перед включением (28.08 ~23:30 UTC): 🔴 3 (OPSSRE·plan 201ч · PROTO·plan 24ч ·
    #    STUD·plan 20ч) ⇒ включается КРАСНЫМ НАМЕРЕННО: долг видим, руки — свои у ролей.
    sub_guard("отставание разделов памяти", None, skip,
              "--db", str(DB), script_path=tool("guard-section-lag.py"))
    # ⑨-б РАЗДЕЛ ПАМЯТИ РАЗДУТ — включён той же волной. Порог 20 000 знаков на раздел;
    #    замер-основание: «состояние» держало 340 КБ на девять ролей, свежее тонуло.
    #    Сжатие не теряет: save-phoenix --allow-shrink кладёт прежнее тело в phoenix_history.
    sub_guard("объём разделов памяти", None, skip,
              "--db", str(DB), script_path=tool("guard-phoenix-volume.py"))
    # ⑨-в ПРАВО В ПАМЯТИ БЕЗ ЗАПИСИ РЕЕСТРА — включён 2026-09-05 (карточка #546, заявка
    # @COORD по слову владельца 05:00:53; правило right-to-registry-same-move).
    # 🎯 ЧТО ЛОВИТ: строку таблицы §ПРАВА, которая объявляет право, но не ссылается ни на
    #    запись реестра, ни на честную пометку «⛔ НЕ В РЕЕСТРЕ — след: …».
    # 🩸 ЖИВОЙ СЛУЧАЙ (карточка #543): право STUD на подъём стенда жило в памяти ПЯТЬ СУТОК,
    #    а в реестре его не было. Стартовая сводка печатала «прав именных нет», память —
    #    «есть»; обе честны, сравнивал никто ⇒ роль пошла спрашивать владельца заново,
    #    и он ответил дважды за минуту двум ролям об одном.
    # 📏 Замер перед включением (05.09 06:28 UTC): 9 ролей с таблицей прав, 17 строк-прав,
    #    🔴 14 ⇒ включается КРАСНЫМ НАМЕРЕННО — как отставание разделов 28.08. Долг видим
    #    поимённо, руки у каждой роли свои: чужую память проверка не правит и не читает
    #    ничего, кроме памяти и реестра.
    # Приёмка: bite-rights-registry.py — 21 случай, 4 порчи, каждая краснит СВОЙ случай.
    sub_guard("права: строка памяти без записи реестра", None, skip,
              "--db", str(DB), script_path=tool("guard-rights-registry.py"))
    # ⑨-г ССЫЛКА НА РАЗДЕЛ ПАМЯТИ БЕЗ АДРЕСАТА — включена 2026-09-15 (карточка #643 ⑥: приём проверки ⑨
    #    из wake-check.py контура AIA, слово владельца 2026-09-15 14:05:59 UTC «перенести приёмы»).
    # ⚖️ МЯГКО (--soft: код 0, находки строками «⚠️»). Замер перед включением на копии живой памяти:
    #    243 ссылки найдены, без адресата 1 — и та ложная (слово «раздел» о выводе другого инструмента).
    #    Провал общего прогона по сигналу с известной долей ложных находок обвинял бы чужую роль за
    #    пробел словаря самой проверки; перевод в провал — отдельным решением после замера качества.
    sub_guard("ссылка на раздел памяти без адресата", None, skip,
              "--db", str(DB), "--soft", script_path=tool("guard-memory-section-refs.py"))
    # ⑨-д session_id РОЛИ ЖИВ ЛИ ОН В ХРАНИЛИЩЕ СЕССИЙ ПРИЛОЖЕНИЯ — включён 2026-09-24
    #    (карточка #649, зона @PROTO). МЯГКО, тем же приёмом, что и соседняя проверка выше:
    #    session_id переживает возобновление чата, но сама сессия может уйти в архив или
    #    пропасть из хранилища — реестр продолжает выглядеть годным молча.
    sub_guard("session_id ролей жив в хранилище сессий приложения", None, skip,
              "--db", str(DB), "--soft", script_path=tool("guard-role-sessions-live.py"))
    # ⑨-е БЛОК «КОНЕЦ СМЕНЫ» В STATE И «СВЕРЕН С STATE» В PLAN — включён 2026-10-11 (карточка #702,
    #    порядок ① и поправка Б, записка #5688). МЯГКО (--soft: код 0, находки строками «⚠️»):
    #    живых блоков на день включения 0 — мерить качество не на чем; перевод в провал — отдельным
    #    решением после замера. Та же функция судит блок при сохранении (save-phoenix.py); здесь
    #    сверх неё — записки роли после блока, кроме самой «смена закрыта».
    sub_guard("блок конца смены в памяти роли", None, skip,
              "--db", str(DB), "--soft", script_path=tool("guard-shift-end.py"))
    # ⑭ УЧЁТ ОТРЕЗКОВ ПИТАЕТСЯ — включён 2026-08-12 11:36 UTC (карточка #193).
    # 🎯 ЗАЧЕМ В ОБЩЕМ ПРОГОНЕ, А НЕ «когда вспомнят»: ловится класс «сосуд заведён,
    #    засеян и не питается». Таблица отрезков простояла мёртвой ПЯТЬ СУТОК при живом
    #    виде, и не заметил этого никто — включая меня, правившего в те дни артефакт о ней.
    #    Сторож вне общего прогона — не сторож, а памятка (формула оплачена 06.08).
    # ⚠️ Признак судит ПОКРЫТИЕ отметки отрезками, а НЕ непустоту таблицы: проверка
    #    «строки есть» была бы зелёной все пять суток смерти — она и есть тот дефект.
    # ⚖️ Отсутствие таблицы даёт код 2 («проверять нечего»), и общий прогон покажет это
    #    красным. Так честнее: зелёное на неразвёрнутом учёте — та же неправда.
    sub_guard("учёт отрезков ленты", "guard-cursor-segments.py", skip, "--db", str(DB))
    # ⑭-БИС НАВЫКИ ПРОТИВ СВОДА — включено 2026-08-22 01:31 UTC по просьбе @PROTO (записка #3737 ①).
    # 🎯 ЗАЧЕМ В ОБЩЕМ ПРОГОНЕ. Навыки собираются ИЗ базы правил и лежат отдельными файлами.
    #    Отстав от свода, навык не молчит и не падает — он ОТВЕЧАЕТ, и роль исполняет
    #    отменённое, будучи уверенной, что читает норму. Это тот же класс, что «артефакт
    #    учит неправдой», но злее: артефакт читают глазами, а навык роль зовёт НАМЕРЕННО,
    #    чтобы узнать, как правильно.
    # ⚖️ Проверка живёт в vnext-tools (зона @PROTO) — зовём через tool(), как метку-под-UTC:
    #    её место не наше, а место в прогоне — наше.
    # 📌 Формула, оплаченная 06.08 и повторённая здесь третий раз: проверка вне общего
    #    прогона — не проверка, а памятка.
    # 🔴 Карточка #555, находка OPSSRE 05.09 (записка #4839 §③): шаг «навыки против свода» звался
    #    БЕЗ --db — прогон, натравленный на копию, читал ЖИВУЮ базу и зеленел там, где копия красна.
    #    Класс уже был оплачен строкой ниже про check-retired-mechanism и ВЕРНУЛСЯ на новом шаге:
    #    починка жила в каждом вызове поодиночке. Теперь --db передаётся ВСЕМ шагам, которые его
    #    принимают (восемь через tool()); guard-stub-expectations --db не знает — отдельная заявка.
    sub_guard("навыки против свода", None, skip,
              "--db", str(DB), script_path=tool("guard-skills-fresh.py"))
    # ⑮ ЗАМЕР ПАМЯТИ — кандидаты на устаревание по всем живым ролям. Включён 2026-08-13
    # (карточка #185): утренний замер дал 49 кандидатов, из них живых лжей — 5; после
    # починки проверки и пяти пометок о снятии стало 0. Порог стабилизации назван владельцу:
    # МЕНЬШЕ 10 суммарно и неделя без вмешательства. Порог без проверки — обещание,
    # проверка вне общего прогона — памятка (формула оплачена 06.08).
    # ⚠️ ИНФОРМАЦИОННЫЙ, exit-код не трогает: кандидат ≠ находка, красить контур за уроки
    # нельзя — привычное красное хуже отсутствующего (класс оплачен 23.07).
    # Список ролей — ИЗ БАЗЫ, не впечатан: пополненный список выпадает при следующей
    # новой зоне, только тише (урок карточки #192).
    sieve_tool = tool("sieve-role-memory.py")
    # Второе имя — как строку печатает сам замер («кандидатов»): скопированное из вывода тоже снимает.
    if not skipped("память: кандидаты на устаревание", "память", "память: кандидатов на устаревание"):
        if not sieve_tool.exists():
            print(f"⚠️ память: проверка памяти не найдена ({sieve_tool}) — замер НЕ сделан, это не ноль")
            counted("память: кандидаты на устаревание")

        else:
            per, total_cand = [], 0
            alive = [r[0] for r in conn.execute(
                "SELECT role FROM roles WHERE lifecycle='alive' ORDER BY role")]
            # 🪤 ПУСТОЙ РЕЕСТР — НЕ НОЛЬ КАНДИДАТОВ. На свежесобранном контуре таблица ролей
            # пуста, и проверка печатала бодрое «✅ кандидатов 0 по 0 живым ролям»: зелёное
            # там, где не проверено НИЧЕГО. Нашёл сосед (контур tapas, 19.08 10:40 UTC)
            # в первый же свой день — и назвал верно: от впечатанного списка ролей мы ушли,
            # а от пустого нет. У роли, которая сутки работала и писала в ленту, в реестре
            # не было строки вовсе.
            if not alive:
                registered_count = conn.execute("SELECT COUNT(*) FROM roles").fetchone()[0]
                print("⚠️ память: ЖИВЫХ РОЛЕЙ В РЕЕСТРЕ НЕТ — проверка не сделана, "
                      "это НЕ «кандидатов ноль»."
                      + (f" Записей в реестре {registered_count}, живых среди них ни одной."
                         if registered_count else " Реестр ролей пуст вовсе — так рождается"
                         " свежий контур."))
                print("   👉 Заведи роль в реестре (role-lifecycle), иначе всё, что считается "
                      "ПО РОЛЯМ, будет молча считаться по пустоте.")
                counted("память: кандидаты на устаревание")
                alive = []
            for role_ in alive:
                r = subprocess.run([sys.executable, str(sieve_tool),
                                    "--role", role_, "--db", str(DB)],
                                   capture_output=True, text=True)
                m = re.search(r"ИТОГО кандидатов: (\d+)", r.stdout or "")
                if m:
                    if int(m.group(1)):
                        per.append(f"{role_} {m.group(1)}")
                    total_cand += int(m.group(1))
                else:
                    per.append(f"{role_} ⁇")   # проверка не запустилась — видно, а не ноль
            if alive:
                mark = "✅" if total_cand < 10 and "⁇" not in " ".join(per) else "⚠️"
                print(f"{mark} память: кандидатов на устаревание {total_cand} "
                      f"по {len(alive)} живым ролям"
                      + (f" ({' · '.join(per)})" if per else " — ни одного")
                      + f" · порог стабилизации <10 · разбор: python {sieve_tool} --role <РОЛЬ>")
                counted("память: кандидаты на устаревание")
    # ⑮б ПРЕЖНИЕ СЛОВА В ПАМЯТЯХ — условие снятия старых написаний из признаков.
    # 17–18.08 вывод переведён на общепонятные слова; проверки знают ОБА написания, и
    # прежнее снимется, когда в памятях его не останется. Условие названо ЧИСЛОМ ⇒ число
    # обязано печататься само: замер, который надо помнить, не проводят (класс оплачен
    # трижды). ⚠️ ИНФОРМАЦИОННЫЙ: прежнее слово в уроке или надгробии уместно, красить
    # за него нельзя — привычное красное хуже отсутствующего.
    words_tool = tool("measure-old-words.py")
    if not skipped("память: прежние слова", "память"):
        if not words_tool.exists():
            print("⚠️ прежние слова: замер не найден (measure-old-words.py) — это не ноль")
        else:
            r = subprocess.run([sys.executable, str(words_tool), "--short", "--db", str(DB)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            line = (r.stdout or "").strip().splitlines()
            print("📊 " + (line[-1] if line else "замер прежних слов не ответил — это не ноль")
                  + " · снимать прежние написания из признаков можно при нуле"
                  + f" · разбор: python {words_tool.as_posix()}")
        counted("память: прежние слова")

    # ⑰ СВЕРКА ТЕЛ УСТАНОВЛЕННЫХ ФАЙЛОВ (карточка #821). Команда verify-install.py (карточка #819) берёт каждую пару записи
    # установки, считает отпечаток тела файла на диске и сравнивает с записанным. Запись хранит отпечаток версии ПАКЕТА, поэтому
    # правка контура, принятая установщиком (--accept-merge), читается командой как порча: провал проверки сразу сломал бы общий
    # прогон соседям с такими правками. Поэтому исход печатается СТРОКОЙ, как замеры выше, а код выхода и число провалов не
    # трогает (check(…, ok=False) здесь нет намеренно). Ни одна строка, кроме исхода «совпало», не несёт знака прохода и слов
    # «совпало»/«прошло»: «не сверено» и «не выполнено» — не ноль и не «прошло».
    # Код 1 даёт и расхождение (последняя строка вывода — «ИТОГ: РАСХОДИТСЯ — …»), и непойманная ошибка Python в самой команде
    # (строки итога нет): без строки итога слово «РАСХОДИТСЯ» не печатается — сбой команды не читается как разница тел (карточка #823).
    verify_tool = tool("verify-install.py")
    if not skipped("verify-install"):
        v_code, v_out, v_why = None, "", ""
        if not verify_tool.exists():
            v_why = f"команда verify-install.py рядом не найдена ({verify_tool})"
        else:
            try:
                v_run = subprocess.run([sys.executable, str(verify_tool), "--db", str(DB)],
                                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
                v_code, v_out = v_run.returncode, (v_run.stdout or "")
            except subprocess.TimeoutExpired:
                v_why = "команда не ответила за 60 с"
            except OSError as e:
                v_why = f"команда не запустилась ({type(e).__name__})"
        v_lines = [x.strip() for x in v_out.splitlines() if x.strip()]
        v_tail = v_lines[-1] if v_lines else ""
        v_renamed = [x for x in v_lines if x.startswith("имя другое, тело то же:")]
        v_call = f"python {verify_tool.as_posix()} --db {Path(DB).as_posix()}"
        if v_code == 0:
            v_done = re.search(r"сверено файлов: (\d+)", v_tail)
            if v_renamed:
                print(f"⚠️ сверка тел: тела совпали, но {len(v_renamed)} файлов лежат под другим именем — файла под именем записи нет"
                      f" · разбор: {v_call}")
            elif v_done is None:
                # код 0 без строки итога (пустой или подменённый файл команды): сверки не было, знак прохода был бы ложным
                print(f"сверка тел НЕ ВЫПОЛНЕНА: команда вернула код 0, но строки с числом сверенных файлов в её выводе нет"
                      f" — это не ноль · вызвать вручную: {v_call}")
            else:
                print(f"✅ сверка тел установленных файлов: совпало — сверено файлов: {v_done.group(1)}")
        elif v_code == 1 and v_tail.startswith("ИТОГ: РАСХОДИТСЯ — "):
            tail = v_tail.split("РАСХОДИТСЯ — ", 1)[-1]
            print(f"⚠️ сверка тел: РАСХОДИТСЯ — {tail} · это не провал общего прогона: правка контура, принятая установщиком, читается так же"
                  f" · разбор: {v_call}")
        elif v_code == 1:
            print(f"сверка тел НЕ ВЫПОЛНЕНА: команда вернула код 1, но строки итога в её выводе нет — похоже на сбой самой команды,"
                  f" а не на разницу тел — это не ноль · вызвать вручную: {v_call}")
        elif v_code == 3:
            reason = v_tail.split("НЕЧЕМ СВЕРЯТЬ — ", 1)[-1]
            print(f"⚠️ сверка тел: нечем сверять — {reason}")
        else:
            why_not = v_why or f"команда вернула код {v_code}"
            print(f"сверка тел НЕ ВЫПОЛНЕНА: {why_not} — это не ноль · вызвать вручную: {v_call}")
        counted("verify-install")

    # ⑯ ОБЪЁМ ПАМЯТИ — проверка регресса «память → запросы» (план 3 этап 7, 14.08).
    # Разовая чистка без проверки отрастает за месяц: сосуд наполняется обратно, и никто
    # не замечает. ИНФОРМАЦИОННЫЙ: объём сам по себе не грех (роль честно наживает уроки),
    # красить нельзя — видимой должна быть ДЕЛЬТА от точки отсчёта. Точка отсчёта — В БАЗЕ (meta),
    # не в коде: впечатанное в проверку число — тот же класс, который она и ловит.
    # Потерянная точка отсчёта говорит о себе вслух, а не молчит и не выдумывает ноль.
    # ⚖️ НУЛЕВОЙ ДЕНЬ (заявка 29 пакета): у свежесобранного контура точки отсчёта нет по построению —
    # её ещё никто не снимал. Это свойство нового контура, а не потеря, и печатается «ℹ️», а не «⚠️».
    # Различитель — ОДИН на все проверки (mezo_paths.is_zero_day: лента пуста вообще, как у
    # карточки #606); как только в ленте появилась записка, отсутствие снова «⚠️».
    # getattr — у модуля старее этой правки признака нет: тогда ведём себя как прежде, а не падаем.
    if not skipped("память: объём", "память"):
        import json as _json
        vols = {r[0]: r[1] for r in conn.execute(
            "SELECT role, SUM(LENGTH(body)) FROM phoenix GROUP BY role")}
        total_now = sum(vols.values())
        row = conn.execute(
            "SELECT value FROM meta WHERE key='memory_volume_baseline'").fetchone()
        zero_day = bool(getattr(mezo_paths, "is_zero_day", lambda _db: False)(conn))
        if not row and zero_day:
            print(f"ℹ️ память: объём {total_now} симв по {len(vols)} ролям — базы сравнения ещё нет "
                  "(meta.memory_volume_baseline): это свойство нового контура (в ленте нет ни одной "
                  "записки), рост мерить пока не от чего. Базу сравнения заводят, когда память накопится.")
        elif not row:
            print("⚠️ память: объём — БАЗЫ СРАВНЕНИЯ НЕТ (meta.memory_volume_baseline): рост "
                  "мерить не от чего. Это не ноль и не зелёный.")
        else:
            base = _json.loads(row[0])
            delta = total_now - sum(base["roles"].values())
            grown = [f"{r} {vols[r] - base['roles'].get(r, 0):+}" for r in sorted(vols)
                     if vols[r] - base["roles"].get(r, 0) > 500]
            print(f"✅ память: объём {total_now} симв по {len(vols)} ролям · рост от "
                  f"базы сравнения {base['date']}: {delta:+}"
                  + (f" · выросло >500: {' · '.join(grown)}" if grown else ""))
        counted("память: объём")

    # ②-бис ПЕРЕСКАЗ ИЗМЕРИМОГО — врезано 2026-08-09 по предложению @PROTO (записка #3479).
    # Признак не требует пометок: он ПЕРЕМЕРЯЕТ число запросом к базе и печатает обе стрелки
    # («в сохранённой памяти 4, в базе 7» — цитата обновлена 2026-09-06 ОДНИМ ходом
    # с переводом самого вывода: карточка #577 ④, порознь нельзя). Предмет — числа, которые база отвечает сама: карточки, правила,
    # шаги схемы; число ролей красное даже ВЕРНЫМ — канон запрещает держать его текстом.
    #
    # ⚖️ ЗОВЁТСЯ ЖЁЛТЫМ, А НЕ КРАСНЫМ, И ЭТО РЕШЕНИЕ, А НЕ ПОЛУМЕРА. Прогон до применения дал
    # две находки, обе НАСТОЯЩИЕ и обе в ЧУЖОЙ сохранённой памяти (@ING: «ролей 8» при девяти) — то есть
    # красное, которое я не могу погасить своей рукой: память чужая, роль правит её сама.
    # 🎯 Мой же довод из проверки копий: красное, которое некому погасить, приучает пролистывать
    # красное вообще — и первым будет пролистан настоящий свежий сигнал.
    # ⇒ Видно в выводе каждому, exit-код не трогает. Станет предметом СВОЕЙ зоны — подниму
    # до красного, и это будет замер, а не смена настроения.
    yellow_probe = tool("check-retold-numbers.py")
    if not skipped("пересказ измеримого") and yellow_probe.exists():
        r = subprocess.run([sys.executable, str(yellow_probe)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        hits = [l for l in (r.stdout or "").splitlines() if l.startswith("🔴")]
        if hits:
            print(f"⚠️ пересказ измеримого: {len(hits) - 1 if len(hits) > 1 else len(hits)} "
                  f"— число в памяти роли разошлось с тем, что база отвечает запросом")
            for l in hits[:4]:
                print(f"   {l[:150]}")
            print("   👉 правит РОЛЬ-владелец памяти: чужую память чинить нельзя, "
                  "можно только показать")
        # 🪤 ЗДЕСЬ Я НАПИСАЛ `note(...)` И УРОНИЛ ВЕСЬ ПРОГОН — через час после того, как
        # чинил ровно этот класс по находке @PROTO (записка #3470). Функция называется
        # `counted`; имя `note` ниже в main занято ЛОКАЛЬНОЙ переменной, поэтому Python
        # счёл локальным и это обращение. Прогон падал трассировкой на седьмой проверке
        # из двадцати, а код возврата 1 читался как обычное «есть красное».
        # 🎯 Знание о классе не защищает от класса — формулировка @PROTO, и сегодня она про меня.
        # Защитила приёмка встраивания: она требует, чтобы проверки ПОСЛЕ выполнялись, — и покраснела.
        counted("пересказ измеримого")

    # ③ хронология id
    if not skipped("хронология id"):
        chk = conn.execute(
            "SELECT COUNT(*) FROM (SELECT timestamp, LAG(timestamp) OVER (ORDER BY id) AS prev "
            "FROM messages) WHERE prev IS NOT NULL AND timestamp < prev").fetchone()[0]
        check("хронология id", chk == 0, f"{chk} разрывов — отметка прочитанного может прыгать")

    # ④ гигиена отметок прочитанного: регистр + каждая отметка подтверждена сохранённой памятью
    if not skipped("отметки прочитанного: регистр"):
        bad_case = [r for r, in conn.execute(
            "SELECT reader_role FROM read_cursors WHERE reader_role != UPPER(reader_role)")]
        check("отметки прочитанного: регистр", not bad_case, f"lowercase-призраки: {bad_case}")
    # зеркало ④: регистр и со стороны ПАМЯТИ. save-phoenix теперь .upper()'ит роль, но lowercase-строка
    # в phoenix (ручная вставка/иной путь) = расщепление сохранённой памяти, которого прежняя проверка НЕ видела (PROTO #2665).
    if not skipped("сохранённая память: регистр"):
        bad_case_phx = [r for r, in conn.execute(
            "SELECT DISTINCT role FROM phoenix WHERE role != UPPER(role)")]
        check("сохранённая память: регистр", not bad_case_phx,
              f"lowercase-роль в phoenix (память роли расщепляется надвое): {bad_case_phx}")
    if not skipped("отметки прочитанного: реестр"):
        ghosts = [r for r, in conn.execute(
            "SELECT reader_role FROM read_cursors WHERE reader_role NOT IN "
            "(SELECT DISTINCT role FROM phoenix)")]
        check("отметки прочитанного: реестр", not ghosts,
              f"отметка есть, а сохранённой памяти роли нет (роль-призрак): {ghosts}")

    # ④-В форма вызова: ИСТОЧНИКИ обязаны учить абсолютному пути (замер PROTO #2694 + TAXO #2697).
    # Роль копирует форму из того, что читает: канон CLAUDE.md и шапка read-phoenix.py (первый экран
    # при пробуждении) породили 24 копии относительной формы в сохранённых памятях. Относительный вызов при
    # уехавшем CWD либо падает, либо — хуже — МОЛЧА пишет в другую живую БД (F20, нота-мусор #2691).
    # КРАСНЫМ — только источники (их чиню я, они уже чисты ⇒ гард зелёный и ловит возврат формы).
    # ЖЁЛТЫМ — сохранённая память ролей: её чинит каждая роль сама, вечно-красный гард обесценил бы сигнал (урок ⑪).
    # 🔴 КАРТОЧКА #50 (находка @ING #2756, чинится 08.08 14:40 UTC): образец искался ПО ВСЕМУ
    # ТЕКСТУ разом, поэтому строка-ПРЕДУПРЕЖДЕНИЕ была неотличима от живого вызова. Роль,
    # записавшая в память урок «⛔ НЕ зови так: python .mezosync/scripts/x.py — падает»,
    # получала вечное красное ЗА ПРАВИЛЬНО ЗАПИСАННЫЙ УРОК и дальше либо портила формулировку,
    # либо переставала верить гарду. Второе дороже: проверка, которой не верят, не защищает ничего.
    # 🎯 Чиню КЛАСС: строка судится по тому, что она ДЕЛАЕТ с читателем — приказывает звать
    # так или предостерегает от этого, — а не по тому, какой образец в ней нашёлся.
    # ⚠️ ЦЕНА НАЗВАНА ВСЛУХ: прощённые строки ПЕЧАТАЮТСЯ числом. Молчаливое прощение
    # превратило бы ложное красное в невидимое зелёное, а это хуже — усыпляет.
    if not skipped("форма вызова: источники"):
        counter_re = re.compile(
            r"⛔|✗|❌|\bНЕ\s|\bне\s+зов|нельзя|запрещ|падает|неверн|ошибочн|было:|вместо",
            re.IGNORECASE)

        def split_calls(text):
            """→ (приказывающие строки, прощённые контрпримеры). Судим ПОСТРОЧНО: контекст
            живёт в строке, а поиск по всему тексту его теряет."""
            orders, excused = [], []
            for line in (text or "").splitlines():
                if not rel_re.search(line):
                    continue
                (excused if counter_re.search(line) else orders).append(line.strip())
            return orders, excused

        rel_re = re.compile(r"python\s+\.mezosync[\\/]scripts")
        src_bad, excused_total = [], 0
        for label, path in (("CLAUDE.md", SCRIPTS.parent.parent / "CLAUDE.md"),
                            ("read-phoenix.py", SCRIPTS / "read-phoenix.py")):
            if path.exists():
                orders, excused = split_calls(path.read_text(encoding="utf-8"))
                excused_total += len(excused)
                if orders:
                    src_bad.append(label)
        check("форма вызова: источники", not src_bad,
              f"относительная форма в ИСТОЧНИКЕ (роли скопируют её себе): {src_bad}")
        snap_bad = []
        for r, s in conn.execute("SELECT role, section FROM phoenix"):
            body = conn.execute("SELECT body FROM phoenix WHERE role=? AND section=?",
                                (r, s)).fetchone()[0]
            orders, excused = split_calls(body)
            excused_total += len(excused)
            if orders:
                snap_bad.append(f"{r}/{s}")
        if snap_bad:
            print(f"⚠️ форма вызова: относительная в памятях ролей ({len(snap_bad)}): {', '.join(snap_bad)}"
                  " — каждая роль правит СВОЮ память; источники уже чисты")
        if excused_total:
            print(f"      ℹ️ прощено как контрпримеры (строка предостерегает, а не приказывает):"
                  f" {excused_total}. Если среди них живой вызов — гард промолчал ЗРЯ, скажи мне")

    # ⑤ фантомные .db вне канона (канон — ровно один файл: .mezosync/mezosync.db)
    # ⚠️ v2 23.07: раньше смотрели ТОЛЬКО в scripts/ и coordination/ — там фантомы появлялись
    # прошлый раз. Гард ловил вчерашнее место, а не класс: пустая БД легла в
    # atlas.archs/.mezosync/mezosync.db (CWD смещался `cd` в PowerShell-команде) и прожила
    # незамеченной, при зелёном гарде. Теперь ищем по ВСЕМУ контейнеру и судим по ПРИЗНАКУ —
    # ноль таблиц: живую БД так не спутать, а фантом иначе не отличить от легитимной.
    if not skipped("фантомные .db"):
        container = mezo_paths.container_root(__file__)   # #157: не путь этой машины
        skip_parts = {"node_modules", "obj", "bin", ".git", "graphify-out"}
        strays = []
        for p in container.rglob("*.db"):
            if p.resolve() == DB.resolve() or any(s in p.parts for s in skip_parts):
                continue
            if p.is_dir():                       # atlas.agents-sync.db — каталог-репо, не файл
                continue
            try:
                if p.stat().st_size == 0:
                    strays.append(p)
                    continue
                c2 = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
                n = c2.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
                c2.close()
                if n == 0:
                    strays.append(p)
            except sqlite3.Error:
                pass                              # нечитаемое — не наш класс, молчим
        check("фантомные .db", not strays,
              f"{[str(p) for p in strays]} — пустая БД: sqlite3.connect по относительному пути "
              f"при смещённом CWD создаёт её МОЛЧА")

    # ⑥ ИСТОЧНИКИ НЕ УЧАТ СНЯТОМУ — вынесено в отдельный механизм 2026-08-09.
    #
    # ⚰️ ЗДЕСЬ ЖИЛА СВЕРКА «ФАЗА В ШАПКЕ CANON», и её история стоит одной строки: она искала
    # в правиле слово «ФАЗА N» и требовала того же слова в шапке. Владелец объявил переход
    # завершённым — слово законно исчезло — и проверка стала ТРЕБОВАТЬ ВОЗВРАТА СНЯТОГО,
    # обвиняя невиновную шапку. Я переписал её в две ветки утром; днём @PROTO нарочной
    # поломкой показал, что при исчезновении правила она роняла ВЕСЬ ПРОГОН (записка #3470).
    #
    # 🤝 ПОЧЕМУ ТЕПЕРЬ ЧУЖОЙ МЕХАНИЗМ, А НЕ МОЯ ВЕТКА. Мы с @PROTO чинили один класс
    # одновременно и порознь: я — веткой здесь, он — отдельным признаком. Две проверки одного
    # класса опаснее одной отсутствующей: расходиться они начинают МОЛЧА, и роль верит тому,
    # который позвали. Взял его тело (слово владельца 2026-08-09), свою ветку снял.
    # 📏 Что он умеет сверх моей ветки — это и было доводом, а не вежливостью:
    #    · НЕСКОЛЬКО ИСТОЧНИКОВ (моя читала только read-phoenix.py);
    #    · ПЕРЕЧЕНЬ СНЯТОГО ОБЩИЙ, а не про один флаг — я добавил вторым снятый запрет
    #      на отправку, и он тут же нашёл ТРИ живых предписания в unsaved.py;
    #    · отдельный исход «ПЕРЕЧЕНЬ УСТАРЕЛ» (код 2) вместо падения — предмет сверки
    #      исчез ⇒ чинить проверку, а не источники, и источники при этом НЕ НАЗЫВАЮТСЯ.
    # ⚠️ БАЗУ И КОРЕНЬ ПЕРЕДАЁМ ЯВНО. Первая редакция применения звала признак без аргументов —
    # и он читал ЖИВУЮ базу даже тогда, когда весь прогон натравлен на копию (`--db`).
    # 🎯 «Молча взять живое вместо заказанного» — класс @PROTO того же дня: испытываешь одно,
    # отвечает другое, и оба ответа выглядят одинаково уверенно. Поймано приёмкой применения.
    sub_guard("источники не учат снятому", "check-retired-mechanism.py", skip,
              "--db", str(DB), "--root", str(SCRIPTS))

    # ⑥-В НАПЕЧАТАННАЯ КОМАНДА ВЕДЁТ В ПУСТОТУ (заявка CORE, карточка #161, 2026-08-10).
    # 🪤 Строка пробуждения CORE приказывала звать полный прогон проверок по пути, где файла нет (он в .run/).
    # Отказ был громкий — код 127, — но стоял ровно в разделе про третий исход «НЕ ЗАПУСТИЛАСЬ»:
    # тот же вызов через конвейер (полный прогон печатает сотни строк) дал бы пустоту вместо красного.
    # 🎯 Почему этого не ловил никто: признак «форма вызова» судит ФОРМУ (абсолютный путь
    # против относительного) и на этой команде молчал бы ЗАКОННО — форма безупречна, цели нет.
    # Форма и существование — РАЗНЫЕ свойства; второе до 10.08 не покрывала ни одна проверка.
    # ⚠️ БАЗУ ПЕРЕДАЁМ ЯВНО — тот же класс, что строкой выше: признак без аргументов молча
    # читал бы живую базу, когда весь прогон натравлен на копию.
    sub_guard("цели напечатанных команд", "guard-command-targets.py", skip, "--db", str(DB))

    # ⑥-Г СИНТАКСИЧЕСКИЕ ПРЕДУПРЕЖДЕНИЯ В ИНСТРУМЕНТАХ — включён 2026-08-29 (карточка #418).
    # 🎯 Замер TAXO: появление SyntaxWarning не стерегла НИ ОДНА проверка — единственное
    #    упоминание в контуре было ПОДАВЛЕНИЕМ чужого шума (guard-machine-paths, законное).
    #    Довод карточки #363: «постоянный шум приучает читать мимо предупреждений» — и
    #    следующее предупреждение жило бы, пока роль не наткнётся глазами в стенограмме.
    # 📏 Замер перед включением (29.08 20:27 UTC): 205 файлов · накопленного шума 0 ·
    #    0.38 с ⇒ включается зелёным. Приёмка: bite-strict-syntax.py, 7 случаев
    #    с обратным ходом (зона @PROTO).
    sub_guard("синтаксис инструментов", None, skip,
              script_path=tool("guard-strict-syntax.py"))

    # ⑥-Д НЕВИДИМЫЕ УПРАВЛЯЮЩИЕ БАЙТЫ В ФАЙЛАХ ТУЛКИТА — включён 2026-09-15 (карточка #643 ⑤,
    #    слово владельца 2026-09-15 14:05:59 UTC «бери guard-control-chars.py в пакет»).
    # 🎯 Инструмент передан контуром AIA (их находка STUD-A, записка #5223, 2026-09-10):
    #    обратный слэш в передаваемом коде уполовинивается слоем вызова, и одиночный байт
    #    ниже 0x20 в тексте невидим глазу, а исполнение ломает. Разбор перед взятием — там же
    #    (карточка #643): инструмент общий, привязки к AIA в нём нет.
    # ⚠️ БЕЗ АРГУМЕНТОВ — инструмент сам вычисляет свои каталоги по умолчанию от собственного
    #    расположения (обе раскладки: контейнер и пакет) и только ЧИТАЕТ: --fix/--unescape
    #    из общего прогона не зовутся никогда — лечение только по явному ручному вызову.
    # 📏 Замер перед включением (15.09, копия дерева): 351 файл, найдено 0 — включается зелёным.
    #    Инструмент в зоне @PROTO (vnext-tools), зовём по пути, как соседние проверки.
    sub_guard("невидимые управляющие байты", None, skip,
              script_path=tool("guard-control-chars.py"))

    # ⑥-бис ЖУРНАЛ СХЕМЫ ПРОТИВ САМОЙ СХЕМЫ (замер @PROTO #3419, врезано 08.08 15:05 UTC).
    # 🪤 База отвечала «рубеж v3, шагов 7, сверх рубежа 0» при ЧЕТЫРЁХ применённых шагах —
    # то есть уверенно и неверно. Шаг 006 убрал ложь из ХРАНЕНИЯ номера версии (он стал
    # вычисляться), но оставил её на ВХОДЕ: писать в журнал было некому.
    # 🎯 Сверяется ОТПЕЧАТОК структуры, а не реестр «что какой шаг создал»: реестр пришлось
    # бы вести руками, и он протух бы первым. Отпечаток ловит обе стороны — и след без
    # записи, и запись без следа.
    # ⚠️ Предел признака назван в самом модуле: шаг, меняющий только ДАННЫЕ, отпечаток
    # не сдвинет. Такой шаг обязан записать себя сам, и проверка его пропуск не увидит.
    if not skipped("журнал схемы"):
        try:
            from schema_journal import verify as _verify_schema
            _ok, _why = _verify_schema(conn)
        except Exception as e:                                    # noqa: BLE001
            _ok, _why = False, f"сверка не выполнена: {e}"
        check("журнал схемы", _ok, _why)

    # ⑦ замороженные md не тронуты — ПО СОДЕРЖИМОМУ (git), а НЕ по mtime.
    # ⚠️ Прежняя версия мерила `mtime > FREEZE`. 2026-07-26 законный `git checkout` @opssre
    # (ветка под свои доки, master→tmp→master) переписал рабочее дерево и сдвинул mtime 21 файла,
    # НЕ тронув содержимого (#2793: `git status` пуст, содержимое = коммит). Гард стал КРАСНЫМ
    # у ВСЕХ восьми ролей навсегда по невиновной причине — а «красный = не работать» превращает
    # вечно-красный-без-вины в «обучение игнорировать красное», и настоящему сигналу потом не
    # поверят. Это же блокировало полный прогон проверок у CORE. ⇒ критерий — РАСХОЖДЕНИЕ С КОММИТОМ (git status
    # --porcelain): mtime подвинет любое копирование (в т.ч. восстановление из бэкапа), содержимое
    # — только реальная правка. generated/ и archive/ — живые, не смотрим; sync.rules.md — из БД.
    # ⛔ ТРЕТИЙ ИСХОД — «НЕ НАШЁЛ, ГДЕ СМОТРЕТЬ». Пустой набор больше не проходит зелёным
    #    (карточка #248): у соседей несуществующий путь давал НОЛЬ файлов и ✅ пять суток.
    #    Зелёное здесь означало бы «проверено и чисто», а верно — «проверять было негде».
    # ⛔ И ПРОДОЛЖАЕМ, А НЕ ВЫХОДИМ: этот блок стои́т внутри main(), после него ещё восемь
    #    проверок. Первая редакция починки писала здесь `return` — он погасил бы их МОЛЧА,
    #    и это был бы тот же класс в новом месте: итог назвал бы меньше проверок, чем есть.
    if not skipped("замороженные md"):
        outcome_recorded = True
        if COORDINATIONS and NO_COORDINATION:
            # ⚡ ОБЪЯВЛЕНИЕ СПОРИТ С НАХОДКОЙ — отдельный исход, а не тихое продолжение
            #    (оборотная сторона долгого носителя, названа @COORD, записка #3766).
            #    Каталог НАЙДЕН, а отказ от него объявлен ⇒ объявление пережило свою причину.
            #    Тихо продолжать нельзя: так рождается вечно-жёлтая проверка при живом
            #    предмете, а вечно-жёлтое учит не смотреть вовсе.
            print(f"   ⚠️ ОБЪЯВЛЕНИЕ СПОРИТ С НАХОДКОЙ: отказ от каталога согласования "
                  f"объявлен ({DECLARED_BY}), а каталог НАЙДЕН — {len(COORDINATIONS)} шт. "
                  f"👉 Объявление пережило свою причину: снимите его, иначе оно однажды "
                  f"погасит настоящую проверку")
        if not COORDINATIONS and NO_COORDINATION:
            counted("замороженные md")
            print(f"   ⚠️ замороженные md: каталога координации нет, и это объявлено явно "
                  f"({DECLARED_BY}) — проверка НЕ ПОСТАВЛЕНА, а не пройдена")
            frozen, repo, git_ok, touched = [], None, False, []
        elif not COORDINATIONS:
            check("замороженные md", False,
                  f"каталог координации НЕ НАЙДЕН. Искал по признаку: {WHERE_SEARCHED}. "
                  "Проверка неприкосновенности замороженных md НЕ ВЫПОЛНЯЛАСЬ — это отказ, "
                  "а не чистота. 👉 Если контур каталогом не пользуется, скажи это вслух: "
                  "MEZO_NO_COORDINATION=yes на один вызов ЛИБО файл .mezo-no-coordination в корне контура — и отказ станет жёлтым «не поставлена»")
            frozen, repo, git_ok, touched = [], None, False, []
        else:
            outcome_recorded = False
            frozen = [p for coord_dir in COORDINATIONS
                      for p in (list(coord_dir.glob("sync.*.md"))
                                + list((coord_dir / "phoenix").glob("*.md")))
                      if p.name != "sync.rules.md"]
            # ⛔ ВОПРОС К GIT ЗАДАЁТСЯ ОДИН РАЗ И О ТРЁХ ВЕЩАХ СРАЗУ (карточка #687): знает ли он
            #    такие файлы · что с их содержимым · нет ли среди известных пропавших с диска.
            #    Прежде git спрашивали ТОЛЬКО по файлам, найденным на диске, — унесённого в списке
            #    нет, и о нём не спрашивали: пропажа ЧАСТИ замороженных файлов была невидима вовсе.
            view = _frozen_git_view(COORDINATIONS)
        if outcome_recorded:
            # ⚠️ Исход уже назван выше (каталога нет). Без этой ветки сюда пришла бы ВТОРАЯ запись —
            #    зелёная, поверх только что вынесенного отказа.
            pass
        elif view["state"] != "ответ" and not frozen:
            # Спросить git нечем, и на диске пусто: сказать «цело» нельзя, но и «охранять нечего»
            # звучало бы как упрёк контуру, который md-каналов, возможно, и не вёл.
            counted("замороженные md")
            if view["state"] == "не-репозиторий":
                print(f"   ℹ️ замороженные md: каталог найден ({len(COORDINATIONS)} шт.), файлов в нём "
                      "нет, и сам он НЕ ПОД git — замораживание здесь не отслеживается, сверять "
                      f"не с чем ({view['why']})")
            else:
                print(f"   ⚠️ замороженные md: каталог найден ({len(COORDINATIONS)} шт.), файлов НОЛЬ, "
                      f"а git не ответил ({view['why']}) — вёл ли контур md-каналы, спросить нечем. "
                      "Не путать с «цело»")
        elif view["state"] != "ответ":
            # Файлы на диске есть, а судьи нет. НЕ блокируем (иначе вечно-красный у контура без git),
            # но честно говорим, что проверка не поставлена, а не рисуем зелёное как факт.
            check("замороженные md", True, "")
            print(f"   ⚠️ замороженные md: на диске {len(frozen)}, но git не ответил ({view['why']}) — "
                  "содержимое НЕ проверено (mtime не смотрим)")
        elif not view["known"] and not frozen:
            # ⚖️ ГЛАВНЫЙ ИСХОД КАРТОЧКИ #687: git таких файлов НЕ ЗНАЕТ — значит их и не было.
            # Это свойство контура, а не упущение охраны: «ℹ️», и так оно будет всегда, сколько бы
            # записок ни появилось в ленте. Прежний различитель смотрел на ленту и ошибался ровно
            # здесь: первая записка свежего контура включала «⚠️ … НОЛЬ» навсегда.
            counted("замороженные md")
            print(f"   ℹ️ замороженные md: каталог найден ({len(COORDINATIONS)} шт.), и git таких "
                  "файлов не знает ни одного — этот контур md-каналов не вёл, замораживать было нечего")
        else:
            trouble = []
            if view["missing"]:
                trouble.append(f"ПРОПАЛИ (git знает, на диске нет) {len(view['missing'])}: "
                               + "; ".join(view["missing"]))
            if view["changed"]:
                trouble.append(f"СОДЕРЖИМОЕ изменено (git) {len(view['changed'])}: "
                               + "; ".join(view["changed"]))
            if view["untracked"]:
                trouble.append(f"НЕ ОТСЛЕЖИВАЮТСЯ git {len(view['untracked'])}: "
                               + "; ".join(view["untracked"]))
            check("замороженные md", not trouble,
                  (" · ".join(trouble) + f" · на диске {len(frozen)}, git знает {len(view['known'])}")
                  if trouble else "")
            if view["partial"]:
                print(f"   ⚠️ замороженные md: часть каталогов git не охватил ({view['partial']}) — "
                      "по ним ни пропажа, ни содержимое НЕ проверены")

    # ⑧ СВЕЖЕСТЬ СОХРАНЁННОЙ ПАМЯТИ: память роли не должна отставать от её последней записки.
    #
    # ЗАЧЕМ (17.07 13:47 UTC): сохранённая память — ЕДИНСТВЕННОЕ, что переживает чат. Лента расскажет
    # новорождённому, что роль СКАЗАЛА, но не то, что у неё в рабочем дереве, в долгах и в
    # голове. Замер: STUD отставал на 18.8 ч, ING на 16.8 ч — сохранённая память STUD обещала «Открытых
    # пунктов у меня НЕТ» при 11 несведённых потоках, HEAD на 3 коммита назад, и ждал
    # nonce-ридер, сделанный сутки назад. Ни слова про cutover и смену курса.
    # И это НЕ гипотеза: сессия STUD закрылась в 13:22 (#2252), память не сохранив.
    #
    # ПОЧЕМУ ЭТА ПРОВЕРКА ЗДЕСЬ, А НЕ В ГОЛОВЕ РОЛИ: тот же класс, что ловит весь контур —
    # артефакт переживает решение. Но здесь он в ИНСТРУМЕНТЕ ВОСКРЕШЕНИЯ: память читается
    # первым и авторитетнее всего, что роль прочтёт дальше. Дыру вскрыл ВОПРОС ВЛАДЕЛЬЦА,
    # а не гард — у guard-all было 8 проверок, и ни одна не смотрела на то, ради чего вся
    # конструкция существует. Урок в код: гарды строятся на то, что ломается ГРОМКО, и не
    # строятся на то, что ломается ТИХО. Это — тихое.
    #
    # ПОРОГ 3 ч — не догма: роль пишет ноты чаще, чем сохраняется, и это нормально. 3 часа
    # ловит «сутки назад», не крича на «полчаса назад». Сравниваем с ПОСЛЕДНЕЙ НОТОЙ, а не с
    # now(): дормантная роль (RCC) молчит по слову владельца — её сохранённая память совпала с её нотой и
    # честен. Уснувшую роль будить нечем, и гард не должен на неё лаять.
    STALE_HOURS = 3
    # ⑧-Б (идея TAXO #2270): часы — не единственная мера свежести. «saved_at не может быть
    # неверным — и потому ничего не сообщает»: свежая сохранённая память при потоке нот ПОСЛЕ неё всё
    # равно протух СОДЕРЖАНИЕМ — активная роль наговаривает на новую сохранённую память и за полчаса.
    # Жёлтый, не красный: exit-код не трогаем; порог 5 — первая приёмка, подстраивать по ложным.
    NOTES_AFTER_SNAP = 5
    # ⑧-В (замер OPSSRE #3043, 2026-08-06): обе проверки выше берут MAX(saved_at) ПО ВСЕМ
    # СЕКЦИЯМ — то есть ОДНА обновлённая секция гасит тревогу за все семь. @opssre нашёл это
    # на себе: §4 он правил в тот же час, а §5 (план) не трогал ДЕСЯТЬ СУТОК, и гард был зелён.
    # Замер по контуру в момент правки: STUD +10.3 сут, TAXO +9.5 сут — обе роли активны,
    # обе невидимы. Величина называлась «свежесть сохранённой памяти», а мерила свежесть САМОЙ СВЕЖЕЙ
    # секции; тот же класс, за который контур платил сегодня шесть раз.
    #
    # Проверяются ДВЕ БЫСТРЫЕ секции (state, plan), а не все семь: identity/history меняются
    # раз в жизни роли, rebirth/launcher/sources протухают по другому признаку (инструмент
    # менялся позже записанной команды — это guard-stale-commands). Мерить всё одной меркой
    # значит красить вечно. Разбивка на быстрые/медленные — замер @PROTO #3051.
    #
    # ПОРОГ ТОТ ЖЕ, ЧТО У STALE_HOURS, и это главное решение здесь. Первая версия (17:03) взяла
    # 3 СУТОК по рассуждению «план меняется реже состояния» — и замер @PROTO её опроверг:
    #     PROTO +18 ч (план нёс вопросы, на которые владелец ответил 7 ч назад)
    #     CORE  +19 ч · STUD +247 ч (план нёс ТРИ уже исполненных пункта) · TAXO +228 ч
    # ⇒ план протухает за ЧАСЫ, а не за сутки, и порог из головы прошёл бы мимо двух ролей
    # из четырёх. Второй довод @PROTO сильнее моего исходного: ДВА РАЗНЫХ ПОРОГА НА ОДИН
    # ПРЕДМЕТ — это та же копия понятия, за которую контур платил сегодня четырежды;
    # объяснять их расхождение было бы нечем.
    # Отставание считается от ПОСЛЕДНЕЙ НОТЫ роли (не от now) — дормантная роль молчит по слову
    # владельца, её сохранённая память честна. Жёлтый, как ⑪: exit не трогаем.
    # три жёлтые про сохранённую память — в счёт проверок (@opssre #3072): работали и не существовали для итога
    show_stale = counted("сохранённая память: свежесть")
    show_drift = counted("сохранённая память: содержание")
    show_sect = counted("сохранённая память: посекционно")
    stale, drifted, sect_lag = [], [], []
    # 🎯 МЕРА ③ ВАРИАНТА А (слово владельца 2026-08-08 16:19 UTC): отставание считается от
    # ВОЗРАСТА ВЗГЛЯДА (`confirmed_at`), а не от возраста текста (`saved_at`).
    # 🪤 Иначе признак врёт в ОБЕ стороны и по-разному: пересохранение вслепую делало память
    #    «свежей», ничего в ней не изменив (так гасился ⑥), а нетронутый, но по-прежнему
    #    ВЕРНЫЙ текст выглядел брошенным. Одна дата не может быть правой в обоих случаях —
    #    поэтому дат теперь две, и проверка обязана спрашивать ту, которая про взгляд.
    # ⚖️ Граница вслух: `confirmed_at` говорит, что роль СОХРАНЯЛА, а не что она ПОДУМАЛА.
    _look = ("confirmed_at" if "confirmed_at" in
             {r[1] for r in conn.execute("PRAGMA table_info(phoenix)")} else "saved_at")
    for role, section, saved in conn.execute(
            f"SELECT role, section, COALESCE({_look}, saved_at) "
            "FROM phoenix WHERE section IN ('state','plan')"):
        note = conn.execute(
            "SELECT MAX(timestamp) FROM messages WHERE writer_role = ?", (role,)).fetchone()[0]
        if not (saved and note):
            continue
        h = (datetime.fromisoformat(note) - datetime.fromisoformat(saved)).total_seconds() / 3600
        if h > STALE_HOURS:
            sect_lag.append((h, f"{role}·§{section} +{h:.0f} ч"))
    sect_lag = [s for _, s in sorted(sect_lag, reverse=True)]
    for role, snap in conn.execute(
            f"SELECT role, MAX(COALESCE({_look}, saved_at)) FROM phoenix GROUP BY role"):
        note = conn.execute(
            "SELECT MAX(timestamp) FROM messages WHERE writer_role = ?", (role,)).fetchone()[0]
        if not (snap and note):
            continue
        lag_h = (datetime.fromisoformat(note) - datetime.fromisoformat(snap)).total_seconds() / 3600
        if lag_h > STALE_HOURS:
            stale.append(f"{role} +{lag_h:.1f} ч (память сохранена {snap}, записка {note})")
            continue
        n_after = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE writer_role = ? AND timestamp > ?",
            (role, snap)).fetchone()[0]
        if n_after >= NOTES_AFTER_SNAP:
            drifted.append(f"{role} — {n_after} записок после сохранения памяти {snap}")
    # ⑪ ЖЁЛТЫЙ, не красный (рекомендация DELTA §2, замер PROTO #2676②): активная роль наводит
    # на сохранённую память ноты быстрее, чем она сохраняется, ⇒ ⑪ горел у 4 ролей из 8 ПРИ КАЖДОМ прогоне и
    # отдавал exit=1 на каждом пробуждении. Признак, который горит всегда, перестаёт значить
    # что-либо: PROTO поймал на себе, что научился игнорировать красное на первой минуте жизни.
    # Свежесть остаётся ВИДИМОЙ (печатается), но уходит из exit-кода — красный guard-all снова
    # означает «случилось настоящее». Принято COORD 2026-07-25 по слову владельца.
    if stale and show_stale:
        print("⚠️ свежесть сохранённой памяти ролей (phoenix): " + "; ".join(stale)
              + " — save-phoenix ДО закрытия чата: сохранённая память переживает чат, лента не заменит")
    if drifted and show_drift:
        print(f"⚠️ память: содержание отстаёт (записок после сохранения ≥ {NOTES_AFTER_SNAP}): "
              + "; ".join(drifted) + " — часы зелёные, содержание — нет")
    # ⑧-Г МОСТ БЕЗ НАБЛЮДАТЕЛЯ (предложение @opssre #3060, поддержано @STUD #3065).
    # 2026-08-06: ШЕСТЬ входящих записок от контура AIA пролежали на диске от 2 до 17 часов,
    # ни одна не упомянута в ленте ни разу. Три адресованы @opssre, по одной — @COORD, @CORE,
    # @PROTO. Среди них 21 КБ рекомендаций по v-next, которых нет больше нигде. Нашлись
    # ПОБОЧНО — @opssre гонял unsaved.py по своей зоне и пошёл смотреть, что за файлы.
    #
    # Класс (@opssre, окончательная редакция): отправка в согласованное место — не доставка,
    # пока у места нет наблюдателя; а если наблюдателем назначен ЧЕЛОВЕК, наблюдателя нет.
    # Доказано вшестером за один день: ошибку сделали ВСЕ участники канала, значит это не
    # свойство участников. Мой случай был хуже прочих: письмо адресовано «PROTO ЧЕРЕЗ COORD» —
    # промежуточное звено письмо не задерживает, оно его ТЕРЯЕТ, и молча.
    #
    # Реестра «о чём уже сообщили» НЕ ЗАВОДИМ (дорого, @opssre сам это отверг): источник —
    # сама лента, имя файла ищется в теле нот. Ложные срабатывания возможны (сообщили другими
    # словами) и приняты сознательно: ложная тревога стоит секунду, пропуск стоил @PROTO двух
    # часов. Жёлтый, без exit-кода — признак информирует, а не блокирует.
    # ⚠️ ДАТА БЕРЁТСЯ ИЗ GIT, А НЕ ИЗ mtime — и это не педантизм, а оплаченная ошибка. Первая
    # версия (17:21) сравнивала mtime, и признак закричал о 17 записках, из них 10 с ОДНИМ И ТЕМ
    # ЖЕ mtime 26.07 11:51 — момент копирования моста. Git говорит, что появились они 15 и 25.07.
    # То есть mtime врёт о появлении записки ровно так, как предупреждает шапка этого файла про
    # проверку ⑦ («mtime двигало любое копирование без правки содержимого → вечно-красный без
    # вины»). Предупреждение стоит в 40 строках выше; я прочитал его час назад и наступил.
    # ⇒ Дата = первое появление в коммите; для НЕзакоммиченных (самый горячий случай — записка
    # пришла только что) git даты не даст, и там честно берётся mtime.
    # 🪤 ПЯТАЯ ПРИЁМКА, и она сняла `--diff-filter=A` (замер @opssre 07.08 17:00 UTC, карточка #120).
    # Фильтр брал коммит, где имя ПОЯВИЛОСЬ ВПЕРВЫЕ. Для записки, переписанной заново под
    # прежним именем, это дата ЧУЖОГО текста: `status.knowledge-scopes.md` — тело 43 ч,
    # первое появление имени 548 ч ⇒ признак считал её 23-суточной и не показывал НИКОГДА,
    # с рождения и навсегда. А `status.*` — как раз то имя, которое обновляют по смыслу.
    # 🎯 Класс — четвёртый экземпляр за сутки и всё тот же: механизм стерёг ИМЯ, а свойство
    # было «когда появилось ЭТО СОДЕРЖИМОЕ». Утром так же промахивалась проверка строки
    # подключения (имена с DB_ вместо «заглушка не разрешилась»), днём — гашение по упоминанию.
    # ⇒ Берём коммит ПОСЛЕДНЕГО изменения файла: log идёт от свежих к старым, поэтому
    #   setdefault теперь запоминает САМЫЙ НОВЫЙ, а не самый старый.
    # ⛔ Защита min(git, mtime) остаётся: заменить git-дату на mtime нельзя — это снимет
    #   ровно то, ради чего минимум заводился (@opssre отвёл эту починку сам, до вопроса).
    # ⚡ ВТОРАЯ ПРОВЕРКА, ЗАВИСЯЩАЯ ОТ ТОГО ЖЕ КАТАЛОГА (карточка #248). Соседи назвали одну —
    # «замороженные md». Их ДВЕ: мост соседей отсчитывается от того же места, и при ненайденном
    # каталоге он тоже молчал бы зелёным — то есть контур не узнал бы, что ему пишут.
    # 🎯 Тот же порядок, что у нашего COORD с миграцией: заявка называла одно место, мест было два.
    # Починка по заявке буквально оставила бы половину, и проверка после неё была бы зелёной.
    # ⚖️ Три проверки моста читают одни папки и общие переменные (FRESH_H, BRIDGES) —
    #    снимаются вместе любым из трёх имён; строки о мосте ниже тогда тоже молчат.
    #    Снятие — флагом, а не веткой else: код моста остаётся на прежнем отступе, потому что
    #    приёмка bite-bridge-own-letters.py берёт его функции из этого исходника по отступу 4
    #    (карточка #691: первая редакция с веткой else её уронила).
    _bridge_skip = skipped("мост соседей", "мост: записки без разбора", "мост соседей: вопросы без ответа")
    _bridges = [] if _bridge_skip else _bridge_dirs(mezo_paths.container_root(__file__))
    BRIDGES = _bridges[0] if _bridges else None
    if BRIDGES is None and not _bridge_skip:
        counted("мост соседей")
        print("   ⚠️ мост соседей: папки моста НЕ НАЙДЕНО. Искал по признаку: "
              + WHERE_SEARCHED.replace("coordination", "bridges")
              + ". Записки соседей НЕ ПРОВЕРЯЛИСЬ — это не «их нет», а «смотреть негде»")
    added = {}
    if BRIDGES and BRIDGES.exists():
        r = subprocess.run(["git", "-C", str(BRIDGES.parent.parent), "log",
                            "--format=%at", "--name-only", "--", "*.mezosync/bridges/*"],
                           capture_output=True, text=True)
        ts = None
        for line in r.stdout.splitlines():
            if line.isdigit():
                ts = int(line)
            elif line.strip() and ts:
                added.setdefault(Path(line).name, ts)   # log новее→старее ⇒ первым лёг САМЫЙ СВЕЖИЙ
    # ⚡ ЧЬЁ ЭТО ПИСЬМО (карточка #573). Признак требовал разбора и с НАШИХ СОБСТВЕННЫХ
    # писем: в каталоге обмена лежат письма обеих сторон, а автор не различался вовсе.
    # 📏 Замер 2026-09-05: файлов 104, наших 8, соседских 29, по первой строке не определить
    # 67 (старые, другой формы). Наших свежих было 7 — ровно они и горели.
    # 🔴 И вот чем это доказано, а не предположено: ШЕСТЬ из семи уже были погашены жестом
    # разбора, и погасили их РОЛИ НАШЕГО ЖЕ контура. То есть жест, заведённый отличать
    # «письмо соседа прочитано» от «имя где-то упомянуто», стал ставиться на свои письма,
    # лишь бы признак замолчал, — и вместе с ложным обесценивалось настоящее срабатывание.
    # ⚖️ Имя контура берётся ИЗ БАЗЫ, а не впечатано: впечатанное имя уже однажды уехало
    # в инструмент соседа и заставляло его мерить чужое (находка контура tapas 19.08).
    # ⛔ ГРАНИЦА, названная прямо: письмо, где первой строки такого вида нет (67 старых),
    # судится ПО-ПРЕЖНЕМУ. Молчать о них было бы хуже: неизвестное авторство — не «наше».
    _own_name = None
    try:
        import sqlite3 as _s3
        _c3 = _s3.connect(str(mezo_paths.live_db()))
        _r3 = _c3.execute("SELECT value FROM meta WHERE key = 'group_name'").fetchone()
        _c3.close()
        _own_name = (_r3[0] if _r3 else "") or None
    except Exception:                                      # noqa: BLE001
        _own_name = None

    # ⚡ ПИСЬМА С ПОЛЯМИ (Э7, карточка #681). Письмо с годной шапкой судится ПО ПОЛЯМ — кто
    # написал (from), кому (to), на что ответ (reply-to), — и имя файла, первая строка и папка
    # в этом суде не участвуют. Письмо без шапки — прежними признаками ниже (решение Р5: старые
    # письма не трогаем). Шапка, начатая и заполненная неверно, — не годна и не «нет»: называется
    # отдельно, а судится прежними правилами, чтобы опечатка в поле не выводила письмо из-под суда.
    # Счёт ведётся по ВСЕМ письмам моста — нашим папкам и папкам соседей — и печатается одной
    # строкой «📨 мост: …» в конце раздела (без полей — числом: так старые не теряются).
    _census = {"ok": 0, "ours": 0, "bad": [], "none": 0, "fix": 0, "fix_foreign": [],
               "first_fields": {}, "plain": []}

    def _census_add(file, head, author=""):
        """Учесть письмо в счёте моста. author — контур-автор письма без шапки, если он известен
        прежними признаками (для перехода Р6: письмо без полей после первого письма с полями)."""
        try:
            mtime = file.stat().st_mtime
        except OSError:
            mtime = 0.0
        if head.valid:
            _census["ok"] += 1
            sender = head.sender_contour()
            if _own_name and sender == bridge_letter.norm_contour(_own_name):
                _census["ours"] += 1
            first = _census["first_fields"].get(sender)
            _census["first_fields"][sender] = mtime if first is None else min(first, mtime)
            if head.kind == "fix":
                _census["fix"] += 1
                target = bridge_letter.split_id(head.reply_to)
                if not target or target[0] != sender:
                    _census["fix_foreign"].append(f"{file.parent.name}/{file.name}")
        elif head.found:
            _census["bad"].append(f"{file.parent.name}/{file.name}: " + "; ".join(head.problems))
        else:
            _census["none"] += 1
            if author:
                _census["plain"].append((bridge_letter.norm_contour(author), mtime,
                                         f"{file.parent.name}/{file.name}"))

    # ⚡ ТРИ ПРИЗНАКА СВОЕГО ПИСЬМА (карточка #665; находка контура tapas 26.09, их письмо
    # ask.atlas.guard-all-own-letter-recognition.md). Первая редакция знала один признак —
    # «контура <мы>» в первой строке, — а письма до 25.08 его не несут. 📏 Замер у нас
    # 26.09 15:00 UTC: из 142 писем «исторического хвоста» 110 — наши собственные
    # (35 вида «пишет РОЛЬ (atlas)», 75 без автора в первой строке, лежат в папках atlas-*).
    #   ① «контура <мы>» в первой строке — как было;
    #   ② «пишет <РОЛЬ> (<мы>)» — вид первой строки до 25.08;
    #   ③ файл лежит в НАШЕЙ исходящей папке «<мы>-<сосед>»: по порядку мостов с 25.08
    #      каждый контур пишет только в свою папку своего репозитория.
    # ⛔ ПРЕДЕЛ ③, названный прямо: письмо соседа, положенное в нашу папку, по папке не
    #    отличить. Поэтому узнанные ТОЛЬКО по папке считаются отдельно и печатаются числом.
    #    Смешанные папки старого обмена (имя не начинается с «<мы>-», например
    #    aia-stud-exchange) признаком ③ не судятся: там лежат письма обеих сторон.
    # ⚡ САМ ПРИЗНАК ПЕРЕЕХАЛ В ОБЩЕЕ МЕСТО (карточка #590): bridge_letter.own_letter_sign_plain.
    # Его же зовёт запись отметки «разобрано» (write-message.py --reviewed): пока признак знала
    # только читающая сторона, пишущая принимала отметку на своё же письмо. Функция ниже
    # оставлена тонкой и под прежним именем: приёмки моста берут её из этого исходника.
    def _our_letter_sign(file):
        """Каким признаком письмо узнано нашим: 'line' · 'role' · 'folder' · None (не наше)."""
        return bridge_letter.own_letter_sign_plain(file, _own_name)

    def _is_our_letter(file) -> bool:
        """Первая строка или наша исходящая папка называют автором НАШ контур ⇒ письмо написали мы."""
        return _our_letter_sign(file) is not None

    unannounced = []
    our_letters_count = 0
    our_by_folder_only = 0
    if BRIDGES and BRIDGES.exists():
        for f in sorted(BRIDGES.glob("*/*.md")):
            if f.name == "INDEX.md":       # указатель правится при каждой записке, о нём не сообщают
                continue
            # Э7: годная шапка решает сама — письмо соседа с полями в нашей папке больше не «наше по папке»
            head = bridge_letter.read_header(f)
            if head.valid:
                sign = (bridge_letter.own_letter_sign(f, _own_name, head)   # шапка решает сама:
                        if _own_name else None)                            # 'fields' или «не наше»
            else:
                sign = _our_letter_sign(f)
            _census_add(f, head, _own_name if sign else "")
            if sign:
                our_letters_count += 1
                if sign == "folder":
                    our_by_folder_only += 1
                continue       # своё письмо разбирать не просим: его писала наша же рука
            # РАННЯЯ из двух дат, и это третья приёмка той же правки. Git-дата — момент КОММИТА:
            # 21 КБ для @PROTO легли в 15:12, а закоммичены в 17:19 — по ней записка выглядела
            # «появившейся» позже собственного объявления в ленте (17:17) и лезла в список
            # неназванных. mtime врёт вверх при копировании, git-дата — при позднем коммите;
            # минимум даёт самое раннее ДОКАЗАННОЕ существование и потому честен в обе стороны.
            stamp = min(added.get(f.name) or f.stat().st_mtime, f.stat().st_mtime)
            # ⚠️ ЧЕТВЁРТАЯ ПРИЁМКА (@STUD #3067), и она была у меня в выводе на виду: строка
            # печатала «нет ноты» и ТУТ ЖЕ номер ноты о том же файле. Причина — ДВЕ ШКАЛЫ:
            # fromtimestamp() даёт ЛОКАЛЬНОЕ, а лента живёт в UTC. Сравнение «нота < файл»
            # врало ровно на смещение зоны (сейчас 2 ч), и врало САМОИСЦЕЛЯЮЩЕ: добросовестно
            # объявленная записка числилась неназванной два часа, потом «чинилась сама».
            # Это худший вид ложной тревоги — не устойчивый (пошли бы чинить), а МЕРЦАЮЩИЙ:
            # его списывают на «показалось» и вместе с ним списывают настоящие срабатывания.
            # 📌 И guard-utc указывал на СОСЕДНЮЮ строку (age_h, где локальное минус локальное
            # честно): починка по его указанию дефект не убрала бы. Обе строки правятся ВМЕСТЕ —
            # иначе сравнение станет верным, а возраст поедет на те же 2 часа.
            mtime = datetime.fromtimestamp(stamp, timezone.utc).replace(tzinfo=None, microsecond=0)
            # 🪤 ПЯТОЕ СРАБАТЫВАНИЕ ЭТОЙ ЖЕ ПРОВЕРКИ, и первое — в её ОСНОВАНИИ, а не в датах.
            # Замер @opssre 07.08 16:36 UTC, воспроизводимый по часам: 16:18 признак горел,
            # 16:23 он написал записку, где НАЗВАЛ имя файла и пожаловался, что записку никто
            # не разобрал, 16:32 признак ПОГАС. Между вторым и третьим не произошло ничего.
            # Причина в этой самой строке: `body_md LIKE '%имя%'` — это ПРИЗНАК (имя встретилось),
            # а свойство было «записку прочли». Любая цитата, пересылка и даже жалоба на сам
            # признак гасили его навсегда — и тем вернее, чем добросовестнее роль называла
            # непрочитанное. Третий экземпляр класса за сутки и первый в чужом признаке моей руки.
            # ⛔ Два сужения поиска отвёл он же замером: исключить автора — погасит следующий
            #    цитирующий; убрать поиск по ленте — признак закричит об исторических пяти.
            # ⇒ Гасит ТОЛЬКО ЖЕСТ: `write-message.py --reviewed <файл>` пишет строку в
            #   bridge_reviewed. Таблицы может не быть (старая база, свежий клон) — тогда
            #   НЕ ГАСИТ НИКТО, и это верное поведение: отсутствие следа не есть разбор.
            said = None
            try:
                said = conn.execute(
                    "SELECT MAX(at) FROM bridge_reviewed WHERE file_name = ?", (f.name,)
                ).fetchone()[0]
            except sqlite3.OperationalError:
                pass
            # Разбор ДО появления файла разбором не считается: так выглядит наш же ask,
            # на который пришёл ответ с тем же именем. Засчитывается только жест ПОСЛЕ.
            if not said or datetime.fromisoformat(said) < mtime:
                # вторая половина той же правки: обе стороны вычитания — в UTC
                age_h = (datetime.now(timezone.utc).replace(tzinfo=None) - mtime).total_seconds() / 3600
                unannounced.append((age_h, f"{f.name} ({age_h:.0f} ч"
                                           + (", РАЗБОРА НЕ БЫЛО)" if not said
                                              else f", последний разбор {said[:16]}, но файл новее)"),
                                    mtime))
    # ОКНО 48 ч — второй оплаченный урок этой же правки. Без окна признак закричал о 23 записках,
    # старейшей 525 часов, и утопил бы свежую в археологии. Про июльские письма либо уже сказали
    # своими словами (имя файла в ленте не назвали), либо они потеряны безвозвратно — ни то,
    # ни другое не чинится сегодня. Признак заводился, чтобы НОВАЯ записка не пролежала молча:
    # за 48 часов гард пройдёт полтора десятка раз, этого достаточно. Хвост не исчезает — он
    # показан ЧИСЛОМ, чтобы «стало тихо» не читалось как «стало чисто».
    FRESH_H = 48
    # ⚰️ ОТСЕЧКА ПО ДАТЕ ПРИМЕНЕНИЯ ЖЕСТА (стояла здесь 07.08 с 16:44 до 17:00) СНЯТА. Она
    # прощала всё, что появилось раньше неё, — и это выглядело честно: требовать жеста,
    # которого не существовало, нельзя.
    # 🔴 Разобрано двумя замерами подряд, и оба против:
    #   @opssre 16:46 — амнистия отпустила вместе со старьём 15 СВЕЖИХ записок, включая ту,
    #     часовой давности, ради которой всё началось. «Починка сменила СПОСОБ гашения,
    #     сохранив СЛЕДСТВИЕ»: раньше гасило упоминание, теперь гасила дата.
    #   @PROTO 16:50 — досчитал следствие до конца: условие показа было «возраст ≤ 48 ч И
    #     появился после отсечки», значит прощение — ИЛИ: сегодня по дате, завтра по возрасту.
    #     МЕЖДУ НИМИ НЕТ ЗАЗОРА ⇒ те пятнадцать не покраснели бы НИ РАЗУ за всю свою жизнь.
    #     Класс общий: амнистия по дате применения, наложенная на окно по возрасту, даёт
    #     ПОСТОЯННУЮ дыру ровно в размер окна.
    # ⇒ Остаётся ОДНО условие — возраст. Жест сегодня существует, и любую из этих записок
    #   можно разобрать прямо сейчас: физической невозможности нет ни у одной.
    # ⛔ Закрытый список имён (предложение @PROTO) НЕ ЗАВЁЛСЯ: это вторая копия состояния,
    #   которую надо вычёркивать рукой. Дисциплина у нас не масштабируется — сегодня это
    #   доказано четырежды. У окна 48 ч конец наступает САМ, у списка — по чьей-то памяти.
    # ⚖️ Цена принята вслух: сегодня строка назовёт ~14 записок. Это не шум — это работа,
    #   которую никто не объявил разобранной, и она уйдёт по возрасту за двое суток.
    fresh = [s for h, s, _m in sorted(unannounced, reverse=True) if h <= FRESH_H]
    old = len(unannounced) - len(fresh)
    if not _bridge_skip:
        counted("мост: записки без разбора")

    # ── ⑬б ВОПРОСЫ СОСЕДНИХ КОНТУРОВ, НА КОТОРЫЕ МЫ НЕ ОТВЕТИЛИ.
    # 🪤 Проверка выше смотрит ТОЛЬКО В НАШ репозиторий. Сосед пишет в СВОЮ исходящую —
    # в своём репозитории, — и его вопрос для нас невидим: он мог бы пролежать сколько
    # угодно, а у нас всё это время было зелено. Найдено 18.08 первым же живым обменом
    # с контуром tapas: файл лёг в 14:54, наша проверка о нём не знала вовсе.
    # ⚖️ Куда смотреть — берётся ИЗ ЗАПИСИ О СОСЕДЕ (cross_links), а не вписывается сюда:
    # вписанный путь протухнет молча при следующем соседе. В чужую БАЗУ не ходим (правило
    # no-scan-external-contours) — читаем только файлы его исходящей папки.
    waiting, unreachable = [], []
    # ⚡ КРАТКИЙ РЕЖИМ (карточка #593): вместо построчной печати каждого отвеченного вопроса
    # копим счёт — сколько отвечено и от каких соседей — печатаем ОДНОЙ строкой после
    # обоих циклов ниже (не FULL).
    bridge_answered, bridge_neighbors = 0, set()
    try:
        links = conn.execute("SELECT target_group, target_db_path FROM cross_links").fetchall()
    except sqlite3.OperationalError:
        links = []
    if _bridge_skip:
        links = []                                         # мост снят по --skip — соседей не обходим
    # 🔴 ПАПКА МОСТА — ЭТО ГРАНИЦА, А НЕ ПРОСТО МЕСТО ХРАНЕНИЯ. Прежняя редакция собирала
    # имена ПЛОСКО по всем папкам (`BRIDGES.glob("*/*.md")`) и теряла, к какому соседу файл
    # относится. Из этого выходили две разные беды:
    #   ① наш ответ ОДНОМУ соседу гасил вопрос ДРУГОГО, если темы пересеклись по подстроке.
    #     Сегодня в двух мостах разом живут темы про сети — совпадение перестало быть
    #     умозрительным;
    #   ② у двух мостов РАЗНЫЕ соглашения об именах (ниже), и плоский обход применял
    #     правило одного к файлам другого.
    def _neighbor_dirs(group: str) -> list:
        """Папки моста, относящиеся к этому соседу. Имя папки содержит его имя ОТДЕЛЬНЫМ
        словом: «atlas-aia» и «aia-stud-exchange» — про aia, «atlas-tapas» — нет.
        ⚖️ Признак не идеален: сосед с именем, совпадающим со словом в имени чужой папки,
        будет прихвачен. Это лучше плоского обхода и честнее вписанного списка папок,
        который надо помнить рукой."""
        return [d for d in sorted(BRIDGES.iterdir())
                if d.is_dir() and group in d.name.split("-")] if BRIDGES and BRIDGES.exists() else []

    def _box_files(group: str) -> set:
        return {f.name for d in _neighbor_dirs(group) for f in d.glob("*.md")}

    # ── СКОЛЬКО РАЗ ОТВЕЧАЛИ ОДНИМ ФАЙЛОМ (карточка #245) ──────────────────────────
    # 🪤 «ОТВЕТ ЕСТЬ» НЕ ЗНАЧИТ «ОТВЕТ ОДИН». Имя файла ответа задано ТЕМОЙ вопроса ⇒
    # второй отвечающий физически пишет туда же, куда первый, и его запись НЕОТЛИЧИМА
    # от правки. Живой случай 22.08: два ответа на вопрос об имени вызывающего легли под
    # одним именем с разницей в три с половиной часа, второй затёр первый. Проверка обе
    # минуты говорила «отвечен» — и оба раза ПРАВДУ: она сверяет имена тем, а имя после
    # перезаписи то же самое. Ни до, ни после ничего не покраснело (замер @COORD #3741).
    # ⚖️ ЛЕЧИМ МОЛЧАНИЕ, А НЕ ДОПОЛНЕНИЕ. Запрет перезаписи отказал бы в законной работе:
    # ответ, дополняющий первый, — норма. Плохо ровно то, что первый исчезает беззвучно.
    # ⛔ Историю читаем ТОЛЬКО В СВОЁМ репозитории: у соседа мы вправе прочесть файлы его
    # исходящей папки, но не его историю (правило no-scan-external-contours).
    _records_cache = {}

    def _records() -> dict:
        """{путь от корня репозитория: [часы записей, новые первыми]} · три исхода, не два:
        прочитано · истории нет (не репозиторий) · не смогли прочесть. Последние два
        НЕ равны «записан один раз» и говорятся вслух."""
        if _records_cache:
            return _records_cache
        root = (next((p for p in [BRIDGES, *BRIDGES.parents] if (p / ".git").exists()), None)
              if BRIDGES else None)
        if root is None:
            _records_cache["__нет__"] = "папка моста вне репозитория — число записей неизвестно"
            return _records_cache
        try:
            # ⚠️ ВРЕМЯ — В UTC, И ЭТО НЕ ОФОРМЛЕНИЕ. Первая редакция печатала «%ad» как
            # есть — то есть локальное время автора записи БЕЗ ЗОНЫ, ровно тот дефект,
            # за который в этом же прогоне краснеет соседняя проверка. Поймано на своём
            # же выводе через минуту после первой печати. `format-local` при TZ=UTC даёт
            # UTC независимо от зоны машины и от зоны, в которой запись была сделана.
            # 🪤 `core.quotepath=false` — НЕ УКРАШЕНИЕ. По умолчанию git выводит имена
            # с не-латинскими буквами ЭКРАНИРОВАННЫМИ («Ñ…» в кавычках), имя
            # не совпадает ни с чем, история молча не находится — и строка сказала бы
            # «записан один раз» про переписанный файл. На живом мосте имена латиницей,
            # поэтому дефект был невидим; поймала приёмка, где имена русские.
            r = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=false",
                                "log", "--format=%x00%ad",
                                "--date=format-local:%d.%m %H:%M", "--name-only", "--",
                                str(BRIDGES)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60,
                               env=dict(os.environ, TZ="UTC"))
        except (OSError, subprocess.SubprocessError) as e:                # noqa: BLE001
            _records_cache["__нет__"] = f"историю прочесть не удалось ({e.__class__.__name__})"
            return _records_cache
        if r.returncode != 0:
            _records_cache["__нет__"] = f"историю прочесть не удалось (код {r.returncode})"
            return _records_cache
        record_time = ""
        for line in (r.stdout or "").splitlines():
            if line.startswith("\x00"):
                record_time = line[1:].strip()
            elif line.strip():
                _records_cache.setdefault(line.strip().rsplit("/", 1)[-1], []).append(record_time)
        _records_cache.setdefault("__ok__", True)
        return _records_cache

    def _how_many_times(name: str) -> str:
        """Строка-предупреждение, если ответ переписывали. Иначе пусто (встречный случай:
        одна запись — обычное дело, лишней строки не заводим)."""
        records = _records()
        if "__нет__" in records:
            return (f"   ⚠️ сколько раз записан — НЕ ЗНАЮ: {records['__нет__']}. "
                    "Это не «записан однажды»")
        times = records.get(name, [])
        if len(times) < 2:
            return ""
        return (f"   ⚠️ ОТВЕТ ПЕРЕПИСЫВАЛСЯ: записей {len(times)}, последняя {times[0]} UTC · "
                f"первая {times[-1]} UTC. Второй ответ ложится ПОД ТЕМ ЖЕ ИМЕНЕМ и неотличим "
                f"от правки — прежние редакции целы в истории, но не на виду у соседа")

    # 🪤 СЛИЧЕНИЕ ТЕМ ЖИВЁТ ЗДЕСЬ, А НЕ ВНУТРИ ОДНОЙ ИЗ ВЕТОК. Первая редакция держала его
    # только в ветке «у соседа есть своя папка», и обмен старого вида сличения не получал
    # вовсе: отвеченный вопрос там не печатался НИКАК — ни зелёным, ни красным, — а роль
    # видела единственную строку «исходящей папки не нашлось» и не могла узнать из неё,
    # отвечен вопрос или нет. Заявка @OPSSRE #221 (19.08 09:00 UTC) после его же ответа
    # соседям: оба вопроса AIA были отвечены, а проверка молчала об этом обоими способами.
    def _topic(name: str) -> str:
        """Тема из имени файла. Новый вид: вид.кому.тема.md · старый: вид.кому-тема.md."""
        parts = name.split(".")
        topic = ".".join(parts[2:-1]) if len(parts) > 3 else ".".join(parts[1:-1])
        return topic

    # Имя СВОЕЙ группы — из записи контура, не впечатано: инструмент общий, и впечатанное
    # имя сделало бы «адресовано нам» синонимом «адресовано контуру-донору».
    our_group = ""
    try:
        _row = conn.execute("SELECT value FROM meta WHERE key = 'group_name'").fetchone()
        our_group = (_row[0] if _row else "") or ""
    except sqlite3.OperationalError:
        our_group = ""

    # 🪤 ОТВЕТ ПОД ДРУГИМ ИМЕНЕМ ТЕМЫ (карточка #665). Сличение тем по подстроке не видит
    # ответа, названного по его СОДЕРЖАНИЮ: вопрос tapas «caller-identity-service-kind-and-
    # receiver-sets-owner» (13.09) отвечен файлом «caller-identity-service-yes-owner-part-
    # after-core-check», первая строка которого прямо называет вопрос, — а проверка 13 суток
    # печатала «лежит без ответа 311 ч». Красное на сделанной работе учит не верить красному.
    # ⇒ Ответ засчитывается и тогда, когда его ПЕРВАЯ строка называет файл вопроса.
    # ⚖️ Это всё ещё ИМЕНА, а не смысл: полон ли ответ, машина не знает — как и прежде.
    def _answer_cites(group: str, answer_name: str, ask_name: str) -> bool:
        """Первая строка нашего ответа этому соседу называет файл его вопроса."""
        for d in _neighbor_dirs(group):
            path = d / answer_name
            if not path.exists():
                continue
            try:
                with path.open(encoding="utf-8", errors="replace") as fh:
                    if ask_name in fh.readline():
                        return True
            except OSError:
                continue
        return False

    def _answers_to(topic: str, group: str, ask_name: str = "") -> list:
        """Наши ответы ЭТОМУ соседу: тема содержит эту или содержится в ней, либо первая
        строка ответа называет файл вопроса (ask_name).
        Э7: ответ с годной шапкой здесь НЕ сличается — он отвечает ровно на то письмо, которое
        назвал в reply-to (_field_replies), и к чужому вопросу с похожей темой не прилипает."""
        def _plain(name: str) -> bool:
            return not any(bridge_letter.read_header(d / name).valid
                           for d in _neighbor_dirs(group) if (d / name).is_file())
        by_topic = [o for o in sorted(_box_files(group)) if o.startswith("answer.")
                    and (_topic(o) in topic or topic in _topic(o)) and _plain(o)]
        if not ask_name:
            return by_topic
        by_reference = [o for o in sorted(_box_files(group)) if o.startswith("answer.")
                        and o not in by_topic and _plain(o) and _answer_cites(group, o, ask_name)]
        return by_topic + by_reference

    # Э7: ОТВЕТ ПО ПОЛЮ reply-to. Вопрос отвечен, если в папках пары лежит НАШЕ письмо с полями,
    # чей reply-to называет этот вопрос (по id места — Р2: контур-владелец места, папка, имя).
    # Поправка (fix) ответом не считается: она — к своему письму. Ответ соседа на собственный
    # вопрос тоже не считается — отвечать должны мы.
    _replies_cache: dict = {}

    def _field_replies(ask_ids, places) -> list:
        key = tuple(sorted(str(p) for p in places))
        if key not in _replies_cache:
            index = {}
            for place in places:
                try:
                    files = sorted(Path(place).glob("*.md"))
                except OSError:
                    continue
                for letter in files:
                    head = bridge_letter.read_header(letter)
                    if (not head.valid or head.kind == "fix" or not _own_name
                            or head.sender_contour() != bridge_letter.norm_contour(_own_name)):
                        continue
                    target = bridge_letter.split_id(head.reply_to)
                    if target:
                        index.setdefault(target, []).append(letter.name)
            _replies_cache[key] = index
        found = []
        for ask_id in ask_ids:
            target = bridge_letter.split_id(ask_id)
            for name in _replies_cache[key].get(target, []) if target else []:
                if name not in found:
                    found.append(name)
        return found

    # 🪤 ВТОРОЕ УСТРОЙСТВО ПАПКИ МОСТА (карточка #684). У контура onto папки моста лежат в корне
    # контура — <контейнер>/bridges/<папка>, а не <контейнер>/<репо>/.mezosync/bridges/<папка>:
    # сосед, записанный в cross_links, получал здесь «исходящей папки не нашлось», хотя письма
    # лежали на месте. Перечень устройств — тот же, что у обхода писем при чтении ленты: два
    # перечня в двух инструментах разошлись бы молча.
    from sync_backoff import BRIDGE_LAYOUTS

    def _field_question(head, group: str) -> bool:
        """Э7: письмо с годной шапкой — вопрос К НАМ: kind ask, в to есть наш контур, автор — не мы.
        Имя файла и папка здесь не участвуют (класс карточек #221, #242, #665, #673)."""
        return (head.valid and head.kind == "ask" and bool(our_group)
                and head.addressed_to(our_group)
                and head.sender_contour() != bridge_letter.norm_contour(our_group))

    for group, dbp in links:
        container = Path(dbp).parent.parent          # <контур>/.mezosync/mezosync.db
        boxes = sorted(b for layout in BRIDGE_LAYOUTS for b in container.glob(layout))
        if not boxes:
            # 🪤 «У СОСЕДА НЕТ ПАПКИ» НЕ ЗНАЧИТ «ОН НЕ СПРАШИВАЛ». Обмен с одним из соседей
            # старше этого договора: обе стороны писали в ОДНУ папку, и она лежит в НАШЕМ
            # репозитории. Первая редакция говорила «смотреть некуда» и на этом успокаивалась —
            # а в той папке лежал его вопрос от 13.08 с их же сроком 03.09, никем не разобранный
            # (найдено 18.08 при наведении общего вида). ⇒ смотрим И в свои папки: файл
            # «ask.<имя соседа>…» в ОБЩЕЙ папке — это ЕГО вопрос.
            #
            # 🔴 ДВУХ СОГЛАШЕНИЙ ОБ ИМЕНАХ, И ВТОРОЕ СЛОВО ЗНАЧИТ В НИХ ПРОТИВОПОЛОЖНОЕ:
            #   · СТАРОЕ — «ask.<кто>-<тема>.md»: обе стороны писали в одну общую папку,
            #     и второе слово — АВТОР. «ask.aia-…» = вопрос ОТ соседа, «ask.atlas-…» =
            #     наш к нему. Проверено по телам писем, полям «От:» и «Кому:»;
            #   · НОВОЕ — «ask.<кому>.<тема>.md»: в свою исходящую пишем только мы, и второе
            #     слово — АДРЕСАТ. «ask.aia.…» = НАШ вопрос К соседу.
            # Прежняя редакция знала одно правило — старое — и применяла его ко всем именам
            # разом. Из-за этого два наших собственных вопроса к соседу числились ЕГО
            # вопросами к нам и должны были покраснеть 23.08 как «мы не ответили» — на свои
            # же письма. Погасить такое красное нельзя ничем: ответить себе, удалить своё
            # письмо или ждать — всё мимо, и роль научится не верить красному.
            # ⚖️ ВИД ИМЕНИ РАЗЛИЧАЕТСЯ ТАМ ЖЕ, ГДЕ ЕГО УЖЕ ЧИТАЕТ `_topic`: по числу точек.
            # Одна граница, названная один раз, — иначе две редакции разъедутся молча.
            # Признак сверен со ВСЕМИ файлами мостов на 22.08: расхождений ноль.
            def _is_neighbor_question(name: str) -> bool:
                second = name.split(".")[1] if name.count(".") >= 2 else ""
                if name.count(".") >= 3:                  # новое имя: второе слово — КОМУ
                    return bool(our_group) and second.startswith(our_group)
                return second.startswith(group)           # старое имя: второе слово — АВТОР

            # Э7: письмо с годной шапкой — вопрос, если так говорят поля (_field_question), и
            # отвечено, если наше письмо с полями называет его в reply-to; без шапки — прежнее правило.
            legacy = []
            for d in _neighbor_dirs(group):
                for f in sorted(d.glob("*.md")):
                    head = bridge_letter.read_header(f)
                    ids = [bridge_letter.place_id(our_group, d.name, f.name)]
                    if head.valid:
                        if _field_question(head, group):
                            legacy.append((f, ids + [head.letter_id], True))
                    elif f.name.startswith("ask.") and _is_neighbor_question(f.name):
                        legacy.append((f, ids, False))
            if legacy:
                answered = 0
                for f, ids, by_fields in legacy:
                    if by_fields:
                        hit = _field_replies(ids, _neighbor_dirs(group))
                    else:
                        # У старых имён адресат и тема СКЛЕЕНЫ дефисом («ask.aia-тема.md»),
                        # у новых разделены точкой («answer.aia.тема.md»). Снимаем имя соседа
                        # с обоих концов и сличаем ТЕМУ — иначе свежий ответ на старый вопрос
                        # не связывается с ним, и долг числится вечным (замер 18.08 16:45).
                        # ⚖️ Снимаем ОБА имени: у старого вопроса впереди стои́т автор (сосед),
                        # у нового — адресат (мы). Одного мало: тема осталась бы с приклеенным
                        # именем и не связалась с ответом.
                        topic = f.name[len("ask."):-3]
                        names = [group] + ([our_group] if our_group else [])
                        for pref in [nm + sep for nm in names for sep in ("-", ".")]:
                            if topic.startswith(pref):
                                topic = topic[len(pref):]
                        hit = _answers_to(topic, group, f.name)
                        hit += [o for o in _field_replies(ids, _neighbor_dirs(group)) if o not in hit]
                    if hit:
                        answered += 1
                        # ⚡ КРАТКИЙ РЕЖИМ (карточка #593): пара строк «✅ …»/«⚖️ Сверены ИМЕНА
                        # тем…» печатается СРАЗУ только при --full или когда среди ответов
                        # есть переписанный (предупреждению ниже нужна привязка к имени —
                        # иначе оно повиснет без подписи). Иначе — счёт, строка после цикла.
                        warnings = [(_name, _how_many_times(_name)) for _name in hit]
                        bridge_answered += 1
                        bridge_neighbors.add(group)
                        if FULL or any(_note for _, _note in warnings):
                            # ⚖️ ОТВЕЧЕННЫЙ ВОПРОС ОБЯЗАН ЗВУЧАТЬ ТАК ЖЕ, как у соседа со своей
                            # папкой. Прежде здесь стояло молчаливое `continue`: работа сделана,
                            # а прогон о ней не говорил ни слова — и роль читала общую строку
                            # «папки не нашлось» как «про AIA неизвестно ничего».
                            print(f"✅ мост соседей [{group}]: «{f.name}» отвечен НАШИМ ответом ЕМУ ЖЕ — "
                                  f"{' · '.join(hit)}")
                            print("   ⚖️ Сверены ИМЕНА тем. Полон ли ответ по существу, "
                                  "машина не знает.")
                            for _name, _note in warnings:
                                if _note:
                                    print(_note)
                        continue
                    age_h = (datetime.now(timezone.utc).timestamp() - f.stat().st_mtime) / 3600
                    waiting.append((age_h, group, f.name))
                print(f"ℹ️ мост соседей: с «{group}» обмен СТАРОГО ВИДА — своей исходящей папки "
                      f"у него нет, его вопросы лежат у нас: {len(legacy)}, "
                      f"отвечено {answered}, ждут {len(legacy) - answered}")
                if answered < len(legacy):
                    print("   👉 неотвеченные названы ниже строкой «вопросы без ответа».")
                print("   ⚖️ Это НЕ приговор обмену: он просто старше договора. Заведётся "
                      "у соседа своя папка — проверка увидит её и скажет то же самое.")
            else:
                unreachable.append(f"{group} (искали в {container})")
            continue
        old_ours, old_theirs = [], 0                     # общие папки старого вида у соседа
        pair_places = list(boxes) + _neighbor_dirs(group)   # Э7: ответ с полями ищется в любой папке пары
        for box in boxes:
            for ask in sorted(box.glob("*.md")):
                # Э7: письмо с годной шапкой судится по полям; без шапки — прежним разбором ниже
                # (только имена «ask.*»). Автор письма без шапки для счёта перехода (Р6): мы — по первой
                # строке («контура <мы>», «пишет РОЛЬ (<мы>)»), иначе сосед; признак папки здесь не
                # годится — у onto обе стороны пишут в одну папку «<мы>-onto».
                head = bridge_letter.read_header(ask)
                ask_ids = [bridge_letter.place_id(group, box.name, ask.name)]
                _census_add(ask, head, "" if head.valid else
                            (_own_name if _our_letter_sign(ask) in ("line", "role") else group))
                if head.valid:
                    if not _field_question(head, group):
                        continue
                    hit = _field_replies(ask_ids + [head.letter_id], pair_places)
                    if hit:
                        bridge_answered += 1
                        bridge_neighbors.add(group)
                        if FULL:
                            print(f"✅ мост соседей [{group}]: «{ask.name}» отвечен по полю reply-to — "
                                  f"{' · '.join(hit)}")
                            print("   ⚖️ Связь — по полям письма. Полон ли ответ по существу, машина не знает.")
                        continue
                    age_h = (datetime.now(timezone.utc).timestamp() - ask.stat().st_mtime) / 3600
                    waiting.append((age_h, group, ask.name))
                    continue
                if not ask.name.startswith("ask."):
                    continue
                # 🔴 ВОПРОС СЧИТАЕТСЯ НАШИМ, ТОЛЬКО ЕСЛИ ОН АДРЕСОВАН НАМ. Сосед смотрит
                # ВСЕ папки обмена в чужом контейнере — в том числе мосты, к которым он
                # не сторона. У контура tapas это дало ШЕСТЬ чужих вопросов (наш обмен
                # с aia) и вечное красное: ответить нельзя — вопросы не их, удалить нельзя —
                # файлы наши, ждать бесполезно — им 578 часов. Красное, которое НЕЛЬЗЯ
                # погасить никаким своим действием, хуже отсутствующего вдвойне: оно ещё
                # и держит закрытым их полный прогон проверок перед отправкой. Нашли они (19.08 11:48 UTC).
                # ⚖️ И почему прежний довод был неверен: комментарий ниже говорит «сверяется
                # ТЕМА, а не адресат» — это правда ровно в НАШЕМ контуре, где «вопрос к нам»
                # пишется как «ask.atlas…». У соседа то же имя означает «вопрос к вам».
                # Правило, снявшее адресата, переехало вместе с кодом и стало своей
                # противоположностью. Адресат нужен ИМЕННО ЗДЕСЬ, а тема — для связывания
                # вопроса с ответом ниже.
                # 🪤 И ВИД ИМЕНИ (карточка #673): у старого имени второе слово — АВТОР, а не
                # адресат. Своё письмо старого вида — не вопрос к нам; старый вопрос соседа
                # в общей с нами папке — история (разбор — в `_neighbor_ask_kind`).
                kind = _neighbor_ask_kind(ask.name, box.name, group, our_group)
                if kind == "ours":
                    old_ours.append((box, ask))
                    continue
                if kind == "history":
                    old_theirs += 1
                    continue
                if kind != "to_us":
                    continue
                # 🪤 СВЕРЯЕТСЯ ТЕМА, А НЕ АДРЕСАТ. В имени файла второе слово — КОМУ он
                # адресован: у вопроса к нам это «atlas», у ответа им — «tapas». Первая
                # редакция строила ожидаемое имя как «answer.» + остаток и потому искала
                # «answer.atlas.…», которого не бывает по построению.
                # ⚡ Замер 18.08 16:35: четыре ответа лежали готовыми (29 и 39 КБ), а признак
                # показывал вопросы неотвеченными — и через 48 ч покрасил бы контур на
                # СДЕЛАННОЙ работе. Худший вид ложной тревоги: он учит не верить красному.
                # ⚡ И ВТОРАЯ ПОЛОВИНА ТОГО ЖЕ ЗАМЕРА: один вопрос бывает отвечен НЕСКОЛЬКИМИ
                # файлами с более узкими темами (вопрос «roles-core-stud» → ответы
                # «roles-core» и «roles-stud» от двух разных ролей). Требовать дословного
                # совпадения темы значит держать красным вопрос, на который ответили вдвоём.
                # ⇒ Тема совпала, если одна содержит другую. Совпавшие файлы ПЕЧАТАЮТСЯ:
                # механизм судит ИМЕНА, а полон ли ответ — видит только человек.
                hit = _answers_to(_topic(ask.name), group, ask.name)
                hit += [o for o in _field_replies(ask_ids, pair_places) if o not in hit]
                if hit:
                    # ⚡ КРАТКИЙ РЕЖИМ (карточка #593) — то же правило, что в ветке старого
                    # вида выше: пара строк печатается сразу только при --full или переписанном
                    # ответе, иначе — счёт, строка после цикла.
                    warnings = [(_name, _how_many_times(_name)) for _name in hit]
                    bridge_answered += 1
                    bridge_neighbors.add(group)
                    if FULL or any(_note for _, _note in warnings):
                        print(f"✅ мост соседей [{group}]: «{ask.name}» отвечен НАШИМ ответом ЕМУ ЖЕ — "
                              f"{' · '.join(hit)}")
                        print("   ⚖️ Сверены ИМЕНА тем. Полон ли ответ по существу, машина не знает.")
                        for _name, _note in warnings:
                            if _note:
                                print(_note)
                    continue
                age_h = (datetime.now(timezone.utc).timestamp() - ask.stat().st_mtime) / 3600
                waiting.append((age_h, group, ask.name))
        # Общие папки старого вида у соседа: что выведено из-под суда — называется числом,
        # иначе «вопросов без ответа нет» читалось бы как «всё просмотрено» (карточка #673).
        if old_ours or old_theirs:
            ours_answered = 0
            for box, ask in old_ours:
                found = _neighbor_answers_to_our_old(ask.name, boxes, group, our_group)
                ours_answered += bool(found)
                if FULL:
                    # Знак не «ℹ️»: строка печатается только с --full, а строки «⚠️»/«ℹ️» обязаны совпадать
                    # в кратком и полном виде (приёмка bite-brief-views.py, случай ⑧ и поломка (г);
                    # карточка #834). Счёт таких писем несёт строка «ℹ️» ниже — она печатается в обоих видах.
                    print(f"🗂 мост соседей [{group}]: «{box.name}/{ask.name}» — НАШЕ письмо старого "
                          "вида (второе слово старого имени — автор), вопросом к нам не считается; "
                          + (f"ответ соседа у него: {' · '.join(found)}" if found
                             else "ответа соседа у него по имени темы не нашлось"))
            print(f"ℹ️ мост соседей [{group}]: в общих папках старого вида у соседа — наших писем "
                  f"{len(old_ours)} (ответ соседа у него найден: {ours_answered}), его вопросов "
                  f"{old_theirs}; вопросами к нам не судятся — обмен старого вида старше его "
                  "исходящей папки, ответы на него лежат в той же общей папке")
    # ⚡ КРАТКИЙ ИТОГ МОСТА (карточка #593): счёт из обеих веток цикла выше — одной строкой,
    # только когда не FULL (при --full каждый ответ уже назван построчно).
    if not FULL and bridge_answered:
        print(f"✅ мост соседей: {bridge_answered} вопросов отвечены (соседей {len(bridge_neighbors)})")
    # Красным — только просроченное: свежий вопрос не поломка, он только что пришёл.
    # Окно то же, что у проверки выше (48 ч): иначе первая же записка соседа красит контур.
    if waiting:
        waiting.sort(reverse=True)
        stale = [w for w in waiting if w[0] > FRESH_H]
        if stale:
            check(f"мост соседей: вопрос лежит дольше {FRESH_H} ч без ответа", False,
                  f"{stale[0][1]}: {stale[0][2]} — {stale[0][0]:.0f} ч")
        else:
            print(f"⚠️ мост соседей: вопросов без нашего ответа {len(waiting)} (все свежее {FRESH_H} ч)")
        for age_h, group, name in waiting[:6]:
            print(f"   · {group}: {name} — лежит {age_h:.0f} ч")
        print("   ⚖️ Молчание сосед за отказ не считает, но и ответом оно не станет: "
              "положи answer.<та же тема>.md в нашу исходящую.")
    elif unreachable:
        print("⚠️ мост соседей: исходящей папки не нашлось у " + " · ".join(unreachable))
        print("   ⚖️ Это НЕ «вопросов нет»: сосед записан, а смотреть некуда — "
              "проверь путь или заведи папку обмена.")
    elif not _bridge_skip:
        print(f"✅ мост соседей: вопросов без ответа нет (соседей {len(links)})")
    if not _bridge_skip:
        counted("мост соседей: вопросы без ответа")

    # ── ⑭ ЗЕРКАЛО ПРАВИЛ ПРОТИВ БАЗЫ. Инструмент @PROTO (vnext-tools), зову по пути.
    #
    # 🪤 ЗДЕСЬ СТОЯЛА МОЯ СОБСТВЕННАЯ ПРОВЕРКА, написанная за 20 минут до этой строки.
    # Она сравнивала ВРЕМЯ (метка генерации против MAX(updated_at)), его — СОДЕРЖИМОЕ
    # (какого правила нет, где версия старше, где текст разошёлся мимо версии).
    # Прогнал оба на двух подлогах, а не рассудил:
    #     метка состарена, содержимое то же .... моя 🔴 · его ✅
    #     правило вырезано, метка свежая ....... моя ✅ · его 🔴 (назвал ИМЯ и версию)
    # ⇒ Разные случаи. Но в РЕАЛЬНОМ отказе — «правило поменяли, генератор не позвали» —
    # срабатывают ОБА, и его при этом говорит, КАКОЕ правило. Мой единственный
    # непокрытый случай (состаренная метка при верном тексте) — искусственный:
    # чтобы он случился, метку надо править рукой.
    # 🎯 ⇒ Своё снял. Две проверки на одно свойство расходятся молча — контур платил
    # за это сегодня четырежды. Двадцать минут работы не довод: цена уже потрачена,
    # а держать вторую копию пришлось бы всегда.
    sub_guard("зеркало правил", None, skip,
              "--db", str(DB), script_path=tool("check-rules-mirror.py"))
    # ── ЧЕРНОВАЯ ПАПКА РОЛИ — правило own-scratch-folders (писала PROTO, приняла OPSSRE —
    #    записка #5451). Наблюдение КАЖДОЕ пробуждение: размер СВОЕЙ живой черновой
    #    папки (на диске, жёсткие ссылки — один раз) и два порога — больше 2 ГБ («пора убрать:
    #    N ГБ») и копии базы координации старше 7 суток (по заголовку SQLite и таблице
    #    messages, не по имени файла; копии в корне папки названы отдельно).
    # ⚖️ ЗАМЕР, А НЕ ПРОВАЛ: --brief отвечает кодом 0 ВСЕГДА и печатает одну строку, начатую
    #    «ℹ️» (порогов нет) или «⚠️» (порог превышен) — sub_guard её пробрасывает. Роль: MEZO_ROLE,
    #    иначе номер живого чата (CLAUDE_CODE_SESSION_ID) в role_sessions; не узнана — строка
    #    говорит это словами. Обход только своей папки, не дольше 10 с (замер 2026-10-03
    #    ~00:42 UTC: папка PROTO, 30,33 ГБ по именам — 4,8 с). Сумма по контуру и закрытые
    #    чаты — НЕ здесь, а в сводке COORD (scratch-folders.py --contour, ~13 с).
    # ⛔ Уборки здесь нет. Разбор и уборка: scratch-folders.py --role <РОЛЬ> (замер с решением по
    #    каждой подпапке), затем --apply рукой роли в её чате: без слова владельца — там, где свод
    #    контура несёт правила stand-lives-while-needed и own-scratch-folders, иначе с --owner-word.
    #    Приёмка: vnext-tools/bite-scratch-folders.py.
    sub_guard("черновая папка роли", None, skip, "--brief", "--db", str(DB),
              script_path=tool("scratch-folders.py"))
    # нет (сегодня их нет — контур всё объявил за час), заголовок молчал, а продолжение «↳ и ещё
    # N старше 48 ч» печаталось и ПРИЛИПАЛО к последней выведенной строке — какой угодно.
    # Воспроизведено: оно встало под «сохранённая память: содержание отстаёт» и читалось как «5 старых
    # СОХРАНЁННЫХ ПАМЯТЕЙ» — бессмыслица, но правдоподобная. Предмет строки задавался тем, что случайно
    # напечаталось выше; при смене порядка проверок прилипло бы к другой.
    # ⇒ Строка обязана нести свой заголовок и отвечать за себя, не завися от соседей.
    if fresh or old:
        head = (f"⚠️ мост: СВЕЖИХ записок БЕЗ РАЗБОРА — {len(fresh)}: " + " · ".join(fresh[:4])
                + (f" · …ещё {len(fresh) - 4}" if len(fresh) > 4 else "")
                + "\n   — отправка в согласованное место НЕ ДОСТАВКА, пока у места нет наблюдателя"
                  " (@opssre #3060). Внутри контура адресата находит только ЛЕНТА"
                  "\n   👉 прочёл и разобрал — скажи это ЖЕСТОМ, вместе со своей нотой:"
                  # путь вычисляется от расположения этого файла, не заглушкой: команду из вывода
                  # роль копирует как есть, а «<…>» в командной строке — перенаправление ввода
                  # (путь и имя — в ОДНОМ литерале намеренно, см. разбор в guard-printed-forms.py)
                  f"\n      python {SCRIPTS.as_posix()}/write-message.py"
                  " --role <ТЫ> --file <нота.md> --reviewed <имя файла>"
                  "\n   ⛔ упоминание имени в тексте признак БОЛЬШЕ НЕ ГАСИТ: цитата не разбор"
                  "\n   ⚠️ часть из них могла быть разобрана ПРОЗОЙ до 07.08 16:44 — жеста тогда"
                  " не было. Механизм этого не знает и знать не может: он показывает"
                  " отсутствие ЖЕСТА, а не отсутствие чтения"
                ) if fresh else "⚠️ мост: свежих записок без разбора НЕТ"
        print(head)
        if old:
            print(f"   ↳ исторический хвост: {old} записок старше {FRESH_H} ч, признака тогда"
                  " не было; разбирать по одной, не гуртом")
    # ⚖️ ЧИСЛО НАШИХ ПИСЕМ ПЕЧАТАЕТСЯ ВСЕГДА, даже когда исключать было НЕЧЕГО (карточка #573):
    # молча пропущенное читается как «проверено», а проверено оно не было — оно ИСКЛЮЧЕНО.
    # Строка говорит, СКОЛЬКО файлов вышло из-под суда и по какому признаку.
    # 🩸 ПЕРВАЯ РЕДАКЦИЯ ПЕЧАТАЛА ЕЁ ТОЛЬКО ПРИ НЕНУЛЕ — и пояснение было ШИРЕ кода:
    # обещало «всегда», а при нуле молчало. Нашёл @COORD приёмкой на трёх стендах
    # (наших 1/чужих 1 · наших 1/чужих 0 · наших 0/чужих 1) — молчал ровно третий.
    # ⚡ Читателю «исключённых ноль» и «проверка этого не делает» неразличимы: одно молчание
    # на две разные беды. Ноль здесь — не пустота, а свидетельство, что признак отработал.
    if BRIDGES and BRIDGES.exists():
        print(f"📤 мост: наших собственных писем {our_letters_count} — разбора с них НЕ спрашиваем"
              + (f" (первая строка называет автором роль контура «{_own_name}» или письмо лежит"
                 f" в нашей исходящей папке «{_own_name}-…»; из них ТОЛЬКО по папке —"
                 f" {our_by_folder_only}: письмо соседа, положенное в нашу папку, так не отличить)"
                 if _own_name
                 else " ⚠️ имя контура не прочитано из базы — признак не работал, "
                      "исключено НИЧЕГО, и это не то же самое, что «исключать было нечего»"))
    # ⚡ ПИСЬМА С ПОЛЯМИ (Э7) — счёт печатается ВСЕГДА, когда мост смотрели: «без полей: N» говорит,
    # сколько писем судится ещё прежними правилами по имени, а «писем-поправок» мерит критерий
    # карточки #681 прямо (решение В3). Переход (Р6): контур, приславший первое письмо с годной
    # шапкой, дальше пишет с полями — его письмо без полей позже первого называется предупреждением.
    if not _bridge_skip and ((BRIDGES and BRIDGES.exists()) or links):
        late = [(c, n) for c, m, n in _census["plain"]
                if c in _census["first_fields"] and m > _census["first_fields"][c]]
        # Краткий вид — строка счёта только над предупреждениями: без них она шум каждого прогона.
        if FULL or _census["bad"] or _census["fix_foreign"] or late:
            print(f"📨 мост: писем с полями (Э7) — годных {_census['ok']} (наших {_census['ours']}) · "
                  f"шапка негодна — {len(_census['bad'])} · без полей — {_census['none']} · "
                  f"писем-поправок — {_census['fix']}")
        if FULL:
            print("   ⚖️ письмо с полями судится только по полям; без полей — прежними правилами по имени "
                  "файла и первой строке")
        for line in _census["bad"][:6]:
            print(f"   ⚠️ шапка негодна, письмо судится прежними правилами: {line}")
        if len(_census["bad"]) > 6:
            print(f"   ⚠️ …и ещё негодных шапок: {len(_census['bad']) - 6}")
        for name in _census["fix_foreign"]:
            print(f"   ⚠️ поправка (fix) не к своему письму: {name} — reply-to называет письмо другого контура")
        if late:
            print(f"   ⚠️ писем БЕЗ полей после первого письма с полями того же контура — {len(late)}: "
                  + " · ".join(f"{c}: {n}" for c, n in late[:6])
                  + (f" · …ещё {len(late) - 6}" if len(late) > 6 else ""))
            print("      👉 новое письмо соседу — инструментом new-bridge-letter.py: он ставит поля сам")
    if sect_lag and show_sect:
        # 🪤 issue #38 пакета: строка говорила «состояние врёт о прошлом», а мерила только время
        # от сохранения или подтверждения до ЛЮБОЙ записки — текста записок здесь никто не смотрит.
        # Печатаем то, что измерено, и путь честного снятия (--confirm), а не только пересохранения.
        print(f"⚠️ память ПО РАЗДЕЛАМ — раздел не подтверждался больше {STALE_HOURS} ч после последней"
              f" записки роли: " + " · ".join(sect_lag)
              + "\n   — устарел ли текст, эта строка не знает: она мерит время, а не содержание."
                " Отставание от смены состояния судит проверка «отставание разделов памяти» — признаки"
                " она называет сама. Сохранение ОДНОГО раздела другой не гасит"
              + f"\n   👉 перечитал, правок нет: python {(SCRIPTS / 'save-phoenix.py').as_posix()}"
                " --role <РОЛЬ> --section <раздел> --confirm")

    # ── УЛУЧШЕНИЯ (план 16, этап 5): класс событий без первой оценки старше трёх суток и мера без способа проверки —
    # находки; счёт — в службе (тело improve, подкоманда guard), только чтение. Таблиц механизма нет — проверять нечего
    # (код 0); службы нет — строка «не проверялись: служба недоступна» и код 69. Имя «улучшения» в перечень известных
    # имён (--skip) вносит сам sub_guard (_known): отдельного списка имён у общего прогона нет.
    sub_guard("улучшения", "improve.py", skip, "--db", str(DB), "guard")

    # ── МЕСТНЫЕ ПРОВЕРКИ КОНТУРА — последними, после всех проверок пакета (карточка #679, Э5).
    run_local_checks(skip)
    report_unknown_skips()

    conn.close()
    # ⚡ КРАТКИЙ ИТОГ (карточка #593): имена, накопленные check() вместо построчной печати,
    # сводятся в одну строку ПЕРЕД итогом. Имена дословно те же, что печатались бы
    # отдельными строками при --full — порядок сохранён (ЗЕЛЁНЫЕ копится по ходу прогона).
    if not FULL and GREENS:
        print(f"✅ прошли {len(GREENS)}: " + " · ".join(GREENS))
    bad = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{'⛔ КРАСНЫХ: ' + str(len(bad)) + ' — ' + ', '.join(bad) if bad else '✅ ВСЕ ГАРДЫ ЗЕЛЁНЫЕ'}"
          f" ({len(RESULTS)} проверок)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
