# -*- coding: utf-8 -*-
r"""ПРИЁМКА scratch-folders.py — правило «черновые папки роли» (own-scratch-folders): подпапка живёт,
пока нужна (признаки ① ② ③ — общий код mezo_stand.py); уборка без слова владельца — только там, где
свод контура несёт правила stand-lives-while-needed и own-scratch-folders, иначе по слову владельца.

ГДЕ ИДЁТ. ТОЛЬКО на песочнице: копия базы (mezo_stand.snapshot_db) с подставными ролями
и их transcript_id в role_sessions, подставной корень черновых папок MEZO_SCRATCH_ROOT
с деревом подпапок и подставная корзина MEZO_TRASH_DIR. Корзина Windows не используется
НИ В ОДНОМ вызове: каждый вызов инструмента получает MEZO_TRASH_DIR внутри песочницы, и
приёмка отказывается звать инструмент, если корень или подменная корзина вне песочницы.
Живая база не открывается на запись: снимок снимается строго на чтение. Для случаев
«в базе нет таблицы/колонки» (⑳ ㉑ ㉟ ㊴) строятся маленькие базы с нужной нехваткой — их
предмет именно нехватка, а не содержимое.
СВОД ПРАВИЛ (таблица rules) стенд берёт из копии базы — какой он у живого контура, такой и в копии.
Чтобы случаи не зависели от контура, где идёт приёмка, правила уборки (stand-lives-while-needed,
own-scratch-folders) приёмка сама снимает с копии до ⑥ и сама заводит заново перед ㊱ ㊲ ㊳
(set_cleanup_rules); для ㊴ — маленькая база вовсе без таблицы rules.

СЛУЧАИ (каждый — свой вызов на своём дереве, у каждого свой встречный):
  ① замер ничего не меняет: отпечаток дерева (пути · размеры · час правки) до и после
     равен; в дереве копия базы в режиме WAL — у неё открытие с одним mode=ro оставило бы
     рядом -shm/-wal (замер 2026-10-02 ~23:09 UTC)
  ② копия базы 8 суток назад при дереве меньше 2 ГБ → названа вторым порогом, «пора
     убрать» нет, назван действующий порог 2 ГБ; встречные: копия 6 суток назад считается
     копией, но не старой; порог, подменённый MEZO_SCRATCH_THRESHOLD_GB, называет «пора убрать»
  ③ ссылки ОТКРЫТЫХ карточек → «оставить» со ссылкой #N: комментарий (полный путь), тело
     («scratchpad/<имя>»), живые формы контура «scratchpad <имя>/» и «scratchpad <РОЛЬ>
     <имя>/» (карточка в статусе blocked); встречные: закрытая карточка (done, dropped) →
     «убрать»; имя вторым звеном пути («scratchpad <РОЛЬ> <имя>/<другое>/») → «убрать»
  ④ правка 10 и 50 минут назад → «оставить: правка за последний час»; правка файла в
     глубине (каталоги — 2 часа назад) и дописывание в открытый файл (запись каталога
     отстала на 2 часа; обход зовём ещё и сам, сразу после записи: пока запускается программа,
     запись каталога успевает догнать файл) → тоже «оставить»; встречный: 2 часа назад → «убрать»
  ⑤ путь ровно 260 знаков и путь в 258 знаков Python, но 261 знак UTF-16 (эмодзи) →
     «отказ», назван с размером, при --apply не тронут; встречный: путь 259 знаков →
     убран; код 1 (ФС не даёт создать такой путь — «не проверено», код 2, без подделки)
  ⑥ контур БЕЗ правил уборки в своде: --apply без --owner-word, с пустым, из пробелов → код 2
     «БЕЗ СЛОВА ВЛАДЕЛЬЦА», названы оба правила и rules-from-pack с настоящими ключами; без часа
     UTC («.») → код 2; дерево не тронуто
  ⑦ --apply со словом владельца → «убрать» уехала в MEZO_TRASH_DIR, «оставить» на месте,
     подмена корзины сказана вслух, слово владельца повторено
  ⑧ --role чужой роли при MEZO_ROLE своей → «ЧУЖАЯ ПАПКА»; без MEZO_ROLE и без номера
     чата, а также с номером чата, которого нет в role_sessions → «НЕ ЗНАЮ, ЧЕЙ ЭТО ЧАТ»;
     всё — код 2, чужое дерево не тронуто; встречный: та же роль в MEZO_ROLE — уборка идёт
  ⑨ мусор с именем mezosync.db и SQLite без таблицы messages копиями базы не считаются
  ⑩ --brief — одна строка и код 0: с папкой (и порогом), без роли, без transcript_id, без папки
  ⑪ --contour: папка закрытого чата — «закрытый чат, роли нет» (с подсказкой из истории
     адресов), живого — с ролью; --contour --apply → код 2 словами (папки закрытых чатов
     убирает координатор контура своей рукой), дерево не тронуто
  ⑫ записки 1 и 6 суток назад берегут подпапку; встречные — записка 8 суток назад и
     имя-приставка («…-n1» при ссылке на «…-n12»)
  ⑬ роль по номеру чата (CLAUDE_CODE_SESSION_ID → role_sessions): узнана замером и
     строкой; чужой номер → «роль не названа» (замер — код 2, строка — код 0); при --apply
     номер чата другой роли → отказ
  ⑭ папка больше свободного места корзины (подмена MEZO_TRASH_CAPACITY_MB) → «отказ: не
     влезает в корзину», сосед убран, код 1
  ⑮ папка занята процессом (файл внутри открыт) → пробное переименование называет её
     занятой, остановка ВСЕЙ уборки на ней, её файлы и следующая папка на месте, код 1
  ⑯ жёсткая ссылка: файл 20 МиБ под двумя именами — на диске 20.0 МБ, по именам 40.0 МБ
     (замер, итог и строка --brief); заодно размер меньше 0,1 ГБ печатается в МБ, а не
     «0.02 ГБ» (замечание приёмки OPSSRE, записка #5451)
  ⑰ копия базы в КОРНЕ папки (10 суток) — посчитана в итоге и строке --brief, названа
     списком отдельно, этим инструментом не убирается
  ⑱ номер чата в базе не похож на номер чата («..\esc18») и scratchpad — ссылка на чужой
     каталог → код 2, ничего за пределами контура не тронуто
  ⑲ ссылки внутри папки: ссылка верхнего уровня → «отказ: ссылка на другое место» и на
     месте; подпапка со ссылкой внутри убрана, а цели обеих ссылок целы
  ⑳ --contour при базе, где role_sessions без transcript_id → код 2 «не проверено», а не
     «все чаты закрытые»
  ㉑ --apply при базе без backlog_events (ссылки не прочитать) → код 2; --apply с --db не
     живой базы контура → код 2; дерево не тронуто
  ㉒ проверка прихода в корзину (та же функция судит настоящую корзину): выросли и
     предметы, и место → пришла; не выросло число предметов или место → «мимо корзины»

  ДВЕ РАСКЛАДКИ ЧЕРНОВЫХ ПАПОК (карточка #807; случаи и ожидания поломок записаны
  2026-11-22 ~19:50 UTC, до первого прогона). Случаи ㉓ ㉔ ㉕ идут СО СВОИМ TEMP: корень
  MEZO_SCRATCH_ROOT инструменту не называется, TEMP/TMP/TMPDIR указывают в песочницу, и
  корень <TEMP>\claude он берёт сам — тем же путём, каким берёт его у живой роли.
  ㉓ только прежняя папка (каталог по пути контура) → найдена одна, названа «прежняя
     раскладка» с путём, слова «СУММА» нет; встречный — папка ЧУЖОГО номера чата в том же
     каталоге в замер не попала
  ㉔ только новая папка (каталог из 16 шестнадцатеричных знаков, каталога прежней раскладки
     нет вовсе) → найдена, названа «новая раскладка» с путём, строка --brief её меряет, а
     не пишет «папки нет»; встречный — папка чужого номера чата в том же каталоге не попала
  ㉕ обе папки → каждая названа своей строкой с путём, счёт подпапок и файлов корня — по
     обеим, итог — «СУММА по 2 папкам чата» (и в замере, и в строке --brief), размер итога
     равен сумме; встречный — папки чужого номера чата в ОБОИХ каталогах не засчитаны
  ㉖ --apply со словом владельца при обеих папках → «убрать» уехала в подменный каталог и
     из прежней, и из новой раскладки; папка чужого чата в том же каталоге на месте
  ㉗ --contour: чат живой роли и чат из истории адресов найдены в каталоге из 16 знаков
     (каталога прежней раскладки нет — это не отказ); чат, которого база не знает, в
     строки не попал и назван числом; каталог из 16 знаков без чатов контура не тронут
  ㉘ папка этого же чата в каталоге с ДРУГИМ именем → названа «раскладка инструменту
     неизвестна», не мерена, при --apply на месте
  ㉙ каталог из 16 знаков сам ссылка на другое место → назван, не мерен, цель ссылки при
     --apply цела (ссылку создать не вышло — «не проверено», без подделки)

  ПРИЗНАК ③ «ДЕРЖУ ДО» И УБОРКА ПО СВОДУ КОНТУРА (случаи и ожидания поломок записаны до первого
  прогона). ㉚–㉞ — один замер на одном дереве, решение по каждой подпапке своим случаем.
  ㉚ «держу до <дата> <час> UTC» с полным путём через «\» в ЗАКРЫТОЙ карточке → «оставить: срок
     объявлен» с карточкой (статус карточки срок не отменяет)
  ㉛ «держу до <дата>» без часа и «scratchpad/<имя>» в записке 9 суток назад → «оставить» с запиской
  ㉜ «держу до» с путём через «/» в памяти роли → «оставить» с разделом памяти
  ㉝ встречный: истёкший срок с путём подпапки → «убрать»
  ㉞ встречный: «держу до» без пути в строке (путь — строкой ниже) → «убрать»
  ㉟ --apply со словом при базе без памяти ролей (тексты «держу до» не прочитать) → код 2, причина
     названа, дерево не тронуто
  ㊱ свод несёт оба правила → --apply без слова: план (что убираю · что оставляю и почему) до
     переноса, строка итога после; «убрать» уехала, «оставить» на месте
  ㊲ в своде одно правило из двух → код 2, недостающее названо, дерево не тронуто
  ㊳ правило снято (status = revoked) → код 2, снятое названо со статусом, дерево не тронуто
  ㊴ свод не читается (нет таблицы rules) → код 2 «прочитать не удалось», дерево не тронуто

  КОРОТКАЯ РАСКЛАДКА <корень>\s\<12 цифр>\scratchpad — номера чата в пути нет (случаи и ожидания
  поломок записаны до первого прогона).
  ㊵ папки чата нет, а в каталоге s — только похожее (11, 13 знаков, буква, нет scratchpad) → прежние
     слова «папки нет — убирать нечего», ключ --folder не назван (замер и --brief)
  ㊶ рядом две короткие папки, без ключа → их число, где чат видит свой путь и готовая команда с
     --folder, слов «убирать нечего» нет, код 0 (замер и --brief); встречный: у роли есть папка по
     номеру чата → о коротких ни слова
  ㊷ --folder меряет названную папку и только её; тот же путь с хвостовой косой, с «/», в другом
     регистре и коротким именем Windows — та же папка; команда уборки в --brief повторяет ключ
  ㊸ --folder с --apply → «убрать» уехала в подменную корзину, свежая оставлена, соседняя короткая
     папка не тронута
  ㊹ отказ кодом 2 словами: путь вне корня (и через «..» из корня наружу), папка по номеру чата,
     подпапка короткой, папки нет, пустой ключ; с --contour — код 2; --brief — та же причина в одной
     строке, код 0; дерево не тронуто
  ㊺ ссылка на месте каталога s, каталога из 12 цифр или scratchpad → код 2, цель цела, в счёт
     коротких папок ссылка не идёт; ссылка, которой Python не узнал, — тоже отказ: и наружу корня, и к соседу внутри
  ㊻ папка по номеру чата и --folder → мерены обе, итог — «СУММА по 2 папкам чата» (замер и --brief)
  ㊼ --contour называет число коротких папок и не меряет их; встречный: нет их — строки нет

  ССЫЛКИ, ОБЩИЕ ФАЙЛЫ И ТОМА ДВУХ РАСКЛАДОК — замечания приёмщика к выпуску 22.11, третьему (случаи и ожидания
  поломок записаны до первого прогона). Номера в кружке кончаются на ㊿, дальше — буква.
  ㊽ каталог чата в каталоге из 16 знаков — ссылка на папку чужого чата в том же каталоге → код 2, папка не
     мерена и при --apply не тронута
  ㊾ один файл под именами в обеих раскладках (жёсткая ссылка) → место на диске посчитано один раз (итог замера
     и строка --brief)
  ㊿ папка чата не на том томе, что назван буквой диска в её пути → уборка не начата, код 2; встречный: все на
     своём томе — уборка идёт. Судит функции: второго тома у стенда нет, том подменён
  Ⓐ --contour называет каталог из 16 знаков, который сам ссылка, и не меряет его; цель цела
  Ⓑ ссылка внутри подпапки, которую пора убрать → в плане названы её путь и цель; встречный: ссылки нет — слов нет

НАРОЧНЫЕ ПОЛОМКИ (--break <имя>) — словарь BREAKS, ожидаемые провалы каждой записаны ДО
прогона в BREAK_FAILS; прогон с --break печатает ожидание до случаев и сверяет с фактом
после. Строка ИТОГ считает покрытие случаев поломками из того же словаря.

⛔ ЧЕГО ЭТА ПРИЁМКА НЕ ПОКРЫВАЕТ — названо, чтобы молчание не читалось как «проверено»:
  · настоящая корзина Windows (send2trash и PowerShell с SendToRecycleBin), чтение её
    вместимости и занятости, проверка сеанса без рабочего стола и политик NoRecycleFiles /
    RecycleBinSize — в опытах корзина запрещена; путь проверен подменой MEZO_TRASH_DIR /
    MEZO_TRASH_CAPACITY_MB, а суждение о приходе — случаем ㉒ на той же функции;
  · отказ MEZO_TRASH_DIR при настоящем корне %TEMP%\claude — испытать его значило бы
    позвать --apply на настоящем корне, а это запрещено;
  · «отказ: нет доступа» — сделать папку недоступной без правки прав Windows нельзя,
    а права в опытах не трогаем;
  · чужая короткая папка, названная ключом --folder: по пути её от своей не отличить, инструмент верит
    названному пути и говорит об этом строкой;
  · подпапка, ставшая отказом между замером и уборкой (одна уборка — один процесс, вклиниться
    между ними снаружи нельзя без гонки);
  · «переименование, НЕ shutil.move» в подменной корзине: с пробным переименованием любое
    условие, при котором не прошёл бы перенос, раньше не даёт пройти пробе (открытый файл),
    а гонка между пробой и переносом не воспроизводится;
  · скорость --brief на настоящей папке роли (у песочницы дерево крошечное) и время
    --contour по всему контуру — меряются замером на живых папках, не здесь.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_stand  # noqa: E402

CASES = DIFFER = GREENS = 0
RUN_IDS = []      # номера прогнанных случаев по порядку (первое слово заголовка)
FAILED = []       # номера провалившихся — для сверки с заранее названным ожиданием поломки
SKIPPED = []      # номера, которые мерить не удалось («не проверено»)
SANDBOX: Path | None = None
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
DAY = 86400
MIB = 1024 * 1024


def case(title, verdict, detail, differ=True):
    global CASES, DIFFER, GREENS
    CASES += 1
    DIFFER += bool(differ)
    GREENS += bool(verdict)
    number = title.split()[0]
    RUN_IDS.append(number)
    if not verdict:
        FAILED.append(number)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def unmeasured(title, reason):
    SKIPPED.append(title.split()[0])
    print(f"⚪ {title}")
    print(f"   не проверено: {reason}")


# 🧪 НАРОЧНЫЕ ПОЛОМКИ в КОПИИ инструмента. Искомое место обязано встретиться ровно один раз,
# иначе прогон отказывает кодом 2 «поломка не легла» — поправить приёмку, а не инструмент.
BREAKS = {
    "measure-changes-tree": (
        '"?mode=ro&immutable=1"',
        '"?mode=ro"',
        "«замер меняет дерево»: копия базы открывается одним mode=ro, без immutable=1 — у копии "
        "в режиме WAL рядом остаются -shm/-wal и сдвигается час правки каталога"),
    "copy-age-ignored": (
        "for m in scan.copies.values() if now - m > OLD_COPY_DAYS * 86400)",
        "for m in scan.copies.values() if now - m > OLD_COPY_DAYS * 86400 * 1000)",
        "возраст копии базы не мерится: старых копий не бывает никогда"),
    "copy-age-9": (
        "OLD_COPY_DAYS = 7 ",
        "OLD_COPY_DAYS = 9 ",
        "копия базы старая только с 9 суток вместо 7"),
    "threshold-200": (
        "THRESHOLD_GB = 2.0 ",
        "THRESHOLD_GB = 200.0 ",
        "порог «пора убрать» 200 ГБ вместо 2"),
    # 🩹 ссылки читает теперь общий код (mezo_stand.reference_texts): поломки card-ref-unread,
    # open-cards-narrow и note-ref-unread ложатся в КОПИЮ mezo_stand.py рядом с копией инструмента
    # (BREAK_TARGET ниже), ожидания прежние
    "card-ref-unread": (
        '"FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id "',
        '"FROM backlog_events e JOIN backlog b ON 0 AND b.id = e.backlog_id "',
        "«ссылка карточки не читается»: комментарии открытых карточек не смотрятся"),
    "ref-live-forms": (
        "            window = text[m.end(): m.end() + REF_WINDOW]",
        r'            window = (re.match(r"[\\/]+[\w.\-]*", text[m.end():]) or re.match("", "")).group(0)',
        "ссылкой считается только «scratchpad/<имя>» вплотную — живые формы «scratchpad <имя>/» "
        "и «scratchpad <РОЛЬ> <имя>/» не видны"),
    "open-cards-narrow": (
        "    open_cards = f\"status NOT IN ({', '.join(repr(s) for s in SIGN_CLOSED_STATUSES)})\"",
        "    open_cards = \"status IN ('open', 'in_progress')\"",
        "открытыми считаются только open и in_progress (blocked/in_review/awaiting_word — закрыты)"),
    "fresh-not-kept": (
        "    if now - scan.last_edit < FRESH_SECONDS:",
        "    if False and now - scan.last_edit < FRESH_SECONDS:",
        "«свежая правка не бережётся»: правка за последний час ничего не оставляет"),
    "fresh-15min": (
        "FRESH_SECONDS = 3600 ",
        "FRESH_SECONDS = 900 ",
        "свежесть 15 минут вместо часа"),
    "mtime-top-only": (
        "            if mtime > scan.last_edit:",
        "            if False and mtime > scan.last_edit:",
        "час правки — только у самой подпапки, правки в глубине не видны"),
    "dirent-mtime": (
        "            mtime = st.st_mtime",
        "            mtime = dst.st_mtime",
        "час правки из записи каталога: дописывание в открытый файл не видно"),
    "long-path-not-refused": (
        "    if scan.longest >= LONG_PATH:\n        return REFUSE",
        "    if False and scan.longest >= LONG_PATH:\n        return REFUSE",
        "«длинный путь не отказывает»: папка с путём от 260 знаков идёт в уборку"),
    "long-path-300": (
        "LONG_PATH = 260 ",
        "LONG_PATH = 300 ",
        "предел длины пути поднят до 300"),
    "long-path-gt": (
        "    if scan.longest >= LONG_PATH:\n        return REFUSE",
        "    if scan.longest > LONG_PATH:\n        return REFUSE",
        "отказ только с 261 знака: путь ровно 260 знаков идёт в уборку"),
    "utf16-ignored": (
        '    return len(s.encode("utf-16-le", "surrogatepass")) // 2',
        "    return len(s)",
        "длина пути в знаках Python, а не UTF-16: эмодзи считается за один знак"),
    # 🩹 без слова уборку теперь разрешает или запрещает свод контура: поломка снимает порог целиком
    "apply-without-word": (
        "    if args.apply and not word:",
        "    if False:",
        "«--apply без слова владельца проходит» при любом своде контура"),
    "owner-word-no-time": (
        "    if not OWNER_WORD_TIME.search(word):",
        "    if False:",
        "слово владельца без часа UTC проходит"),
    "trash-skipped": (
        "        os.rename(src, dest)",
        "        pass  # ПОЛОМКА: перенос не делается",
        "перенос в подменную корзину не делается (проверка после переноса это называет "
        "отказом среды и останавливает уборку)"),
    "foreign-role": (
        "            if foreign is not None:",
        "            if False and foreign is not None:",
        "«чужая роль проходит»: --apply не сверяет --role ни с MEZO_ROLE, ни с номером чата"),
    "unknown-chat-proceeds": (
        "            if not env_role and not session_role:",
        "            if False:",
        "--apply при неузнанной своей роли проходит: --role любой роли без MEZO_ROLE и номера чата"),
    "copy-by-name": (
        "    if size < MIN_DB_SIZE or size % DB_PAGE_MIN:",
        '    return Path(path).name.lower() == "mezosync.db"\n'
        "    if size < MIN_DB_SIZE or size % DB_PAGE_MIN:",
        "«копия базы по имени файла»: копией считается файл с именем mezosync.db"),
    "header-only": (
        "    return has_messages_table(path)",
        "    return True",
        "копия базы по одному заголовку SQLite, без таблицы messages"),
    "brief-multiline": (
        '    return mark + " " + " · ".join(parts)',
        '    return mark + " " + "\\n".join(parts)',
        "--brief печатает части строки отдельными строками"),
    "closed-chat-claimed": (
        '        owner = f"роль {role} (живой чат)" if role else CLOSED_CHAT',
        '        owner = f"роль {role or \'COORD\'} (живой чат)"',
        "сводка контура приписывает папку закрытого чата роли"),
    "note-ref-unread": (
        "\"SELECT id, body_md FROM messages WHERE timestamp >= datetime(?, 'unixepoch', ?)\"",
        "\"SELECT id, body_md FROM messages WHERE 0 AND timestamp >= datetime(?, 'unixepoch', ?)\"",
        "записки за 7 суток не смотрятся"),
    "prefix-match": (
        '                for cand in {token, token.rstrip(".")}:',
        "                for cand in [p for p in plain if token.startswith(p)]:",
        "имя подпапки сверяется приставкой, а не целиком"),
    "note-window-2": (
        "NOTE_WINDOW_DAYS = 7 ",
        "NOTE_WINDOW_DAYS = 2 ",
        "записки берегут только 2 суток вместо 7"),
    "session-role-unknown": (
        "    session_role = by_tid.get(session) if session else None",
        "    session_role = None",
        "номер живого чата не узнаёт роль"),
    "capacity-unchecked": (
        "        if room is not None and again.size * TRASH_MARGIN > room:",
        "        if False and room is not None and again.size * TRASH_MARGIN > room:",
        "свободное место корзины не сверяется"),
    "env-stop-continues": (
        "            stopped = (r, str(e))\n            break",
        "            stopped = (r, str(e))\n            continue",
        "отказ среды не останавливает уборку — следующие папки уезжают"),
    "busy-not-probed": (
        "            busy = busy_words(r.path)",
        "            busy = None",
        "занятость папки не проверяется пробным переименованием до переноса"),
    "hardlinks-twice": (
        "    if st.st_nlink > 1:",
        "    if False and st.st_nlink > 1:",
        "жёсткая ссылка считается по каждому имени: место на диске завышено"),
    "small-size-in-gb": (
        "    if size < GB // 10:",
        "    if False and size < GB // 10:",
        "размер меньше 0,1 ГБ печатается в ГБ («0.02 ГБ» — читается как «пусто»)"),
    "root-copies-dropped": (
        "+ old_copies(root_files, now)",
        "+ 0",
        "копии базы в корне папки не входят в итог"),
    # 🩹 22.11.2026 (карточка #807): папка теперь ищется по номеру чата в нескольких каталогах,
    # и прежняя подмена («вернуть путь сразу») под новый поиск не ложится. Поломка снимает
    # сверку вида номера; вторая сверка — «внутри своего каталога» — отказывает другими
    # словами, и случай ⑱ это различает.
    "folder-unchecked": (
        "    if not UUID_RE.fullmatch(tid):",
        "    if False:",
        "номер чата из базы не сверяется с видом номера"),
    "links-followed": (
        '        return entry.is_symlink() or bool(getattr(entry, "is_junction", lambda: False)())',
        "        return False",
        "ссылки (junction/symlink) внутри папки проходятся как каталоги"),
    "contour-roles-silent": (
        '    if roles_err:\n        print(f"⚪ не проверено',
        '    if False:\n        print(f"⚪ не проверено',
        "роли не прочитались — сводка всё равно печатается, и все чаты в ней «закрытые»"),
    "ref-errors-apply-proceeds": (
        '        if args.apply:\n            print("⛔ без ссылок',
        '        if False:\n            print("⛔ без ссылок',
        "ссылки не прочитались — уборка всё равно идёт"),
    "apply-any-db": (
        "    if args.apply and args.db and not same_path(Path(args.db), live_db):",
        "    if False:",
        "--apply с любой базой (--db), а не только с живой базой контура"),
    "arrival-unchecked": (
        "    items0, size0 = before",
        "    return None\n    items0, size0 = before",
        "приход в корзину не проверяется: «мимо корзины» не замечается"),
    # ── две раскладки (карточка #807) ──
    "old-layout-only": (
        "        known = is_old or bool(HEX16_RE.fullmatch(name))",
        "        known = is_old",
        "«искать только по прежнему имени каталога»: папка в каталоге из 16 знаков не находится"),
    "new-chat-link-followed": (
        "            if is_link_path(p):",
        "            if is_old and is_link_path(p):",
        "«проверка ссылки только для прежней раскладки»: каталог чата в каталоге из 16 знаков может быть ссылкой"),
    "merged-names-twice": (
        "        total.multi.update(s.multi)",
        "        total.multi.update({(id(s), key): size for key, size in s.multi.items()})",
        "файл с именами в двух папках чата считается по разу в каждой"),
    "volume-unchecked": (
        "    if away:",
        "    if False:",
        "«отказ снят»: папка чата не на своём томе уборку не останавливает"),
    "contour-link-top-silent": (
        "            linked_tops.append(top_name)",
        "            pass",
        "каталог из 16 знаков, который сам ссылка, сводка контура пропускает молча"),
    "measure-first-only": (
        "    measured = [(f, *measure_folder(f.folder, index, now, sources)) for f in found]",
        "    measured = [(f, *measure_folder(f.folder, index, now, sources)) for f in found[:1]]",
        "меряется только первая из найденных папок чата: итог — не сумма"),
    "contour-new-layout-blind": (
        "        if not HEX16_RE.fullmatch(top_name):",
        "        if True:",
        "сводка контура не смотрит каталоги из 16 знаков"),
    "unknown-layout-silent": (
        "            if folder.is_dir():\n                skipped.append(",
        "            if False:\n                skipped.append(",
        "папка чата в каталоге неизвестной раскладки или в каталоге-ссылке не называется"),
    "link-top-followed": (
        "        if not known or (link and not is_old):",
        "        if not known:",
        "каталог из 16 знаков, сам ссылка на другое место, меряется и убирается как обычный"),
    "sum-claimed-for-one": (
        '    if len(found) > 1:\n        print(f"   итог — СУММА по',
        '    if True:\n        print(f"   итог — СУММА по',
        "слово «СУММА» печатается и при единственной папке: читается так, будто их несколько"),
    # ── признак ③ «держу до» (общий код mezo_stand.py) ──
    "hold-cards-unread": (
        'blocked_reason FROM backlog"):',
        'blocked_reason FROM backlog WHERE 0"):',
        "«держу до» в карточках не ищется"),
    "hold-notes-unread": (
        '    for table in ("messages", "messages_archive", "messages_history"):',
        '    for table in ("messages_archive", "messages_history"):',
        "«держу до» в записках живой ленты не ищется (только в архиве и истории записок)"),
    "hold-memory-skipped": (
        '        if holds_only and not _HOLD_WORDS.search(body or ""):',
        "        if holds_only:",
        "«держу до» в памяти ролей не ищется"),
    "expiry-ignored": (
        "        if end is not None and moment < end:",
        "        if end is not None:",
        "истёкший срок «держу до» всё ещё держит"),
    "hold-any-line": (
        "if not _HOLD_WORDS.search(line) or not _spelled_in(_normalized(line), spellings):",
        "if not _HOLD_WORDS.search(line) or not _spelled_in(_normalized(text), spellings):",
        "«держу до» держит каталог, названный в ЛЮБОЙ строке текста, а не в своей"),
    "hold-errors-silent": (
        '        errors.extend(f"«держу до»: {x}" for x in e.errors)',
        "        pass",
        "тексты «держу до» не прочитались — уборка этого не замечает"),
    # ── уборка без слова владельца по своду контура ──
    "no-word-always-refused": (
        "    if not allowed:",
        "    if True:",
        "без слова уборка запрещена всегда, даже где свод несёт оба правила"),
    "plan-silent": (
        "    print_plan(reports, trash)",
        "    pass",
        "план уборки до переноса не печатается"),
    "rules-any-one": (
        "    if absent or retired:",
        "    if len(absent) == len(keys) or retired:",
        "хватает одного правила уборки из двух"),
    "rules-status-ignored": (
        '[f"{k} (status={status[k] or \'пусто\'})" for k in keys if k in status and status[k] != "active"]',
        '[f"{k} (status={status[k] or \'пусто\'})" for k in keys if False]',
        "снятое правило (status не active) считается действующим"),
    "rules-none-as-true": (
        '        return None, f"таблица rules не читается: {e}"',
        '        return True, f"таблица rules не читается: {e}"',
        "свод не прочитался — считается, что правила есть"),
    # ── короткая раскладка: номера чата в пути нет ──
    "short-layout-unrecognized": (
        'SHORT_NAME_RE = re.compile(r"[0-9]{12}")',
        'SHORT_NAME_RE = re.compile(r"[0-9]{99}")',
        "короткая раскладка не узнаётся"),
    "short-silent": (
        "    if not count:",
        "    if True:",
        "короткие папки рядом лежат, а в ответе снова «убирать нечего»"),
    "short-lookalikes-counted": (
        "             if not link and SHORT_NAME_RE.fullmatch(name)]",
        "             if not link]",
        "короткой папкой считается любой каталог внутри s, а не только имя из 12 цифр"),
    "foreign-path-accepted": (
        "    tail = below_root(path, root)",
        "    root, tail = path.parents[2], path.parts[-3:]",
        "ключ --folder принимает папку вне корня черновых папок"),
    "named-link-accepted": (
        "        if is_link_path(part):",
        "        if False:",
        "ссылка в пути, названном ключом --folder, не замечается"),
    "named-escape-unchecked": (
        "    if os.path.normcase(real) != os.path.normcase(named):",
        "    if False:",
        "куда названная папка ведёт на деле, не сверяется"),
    "named-escape-inside-root": (
        "    if os.path.normcase(real) != os.path.normcase(named):",
        "    if not real.is_relative_to(root.resolve()):",
        "неузнанная ссылка в соседнюю папку того же корня проходит: сверяется «внутри корня», а не «ровно эта папка»"),
    "named-dropped": (
        "    return [*found, folder], skipped, None",
        "    return found, skipped, None",
        "названная папка в замер и уборку не входит"),
    "named-only": (
        "    return [*found, folder], skipped, None",
        "    return [folder], skipped, None",
        "с ключом --folder папка по номеру чата перестаёт меряться"),
    "hint-drops-folder": (
        "--role {role}{folder_arg(found)}",
        "--role {role}",
        "команда уборки в --brief не повторяет --folder: следующий вызов папку не увидит"),
    "contour-short-silent": (
        "    if short_count:",
        "    if False:",
        "сводка контура молчит о коротких папках"),
    "inner-link-silent": (
        "    if not links:",
        "    if True:",
        "ссылка внутри подпапки не названа: план говорит «убрать» и молчит о ней"),
}

# В какой файл копии ложится поломка: по умолчанию — в копию инструмента; поломки общего кода
# (признаки и правила уборки) — в копию mezo_stand.py, которую copy_tool кладёт рядом.
BREAK_TARGET = {name: "mezo_stand.py" for name in (
    "card-ref-unread", "open-cards-narrow", "note-ref-unread",
    "hold-cards-unread", "hold-notes-unread", "hold-memory-skipped", "expiry-ignored", "hold-any-line",
    "rules-any-one", "rules-status-ignored", "rules-none-as-true")}

# 📋 СПИСОК ПРОВАЛОВ КАЖДОЙ ПОЛОМКИ — ЗАПИСАН ДО ПРОГОНА (2026-10-03 ~00:20 UTC, до первого
# прогона этой редакции). Расхождение с прогоном не исправляется молча: запись остаётся,
# а рядом пишется, что дал прогон и почему.
BREAK_FAILS = {
    "measure-changes-tree": "①",
    "copy-age-ignored": "②⑰",
    "copy-age-9": "②",
    "threshold-200": "②",
    "card-ref-unread": "③",
    "ref-live-forms": "③",
    "open-cards-narrow": "③",
    "fresh-not-kept": "④⑦㊱㊸",
    "fresh-15min": "④",
    "mtime-top-only": "④",
    "dirent-mtime": "④",
    "long-path-not-refused": "⑤",
    "long-path-300": "⑤",
    "long-path-gt": "⑤",
    "utf16-ignored": "⑤",
    "apply-without-word": "⑥㊲㊳㊴",
    "owner-word-no-time": "⑥",
    "trash-skipped": "⑤⑦⑧⑭⑲㉖㊱㊸",
    "foreign-role": "⑧⑬",
    "unknown-chat-proceeds": "⑧",
    "copy-by-name": "①②⑨⑰",
    "header-only": "⑨",
    "brief-multiline": "⑩",
    "closed-chat-claimed": "⑪㉗",
    "note-ref-unread": "⑫",
    "prefix-match": "⑫",
    "note-window-2": "⑫",
    "session-role-unknown": "⑬",
    "capacity-unchecked": "⑭",
    "env-stop-continues": "⑮",
    "busy-not-probed": "⑮",
    "hardlinks-twice": "⑯㊾",
    "small-size-in-gb": "⑯㉕㊻㊾",
    "root-copies-dropped": "⑰",
    "folder-unchecked": "⑱",
    "links-followed": "⑲Ⓑ",
    "contour-roles-silent": "⑳",
    "ref-errors-apply-proceeds": "㉑㉟",
    "apply-any-db": "㉑",
    "arrival-unchecked": "㉒",
    # 📋 22.11.2026 ~19:50 UTC, ДО первого прогона случаев ㉓–㉙ (карточка #807). Три прежние
    # записи выше дополнены тем же ходом и тоже до прогона: «trash-skipped» + ㉖ (перенос по
    # двум раскладкам — тот же перенос), «closed-chat-claimed» + ㉗ (закрытый чат в каталоге
    # из 16 знаков), «small-size-in-gb» + ㉕ (сумма сверяется по размеру в МБ).
    # «old-layout-only» — поломка из критерия карточки: роняет «только новую» (㉔) и «обе»
    # (㉕); ㉖ — то же дерево «обе», только с переносом, поэтому падает вместе с ними.
    "old-layout-only": "㉔㉕㉖㊽㊾",
    "measure-first-only": "㉕㉖㊻㊾",
    "contour-new-layout-blind": "㉗Ⓐ",
    "unknown-layout-silent": "㉘㉙",
    "link-top-followed": "㉙",
    # записана 22.11.2026 ~19:51 UTC, после первого чистого прогона (он показал, что ㉓ не
    # покрыт ни одной поломкой) и ДО первого прогона с поломками
    "sum-claimed-for-one": "㉓㉔",
    # 📋 Признаки «нужна» общим кодом и уборка без слова по своду контура — записано ДО первого
    # прогона случаев ㉚–㊴. Прежние записи дополнены тем же ходом, тоже до прогона:
    # «apply-without-word» — порог снят целиком, проходят и контуры без правил (⑥ ㊲ ㊳ ㊴);
    # «ref-errors-apply-proceeds» + ㉟ (нечитаемые «держу до» — те же ссылки);
    # «trash-skipped» + ㊱ (перенос при уборке без слова — тот же перенос);
    # «fresh-not-kept» + ㊱ (в ㊱ «оставить» держит свежая правка).
    "hold-cards-unread": "㉚",
    "hold-notes-unread": "㉛",
    "hold-memory-skipped": "㉜",
    "expiry-ignored": "㉝",
    "hold-any-line": "㉞",
    "hold-errors-silent": "㉟",
    "no-word-always-refused": "㊱",
    # первый прогон этой поломки дал ⑦ ㊱: основание (слово владельца) печаталось внутри плана, и без
    # плана ⑦ не видел слова. Основание вынесено из плана в инструменте; запись прежняя
    "plan-silent": "㊱",
    "rules-any-one": "㊲",
    "rules-status-ignored": "㊳",
    "rules-none-as-true": "㊴",
    # 📋 Короткая раскладка — записано ДО первого прогона случаев ㊵–㊼. Прежние записи дополнены тем же ходом:
    # «fresh-not-kept» и «trash-skipped» + ㊸, «small-size-in-gb» и «measure-first-only» + ㊻.
    # «short-layout-unrecognized» не роняет только ㊵: там коротких папок и нет.
    "short-layout-unrecognized": "㊶㊷㊸㊹㊺㊻㊼",
    "short-silent": "㊶",
    "short-lookalikes-counted": "㊵",
    "foreign-path-accepted": "㊹",
    "named-link-accepted": "㊺",
    "named-escape-unchecked": "㊺",
    "named-escape-inside-root": "㊺",
    "named-dropped": "㊷㊸㊻",
    "named-only": "㊻",
    "hint-drops-folder": "㊷",
    "contour-short-silent": "㊼",
    # 📋 Ссылки, общие файлы и тома двух раскладок — записано 25.12.2026 ~01:15 UTC, ДО первого прогона случаев ㊽–Ⓐ.
    # Прежние записи дополнены тем же ходом: «contour-new-layout-blind» + Ⓐ (сводка не смотрит каталоги из 16 знаков
    # вовсе), «old-layout-only» + ㊽ ㊾ и «measure-first-only» + ㊾ (новой папки в замере нет), «small-size-in-gb» + ㊾
    # (размер сверяется в МБ).
    "new-chat-link-followed": "㊽",
    "merged-names-twice": "㊾",
    "volume-unchecked": "㊿",
    "contour-link-top-silent": "Ⓐ",
    # 📋 Ссылка внутри подпапки — записано 25.12.2026 ~03:05 UTC, ДО первого прогона случая Ⓑ. Прогон добавил Ⓑ к
    # «links-followed»: обход, идущий по ссылке, её не называет.
    "inner-link-silent": "Ⓑ",
}


# ═══ ДЕРЕВЬЯ ════════════════════════════════════════════════════════════════════════════

def contour_dir_name(container: Path) -> str:
    """То же правило, что у инструмента: каждый знак, кроме латинских букв и цифр, — «-».
    Повторено здесь нарочно: приёмка строит дерево ПО ПРАВИЛУ, а не по ответу инструмента."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(container))


