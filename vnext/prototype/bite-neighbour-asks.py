#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-neighbour-asks — приёмка проверки «вопросы соседей без нашего ответа».

ЗАЧЕМ. 18.08 первый живой обмен с контуром tapas показал: проверка моста смотрела ТОЛЬКО
в наш репозиторий, а сосед пишет в СВОЮ исходящую папку — в своём. Его вопрос был для нас
невидим, и всё это время у нас было зелено. Здесь испытывается починка: видит ли проверка
чужую исходящую, молчит ли она, когда ответ уже положен, и говорит ли вслух, когда сосед
записан, а смотреть некуда.

⑭ (карточка #684): у соседа второе устройство папки моста — <контейнер>/bridges/<папка>, как
у контура onto. Вопрос в ней виден, «исходящей папки не нашлось» не печатается. Нарочная поломка
в том же прогоне: в копии sync_backoff.py стенда перечень устройств урезан до первого — ⑭ обязан
провалиться (проверка берёт перечень оттуда же, откуда обход писем при чтении ленты).

    python <КОНТУР>/vnext-tools/bite-neighbour-asks.py
"""
from __future__ import annotations

import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402 — какой каталог инструментов испытуем (карточка #682)

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

CASES = DIFFER = 0


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += 1 if differ else 0
    print(("✅ " if ok else "🔴 ") + title)
    print("   " + detail)
    return ok


def build(tmp: pathlib.Path, with_ask: bool, with_answer: bool, with_box: bool,
          root_layout: bool = False):
    """Собирает две стороны: наш контур и соседа. Возвращает путь к нашему guard-all.
    root_layout — папка моста соседа во втором устройстве: <сосед>/bridges/atlas-neigh (карточка #684)."""
    # Каталог группы ищется ПОДЪЁМОМ ПО ПРИЗНАКУ, а не угадыванием глубины:
    # у копии в публичном образце «два уровня вверх» указывают в пустоту,
    # и приёмка падала ещё до первого случая (замер 2026-08-19 16:34 UTC).
    live = mezo_paths.container_root(__file__) / ".mezosync"
    ours = tmp / "atlas"
    # Инструменты стенда — из ИСПЫТУЕМОГО каталога (mezo_target), а не из живого контура: иначе
    # прогон «по клону» испытывал живые скрипты и молчал о клоне (карточка #682, Э7 #681).
    shutil.copytree(mezo_target.scripts_root(), ours / ".mezosync" / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__"))
    # адрес службы испытуемого места: общий прогон читает базу через неё, без службы он останавливается на первом чтении
    lost = mezo_stand.give_service(mezo_target.scripts_root(), ours / ".mezosync" / "scripts")
    if lost:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {lost}")
    mezo_stand.snapshot_db(live / "mezosync.db", ours / ".mezosync" / "mezosync.db")
    ourbox = ours / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
    ourbox.mkdir(parents=True)
    if with_answer:
        # ⚠️ ИМЕНА РАЗНЫЕ НАМЕРЕННО: второе слово — КОМУ файл адресован, у вопроса
        # это мы, у ответа — сосед. Первая редакция ждала «answer.atlas.…»,
        # которого не бывает по построению, и не видела готовых ответов.
        (ourbox / "answer.neigh.thing.md").write_text("ответ", encoding="utf-8")

    theirs = tmp / "neigh"
    (theirs / ".mezosync").mkdir(parents=True)
    # база-признак — настоящий файл (заголовок SQLite), не пустышка 0 байт: пустую поиск корня
    # с 06.10 пропускает (починка (б), карточка #678)
    marker = sqlite3.connect(theirs / ".mezosync" / "mezosync.db")
    marker.execute("PRAGMA user_version = 1")
    marker.close()
    if with_box:
        box = (theirs / "bridges" / "atlas-neigh" if root_layout
               else theirs / "neigh.archs" / ".mezosync" / "bridges" / "neigh-atlas")
        box.mkdir(parents=True)
        if with_ask:
            (box / "ask.atlas.thing.md").write_text("вопрос", encoding="utf-8")

    con = sqlite3.connect(ours / ".mezosync" / "mezosync.db")
    # ⚖️ Имя СВОЕЙ группы приёмка назначает в своей копии сама (карточка #667): на пустом
    # новом контуре meta.group_name несёт имя СБОРКИ, а не «atlas», и проверка (our_group
    # в guard-all.py) не узнаёт вопросы «ask.atlas.…», которые строит эта приёмка, своими —
    # случаи ①②⑤⑨⑫⑬ краснели там не от поломки, а от чужого имени в снимке базы.
    con.execute("INSERT INTO meta (key, value) VALUES ('group_name', 'atlas') "
                "ON CONFLICT(key) DO UPDATE SET value = 'atlas'")
    con.execute("DELETE FROM cross_links")
    con.execute("INSERT INTO cross_links (source_group, target_group, target_db_path, description)"
                " VALUES ('atlas','neigh',?,'проба')",
                (str(theirs / ".mezosync" / "mezosync.db"),))
    con.commit()
    con.close()
    return ours / ".mezosync" / "scripts" / "guard-all.py"


def bridge_part(out: str) -> str:
    """Только строки про вопросы соседей. 🪤 Первая редакция случаев ⑩–⑪ искала имя файла
    во ВСЁМ выводе и краснела на посторонней строке: то же имя законно называет соседняя
    проверка — «записки без разбора». Приёмка обязана спрашивать ровно о своём предмете,
    иначе она краснеет от чужой исправной работы и учит не верить красному."""
    wanted = ("мост соседей", "вопросы без ответа", "лежит ", "ждут ")
    return "\n".join(line for line in out.splitlines()
                     if any(s in line for s in wanted))


def run(guard) -> str:
    r = subprocess.run([sys.executable, str(guard), "--full", "--skip", "drift,память,чтение ленты"],
                       capture_output=True, text=True, encoding="utf-8", timeout=300,
                       env=mezo_stand.stand_env(guard.parents[2]))  # стенд — контур, где лежит его guard-all
    return (r.stdout or "") + (r.stderr or "")


def main() -> int:
    ok = True
    tmp = mezo_stand.new("bite-neigh-")
    try:
        out = run(build(tmp / "a", with_ask=True, with_answer=False, with_box=True))
        ok &= case("① вопрос в ИСХОДЯЩЕЙ СОСЕДА виден, хотя лежит в чужом репозитории",
                   "ask.atlas.thing.md" in out,
                   "именно этого проверка не умела до 18.08: сосед пишет у себя, "
                   "а у нас всё проходит — вопрос мог пролежать сколько угодно", differ=True)

        out = run(build(tmp / "b", with_ask=True, with_answer=True, with_box=True))
        ok &= case("② ответ с ДРУГИМ адресатом в имени всё равно считается ответом",
                   "отвечен" in out,
                   "замер 18.08: четыре ответа лежали готовыми (29 и 39 КБ), а признак "
                   "показывал вопросы неотвеченными — и через 48 ч провалил бы проверку контура на "
                   "СДЕЛАННОЙ работе. Худший вид тревоги: он учит не верить провалам", differ=True)

        # ⑤ ОДИН ВОПРОС, ОТВЕЧЕННЫЙ ВДВОЁМ более узкими темами.
        d5 = tmp / "e"
        guard5 = build(d5, with_ask=True, with_answer=False, with_box=True)
        (d5 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
         / "answer.neigh.thing-first-half.md").write_text("половина", encoding="utf-8")
        out = run(guard5)
        ok &= case("⑤ вопрос, отвечённый файлом с более УЗКОЙ темой, не числится ошибкой",
                   "отвечен" in out,
                   "вопрос про две роли отвечают двое, каждый про свою: требовать дословного",
                   differ=True)

        out = run(build(tmp / "c", with_ask=False, with_answer=False, with_box=True))
        ok &= case("③ на пустой папке проверка не выдумывает вопросов",
                   "вопросов без ответа нет" in out,
                   "контроль: если бы она проваливалась на пустом месте, провалы перестали бы читать",
                   differ=True)

        # ⑥ ОБМЕН СТАРОГО ВИДА: у соседа своей папки нет, его вопрос лежит в НАШЕЙ.
        # 🪤 Замер 18.08: у соседа, с которым обмен идёт с июля, папки в его контуре нет —
        # и проверка говорила «смотреть некуда», успокаиваясь на этом. А в нашей папке лежал
        # его вопрос от 13.08 с ЕГО ЖЕ сроком 03.09, никем не разобранный 126 часов.
        d6 = tmp / "f"
        guard6 = build(d6, with_ask=False, with_answer=False, with_box=False)
        (d6 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
         / "ask.neigh-old-shape-topic.md").write_text("вопрос старого вида", encoding="utf-8")
        out = run(guard6)
        ok &= case("⑥ вопрос соседа в НАШЕЙ папке (обмен старого вида) виден, а не списан",
                   "old-shape-topic" in out,
                   "«у соседа нет папки» не значит «он не спрашивал»: 126 часов молчания "
                   "выглядели порядком именно из-за этого", differ=True)

        # ⑦ ОБМЕН СТАРОГО ВИДА, ВОПРОС ОТВЕЧЕН — вердикт обязан быть ОПРЕДЕЛЁННЫМ.
        # 🪤 Заявка @OPSSRE #221 (19.08 09:00 UTC), поданная сразу после его же ответа соседям:
        # оба вопроса AIA были отвечены и лежали на месте, а прогон печатал ровно одну строку —
        # «исходящей папки не нашлось». Отвеченный вопрос старого вида не печатался НИКАК:
        # ветка сличения тем жила только у соседа со своей папкой, здесь стоял молчаливый
        # `continue`. Роль не могла узнать из прогона ни «отвечено», ни «ждёт» — а это две
        # разные вещи, и молчание похоже на вторую.
        d7 = tmp / "g"
        guard7 = build(d7, with_ask=False, with_answer=False, with_box=False)
        box7 = d7 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
        (box7 / "ask.neigh-old-shape-topic.md").write_text("вопрос старого вида", encoding="utf-8")
        (box7 / "answer.neigh.old-shape-topic.md").write_text("ответ", encoding="utf-8")
        out = run(guard7)
        ok &= case("⑦ вопрос старого вида, на который ОТВЕТИЛИ, назван отвеченным поимённо",
                   "«ask.neigh-old-shape-topic.md» отвечен" in out,
                   "различающий против ⑥: там тот же вопрос БЕЗ ответа назван ждущим. "
                   "Если бы обе ветки молчали одинаково, сделанная работа и несделанная "
                   "выглядели бы одним и тем же", differ=True)
        ok &= case("⑧ при этом строка про обмен старого вида НЕ ИСЧЕЗЛА",
                   "обмен СТАРОГО ВИДА" in out and "отвечено 1" in out,
                   "⛔ запрещённый способ закрыть заявку #221 — убрать предупреждение, "
                   "не научив сличать: тогда молчание стало бы выглядеть успехом. "
                   "Здесь проверяется, что чинили сличение, а не глушили строку", differ=True)

        # ⑨ ВОПРОС, АДРЕСОВАННЫЙ ТРЕТЬЕЙ СТОРОНЕ, НАС НЕ КАСАЕТСЯ.
        # 🪤 Найдено соседом 19.08 11:48 UTC на себе: наша проверка смотрит ВСЕ папки обмена
        # в чужом контейнере, включая мосты, к которым читатель не сторона. У контура tapas
        # это дало шесть чужих вопросов (наш обмен с третьим контуром) и КРАСНОЕ, которое
        # нельзя погасить никаким своим действием: ответить нельзя — вопросы не их, удалить
        # нельзя — файлы чужие, ждать бесполезно — им 578 часов. И оно держало закрытыми
        # их ворота перед отправкой.
        d9 = tmp / "h"
        guard9 = build(d9, with_ask=True, with_answer=False, with_box=True)
        (d9 / "neigh" / "neigh.archs" / ".mezosync" / "bridges" / "neigh-atlas"
         / "ask.third.not-our-business.md").write_text("вопрос третьей стороне",
                                                       encoding="utf-8")
        out = run(guard9)
        ok &= case("⑨ вопрос, адресованный ТРЕТЬЕЙ стороне, не вменяется нам",
                   "not-our-business" not in out and "ask.atlas.thing.md" in out,
                   "различающий: в той же папке лежат наш вопрос и чужой — первый виден, "
                   "второй не вменяется. Иначе контур получает провал вечно по долгу, который "
                   "не его и который он не может закрыть ничем", differ=True)

        # ⑩ НАШ СОБСТВЕННЫЙ ВОПРОС К СОСЕДУ НЕ ВМЕНЯЕТСЯ НАМ КАК ЕГО.
        # 🪤 Найдено 22.08 на живых файлах. Второе слово имени значит РАЗНОЕ у двух
        # соглашений: у старого («ask.кто-тема.md», общая папка, писали обе стороны) это
        # АВТОР, у нового («ask.кому.тема.md», своя исходящая) — АДРЕСАТ. Проверка знала
        # одно правило и применяла его ко всем именам: два наших письма к соседу числились
        # его вопросами к нам и должны были покраснеть через 48 ч как «мы не ответили» —
        # на свои же письма. Погасить это нельзя ничем: ответить себе, удалить своё письмо
        # или ждать — всё мимо, а роль научится не верить красному.
        d10 = tmp / "i"
        guard10 = build(d10, with_ask=False, with_answer=False, with_box=False)
        box10 = d10 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
        (box10 / "ask.neigh.our-own-letter.md").write_text("наш вопрос к соседу",
                                                          encoding="utf-8")
        out = bridge_part(run(guard10))
        ok &= case("⑩ НАШ вопрос к соседу (новое имя) не вменяется нам как его вопрос",
                   "our-own-letter" not in out,
                   "иначе контур получает провал за то, что не ответил на собственное письмо, "
                   "и погасить это нельзя ни одним своим действием", differ=True)

        # ⑪ ВСТРЕЧНЫЙ К ⑩, И ОН ВАЖНЕЕ САМОГО ⑩: различает ли проверка ВИД ИМЕНИ или просто
        # разучилась смотреть в нашу папку. Оба файла лежат в ОДНОЙ папке — виден обязан
        # быть ровно один.
        d11 = tmp / "j"
        guard11 = build(d11, with_ask=False, with_answer=False, with_box=False)
        box11 = d11 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-neigh"
        (box11 / "ask.neigh.our-own-letter.md").write_text("наш вопрос", encoding="utf-8")
        (box11 / "ask.neigh-his-old-letter.md").write_text("его вопрос", encoding="utf-8")
        out = bridge_part(run(guard11))
        ok &= case("⑪ ВСТРЕЧНЫЙ: в ТОЙ ЖЕ папке его вопрос старого вида — виден",
                   "his-old-letter" in out and "our-own-letter" not in out,
                   "без него ⑩ прошёл бы и от того, что проверка вовсе перестала смотреть "
                   "в нашу папку: тогда чинили бы не различение, а слепоту", differ=True)

        # ⑫ ОТВЕТ ДРУГОМУ СОСЕДУ НЕ ГАСИТ ВОПРОС ЭТОГО.
        # 🪤 Прежняя редакция собирала имена ответов ПЛОСКО по всем папкам моста и теряла,
        # кому ответ адресован. Сегодня в двух мостах разом живут темы про одно и то же —
        # совпадение перестало быть умозрительным. Цена ошибки: вопрос числится отвеченным,
        # сосед ждёт, а прогон зелен.
        d12 = tmp / "k"
        guard12 = build(d12, with_ask=True, with_answer=False, with_box=True)
        foreign_box = (d12 / "atlas" / "atlas.archs" / ".mezosync" / "bridges" / "atlas-third")
        foreign_box.mkdir(parents=True)
        (foreign_box / "answer.third.thing.md").write_text("ответ ТРЕТЬЕМУ контуру",
                                                     encoding="utf-8")
        out = run(guard12)
        ok &= case("⑫ ответ ДРУГОМУ соседу не засчитывается ответом этому",
                   "ask.atlas.thing.md" in out and "отвечен" not in out,
                   "тема та же, адресат другой: засчитать — значит объявить сделанным то, "
                   "чего сосед не получал", differ=True)

        # ⑬ 🩸 РЕГРЕССИЯ, НАЙДЕННАЯ СОСЕДЯМИ 23.08 16:58 UTC — и просьба назвать свойство
        # ЯВНО, а не покрыть случайно. Их замер: контур БЕЗ каталога согласования, мост
        # видит ВОПРОСЫ и не видит ОТВЕТЫ ⇒ пять ложных красных на сделанной работе.
        # ⛔ Это хуже, чем «мост не проверяется вовсе»: пробел заметен, а уверенное ложное
        # красное на сделанном учит НЕ ВЕРИТЬ КРАСНОМУ.
        # 🎯 Их класс, забираю дословно: ПРИЁМКА ЛОВИТ ТО, ЧТО ЕЙ ПОКАЗАЛИ, И МОЛЧИТ
        # О ТОМ, ЧЕГО В НЕЙ НЕТ. Двенадцать случаев выше уже идут без каталога
        # согласования — но НИ ОДИН этого не утверждал, и свойство держалось случайно.
        # ⚖️ Причина была в том, что мост отсчитывался от каталога согласования; теперь он
        # ищется своим признаком (`_папки_моста`). Случай стережёт, чтобы связь не вернули.
        d13 = tmp / "l"
        guard13 = build(d13, with_ask=True, with_answer=True, with_box=True)
        absent_dirs = [p for p in (d13 / "atlas").rglob("coordination") if p.is_dir()]
        for p in absent_dirs:
            shutil.rmtree(p)
        out13 = bridge_part(run(guard13))
        # ⚠️ Условие опыта ПРОВЕРЯЕТСЯ, а не предполагается: сегодня стенд каталога
        #    согласования не создаёт вовсе, и «снесено 0» — это правда. Но зелёное,
        #    держащееся на устройстве стенда, замолчит в день, когда стенд начнёт его
        #    создавать. Поэтому отсутствие каталога — ЧАСТЬ условия случая.
        left_dirs = [p for p in (d13 / "atlas").rglob("coordination") if p.is_dir()]
        ok &= case("⑬ БЕЗ каталога согласования мост видит и вопрос, И ОТВЕТ на него",
                   not left_dirs and "отвечен" in out13 and "без ответа нет" in out13,
                   f"каталогов согласования снесено {len(absent_dirs)}, осталось "
                   f"{len(left_dirs)} (условие опыта проверено); строка: "
                   f"{(out13.splitlines() or ['(пусто)'])[0][:110]}", differ=True)

        out = run(build(tmp / "d", with_ask=True, with_answer=False, with_box=False))
        ok &= case("④ сосед записан, а папки обмена нет — сказано вслух, а не молчанием",
                   "исходящей папки не нашлось" in out,
                   "молчание здесь неотличимо от «вопросов нет», а это разные вещи: "
                   "во втором случае мы просто не туда смотрим", differ=True)

        # ⑭ ВТОРОЕ УСТРОЙСТВО ПАПКИ МОСТА (карточка #684): у контура onto папки моста лежат
        # в корне контура. Проверка знала одно устройство и говорила «исходящей папки не
        # нашлось» о соседе, чьи письма лежали на месте.
        guard14 = build(tmp / "m", with_ask=True, with_answer=False, with_box=True, root_layout=True)
        out14 = bridge_part(run(guard14))
        seen14 = case("⑭ вопрос в папке ВТОРОГО устройства (<сосед>/bridges/atlas-neigh) виден",
                      "ask.atlas.thing.md" in out14 and "исходящей папки не нашлось" not in out14,
                      f"строка: {(out14.splitlines() or ['(пусто)'])[0][:110]}", differ=True)
        ok &= seen14
        # нарочная поломка в том же стенде: перечень устройств урезан до первого. Гоняется только
        # на исправной проверке — у не прошедшей ⑭ мерить чувствительность нечего.
        sb = guard14.parent / "sync_backoff.py"
        text = sb.read_text(encoding="utf-8")
        anchor = 'BRIDGE_LAYOUTS = ("*/.mezosync/bridges/*", "bridges/*")'
        if not seen14:
            print("⚪ поломка ⑭ не гонялась: проверка сама не прошла ⑭")
        elif text.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: поломку ⑭ некуда вложить — образец найден {text.count(anchor)} раз "
                  f"в {sb.name}")
            return 2
        else:
            sb.write_text(text.replace(anchor, 'BRIDGE_LAYOUTS = ("*/.mezosync/bridges/*",)'),
                          encoding="utf-8")
            out14b = bridge_part(run(guard14))
            ok &= case("⑭-поломка: перечень устройств без второго — ⑭ проваливается",
                       "ask.atlas.thing.md" not in out14b and "исходящей папки не нашлось" in out14b,
                       "проверка берёт перечень из sync_backoff.py: урезанный перечень обязан вернуть "
                       "прежнюю слепоту, иначе ⑭ проходил бы по другой причине", differ=True)
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    print()
    print((f"✅ ВОПРОСЫ СОСЕДЕЙ — ПРИНЯТО — случаев {CASES}, различающих {DIFFER}" if ok
           else f"🔴 НЕ ПРИНЯТО — случаев {CASES}, различающих {DIFFER}"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