def u16(s: str) -> int:
    """Длина в знаках UTF-16 — по правилу Windows, а не по ответу инструмента."""
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def age(path: Path, seconds_ago: float) -> None:
    """Час правки всего дерева — снизу вверх, чтобы правка ребёнка не сдвинула родителя.
    ⚠️ os.walk проходит junction — звать ДО того, как в дереве появятся ссылки."""
    t = time.time() - seconds_ago
    for dirpath, _dirnames, filenames in os.walk(path, topdown=False):
        for n in filenames:
            os.utime(os.path.join(dirpath, n), (t, t))
        os.utime(dirpath, (t, t))


def touch(path: Path, seconds_ago: float) -> None:
    t = time.time() - seconds_ago
    os.utime(path, (t, t))


def folder(scratch: Path, name: str, seconds_ago: float = 2 * DAY, size: int = 4096) -> Path:
    d = scratch / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "data.bin").write_bytes(b"\0" * size)
    age(d, seconds_ago)
    return d


def path_of_length(top: Path, total: int, tail: str = "") -> Path:
    """Путь файла под top длиной ровно total знаков UTF-16 (каталоги по ≤ 100 знаков);
    tail — конец имени файла (например, эмодзи)."""
    cur = top
    while True:
        rest = total - u16(str(cur)) - 1
        if rest <= 120:
            break
        cur = cur / ("d" * min(100, rest - 20))
    if rest - u16(tail) < 1:
        raise OSError(f"корень песочницы слишком длинный для пути в {total} знаков")
    return cur / ("f" * (rest - u16(tail)) + tail)


def make_db(path: Path, with_messages: bool = True, wal: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    if wal:
        con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, body_md TEXT)" if with_messages
                else "CREATE TABLE notes (id INTEGER PRIMARY KEY)")
    con.commit()
    con.close()


def bring_wal_db(path: Path) -> None:
    """База в режиме WAL, внесённая готовым файлом: собрана в стороне и скопирована. Собирать её на месте нельзя: час
    правки каталога, где закрыли такую базу, Windows сдвигает ещё через 1,5–7 с (замер 25.12.2026), то есть между двумя
    отпечатками, и замер выглядел бы виновным."""
    side = SANDBOX / "made-aside" / path.name
    make_db(side, wal=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(side, path)


def tiny_contour_db(path: Path, role: str, tid: str, with_tid: bool = True,
                    with_events: bool = True, with_phoenix: bool = False) -> None:
    """Маленькая база контура с НАРОЧНОЙ нехваткой: без колонки transcript_id, без таблицы
    backlog_events, без памяти ролей (phoenix — по умолчанию её нет) и всегда без свода правил
    (rules). Предмет случаев ⑳ ㉑ ㉟ ㊴ — именно нехватка, а не содержимое."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    if with_tid:
        con.execute("CREATE TABLE role_sessions (role TEXT PRIMARY KEY, address TEXT, transcript_id TEXT)")
        con.execute("INSERT INTO role_sessions VALUES (?, 'acc', ?)", (role, tid))
    else:
        con.execute("CREATE TABLE role_sessions (role TEXT PRIMARY KEY, address TEXT)")
        con.execute("INSERT INTO role_sessions VALUES (?, 'acc')", (role,))
    con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, title TEXT, body_md TEXT, "
                "done_when TEXT, blocked_reason TEXT, status TEXT)")
    if with_events:
        con.execute("CREATE TABLE backlog_events (id INTEGER PRIMARY KEY, backlog_id INTEGER, body_md TEXT)")
    con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, timestamp TEXT, body_md TEXT)")
    if with_phoenix:
        con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, body TEXT, PRIMARY KEY (role, section))")
    con.commit()
    con.close()


CLEANUP_KEYS = ("stand-lives-while-needed", "own-scratch-folders")   # правила уборки без слова — имена из пакета


def set_cleanup_rules(db: Path, active=(), revoked=()) -> None:
    """Свод копии базы: правила уборки CLEANUP_KEYS сначала убираются, затем заводятся заново —
    active со status 'active', revoked — снятыми (со всеми обстоятельствами, как велит схема)."""
    con = sqlite3.connect(str(db))
    con.execute(f"DELETE FROM rules WHERE rule_key IN ({', '.join('?' * len(CLEANUP_KEYS))})", CLEANUP_KEYS)
    for key in active:
        con.execute("INSERT INTO rules (rule_key, body, status) VALUES (?, ?, 'active')",
                    (key, f"приёмка: правило {key}"))
    for key in revoked:
        con.execute("INSERT INTO rules (rule_key, body, status, revoked_at, revoked_by, revoked_reason) "
                    "VALUES (?, ?, 'revoked', datetime('now'), 'ACCSCR', 'приёмка: снято')",
                    (key, f"приёмка: правило {key}"))
    con.commit()
    con.close()


def make_junction(target: Path, link: Path) -> None:
    import _winapi
    target.mkdir(parents=True, exist_ok=True)
    link.parent.mkdir(parents=True, exist_ok=True)
    _winapi.CreateJunction(str(target), str(link))


def unlink_junctions(root: Path) -> int:
    """Снять все ссылки-junction в песочнице (только саму ссылку, не цель) — до её уборки."""
    removed = 0
    stack = [str(root)]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_junction() or e.is_symlink():
                    os.rmdir(e.path)
                    removed += 1
                elif e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
            except OSError:
                pass
    return removed


def fingerprint(root: Path) -> list:
    """Отпечаток дерева: относительный путь · размер файла · час правки (и у каталогов)."""
    rows = []
    for dirpath, _dirnames, filenames in os.walk(root):
        rows.append((os.path.relpath(dirpath, root), -1, os.stat(dirpath).st_mtime_ns))
        for n in filenames:
            p = os.path.join(dirpath, n)
            st = os.stat(p)
            rows.append((os.path.relpath(p, root), st.st_size, st.st_mtime_ns))
    return sorted(rows)


def fp_diff(a, b) -> str:
    sa, sb = set(a), set(b)
    gone = sorted({r[0] for r in sa - sb})
    new = sorted({r[0] for r in sb - sa})
    return f"изменились/пропали: {gone[:3]} · появились/изменились: {new[:3]}"


def inside(path, base) -> bool:
    try:
        Path(path).resolve().relative_to(Path(base).resolve())
        return True
    except ValueError:
        return False


def run_tool(tool: Path, stand: Path, scr_root: Path, trash: Path, *args,
             role=None, session=None, extra=None, own_temp=None):
    """Позвать КОПИЮ инструмента со средой стенда. MEZO_TRASH_DIR ставится ВСЕГДА — даже
    там, где ждём отказа: под нарочной поломкой отказ может не случиться, и тогда уборка
    обязана уехать в подменный каталог, а не в корзину Windows.

    own_temp — СВОЙ TEMP вместо подставного корня: MEZO_SCRATCH_ROOT инструменту не
    называется, а TEMP/TMP/TMPDIR указывают в песочницу, и корень <TEMP>\\claude он берёт
    сам. Только для замера: подмену корзины инструмент принимает лишь с MEZO_SCRATCH_ROOT."""
    env = mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8",
                               MEZO_SCRATCH_ROOT=str(scr_root), MEZO_TRASH_DIR=str(trash))
    for name in ("MEZO_ROLE", SESSION_ENV, "MEZO_SCRATCH_THRESHOLD_GB", "MEZO_TRASH_CAPACITY_MB"):
        env.pop(name, None)
    if role:
        env["MEZO_ROLE"] = role
    if session:
        env[SESSION_ENV] = session
    if extra:
        env.update(extra)
    checked = ["MEZO_SCRATCH_ROOT", "MEZO_TRASH_DIR", "MEZO_CONTAINER"]
    if own_temp is not None:
        env.pop("MEZO_SCRATCH_ROOT", None)
        Path(own_temp).mkdir(parents=True, exist_ok=True)
        for name in ("TEMP", "TMP", "TMPDIR"):
            env[name] = str(own_temp)
        checked = ["TEMP", "TMP", "TMPDIR", "MEZO_TRASH_DIR", "MEZO_CONTAINER"]
    for what in checked:
        if not inside(env[what], SANDBOX):
            raise SystemExit(f"⛔ НЕ ПРОВЕРЕНО: {what}={env[what]} вне песочницы {SANDBOX} — "
                             f"инструмент не позван")
    t0 = time.monotonic()
    r = subprocess.run([sys.executable, "-B", str(tool), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=600)
    return r.returncode, (r.stdout or "") + (r.stderr or ""), time.monotonic() - t0


SUB_RE = re.compile(r"копий базы: (\d+) \(старше \d+ суток: (\d+)\) · (.*)$")


def sub_line(output: str, name: str) -> str:
    return next((line for line in output.splitlines() if f"📁 {name} ·" in line), "")


def decision(output: str, name: str) -> str:
    m = SUB_RE.search(sub_line(output, name))
    return m.group(3) if m else "(строки нет)"


def copies(output: str, name: str):
    m = SUB_RE.search(sub_line(output, name))
    return (int(m.group(1)), int(m.group(2))) if m else None


def itog_old(output: str):
    m = re.search(r"ИТОГ: всего .* · к уборке .* · копий базы старше \d+ суток: (\d+)", output)
    return int(m.group(1)) if m else None


def lines_of(output: str) -> list:
    return [line for line in output.splitlines() if line.strip()]


def refused_named(output: str, name: str, words: str) -> bool:
    tail = output.split("ИТОГ УБОРКИ", 1)[-1]
    return any(name in line and ("ГБ" in line or "МБ" in line) and words in line
               for line in tail.splitlines())


# ═══ ПРОГОН ═════════════════════════════════════════════════════════════════════════════

def main() -> int:
    global SANDBOX
    ap = argparse.ArgumentParser()
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="нарочная поломка: чем испортить КОПИЮ инструмента перед прогоном")
    a = ap.parse_args()
    break_name = a.break_name

    live_tool = Path(__file__).resolve().parent / "scratch-folders.py"
    if not live_tool.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛСЯ: инструмента нет: {live_tool}")
        return 2

    sandbox = mezo_stand.new("bite-scratch-")
    try:
        SANDBOX = sandbox.resolve()
        stand = SANDBOX / "ctr"
        (stand / ".mezosync").mkdir(parents=True)
        db = mezo_stand.snapshot_db(mezo_paths.live_db(__file__), stand / ".mezosync" / "mezosync.db")
        tool = mezo_stand.copy_tool(live_tool, SANDBOX / "tool")
        if break_name:
            before_text, after_text, expectation = BREAKS[break_name]
            target = tool.parent / BREAK_TARGET.get(break_name, tool.name)
            text = target.read_text(encoding="utf-8")
            if text.count(before_text) != 1:
                print(f"⛔ НЕ ПРОВЕРЕНО: поломка «{break_name}» НЕ ЛЕГЛА — искомое место встречается "
                      f"{text.count(before_text)} раз в копии {target.name}; поправь приёмку, а не инструмент")
                return 2
            # байтами, а не текстом: запись текстом на Windows сменила бы окончания строк копии
            target.write_bytes(text.replace(before_text, after_text).encode("utf-8"))
            print(f"🧪 НАРОЧНАЯ ПОЛОМКА «{break_name}» (в копии {target.name}): {expectation}")
            print(f"   ждём провала РОВНО: {' '.join(BREAK_FAILS[break_name])} "
                  f"(записано в BREAK_FAILS до прогона)\n")

        token = uuid.uuid4().hex[:6]
        role, other, notid, nofolder = "ACCSCR", "ACCOTHER", "ACCNOTID", "ACCNOFLD"
        esc, jn = "ACCESC", "ACCJN"
        tid = f"{token}aa-1111-4222-8333-000000000001"
        tid_other = f"{token}aa-1111-4222-8333-000000000002"
        tid_closed = f"{token}aa-1111-4222-8333-000000000003"
        tid_nofolder = f"{token}aa-1111-4222-8333-000000000004"
        tid_jn = f"{token}aa-1111-4222-8333-000000000005"
        tid_esc = "..\\esc18"
        contour = contour_dir_name(stand)
        word = "«убери черновики» 2026-10-03 00:00 UTC (приёмка)"

        def n(suffix):
            return f"z{token}-{suffix}"

        def root(tag):
            return SANDBOX / f"s{tag}"

        def trash(tag):
            return SANDBOX / f"t{tag}"

        def scratch(tag, chat=tid, cont=contour):
            return root(tag) / cont / chat / "scratchpad"

        # две раскладки (карточка #807): каталог новой — 16 шестнадцатеричных знаков; у случаев
        # со своим TEMP корень черновых папок — <TEMP>\claude, как у живой роли
        hex_a = (token + "0123456789abcdef")[:16]
        hex_b = (token + "fedcba9876543210")[:16]
        tid_stranger = f"{token}bb-1111-4222-8333-000000000009"     # в базе такого чата нет

        # короткая раскладка: имя каталога — 12 цифр, чей он, по имени не узнать
        num_own, num_near, num_third = "120000000001", "120000000002", "120000000003"

        def short(tag, number=num_own):
            return root(tag) / "s" / number / "scratchpad"

        def temp(tag):
            return SANDBOX / f"e{tag}"

        def old_scratch(tag, chat=tid):
            return temp(tag) / "claude" / contour / chat / "scratchpad"

        def new_scratch(tag, chat=tid, top=hex_a):
            return temp(tag) / "claude" / top / chat / "scratchpad"

        # 🩹 03.10.2026 (повторная приёмка карточки #657): деревья приёмки лежат ВНУТРИ имени каталога
        # контура, а оно строится из пути песочницы — длина путей растёт как УДВОЕННАЯ глубина
        # %TEMP%. В глубоком %TEMP% (песочница помощника, 143 знака) инструмент честно отказывал
        # «путь длиннее 260 знаков» в восьми случаях, и приёмка ложно проваливалась (13 из 21).
        # Замер 2026-10-03 ~02:40 UTC: при TEMP в 39 знаков самый длинный путь (кроме ⑤) — 203,
        # это файл в глубине подпапки случая ④. ⇒ слишком глубокий %TEMP% — «не проверено»
        # кодом 2 до всякой работы, а не провал случаев.
        deepest = max((scratch(4) / n("deep4") / "run1" / "log.txt",
                       old_scratch(25, tid_other) / n("xo") / "data.bin"), key=lambda p: u16(str(p)))
        if u16(str(deepest)) >= 260:
            print(f"⚪ НЕ ПРОВЕРЕНО: временный каталог слишком глубок — самый длинный путь приёмки "
                  f"вышел бы {u16(str(deepest))} знаков (от 260 инструмент честно отказывает), "
                  f"путь песочницы {u16(str(SANDBOX))} знаков. Запусти с TEMP короче")
            return 2

        # ── копия базы: роли, карточки, записки ──
        con = sqlite3.connect(str(db))
        cols = {r[1] for r in con.execute("PRAGMA table_info(role_sessions)")}
        if "transcript_id" not in cols:
            con.close()
            print("⛔ НЕ ПРОВЕРЕНО: в role_sessions копии нет колонки transcript_id — у контура "
                  "не пройден шаг схемы 20260924-role-sessions-transcript-id.py")
            return 2
        for r_name, r_tid in ((role, tid), (other, tid_other), (notid, None), (nofolder, tid_nofolder),
                              (esc, tid_esc), (jn, tid_jn)):
            con.execute("INSERT OR REPLACE INTO role_sessions (role, address, noted_at, noted_by, "
                        "source, transcript_id) VALUES (?, ?, datetime('now'), ?, 'self', ?)",
                        (r_name, f"acc {r_name.lower()} [{token}]", r_name, r_tid))
        con.execute("INSERT INTO role_sessions_history (role, address, noted_at, noted_by, source, "
                    "transcript_id, superseded_by) VALUES ('ACCPAST', 'acc past', datetime('now', "
                    "'-3 days'), 'ACCPAST', 'self', ?, 'ACCPAST')", (tid_closed,))

        def add_card(status, body):
            return con.execute("INSERT INTO backlog (role, title, body_md, status, created_by) "
                               "VALUES (?, ?, ?, ?, ?)",
                               (role, f"приёмка черновых папок {token}", body, status, role)).lastrowid

        def add_comment(card, body):
            con.execute("INSERT INTO backlog_events (backlog_id, actor_role, event_type, body_md) "
                        "VALUES (?, ?, 'comment', ?)", (card, role, body))

        def add_note(body, days_ago):
            return con.execute("INSERT INTO messages (writer_role, timestamp, body_md) "
                               "VALUES (?, datetime('now', ?), ?)",
                               (role, f"-{days_ago} days", body)).lastrowid

        card_open = add_card("open", "тело без ссылки на папку")
        add_comment(card_open, f"рабочая папка: {scratch(3) / n('copen')}")
        card_done = add_card("done", "тело без ссылки на папку")
        add_comment(card_done, f"рабочая папка: {scratch(3) / n('cdone')}")
        card_body = add_card("in_progress", f"песочница: scratchpad/{n('cbody')}/out.txt")
        card_live = add_card("open", f"песочница: scratchpad {n('clive')}/ (test1…test5)")
        card_blocked = add_card("blocked", f"вывод: scratchpad {role} {n('crole')}/{n('cdeep')}/full.txt")
        card_dropped = add_card("dropped", f"песочница: scratchpad {n('cdrop')}/ (вывод)")
        note_fresh = add_note(f"вывод лежит в scratchpad/{n('n12')}/вывод.txt", 1)
        note_6d = add_note(f"вывод лежит в scratchpad/{n('n6d')}/вывод.txt", 6)
        note_old = add_note(f"вывод лежит в scratchpad/{n('nold')}/вывод.txt", 8)
        # ③ «держу до» (случаи ㉚–㉞): срок в будущем — через двое суток, истёкший — трое суток назад
        fut_dt = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 2 * DAY))
        fut_d = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 2 * DAY))
        past_d = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 3 * DAY))
        hold_card = add_card("done", f"держу до {fut_dt} UTC: {scratch(30) / n('h30')}")
        hold_note = add_note(f"держу до {fut_d}: вывод в scratchpad/{n('h31')}/out.txt", 9)
        con.execute("INSERT OR REPLACE INTO phoenix (role, section, body) VALUES (?, 'state', ?)",
                    (role, f"рабочие каталоги:\nдержу до {fut_dt} UTC — {(scratch(30) / n('h32')).as_posix()}"))
        expired_note = add_note(f"держу до {past_d}: {scratch(30) / n('h33')}", 10)
        nopath_note = add_note(f"держу до {fut_d}: вывод ниже\n{scratch(30) / n('h34')}", 10)
        con.commit()
        con.close()
        # ⑥ — контур БЕЗ правил уборки в своде: правила, взятые копией у живой базы, сняты с копии
        set_cleanup_rules(db)

        # ── ① замер ничего не меняет ──
        d = scratch(1) / n("wal")
        bring_wal_db(d / "snap.sqlite")
        (d / "note.txt").write_text("x", encoding="utf-8")
        age(d, 2 * DAY)
        folder(scratch(1), n("plain1"))
        before = fingerprint(root(1))
        code, out, _t = run_tool(tool, stand, root(1), trash(1), "--role", role)
        after = fingerprint(root(1))
        same = before == after
        case("① замер ничего не меняет: отпечаток дерева (пути · размеры · час правки) до и после "
             "равен, копия базы в режиме WAL при этом прочитана",
             code == 0 and same and copies(out, n("wal")) == (1, 0),
             f"код {code} · отпечаток: {'равен' if same else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}"
             f" · копия WAL посчитана: {copies(out, n('wal'))} (ждём (1, 0))")

        # ── ② копия 8 суток назад при дереве меньше 2 ГБ ──
        make_db(scratch(2) / n("oldcopy") / "snap.sqlite")
        age(scratch(2) / n("oldcopy"), 8 * DAY)
        make_db(scratch(2) / n("newcopy") / "snap2.sqlite")
        age(scratch(2) / n("newcopy"), 6 * DAY)
        code, out, _t = run_tool(tool, stand, root(2), trash(2), "--role", role)
        code_t, out_t, _t = run_tool(tool, stand, root(2), trash(2), "--role", role,
                                     extra={"MEZO_SCRATCH_THRESHOLD_GB": "0.000001"})
        second = "⚠️ копий базы старше 7 суток: 1" in out
        no_first = "⚠️ пора убрать" not in out
        default_thr = "«пора убрать» — больше 2.00 ГБ на диске" in out
        first_sub = "⚠️ пора убрать:" in out_t
        case("② копия базы 8 суток назад при дереве меньше 2 ГБ → назван второй порог, «пора "
             "убрать» нет, назван порог 2 ГБ; копия 6 суток назад — копия, но не старая; "
             "подменённый порог по размеру называет «пора убрать»",
             code == 0 and second and no_first and default_thr and itog_old(out) == 1
             and copies(out, n("oldcopy")) == (1, 1) and copies(out, n("newcopy")) == (1, 0)
             and code_t == 0 and first_sub,
             f"код {code} · второй порог назван: {second} · «пора убрать» не названо: {no_first} · "
             f"порог 2.00 ГБ назван: {default_thr} · в итоге старых копий: {itog_old(out)} (ждём 1) "
             f"· 8 суток {copies(out, n('oldcopy'))} (ждём (1, 1)) · 6 суток "
             f"{copies(out, n('newcopy'))} (ждём (1, 0)) · с порогом 0.000001 ГБ: код {code_t}, "
             f"«пора убрать» названо: {first_sub}")

        # ── ③ ссылки открытых карточек ──
        for x in ("copen", "cdone", "cbody", "clive", "crole", "cdeep", "cdrop"):
            folder(scratch(3), n(x))
        code, out, _t = run_tool(tool, stand, root(3), trash(3), "--role", role)
        got = {x: decision(out, n(x)) for x in ("copen", "cdone", "cbody", "clive", "crole", "cdeep", "cdrop")}
        want = {"copen": f"оставить: упомянута в открытой карточке #{card_open}",
                "cbody": f"оставить: упомянута в открытой карточке #{card_body}",
                "clive": f"оставить: упомянута в открытой карточке #{card_live}",
                "crole": f"оставить: упомянута в открытой карточке #{card_blocked}",
                "cdone": "убрать", "cdeep": "убрать", "cdrop": "убрать"}
        bad3 = {x: got[x] for x in want if got[x] != want[x]}
        case("③ ссылки ОТКРЫТЫХ карточек → «оставить» со ссылкой: комментарий (полный путь), тело "
             "(«scratchpad/<имя>»), «scratchpad <имя>/», «scratchpad <РОЛЬ> <имя>/» в карточке "
             "blocked; встречные: закрытые (done, dropped) и имя вторым звеном пути → «убрать»",
             code == 0 and not bad3,
             f"код {code} · комментарий #{card_open}: «{got['copen']}» · тело #{card_body}: "
             f"«{got['cbody']}» · «scratchpad <имя>/» #{card_live}: «{got['clive']}» · blocked "
             f"#{card_blocked}: «{got['crole']}» · второе звено: «{got['cdeep']}» · done "
             f"#{card_done}: «{got['cdone']}» · dropped #{card_dropped}: «{got['cdrop']}»"
             + (f" · НЕ СОВПАЛО: {sorted(bad3)}" if bad3 else ""))

        # ── ④ свежая правка ──
        spec = importlib.util.spec_from_file_location(f"scratch_folders_copy_{token}", str(tool))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod          # dataclasses ищут свой модуль в sys.modules
        spec.loader.exec_module(mod)
        folder(scratch(4), n("fresh"), seconds_ago=600)
        folder(scratch(4), n("f50"), seconds_ago=50 * 60)
        folder(scratch(4), n("stale"), seconds_ago=7200)
        deep4 = scratch(4) / n("deep4")
        (deep4 / "run1").mkdir(parents=True)
        (deep4 / "run1" / "log.txt").write_text("x", encoding="utf-8")
        age(deep4, 7200)
        touch(deep4 / "run1" / "log.txt", 300)
        open4 = scratch(4) / n("open4")
        open4.mkdir(parents=True)
        (open4 / "log.txt").write_bytes(b"start\n")
        age(open4, 7200)
        held4 = open(open4 / "log.txt", "ab")
        try:
            held4.write(b"x" * 25000)
            held4.flush()
            stale_entry = next(e for e in os.scandir(open4) if e.name == "log.txt").stat().st_mtime
            stale = time.time() - stale_entry > 3600
            seen4 = time.time() - mod.scan_tree(open4).last_edit < 3600
            code, out, _t = run_tool(tool, stand, root(4), trash(4), "--role", role)
        finally:
            held4.close()
        got4 = {x: decision(out, n(x)) for x in ("fresh", "f50", "stale", "deep4", "open4")}
        keep_words = "оставить: правка за последний час"
        title4 = ("④ правка 10 и 50 минут назад, правка файла в глубине (каталоги — 2 часа назад) и "
                  "дописывание в открытый файл → «оставить: правка за последний час»; встречный: "
                  "2 часа назад → «убрать»")
        detail4 = (f"код {code} · 10 минут: «{got4['fresh']}» · 50 минут: «{got4['f50']}» · в глубине: "
                   f"«{got4['deep4']}» · открытый файл: «{got4['open4']}» (запись каталога отстала: "
                   f"{stale}; обход сразу после записи её увидел: {seen4}) · 2 часа: «{got4['stale']}»")
        if not stale:
            unmeasured(title4, "запись каталога у открытого файла не отстала — дописывание "
                               "неотличимо от обычной правки; " + detail4)
        else:
            case(title4,
                 code == 0 and seen4 and all(got4[x] == keep_words for x in ("fresh", "f50", "deep4", "open4"))
                 and got4["stale"] == "убрать", detail4)

        # ── ⑤ путь от 260 знаков UTF-16 ──
        made = True
        try:
            p260 = path_of_length(scratch(5) / n("p260"), 260)
            p259 = path_of_length(scratch(5) / n("p259"), 259)
            emo = path_of_length(scratch(5) / n("emo"), 261, tail="😀😀😀")
            for p in (p260, p259, emo):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"\0" * 4096)
            for x in ("p260", "p259", "emo"):
                age(scratch(5) / n(x), 2 * DAY)
        except OSError as e:
            made = False
            unmeasured("⑤ путь от 260 знаков → «отказ», при --apply не тронут",
                       f"ФС не дала создать путь ({e}) — случай не подделывается")
        if made:
            lens = (u16(str(p260)), u16(str(p259)), u16(str(emo)), len(str(emo)))
            code, out, _t = run_tool(tool, stand, root(5), trash(5), "--role", role, "--apply",
                                     "--owner-word", word, role=role)
            d260, d259, demo = decision(out, n("p260")), decision(out, n("p259")), decision(out, n("emo"))
            named = (refused_named(out, n("p260"), "путь длиннее 260 знаков")
                     and refused_named(out, n("emo"), "путь длиннее 260 знаков"))
            kept5 = p260.is_file() and emo.is_file()
            moved5 = not (scratch(5) / n("p259")).exists() and (trash(5) / n("p259")).is_dir()
            case("⑤ путь ровно 260 знаков и 261 знак UTF-16 при 258 знаках Python (эмодзи) → «отказ», "
                 "назван с размером, при --apply не тронут; встречный: 259 знаков → убран; код 1",
                 lens[:3] == (260, 259, 261) and lens[3] < 260 and code == 1
                 and d260.startswith("отказ: путь длиннее 260 знаков")
                 and demo.startswith("отказ: путь длиннее 260 знаков") and d259 == "убрать"
                 and named and kept5 and moved5,
                 f"длины UTF-16 {lens[:3]} (ждём (260, 259, 261)), эмодзи в знаках Python {lens[3]} · "
                 f"код {code} (ждём 1) · 260: «{d260}» · эмодзи: «{demo}» · 259: «{d259}» · отказы "
                 f"названы с размером: {named} · на месте: {kept5} · 259 в подменной корзине: {moved5}")

        # ── ⑥ --apply без слова владельца в контуре БЕЗ правил уборки в своде ──
        folder(scratch(6), n("x6"))
        before = fingerprint(root(6))
        results = []
        named6 = None
        for word_args, expect in (([], "БЕЗ СЛОВА ВЛАДЕЛЬЦА"), (["--owner-word", ""], "БЕЗ СЛОВА ВЛАДЕЛЬЦА"),
                                  (["--owner-word", "   "], "БЕЗ СЛОВА ВЛАДЕЛЬЦА"),
                                  (["--owner-word", "."], "НЕТ ЧАСА UTC")):
            c6, o6, _t = run_tool(tool, stand, root(6), trash(6), "--role", role, "--apply",
                                  *word_args, role=role)
            results.append((c6, expect in o6))
            if named6 is None:
                # отказ называет оба недостающих правила, порядок «только по слову владельца» и
                # программу сверки правил с пакетом с её настоящими ключами
                named6 = (f"нет в своде: {', '.join(CLEANUP_KEYS)}" in o6
                          and "только по слову владельца (--owner-word)" in o6
                          and "rules-from-pack.py --state new" in o6 and "--adopt <ключ>" in o6)
        after = fingerprint(root(6))
        case("⑥ контур без правил уборки в своде: --apply без --owner-word, с пустым, из пробелов → код 2 "
             "«БЕЗ СЛОВА ВЛАДЕЛЬЦА» с именами обоих правил и rules-from-pack; без часа UTC («.») → код 2; "
             "дерево не тронуто",
             all(c == 2 and w for c, w in results) and named6 and before == after,
             f"коды и слова: {results} (ждём четырежды (2, True)) · названы оба правила, порядок и "
             f"rules-from-pack: {named6} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ⑦ --apply со словом владельца ──
        folder(scratch(7), n("rm7"))
        folder(scratch(7), n("keep7"), seconds_ago=600)
        word7 = "«убери черновики» 2026-10-03 00:07 UTC (приёмка)"
        code, out, _t = run_tool(tool, stand, root(7), trash(7), "--role", role, "--apply",
                                 "--owner-word", word7, role=role)
        moved = (trash(7) / n("rm7")).is_dir() and not (scratch(7) / n("rm7")).exists()
        kept = (scratch(7) / n("keep7")).is_dir()
        aloud = "MEZO_TRASH_DIR" in out and "вместо корзины" in out
        case("⑦ --apply со словом владельца → «убрать» уехала в MEZO_TRASH_DIR, «оставить» на "
             "месте, подмена корзины сказана вслух, слово владельца повторено",
             code == 0 and moved and kept and aloud and word7 in out,
             f"код {code} · «убрать» в подменной корзине: {moved} · «оставить» на месте: {kept} · "
             f"подмена названа: {aloud} · слово повторено: {word7 in out}")

        # ── ⑧ чужая роль и неузнанная своя ──
        folder(scratch(8, tid_other), n("other8"))
        before = fingerprint(root(8))
        stranger = f"{token}ff-0000-4000-8000-000000000000"
        c_a, o_a, _t = run_tool(tool, stand, root(8), trash(8), "--role", other, "--apply",
                                "--owner-word", word, role=role)
        c_b, o_b, _t = run_tool(tool, stand, root(8), trash(8), "--role", other, "--apply",
                                "--owner-word", word)
        c_c, o_c, _t = run_tool(tool, stand, root(8), trash(8), "--role", other, "--apply",
                                "--owner-word", word, session=stranger)
        after = fingerprint(root(8))
        code_own, _out_own, _t = run_tool(tool, stand, root(8), trash(8), "--role", other, "--apply",
                                          "--owner-word", word, role=other)
        own_moved = (trash(8) / n("other8")).is_dir()
        ok_a = c_a == 2 and "ЧУЖАЯ ПАПКА" in o_a
        ok_b = c_b == 2 and "НЕ ЗНАЮ, ЧЕЙ ЭТО ЧАТ" in o_b
        ok_c = c_c == 2 and "НЕ ЗНАЮ, ЧЕЙ ЭТО ЧАТ" in o_c
        case("⑧ --role чужой роли при MEZO_ROLE своей → «ЧУЖАЯ ПАПКА»; без MEZO_ROLE и без номера "
             "чата, и с номером не из role_sessions → «НЕ ЗНАЮ, ЧЕЙ ЭТО ЧАТ»; всё — код 2, дерево "
             "не тронуто; встречный: та же роль в MEZO_ROLE — уборка идёт",
             ok_a and ok_b and ok_c and before == after and code_own == 0 and own_moved,
             f"MEZO_ROLE своя: код {c_a}, {ok_a} · ни MEZO_ROLE, ни номера: код {c_b}, {ok_b} · "
             f"номер не из реестра: код {c_c}, {ok_c} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)} · "
             f"встречный: код {code_own}, папка уехала: {own_moved}")

        # ── ⑨ не копии базы ──
        junk = scratch(9) / n("junk")
        junk.mkdir(parents=True)
        (junk / "mezosync.db").write_bytes((b"not a database " * 200)[:2048])
        age(junk, 10 * DAY)
        make_db(scratch(9) / n("foreign") / "mezosync.db", with_messages=False)
        age(scratch(9) / n("foreign"), 10 * DAY)
        code, out, _t = run_tool(tool, stand, root(9), trash(9), "--role", role)
        c_junk, c_foreign = copies(out, n("junk")), copies(out, n("foreign"))
        case("⑨ мусор с именем mezosync.db и SQLite без таблицы messages копиями базы не считаются",
             code == 0 and c_junk == (0, 0) and c_foreign == (0, 0) and itog_old(out) == 0
             and "⚠️ копий базы" not in out,
             f"код {code} · мусор: {c_junk} · SQLite без messages: {c_foreign} (ждём (0, 0) оба) · "
             f"старых копий в итоге: {itog_old(out)} (ждём 0)")

        # ── ⑩ --brief ──
        folder(scratch(10), n("b10"))
        tiny = {"MEZO_SCRATCH_THRESHOLD_GB": "0.000001"}
        c_a, o_a, t_a = run_tool(tool, stand, root(10), trash(10), "--role", role, "--brief", extra=tiny)
        c_b, o_b, _t = run_tool(tool, stand, root(10), trash(10), "--brief")
        c_c, o_c, _t = run_tool(tool, stand, root(10), trash(10), "--role", notid, "--brief")
        c_d, o_d, _t = run_tool(tool, stand, root(10), trash(10), "--role", nofolder, "--brief")
        ok_a = (c_a == 0 and len(lines_of(o_a)) == 1 and f"черновая папка {role}:" in o_a
                and "ГБ" in o_a and "пора убрать:" in o_a and t_a < 15)
        ok_b = c_b == 0 and len(lines_of(o_b)) == 1 and "роль не названа" in o_b
        ok_c = c_c == 0 and len(lines_of(o_c)) == 1 and "transcript_id" in o_c
        ok_d = c_d == 0 and len(lines_of(o_d)) == 1 and "папки нет" in o_d
        case("⑩ --brief — одна строка и код 0: с папкой и порогом · без роли · без transcript_id · без папки",
             ok_a and ok_b and ok_c and ok_d,
             f"с папкой: код {c_a}, строк {len(lines_of(o_a))}, {t_a:.1f} с, «пора убрать»: "
             f"{'пора убрать:' in o_a} · без роли: код {c_b}, строк {len(lines_of(o_b))} · без "
             f"transcript_id: код {c_c}, строк {len(lines_of(o_c))} · без папки: код {c_d}, строк "
             f"{len(lines_of(o_d))}")

        # ── ⑪ --contour ──
        folder(scratch(11), n("live11"))
        folder(scratch(11, tid_closed), n("c11"))
        folder(scratch(11, tid_other), n("o11"))
        (root(11) / contour / "no-scratchpad-chat").mkdir(parents=True)
        before = fingerprint(root(11))
        code, out, _t = run_tool(tool, stand, root(11), trash(11), "--contour")
        code_ap, out_ap, _t = run_tool(tool, stand, root(11), trash(11), "--contour", "--apply",
                                       "--owner-word", word, role=role)
        after = fingerprint(root(11))
        line_closed = next((x for x in out.splitlines() if tid_closed in x), "")
        line_live = next((x for x in out.splitlines() if f" {tid} " in x), "")
        refused = (code_ap == 2 and "папки закрытых чатов убирает координатор контура" in out_ap
                   and "по слову владельца" not in out_ap)
        case("⑪ --contour: папка закрытого чата — «закрытый чат, роли нет» (с подсказкой истории "
             "адресов), живого — с ролью; --contour --apply → код 2 словами (кто убирает папки "
             "закрытых чатов), дерево не тронуто",
             code == 0 and "закрытый чат, роли нет" in line_closed and "ACCPAST" in line_closed
             and f"роль {role}" in line_live and "ИТОГ: папок 3" in out and refused and before == after,
             f"код {code} · строка закрытого: «{line_closed.strip()}» · строка живого: "
             f"«{line_live.strip()}» · итог по трём папкам: {'ИТОГ: папок 3' in out} · --apply: код "
             f"{code_ap}, отказ словами: {refused} · отпечаток: {'равен' if before == after else 'ИЗМЕНИЛСЯ'}")

        # ── ⑫ записки ──
        for x in ("n12", "n1", "n6d", "nold"):
            folder(scratch(12), n(x))
        code, out, _t = run_tool(tool, stand, root(12), trash(12), "--role", role)
        d12, d1, d6, dold = (decision(out, n("n12")), decision(out, n("n1")), decision(out, n("n6d")),
                             decision(out, n("nold")))
        case("⑫ записки сутки и 6 суток назад → «оставить» со ссылкой; встречные: записка 8 суток "
             "назад → «убрать», имя-приставка → «убрать»",
             code == 0 and d12 == f"оставить: упомянута в записке #{note_fresh}"
             and d6 == f"оставить: упомянута в записке #{note_6d}"
             and d1 == "убрать" and dold == "убрать",
             f"код {code} · записка #{note_fresh} (сутки назад): «{d12}» · записка #{note_6d} "
             f"(6 суток назад): «{d6}» · приставка: «{d1}» · записка #{note_old} (8 суток назад): «{dold}»")

        # ── ⑬ роль по номеру чата ──
        folder(scratch(13), n("s13"))
        folder(scratch(13, tid_other), n("o13"))
        c_a, o_a, _t = run_tool(tool, stand, root(13), trash(13), "--brief", session=tid)
        c_b, o_b, _t = run_tool(tool, stand, root(13), trash(13), session=tid)
        c_c, o_c, _t = run_tool(tool, stand, root(13), trash(13), "--brief", session=stranger)
        c_d, o_d, _t = run_tool(tool, stand, root(13), trash(13), session=stranger)
        before = fingerprint(root(13))
        c_e, o_e, _t = run_tool(tool, stand, root(13), trash(13), "--role", other, "--apply",
                                "--owner-word", word, session=tid)
        after = fingerprint(root(13))
        ok_a = c_a == 0 and f"черновая папка {role}:" in o_a
        ok_b = c_b == 0 and f"черновая папка роли {role} (роль — номер чата" in o_b
        ok_c = c_c == 0 and "роль не названа" in o_c
        ok_d = c_d == 2 and "роль не названа" in o_d
        ok_e = c_e == 2 and "ЧУЖАЯ ПАПКА" in o_e and before == after
        case("⑬ роль по номеру чата (CLAUDE_CODE_SESSION_ID → role_sessions): узнана строкой и "
             "замером; чужой номер → «роль не названа»; --apply с номером чата другой роли → отказ",
             ok_a and ok_b and ok_c and ok_d and ok_e,
             f"строка: {ok_a} · замер: {ok_b} · чужой номер, строка (код 0): {ok_c} · чужой номер, "
             f"замер (код 2): {ok_d} (код {c_d}) · --apply чужой роли при номере своего чата: "
             f"код {c_e}, отпечаток {'равен' if before == after else 'ИЗМЕНИЛСЯ'}")

        # ── ⑭ вместимость корзины ──
        folder(scratch(14), n("big"), size=2 * MIB)
        folder(scratch(14), n("small"), size=10 * 1024)
        code, out, _t = run_tool(tool, stand, root(14), trash(14), "--role", role, "--apply",
                                 "--owner-word", word, role=role,
                                 extra={"MEZO_TRASH_CAPACITY_MB": "1"})
        named = refused_named(out, n("big"), "не влезает в корзину")
        case("⑭ папка больше свободного места корзины → «отказ: не влезает в корзину», названа с "
             "размером, не тронута; сосед убран; код 1",
             code == 1 and named and (scratch(14) / n("big")).is_dir()
             and (trash(14) / n("small")).is_dir(),
             f"код {code} (ждём 1) · отказ назван с размером: {named} · большая на месте: "
             f"{(scratch(14) / n('big')).is_dir()} · малая в подменной корзине: "
             f"{(trash(14) / n('small')).is_dir()}")

        # ── ⑮ папка занята процессом ──
        # Занятость здесь ставится открытым файлом: на Windows он не даёт перенести каталог. Вне Windows
        # открытый файл переносу не мешает — занятость этим способом не построить, и случай не ставится
        # (как ⑱ ⑲ ㉙, где без Windows нет ссылки-junction).
        if os.name != "nt":
            unmeasured("⑮ папка занята процессом → названа занятой, остановка уборки, код 1",
                       "вне Windows открытый файл не мешает переносу каталога — занятость так не построить")
        else:
            a15 = folder(scratch(15), n("a15"))
            (a15 / "second.bin").write_bytes(b"\1" * 4096)
            age(a15, 2 * DAY)
            folder(scratch(15), n("b15"))
            held = open(a15 / "data.bin", "rb")
            try:
                code, out, _t = run_tool(tool, stand, root(15), trash(15), "--role", role, "--apply",
                                         "--owner-word", word, role=role)
            finally:
                held.close()
            stop_line = next((x for x in out.splitlines() if "ОСТАНОВКА" in x and n("a15") in x), "")
            busy_named = "занята процессом" in stop_line
            a15_whole = (a15 / "data.bin").is_file() and (a15 / "second.bin").is_file()
            case("⑮ папка занята процессом (файл внутри открыт) → названа занятой до переноса, "
                 "остановка всей уборки на ней, её файлы и следующая папка на месте, код 1",
                 code == 1 and bool(stop_line) and busy_named and a15_whole
                 and (scratch(15) / n("b15")).is_dir(),
                 f"код {code} (ждём 1) · строка остановки: «{stop_line.strip()}» · «занята процессом»: "
                 f"{busy_named} · оба файла первой на месте: {a15_whole} · следующая на месте: "
                 f"{(scratch(15) / n('b15')).is_dir()}")

        # ── ⑯ жёсткая ссылка ──
        hl = scratch(16) / n("hl16")
        hl.mkdir(parents=True)
        (hl / "big.bin").write_bytes(b"\0" * (20 * MIB))
        os.link(hl / "big.bin", hl / "big-link.bin")
        age(hl, 2 * DAY)
        code, out, _t = run_tool(tool, stand, root(16), trash(16), "--role", role)
        c_br, o_br, _t = run_tool(tool, stand, root(16), trash(16), "--role", role, "--brief")
        sizes = "20.0 МБ на диске (по именам файлов 40.0 МБ"
        in_line = sizes in sub_line(out, n("hl16"))
        in_itog = any(x.startswith("ИТОГ: всего " + sizes) for x in out.splitlines())
        in_brief = ("≈" + sizes) in o_br
        case("⑯ жёсткая ссылка: файл 20 МиБ под двумя именами — на диске 20.0 МБ, по именам 40.0 МБ "
             "(строка подпапки, итог, строка --brief; меньше 0,1 ГБ — в МБ)",
             code == 0 and c_br == 0 and in_line and in_itog and in_brief,
             f"код {code}/{c_br} · строка подпапки: {in_line} · итог: {in_itog} · --brief: {in_brief} "
             f"· строка: «{sub_line(out, n('hl16')).strip()}»")

        # ── ⑰ копия базы в корне папки ──
        make_db(scratch(17) / "root-old.sqlite")
        touch(scratch(17) / "root-old.sqlite", 10 * DAY)
        folder(scratch(17), n("plain17"))
        code, out, _t = run_tool(tool, stand, root(17), trash(17), "--role", role)
        c_br, o_br, _t = run_tool(tool, stand, root(17), trash(17), "--role", role, "--brief")
        itog17 = itog_old(out) == 1 and "(из них в корне папки 1" in out
        # число суток в словах не сверяется: предмет случая — корень папки, а не граница 7 суток
        listed = (re.search(r"в корне папки копий базы: 1, из них старше \d+ суток: 1", out) is not None
                  and "🗄 root-old.sqlite" in out)
        brief17 = "из них в корне папки 1" in o_br
        case("⑰ копия базы в корне папки (10 суток) — посчитана в итоге и строке --brief, названа "
             "списком отдельно, этим инструментом не убирается",
             code == 0 and c_br == 0 and itog17 and listed and brief17,
             f"код {code}/{c_br} · итог: старых {itog_old(out)}, «из них в корне папки 1»: {itog17} · "
             f"названа списком: {listed} · строка --brief: {brief17}")

        # ── ⑱ папка за пределами контура ──
        junction_ok = True
        try:
            v18 = folder(root(18) / "esc18" / "scratchpad", "v18")
            core18 = folder(root(18) / "victimrepo", "core18")
            make_junction(root(18) / "victimrepo", scratch(18, tid_jn))
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("⑱ папка за пределами контура → код 2",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_ok:
            before = fingerprint(root(18))
            c_a, o_a, _t = run_tool(tool, stand, root(18), trash(18), "--role", esc, "--apply",
                                    "--owner-word", word, role=esc)
            c_b, o_b, _t = run_tool(tool, stand, root(18), trash(18), "--role", jn, "--apply",
                                    "--owner-word", word, role=jn)
            after = fingerprint(root(18))
            ok_a = c_a == 2 and "не похож на номер чата" in o_a and v18.is_dir()
            ok_b = c_b == 2 and "ссылка на другое место" in o_b and core18.is_dir()
            case("⑱ номер чата в базе «..\\esc18» и scratchpad — ссылка на чужой каталог → код 2, "
                 "за пределами контура ничего не тронуто",
                 ok_a and ok_b and before == after,
                 f"номер «..\\esc18»: код {c_a}, {ok_a} · scratchpad-ссылка: код {c_b}, {ok_b} · "
                 f"отпечаток: {'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ⑲ ссылки внутри папки ──
        junction_ok = True
        try:
            tgt_top = root(19) / "tgt-top"
            tgt_in = root(19) / "tgt-in"
            for t in (tgt_top, tgt_in):
                t.mkdir(parents=True)
                (t / "keep.txt").write_text("цель", encoding="utf-8")
            withjn = folder(scratch(19), n("withjn"))
            make_junction(tgt_in, withjn / "inner")
            touch(withjn, 2 * DAY)                      # ссылка сдвинула час правки каталога
            make_junction(tgt_top, scratch(19) / n("jtop"))
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("⑲ ссылки внутри папки", f"ссылку-junction создать не вышло ({e})")
        if junction_ok:
            code, out, _t = run_tool(tool, stand, root(19), trash(19), "--role", role, "--apply",
                                     "--owner-word", word, role=role)
            d_top, d_with = decision(out, n("jtop")), decision(out, n("withjn"))
            top_left = os.path.isjunction(scratch(19) / n("jtop"))
            with_moved = (trash(19) / n("withjn")).is_dir() and not (scratch(19) / n("withjn")).exists()
            targets = (tgt_top / "keep.txt").is_file() and (tgt_in / "keep.txt").is_file()
            case("⑲ ссылка верхнего уровня → «отказ: ссылка на другое место» и на месте; подпапка со "
                 "ссылкой внутри убрана; цели обеих ссылок целы; код 1",
                 # решение — до « · »: слова о ссылке внутри, что идут следом, судит случай Ⓑ
                 code == 1 and d_top == "отказ: ссылка на другое место" and d_with.split(" · ")[0] == "убрать"
                 and top_left and with_moved and targets,
                 f"код {code} (ждём 1) · верхняя ссылка: «{d_top}», на месте: {top_left} · подпапка "
                 f"со ссылкой: «{d_with}», в подменной корзине: {with_moved} · цели целы: {targets}")

        # ── ⑳ --contour при нечитаемых ролях ──
        ctr20 = SANDBOX / "ctr20"
        tiny_contour_db(ctr20 / ".mezosync" / "mezosync.db", role, tid, with_tid=False)
        folder(scratch(20, cont=contour_dir_name(ctr20)), n("x20"))
        code, out, _t = run_tool(tool, ctr20, root(20), trash(20), "--contour")
        case("⑳ --contour при базе, где role_sessions без transcript_id → код 2 «не проверено», "
             "сводка не печатается",
             code == 2 and "не проверено: роли не читаются" in out and "закрытый чат" not in out,
             f"код {code} (ждём 2) · «не проверено: роли не читаются»: "
             f"{'не проверено: роли не читаются' in out} · «закрытый чат» в выводе: {'закрытый чат' in out}")

        # ── ㉑ --apply без ссылок и с чужой базой ──
        ctr21 = SANDBOX / "ctr21"
        tiny_contour_db(ctr21 / ".mezosync" / "mezosync.db", role, tid, with_events=False)
        db21b = SANDBOX / "db21b" / "other.db"
        tiny_contour_db(db21b, role, tid)
        folder(scratch(21, cont=contour_dir_name(ctr21)), n("x21"))
        folder(scratch(21), n("y21"))
        before = fingerprint(root(21))
        c_a, o_a, _t = run_tool(tool, ctr21, root(21), trash(21), "--role", role, "--apply",
                                "--owner-word", word, role=role)
        c_b, o_b, _t = run_tool(tool, stand, root(21), trash(21), "--role", role, "--apply",
                                "--owner-word", word, "--db", str(db21b), role=role)
        after = fingerprint(root(21))
        ok_a = c_a == 2 and "без ссылок" in o_a
        ok_b = c_b == 2 and "только с живой базой" in o_b
        case("㉑ --apply при базе без backlog_events (ссылки не прочитать) → код 2; --apply с --db не "
             "живой базы → код 2; дерево не тронуто",
             ok_a and ok_b and before == after,
             f"без backlog_events: код {c_a}, {ok_a} · --db не живой: код {c_b}, {ok_b} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㉒ проверка прихода в корзину ──
        came = mod.arrived_words((5, 1000), (6, 1000 + 4096), 4096)
        no_item = mod.arrived_words((5, 1000), (5, 1000 + 4096), 4096)
        no_size = mod.arrived_words((5, 1000), (6, 1010), 4096)
        case("㉒ проверка прихода в корзину: выросли и предметы, и место → пришла; не выросло число "
             "предметов или место → «мимо корзины»",
             came is None and no_item is not None and no_size is not None,
             f"выросло всё: {came!r} (ждём None) · предметов столько же: {no_item!r} · место выросло "
             f"на 10 байт из 4096: {no_size!r}")

        # ── ㉓ только прежняя папка (свой TEMP) ──
        folder(old_scratch(23), n("o"), size=MIB)
        folder(old_scratch(23, tid_other), n("x"), size=2 * MIB)        # чужой номер чата рядом
        code, out, _t = run_tool(tool, stand, temp(23) / "claude", trash(23), "--role", role,
                                 own_temp=temp(23))
        c_b, o_b, _t = run_tool(tool, stand, temp(23) / "claude", trash(23), "--role", role,
                                "--brief", own_temp=temp(23))
        named = f"📂 прежняя раскладка: {old_scratch(23)}" in out
        alone = "новая раскладка" not in out and "СУММА" not in out and "подпапок: 1 ·" in out
        own = bool(sub_line(out, n("o"))) and not sub_line(out, n("x"))
        ok_b = c_b == 0 and "прежняя раскладка" in o_b and "папки нет" not in o_b
        case("㉓ только прежняя папка, свой TEMP → найдена одна, названа «прежняя раскладка» с "
             "путём, слова «СУММА» нет; папка чужого номера чата в том же каталоге не попала",
             code == 0 and named and alone and own and ok_b,
             f"код {code} · названа с путём: {named} · одна, без «СУММА»: {alone} · своя подпапка "
             f"есть, чужой нет: {own} · строка --brief: код {c_b}, {ok_b}")

        # ── ㉔ только новая папка (свой TEMP; каталога прежней раскладки нет вовсе) ──
        folder(new_scratch(24), n("w"), size=3 * MIB)
        folder(new_scratch(24, tid_other), n("x"), size=2 * MIB)
        code, out, _t = run_tool(tool, stand, temp(24) / "claude", trash(24), "--role", role,
                                 own_temp=temp(24))
        c_b, o_b, _t = run_tool(tool, stand, temp(24) / "claude", trash(24), "--role", role,
                                "--brief", own_temp=temp(24))
        named = f"📂 новая раскладка: {new_scratch(24)}" in out
        alone = "прежняя раскладка:" not in out and "СУММА" not in out and "подпапок: 1 ·" in out
        own = bool(sub_line(out, n("w"))) and not sub_line(out, n("x"))
        ok_b = c_b == 0 and "новая раскладка" in o_b and "папки нет" not in o_b
        case("㉔ только новая папка (каталог из 16 знаков), свой TEMP → найдена, названа «новая "
             "раскладка» с путём, строка --brief её меряет; папка чужого номера чата не попала",
             code == 0 and named and alone and own and ok_b,
             f"код {code} · названа с путём: {named} · одна, без «СУММА»: {alone} · своя подпапка "
             f"есть, чужой нет: {own} · строка --brief: код {c_b}, {ok_b} («{o_b.strip()[:90]}…»)")

        # ── ㉕ обе папки (свой TEMP) ──
        folder(old_scratch(25), n("o"), size=MIB)
        (old_scratch(25) / "root-a.txt").write_text("a", encoding="utf-8")
        folder(new_scratch(25), n("w"), size=3 * MIB)
        folder(new_scratch(25), n("v"), size=MIB)
        for name in ("root-b.txt", "root-c.txt"):
            (new_scratch(25) / name).write_text("b", encoding="utf-8")
        folder(old_scratch(25, tid_other), n("xo"), size=7 * MIB)       # чужой номер чата —
        folder(new_scratch(25, tid_other), n("xn"), size=7 * MIB)       # в ОБОИХ каталогах
        code, out, _t = run_tool(tool, stand, temp(25) / "claude", trash(25), "--role", role,
                                 own_temp=temp(25))
        c_b, o_b, _t = run_tool(tool, stand, temp(25) / "claude", trash(25), "--role", role,
                                "--brief", own_temp=temp(25))
        both = (f"📂 прежняя раскладка: {old_scratch(25)}" in out
                and f"📂 новая раскладка: {new_scratch(25)}" in out)
        counts = "подпапок: 3 · файлов в корне: 3 " in out
        parts = ("── прежняя раскладка: 1.0 МБ · подпапок: 1 · файлов в корне: 1 ·" in out
                 and "── новая раскладка: 4.0 МБ · подпапок: 2 · файлов в корне: 2 ·" in out)
        total = "ИТОГ: всего 5.0 МБ" in out and "итог — СУММА по 2 папкам чата" in out
        foreign_out = not sub_line(out, n("xo")) and not sub_line(out, n("xn"))
        ok_b = c_b == 0 and "≈5.0 МБ" in o_b and "СУММА по 2 папкам чата" in o_b
        case("㉕ обе папки, свой TEMP → каждая названа своей строкой с путём, счёт и размер — "
             "по обеим, итог — «СУММА по 2 папкам чата» (замер и строка --brief); папки чужого "
             "номера чата в обоих каталогах не засчитаны",
             code == 0 and both and counts and parts and total and foreign_out and ok_b,
             f"код {code} · обе названы с путём: {both} · подпапок 3 и файлов корня 3: {counts} · "
             f"строки по папкам 1.0 и 4.0 МБ: {parts} · итог 5.0 МБ и «СУММА»: {total} · чужие "
             f"(по 7 МБ) не засчитаны: {foreign_out} · строка --brief: код {c_b}, {ok_b}")

        # ── ㉖ --apply при обеих папках (подставной корень, каталог вместо корзины) ──
        old26 = root(26) / contour / tid / "scratchpad"
        new26 = root(26) / hex_a / tid / "scratchpad"
        folder(old26, n("ro"))
        folder(new26, n("rn"))
        other26 = folder(root(26) / hex_a / tid_other / "scratchpad", n("xk"))
        code, out, _t = run_tool(tool, stand, root(26), trash(26), "--role", role, "--apply",
                                 "--owner-word", word, role=role)
        moved_o = (trash(26) / n("ro")).is_dir() and not (old26 / n("ro")).exists()
        moved_n = (trash(26) / n("rn")).is_dir() and not (new26 / n("rn")).exists()
        case("㉖ --apply при обеих папках → «убрать» уехала в подменный каталог и из прежней, "
             "и из новой раскладки; папка чужого чата в том же каталоге на месте",
             code == 0 and moved_o and moved_n and other26.is_dir() and "перенесено 2 папок" in out,
             f"код {code} · из прежней уехала: {moved_o} · из новой уехала: {moved_n} · чужая на "
             f"месте: {other26.is_dir()} · «перенесено 2 папок»: {'перенесено 2 папок' in out}")

        # ── ㉗ --contour: каталог из 16 знаков ──
        folder(root(27) / hex_a / tid / "scratchpad", n("l"))
        folder(root(27) / hex_a / tid_closed / "scratchpad", n("h"))
        folder(root(27) / hex_a / tid_stranger / "scratchpad", n("s"))  # базе не известен
        folder(root(27) / hex_b / tid_stranger / "scratchpad", n("t"))  # каталог без чатов контура
        code, out, _t = run_tool(tool, stand, root(27), trash(27), "--contour")
        line_live = next((x for x in out.splitlines() if f" {tid} " in x), "")
        line_closed = next((x for x in out.splitlines() if tid_closed in x), "")
        ok_live = "новая раскладка" in line_live and f"роль {role}" in line_live
        ok_closed = "закрытый чат, роли нет" in line_closed and "ACCPAST" in line_closed
        ok_rest = (tid_stranger not in out and hex_b not in out and "база не знает: 1 —" in out
                   and "ИТОГ: папок 2" in out and "каталога нет" in out)
        case("㉗ --contour: чат живой роли и чат из истории адресов найдены в каталоге из 16 "
             "знаков (каталога прежней раскладки нет — не отказ); чат, которого база не знает, "
             "в строки не попал и назван числом",
             code == 0 and ok_live and ok_closed and ok_rest,
             f"код {code} · строка живого: «{line_live.strip()}» · строка закрытого: "
             f"«{line_closed.strip()}» · неизвестный чат не в строках, назван числом 1, итог по "
             f"двум папкам, «каталога нет» сказано: {ok_rest}")

        # ── ㉘ папка чата в каталоге с другим именем ──
        folder(root(28) / contour / tid / "scratchpad", n("k"), seconds_ago=600)
        alien_top = root(28) / f"other-{token}"
        alien = folder(alien_top / tid / "scratchpad", n("u"), size=2 * MIB)
        before = fingerprint(alien_top)
        c_b, o_b, _t = run_tool(tool, stand, root(28), trash(28), "--role", role, "--brief")
        code, out, _t = run_tool(tool, stand, root(28), trash(28), "--role", role, "--apply",
                                 "--owner-word", word, role=role)
        after = fingerprint(alien_top)
        named = (f"other-{token} (раскладка инструменту неизвестна)" in out
                 and "не мерена и не убирается" in out)
        ok_b = c_b == 0 and f"other-{token} (раскладка инструменту неизвестна)" in o_b
        case("㉘ папка этого же чата в каталоге с другим именем → названа «раскладка инструменту "
             "неизвестна» (замер и строка --brief), не мерена, при --apply на месте",
             code == 0 and named and ok_b and not sub_line(out, n("u")) and alien.is_dir()
             and before == after,
             f"код {code} · названа: {named} · в строке --brief: {ok_b} · подпапки в замере нет: "
             f"{not sub_line(out, n('u'))} · отпечаток каталога: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㉙ каталог из 16 знаков сам ссылка ──
        junction_ok = True
        target29 = SANDBOX / f"j29-{token}"
        try:
            folder(root(29) / contour / tid / "scratchpad", n("k"), seconds_ago=600)
            victim29 = folder(target29 / tid / "scratchpad", n("j"), size=2 * MIB)
            make_junction(target29, root(29) / hex_a)
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("㉙ каталог из 16 знаков сам ссылка → назван, не мерен",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_ok:
            before = fingerprint(target29)
            code, out, _t = run_tool(tool, stand, root(29), trash(29), "--role", role, "--apply",
                                     "--owner-word", word, role=role)
            after = fingerprint(target29)
            named = f"{hex_a} (каталог — ссылка на другое место)" in out
            case("㉙ каталог из 16 знаков сам ссылка на другое место → назван, не мерен, цель "
                 "ссылки при --apply цела",
                 code == 0 and named and not sub_line(out, n("j")) and victim29.is_dir()
                 and before == after,
                 f"код {code} · назван: {named} · подпапки в замере нет: {not sub_line(out, n('j'))} "
                 f"· отпечаток цели: {'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㉚–㉞ признак ③ «держу до»: один замер на одном дереве, решение по каждой подпапке ──
        for x in ("h30", "h31", "h32", "h33", "h34"):
            folder(scratch(30), n(x))
        code30, out30, _t = run_tool(tool, stand, root(30), trash(30), "--role", role)
        got30 = {x: decision(out30, n(x)) for x in ("h30", "h31", "h32", "h33", "h34")}
        want30 = f"оставить: срок объявлен: «держу до {fut_dt} UTC» — карточка #{hold_card}"
        case("㉚ «держу до <дата> <час> UTC» с полным путём (через «\\») в ЗАКРЫТОЙ карточке → «оставить: "
             "срок объявлен» с карточкой",
             code30 == 0 and got30["h30"] == want30,
             f"код {code30} · решение: «{got30['h30']}» (ждём «{want30}»)")
        want31 = f"оставить: срок объявлен: «держу до {fut_d}» — записка #{hold_note}"
        case("㉛ «держу до <дата>» без часа и «scratchpad/<имя>» в записке 9 суток назад → «оставить: срок "
             "объявлен» с запиской (возраст записки срок не ограничивает)",
             code30 == 0 and got30["h31"] == want31,
             f"код {code30} · решение: «{got30['h31']}» (ждём «{want31}»)")
        want32 = f"оставить: срок объявлен: «держу до {fut_dt} UTC» — память {role} · state"
        case("㉜ «держу до» с путём через «/» в памяти роли → «оставить: срок объявлен» с разделом памяти",
             code30 == 0 and got30["h32"] == want32,
             f"код {code30} · решение: «{got30['h32']}» (ждём «{want32}»)")
        case("㉝ истёкший срок «держу до» с путём подпапки (записка #%d) → «убрать»" % expired_note,
             code30 == 0 and got30["h33"] == "убрать",
             f"код {code30} · решение: «{got30['h33']}» (ждём «убрать»)")
        case("㉞ «держу до» без пути в строке, путь — строкой ниже (записка #%d) → «убрать»" % nopath_note,
             code30 == 0 and got30["h34"] == "убрать",
             f"код {code30} · решение: «{got30['h34']}» (ждём «убрать»)")

        # ── ㉟ тексты «держу до» не прочитались (нет памяти ролей) → уборка не начата ──
        ctr35 = SANDBOX / "ctr35"
        tiny_contour_db(ctr35 / ".mezosync" / "mezosync.db", role, tid)
        folder(scratch(35, cont=contour_dir_name(ctr35)), n("x35"))
        before = fingerprint(root(35))
        code, out, _t = run_tool(tool, ctr35, root(35), trash(35), "--role", role, "--apply",
                                 "--owner-word", word, role=role)
        after = fingerprint(root(35))
        said35 = "«держу до»: память ролей" in out and "без ссылок" in out
        case("㉟ --apply со словом при базе без памяти ролей (тексты «держу до» не прочитать) → код 2, "
             "причина названа, дерево не тронуто",
             code == 2 and said35 and before == after,
             f"код {code} (ждём 2) · названо «держу до»: память ролей и «без ссылок»: {said35} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊱ свод несёт оба правила → уборка без слова владельца: план до, итог после ──
        set_cleanup_rules(db, active=CLEANUP_KEYS)
        folder(scratch(36), n("rm36"))
        folder(scratch(36), n("keep36"), seconds_ago=600)
        code, out, _t = run_tool(tool, stand, root(36), trash(36), "--role", role, "--apply", role=role)
        moved = (trash(36) / n("rm36")).is_dir() and not (scratch(36) / n("rm36")).exists()
        kept = (scratch(36) / n("keep36")).is_dir()
        plan_at, itog_at = out.find("📋 ПЛАН УБОРКИ"), out.find("ИТОГ УБОРКИ: перенесено 1 папок")
        plan = (0 <= plan_at < itog_at and f"➖ убираю {n('rm36')}" in out
                and f"✋ оставляю {n('keep36')} · правка за последний час" in out)
        basis = "свод контура" in out and "слово владельца «" not in out
        case("㊱ свод несёт stand-lives-while-needed и own-scratch-folders → --apply без слова владельца: "
             "план (что убираю · что оставляю и почему) до переноса, строка итога после; «убрать» уехала, "
             "«оставить» на месте",
             code == 0 and moved and kept and plan and basis,
             f"код {code} · «убрать» в подменной корзине: {moved} · «оставить» на месте: {kept} · план до "
             f"итога с обеими строками: {plan} · основание — свод, не слово: {basis}")

        # ── ㊲ одного правила нет ──
        set_cleanup_rules(db, active=("own-scratch-folders",))
        folder(scratch(37), n("x37"))
        before = fingerprint(root(37))
        code, out, _t = run_tool(tool, stand, root(37), trash(37), "--role", role, "--apply", role=role)
        after = fingerprint(root(37))
        said37 = "нет в своде: stand-lives-while-needed." in out      # только оно, без действующего соседа
        case("㊲ в своде одно правило уборки из двух → --apply без слова: код 2, недостающее названо, "
             "дерево не тронуто",
             code == 2 and said37 and "rules-from-pack.py" in out and before == after,
             f"код {code} (ждём 2) · названо недостающее stand-lives-while-needed: {said37} · "
             f"rules-from-pack назван: {'rules-from-pack.py' in out} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊳ правило снято (status не active) ──
        set_cleanup_rules(db, active=("own-scratch-folders",), revoked=("stand-lives-while-needed",))
        folder(scratch(38), n("x38"))
        before = fingerprint(root(38))
        code, out, _t = run_tool(tool, stand, root(38), trash(38), "--role", role, "--apply", role=role)
        after = fingerprint(root(38))
        said38 = "снято: stand-lives-while-needed (status=revoked)" in out
        case("㊳ правило уборки в своде снято (status = revoked) → --apply без слова: код 2, снятое "
             "названо со статусом, дерево не тронуто",
             code == 2 and said38 and before == after,
             f"код {code} (ждём 2) · названо снятое со статусом: {said38} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊴ свод не читается (в базе нет таблицы rules) ──
        ctr39 = SANDBOX / "ctr39"
        tiny_contour_db(ctr39 / ".mezosync" / "mezosync.db", role, tid, with_phoenix=True)
        folder(scratch(39, cont=contour_dir_name(ctr39)), n("x39"))
        before = fingerprint(root(39))
        code, out, _t = run_tool(tool, ctr39, root(39), trash(39), "--role", role, "--apply", role=role)
        after = fingerprint(root(39))
        said39 = "прочитать не удалось" in out and "таблица rules не читается" in out
        case("㊴ свод правил не читается (нет таблицы rules) → --apply без слова: код 2 «прочитать не "
             "удалось», а не «правил нет» и не «правила есть»; дерево не тронуто",
             code == 2 and said39 and before == after,
             f"код {code} (ждём 2) · «прочитать не удалось» с причиной: {said39} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊵ коротких папок нет, есть только похожее ──
        for name in ("12345678901", "1234567890123", "12345678901a"):
            (root(40) / "s" / name / "scratchpad").mkdir(parents=True)
        (root(40) / "s" / num_own).mkdir()
        code, out, _t = run_tool(tool, stand, root(40), trash(40), "--role", role)
        c_b, o_b, _t = run_tool(tool, stand, root(40), trash(40), "--role", role, "--brief")
        old_words = ("(роль — --role): папки нет" in out and "   папки нет — убирать нечего (чат ещё ничего" in out)
        old_brief = f"черновая папка {role}: папки нет (искал по номеру чата" in o_b and "— убирать нечего" in o_b
        quiet = "--folder" not in out and "--folder" not in o_b
        case("㊵ папки чата нет, в каталоге s только похожее на короткую раскладку → прежние слова «папки нет — "
             "убирать нечего», ключ --folder не назван (замер и строка --brief)",
             code == 0 and c_b == 0 and old_words and old_brief and quiet,
             f"коды {code}/{c_b} · прежние слова замера: {old_words} · строки --brief: {old_brief} · --folder не "
             f"назван: {quiet}")

        # ── ㊶ короткие рядом есть, ключа нет ──
        folder(short(41), n("a41"))
        folder(short(41, num_near), n("b41"))
        folder(scratch(41, tid_other), n("o41"))
        before = fingerprint(root(41))
        code, out, _t = run_tool(tool, stand, root(41), trash(41), "--role", role)
        c_b, o_b, _t = run_tool(tool, stand, root(41), trash(41), "--role", role, "--brief")
        c_c, o_c, _t = run_tool(tool, stand, root(41), trash(41), "--role", other)
        c_d, o_d, _t = run_tool(tool, stand, root(41), trash(41), "--role", other, "--brief")
        after = fingerprint(root(41))
        told = [all(x in text for x in ("scratchpad): 2 — номера чата в их пути нет", "«Scratchpad directory»",
                                        f'--role {role} --folder "')) for text in (out, o_b)]
        no_empty = "убирать нечего" not in out and "убирать нечего" not in o_b
        noise = any("--folder" in text or "коротк" in text for text in (o_c, o_d))
        case("㊶ папки по номеру чата нет, рядом две короткие → число, где чат видит свой путь и команда с --folder, "
             "слов «убирать нечего» нет, код 0 (замер и строка --brief); встречный: папка по номеру чата есть → о "
             "коротких ни слова",
             code == 0 and c_b == 0 and len(lines_of(o_b)) == 1 and all(told) and no_empty
             and c_c == 0 and c_d == 0 and bool(sub_line(o_c, n("o41"))) and not noise and before == after,
             f"коды {code}/{c_b} · число, путь и команда в замере и --brief: {told} · «убирать нечего» нет: "
             f"{no_empty} · строк --brief: {len(lines_of(o_b))} · встречный: коды {c_c}/{c_d}, лишних слов: {noise} · "
             f"отпечаток: {'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊷ --folder меряет названную папку, как бы путь ни был записан ──
        folder(short(42), n("w42"), size=3 * MIB)
        folder(short(42, num_near), n("x42"), size=2 * MIB)
        plain = str(short(42))
        spelled = {"как в инструкциях": plain, "«/» и хвостовая": short(42).as_posix() + "/"}
        if os.name == "nt":
            spelled["хвостовая «\\»"] = plain + "\\"
            spelled["другой регистр"] = plain.upper()
            spelled["TEMP как задан"] = str(sandbox / short(42).relative_to(SANDBOX))
        bad42 = []
        for how, spelling in spelled.items():
            code, out, _t = run_tool(tool, stand, root(42), trash(42), "--role", role, "--folder", spelling)
            if code != 0 or not sub_line(out, n("w42")) or sub_line(out, n("x42")):
                bad42.append(how)
            if how == "как в инструкциях":
                named = f"📂 короткая раскладка: {short(42)}" in out and "чья она, по пути не узнать" in out
        c_b, o_b, _t = run_tool(tool, stand, root(42), trash(42), "--role", role, "--brief", "--folder", plain,
                                extra=tiny)
        ok_b = c_b == 0 and "короткая раскладка" in o_b and "пора убрать:" in o_b
        hint = f'--role {role} --folder "{short(42).as_posix()}"' in o_b
        case("㊷ --folder меряет названную папку, соседнюю короткую — нет; путь с хвостовой косой, с «/», в другом "
             "регистре и коротким именем Windows — та же папка; команда уборки в --brief повторяет --folder",
             not bad42 and named and ok_b and hint,
             f"записей пути {len(spelled)}, не приняты: {bad42 or 'нет'} · названа своей раскладкой, сказано сверить "
             f"путь: {named} · строка --brief: код {c_b}, {ok_b} · команда с --folder: {hint}")

        # ── ㊸ --folder с --apply ──
        rm43 = folder(short(43), n("rm43"))
        keep43 = folder(short(43), n("keep43"), seconds_ago=600)
        folder(short(43, num_near), n("near43"))
        before = fingerprint(short(43, num_near))
        code, out, _t = run_tool(tool, stand, root(43), trash(43), "--role", role, "--apply", "--owner-word", word,
                                 "--folder", str(short(43)), role=role)
        after = fingerprint(short(43, num_near))
        moved = (trash(43) / n("rm43")).is_dir() and not rm43.exists()
        case("㊸ --folder с --apply → «убрать» уехала в подменную корзину, свежая оставлена, соседняя короткая папка "
             "не тронута",
             code == 0 and moved and keep43.is_dir() and before == after,
             f"код {code} · «убрать» в подменной корзине: {moved} · свежая на месте: {keep43.is_dir()} · отпечаток "
             f"соседней: {'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊹ отказы ключу --folder ──
        out44 = SANDBOX / f"o44-{token}"
        folder(out44 / "s" / num_own / "scratchpad", n("v44"))       # та же раскладка, но не под корнем
        folder(scratch(44, tid_other), n("i44"))
        folder(short(44, num_near), n("k44"))
        beyond = "вне корня черновых папок"
        shape = "не папка короткой раскладки"
        wants = (("вне корня", str(out44 / "s" / num_own / "scratchpad"), beyond),
                 ("«..» из корня наружу", os.path.join(root(44), "s", "..", "..", out44.name, "s", num_own,
                                                       "scratchpad"), beyond),
                 ("папка по номеру чата", str(scratch(44, tid_other)), shape),
                 ("подпапка короткой", str(short(44, num_near) / n("k44")), shape),
                 ("папки нет", str(short(44)), "названной папки нет"),
                 ("пустой ключ", "", "ключ --folder пуст"))
        before = fingerprint(root(44)) + fingerprint(out44)
        got44 = {}
        for what, named_path, words in wants:
            code, out, _t = run_tool(tool, stand, root(44), trash(44), "--role", role, "--apply", "--owner-word", word,
                                     "--folder", named_path, role=role)
            got44[what] = (code, words in out and "Ничего не тронуто" in out)
        c_m, o_m, _t = run_tool(tool, stand, root(44), trash(44), "--role", role, "--folder", wants[2][1])
        c_b, o_b, _t = run_tool(tool, stand, root(44), trash(44), "--role", role, "--brief", "--folder", wants[0][1])
        c_c, o_c, _t = run_tool(tool, stand, root(44), trash(44), "--contour", "--folder", str(short(44, num_near)))
        after = fingerprint(root(44)) + fingerprint(out44)
        bad44 = {k: v for k, v in got44.items() if v != (2, True)}
        ok_m = c_m == 2 and "находит сам — без этого ключа" in o_m
        ok_b = c_b == 0 and len(lines_of(o_b)) == 1 and beyond in o_b and "замер не сделан" in o_b
        ok_c = c_c == 2 and "--folder с --contour не сочетается" in o_c
        case("㊹ --folder: путь вне корня (и через «..»), папка по номеру чата, подпапка короткой, папки нет, пустой "
             "ключ → код 2 словами, и без --apply тоже; с --contour → код 2; строка --brief — та же причина, код 0; "
             "дерево не тронуто",
             not bad44 and ok_m and ok_b and ok_c and before == after,
             f"отказов {len(got44)}, не так: {bad44 or 'нет'} · без --apply: код {c_m}, {ok_m} · --brief: код {c_b}, "
             f"{ok_b} · --contour: код {c_c}, {ok_c} · отпечаток: "
             f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊺ ссылка в названном пути ──
        junction_ok = True
        far45 = SANDBOX / f"o45-{token}"
        try:
            folder(short(45, num_near), n("near45"))
            folder(far45, n("far45"))
            make_junction(short(45, num_near).parent, short(45).parent)     # ведёт в соседнюю, внутри корня
            make_junction(far45, short(45, num_third))
            make_junction(root(45) / "s", root(451) / "s")
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("㊺ ссылка в пути, названном --folder → код 2",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_ok:
            before = fingerprint(short(45, num_near)) + fingerprint(far45)
            got45 = {}
            for what, tag, number in (("каталог из 12 цифр", 45, num_own), ("scratchpad", 45, num_third),
                                      ("каталог s", 451, num_near)):
                code, out, _t = run_tool(tool, stand, root(tag), trash(45), "--role", role, "--apply", "--owner-word",
                                         word, "--folder", str(short(tag, number)), role=role)
                got45[what] = (code, "ссылка на другое место" in out)
            counted = mod.short_folders(root(45)) == [short(45, num_near)] and mod.short_folders(root(451)) == []
            # ссылка, которой Python не узнал: первая сверка молчит, отказать обязана вторая — по месту на деле
            knows_links, mod.is_link_path = mod.is_link_path, lambda _p: False
            try:
                blind = {what: mod.named_folder(root(45), str(short(45, number)))
                         for what, number in (("наружу корня", num_third), ("к соседу внутри корня", num_own))}
            finally:
                mod.is_link_path = knows_links
            passed45 = [what for what, (seen, why) in blind.items() if seen is not None or "на деле ведёт в другое место" not in why]
            after = fingerprint(short(45, num_near)) + fingerprint(far45)
            bad45 = {k: v for k, v in got45.items() if v != (2, True)}
            case("㊺ в пути, названном --folder, ссылка (каталог s, каталог из 12 цифр, scratchpad) → код 2, цель "
                 "цела, в счёт коротких папок ссылка не идёт; ссылка, которой Python не узнал, — наружу и к соседу — тоже отказ",
                 not bad45 and counted and not passed45 and before == after,
                 f"отказов {len(got45)}, не так: {bad45 or 'нет'} · в счёт не идут: {counted} · неузнанные ссылки, "
                 f"которые прошли: {passed45 or 'нет'} · отпечаток целей: "
                 f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊻ папка по номеру чата и названная ──
        folder(scratch(46), n("o46"), size=MIB)
        folder(short(46), n("w46"), size=3 * MIB)
        folder(short(46, num_near), n("x46"), size=7 * MIB)
        code, out, _t = run_tool(tool, stand, root(46), trash(46), "--role", role, "--folder", str(short(46)))
        c_b, o_b, _t = run_tool(tool, stand, root(46), trash(46), "--role", role, "--brief", "--folder",
                                str(short(46)))
        both = (f"📂 прежняя раскладка: {scratch(46)}" in out and f"📂 короткая раскладка: {short(46)}" in out)
        parts = "── прежняя раскладка: 1.0 МБ ·" in out and "── короткая раскладка: 3.0 МБ ·" in out
        total = "ИТОГ: всего 4.0 МБ" in out and "итог — СУММА по 2 папкам чата" in out
        ok_b = c_b == 0 and "≈4.0 МБ" in o_b and "СУММА по 2 папкам чата" in o_b
        case("㊻ папка по номеру чата и --folder → мерены обе, каждая названа своей раскладкой, итог — «СУММА по 2 "
             "папкам чата» (замер и строка --brief); соседняя короткая не засчитана",
             code == 0 and both and parts and total and ok_b and not sub_line(out, n("x46")),
             f"код {code} · обе названы: {both} · 1.0 и 3.0 МБ: {parts} · итог 4.0 МБ и «СУММА»: {total} · строка "
             f"--brief: код {c_b}, {ok_b}")

        # ── ㊼ --contour ──
        folder(scratch(47), n("l47"))
        folder(short(47), n("s47"))
        folder(short(47, num_near), n("t47"))
        code, out, _t = run_tool(tool, stand, root(47), trash(47), "--contour")
        c_n, o_n, _t = run_tool(tool, stand, root(11), trash(11), "--contour")
        named = "scratchpad): 2 — не мерены" in out
        apart = "ИТОГ: папок 1 " in out and num_own not in out
        case("㊼ --contour называет число коротких папок и не меряет их; встречный: коротких нет — строки нет",
             code == 0 and named and apart and c_n == 0 and "короткой раскладки" not in o_n,
             f"код {code} · число названо: {named} · в итог не вошли: {apart} · встречный: код {c_n}, строки нет: "
             f"{'короткой раскладки' not in o_n}")

        # ── ㊽ каталог чата новой раскладки — ссылка на папку чужого чата ──
        junction_ok = True
        try:
            victim48 = folder(root(48) / hex_a / tid_other / "scratchpad", n("v48"), size=2 * MIB)
            make_junction(root(48) / hex_a / tid_other, root(48) / hex_a / tid)
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("㊽ каталог чата в каталоге из 16 знаков — ссылка на папку чужого чата → код 2",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_ok:
            before = fingerprint(victim48.parent)
            code, out, _t = run_tool(tool, stand, root(48), trash(48), "--role", role)
            c_a, o_a, _t = run_tool(tool, stand, root(48), trash(48), "--role", role, "--apply",
                                    "--owner-word", word, role=role)
            after = fingerprint(victim48.parent)
            told = all("ссылка на другое место" in o and hex_a in o for o in (out, o_a))
            silent = not sub_line(out, n("v48")) and not sub_line(o_a, n("v48"))
            case("㊽ каталог чата в каталоге из 16 знаков — ссылка на папку чужого чата в том же каталоге → код 2, "
                 "папка не мерена, при --apply цела",
                 (code, c_a) == (2, 2) and told and silent and before == after,
                 f"коды замера и уборки: {code} и {c_a} (ждём 2 и 2) · ссылка названа: {told} · подпапки в замере "
                 f"нет: {silent} · отпечаток чужой папки: "
                 f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ── ㊾ один файл под именами в обеих раскладках ──
        o49, n49 = old_scratch(49) / n("o49"), new_scratch(49) / n("n49")
        for d in (o49, n49):
            d.mkdir(parents=True)
        (o49 / "big.bin").write_bytes(b"\0" * (20 * MIB))
        os.link(o49 / "big.bin", n49 / "same.bin")
        for d in (o49, n49):
            age(d, 2 * DAY)
        code, out, _t = run_tool(tool, stand, temp(49) / "claude", trash(49), "--role", role, own_temp=temp(49))
        c_b, o_b, _t = run_tool(tool, stand, temp(49) / "claude", trash(49), "--role", role, "--brief",
                                own_temp=temp(49))
        sizes = "20.0 МБ на диске (по именам файлов 40.0 МБ"
        in_itog = any(x.startswith("ИТОГ: всего " + sizes) for x in out.splitlines())
        case("㊾ файл 20 МиБ под именами в обеих раскладках (жёсткая ссылка) → на диске 20.0 МБ, по именам 40.0 МБ: "
             "итог замера и строка --brief",
             code == 0 and c_b == 0 and in_itog and "≈" + sizes in o_b,
             f"код {code}/{c_b} · итог замера: {in_itog} · --brief: {'≈' + sizes in o_b}")

        # ── ㊿ папка не на своём томе: функции копии инструмента, том подменён ──
        near50, far50 = folder(scratch(50), n("near")).parent, folder(new_scratch(50), n("far")).parent
        here = mod.folders_off_volume([near50, far50])
        cleanup = argparse.Namespace(owner_word=word, word_hour_reason=None)
        kept_env = {k: os.environ.get(k) for k in ("MEZO_TRASH_DIR", "MEZO_SCRATCH_ROOT", "MEZO_CONTAINER")}
        os.environ.update(MEZO_TRASH_DIR=str(trash(50)), MEZO_SCRATCH_ROOT=str(root(50)), MEZO_CONTAINER=str(stand))
        real_device = mod.device_of
        try:
            said_own, said_away = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(said_own):
                code_own = mod.apply_cleanup(cleanup, [], [near50, far50], time.time(), db)
            mod.device_of = lambda path: 2 if Path(path) == far50 else 1
            away = mod.folders_off_volume([near50, far50])
            with contextlib.redirect_stdout(said_away):
                code_away = mod.apply_cleanup(cleanup, [], [near50, far50], time.time(), db)
        finally:
            mod.device_of = real_device
            for k, v in kept_env.items():
                os.environ.pop(k, None) if v is None else os.environ.update({k: v})
        refused50 = "УБОРКА НЕ НАЧАТА" in said_away.getvalue() and str(far50) in said_away.getvalue()
        case("㊿ папка чата не на том томе, что назван буквой диска в её пути → уборка не начата, код 2, папка "
             "названа; встречный: обе на своём томе — уборка идёт",
             here == [] and away == [far50] and code_away == 2 and refused50
             and code_own == 0 and "ИТОГ УБОРКИ" in said_own.getvalue(),
             f"том подменён: код {code_away} (ждём 2), папка названа: {refused50} · тома настоящие: код {code_own} "
             f"(ждём 0), лишних папок: {len(here)}")

        # ── Ⓐ --contour: каталог из 16 знаков сам ссылка ──
        junction_ok = True
        target_a = SANDBOX / f"ja-{token}"
        try:
            folder(root("A") / hex_a / tid / "scratchpad", n("l"))
            folder(target_a / tid_closed / "scratchpad", n("j"), size=2 * MIB)
            make_junction(target_a, root("A") / hex_b)
        except (OSError, ImportError, AttributeError) as e:
            junction_ok = False
            unmeasured("Ⓐ --contour называет каталог из 16 знаков, который сам ссылка",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_ok:
            before = fingerprint(target_a)
            code, out, _t = run_tool(tool, stand, root("A"), trash("A"), "--contour")
            after = fingerprint(target_a)
            named = f"каталог новой раскладки сам ссылка на другое место: {hex_b}" in out
            c_n, o_n, _t = run_tool(tool, stand, root(27), trash(27), "--contour")
            case("Ⓐ --contour называет каталог из 16 знаков, который сам ссылка, и не меряет его; цель цела; "
                 "встречный: ссылки нет — строки нет",
                 code == 0 and named and "ИТОГ: папок 1 " in out and tid_closed not in out and before == after
                 and c_n == 0 and "сам ссылка на другое место" not in o_n,
                 f"код {code} · каталог назван: {named} · в итоге одна папка: {'ИТОГ: папок 1 ' in out} · отпечаток "
                 f"цели: {'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)} · встречный: код "
                 f"{c_n}, строки нет: {'сам ссылка на другое место' not in o_n}")

        # ── Ⓑ ссылка внутри подпапки ──
        junction_b = True
        target_b, holder, plain = SANDBOX / f"jb-{token}", n("with"), n("plain")
        try:
            folder(target_b, "keep", size=MIB)
            top_b = folder(scratch("B"), holder)
            (top_b / "sub").mkdir()
            make_junction(target_b, top_b / "sub" / "out")
            for d in (top_b / "sub", top_b):          # не age(): os.walk прошёл бы по ссылке
                touch(d, 2 * DAY)
            folder(scratch("B"), plain)
        except (OSError, ImportError, AttributeError) as e:
            junction_b = False
            unmeasured("Ⓑ ссылка внутри подпапки названа в плане уборки",
                       f"ссылку-junction создать не вышло ({e}) — случай не подделывается")
        if junction_b:
            before = fingerprint(target_b)
            code, out, _t = run_tool(tool, stand, root("B"), trash("B"), "--role", role)
            after = fingerprint(target_b)
            row_with = next((l for l in lines_of(out) if holder in l and "убрать" in l), "")
            row_plain = next((l for l in lines_of(out) if plain in l and "убрать" in l), "")
            named = (f"внутри ссылка на другое место: {os.path.join('sub', 'out')} → {target_b}" in row_with
                     and "её цель остаётся" in row_with)
            silent = bool(row_plain) and "внутри ссылка" not in row_plain
            case("Ⓑ ссылка внутри подпапки, которую пора убрать → в плане названы её путь и цель; цель цела; "
                 "встречный: ссылки нет — слов нет",
                 code == 0 and named and silent and before == after,
                 f"код {code} · ссылка названа: {named} · соседняя подпапка без лишних слов: {silent} · отпечаток цели: "
                 f"{'равен' if before == after else 'ИЗМЕНИЛСЯ — ' + fp_diff(before, after)}")

        # ═══ ИТОГ: счёт случаев и покрытие поломками — из словаря, а не числом в тексте ═══
        covered = set().union(*(set(v) for v in BREAK_FAILS.values()))
        covered_run = [x for x in RUN_IDS if x in covered]
        uncovered = [x for x in RUN_IDS if x not in covered]
        unknown = sorted(covered - set(RUN_IDS) - set(SKIPPED))
        print("")
        mismatch = False
        if break_name:
            expected_fail = set(BREAK_FAILS[break_name])
            actual_fail = set(FAILED)
            mismatch = expected_fail != actual_fail
            if not mismatch:
                print(f"🧪 ожидание поломки «{break_name}» ПОДТВЕРДИЛОСЬ: провалены ровно "
                      f"{' '.join(x for x in RUN_IDS if x in actual_fail)}")
                # Поломка поймана как записано — стенд с копией живой базы хранить незачем;
                # код выхода прежний (карточка #657, пункт (3), записка #5437)
                mezo_stand.expected_break()
            else:
                print(f"⚠️ ожидание поломки «{break_name}» НЕ ПОДТВЕРДИЛОСЬ: ждали "
                      f"{' '.join(sorted(expected_fail)) or 'ничего'}, провалены "
                      f"{' '.join(x for x in RUN_IDS if x in actual_fail) or 'ничего'}")
        print(f"ИТОГ: {GREENS} из {CASES} · различающих {DIFFER}, из них покрыто нарочной поломкой "
              f"из словаря {len(covered_run)} (список провалов каждой поломки записан до прогона; "
              f"совпадение проверяет прогон с --break <имя>) · ни одной поломкой не покрыты: "
              f"{' '.join(uncovered) if uncovered else 'нет'}"
              + (f" · не проверены: {' '.join(SKIPPED)}" if SKIPPED else ""))
        if unknown:
            print(f"⚠️ словарь поломок расходится со случаями: номера без случая — {' '.join(unknown)}")
        if GREENS != CASES or mismatch:
            return 1
        if SKIPPED:
            # Пропуск при принятом вердикте — не отказ мерить: стенды убираются (карточка #729).
            # Через getattr: часть приёмок берёт mezo_stand из УСТАНОВЛЕННОГО каталога контура
            # (mezo_paths.live_scripts), и до установки он там прежний — прямой вызов ронял
            # приёмку на AttributeError (поймано прогоном 13.11). Прежний помощник сохранит
            # стенд по-старому, и об этом сказано СТРОКОЙ, а не молчанием.
            declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
            if declare_skips is None:
                print("⚠️ mezo_stand испытуемого каталога старше этой приёмки: объявления "
                      "о пропуске в нём нет — стенды останутся как при отказе мерить "
                      "(карточка #729)")
            else:
                declare_skips()
            return 2
        return 0
    finally:
        if SANDBOX is not None:
            unlink_junctions(SANDBOX)
        mezo_stand.release(sandbox)


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
