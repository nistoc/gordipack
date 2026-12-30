#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: проверка моста говорит, СКОЛЬКО РАЗ записан ответ (карточка #245).

🎯 КЛАСС. Имя файла ответа задано ТЕМОЙ вопроса ⇒ второй отвечающий физически пишет туда
же, куда первый, и его запись неотличима от правки. Живой случай 22.08: два ответа на один
вопрос легли под одним именем с разницей в три с половиной часа, второй затёр первый,
а проверка обе минуты говорила «отвечен» — и оба раза ПРАВДУ: она сверяет имена тем, имя
после перезаписи то же. Ни до, ни после ничего не покраснело.

⚖️ ЛЕЧИМ МОЛЧАНИЕ, А НЕ ДОПОЛНЕНИЕ: запрет перезаписи отказал бы в законной работе.

Случаи (различающий = обязан ответить ИНАЧЕ, а не одинаково):
  ① контроль: ответ записан ОДИН раз — лишней строки нет, и видно, что смотрели
  ② ответ переписан → названы число записей и оба часа                     РАЗЛИЧАЮЩИЙ
  ③ часы в UTC, а не в зоне машины                                          РАЗЛИЧАЮЩИЙ
  ④ папка моста вне репозитория → «НЕ ЗНАЮ», а не «записан однажды»         РАЗЛИЧАЮЩИЙ
  ⑤ история не читается → та же честность, с причиной                       РАЗЛИЧАЮЩИЙ
  ⑥ ВСТРЕЧНЫЙ: вопрос СОСЕДА, лежащий в ЕГО репозитории, историю не получает РАЗЛИЧАЮЩИЙ

⛔ Живого контура не касается: контур, сосед и репозиторий — во временном каталоге.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402 — пути машины выводятся, не впечатаны (#153)

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии

CASES = DIFFER = 0


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if ok else '🔴'} {title}")
    print(f"   {detail}")
    return ok


def git(root, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="проба", GIT_AUTHOR_EMAIL="p@p",
               GIT_COMMITTER_NAME="проба", GIT_COMMITTER_EMAIL="p@p")
    if when:                    # час записи задаём явно: приёмка не должна зависеть от «сейчас»
        env["GIT_AUTHOR_DATE"] = when
        env["GIT_COMMITTER_DATE"] = when
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, encoding="utf-8", timeout=120, env=env)


def make_stand(tmp: pathlib.Path, with_repo=True) -> tuple:
    """Наш контур + сосед со своей исходящей. → (guard-all, наша папка, папка соседа)."""
    live = mezo_paths.container_root(__file__) / ".mezosync"
    tested = mezo_target.scripts_root()
    our_root = tmp / "atlas"
    shutil.copytree(tested, our_root / ".mezosync" / "scripts")
    # адрес службы испытуемого места: общий прогон читает базу через неё, без службы он останавливается на первом чтении
    lost = mezo_stand.give_service(tested, our_root / ".mezosync" / "scripts")
    if lost:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {lost}")
    mezo_stand.snapshot_db(live / "mezosync.db", our_root / ".mezosync" / "mezosync.db")
    archs = our_root / "atlas.archs"
    our_box = archs / ".mezosync" / "bridges" / "atlas-neigh"
    our_box.mkdir(parents=True)

    neigh_root = tmp / "neigh"
    (neigh_root / ".mezosync").mkdir(parents=True)
    # база-признак — настоящий файл (заголовок SQLite), не пустышка 0 байт: пустую поиск корня
    # с 06.10 пропускает (починка (б), карточка #678)
    marker = sqlite3.connect(neigh_root / ".mezosync" / "mezosync.db")
    marker.execute("PRAGMA user_version = 1")
    marker.close()
    their_box = neigh_root / "neigh.archs" / ".mezosync" / "bridges" / "neigh-atlas"
    their_box.mkdir(parents=True)

    con = sqlite3.connect(our_root / ".mezosync" / "mezosync.db")
    # ⚖️ Имя СВОЕЙ группы — своё, а не унаследованное из снимка базы контура (карточка
    # #667): на пустом новом контуре meta.group_name несёт имя СБОРКИ, а не «atlas», и
    # признак «наш вопрос» / «наш ответ» в guard-all.py (our_group, _own_name) перестаёт
    # узнавать вопросы с адресатом «atlas», которых строит эта приёмка. Приёмка — хозяин
    # своей копии базы: имя группы в НЕЙ назначает сама, а не берёт из снимка.
    con.execute("INSERT INTO meta (key, value) VALUES ('group_name', 'atlas') "
                "ON CONFLICT(key) DO UPDATE SET value = 'atlas'")
    con.execute("DELETE FROM cross_links")
    con.execute("INSERT INTO cross_links (source_group, target_group, target_db_path,"
                " description) VALUES ('atlas','neigh',?,'проба')",
                (str(neigh_root / ".mezosync" / "mezosync.db"),))
    con.commit()
    con.close()
    if with_repo:
        git(archs, "init", "-q")
    return our_root / ".mezosync" / "scripts" / "guard-all.py", our_box, their_box


def write_file(folder, name, text, when=None):
    (folder / name).write_text(text, encoding="utf-8")
    root = folder.parents[2]
    if (root / ".git").exists():
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", f"запись {name}", when=when)


def run(guard) -> str:
    r = subprocess.run([sys.executable, str(guard), "--full", "--skip", "drift,память,чтение ленты"],
                       capture_output=True, text=True, encoding="utf-8", timeout=600,
                       env=mezo_stand.stand_env(guard.parents[2]))  # стенд — контур, где лежит его guard-all
    return (r.stdout or "") + (r.stderr or "")


def main() -> int:
    ok = True
    tmp = mezo_stand.new("bite-answer-over-")
    try:
        # ① КОНТРОЛЬ: один ответ — лишней строки нет. Без него краснота ниже ничего
        #    не значит: молчать можно и от того, что проверка не смотрит вовсе.
        guard, ours, theirs = make_stand(tmp / "a")
        write_file(theirs, "ask.atlas.тема.md", "вопрос", when="2026-08-20T10:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "ответ", when="2026-08-20T11:00:00+0000")
        out = run(guard)
        ok &= case("① контроль: ответ записан ОДИН раз — лишней строки нет",
                   "отвечен НАШИМ ответом" in out and "ПЕРЕПИСЫВАЛСЯ" not in out,
                   "«ничего не нашёл» и «ничего не искал» обязаны различаться: вопрос "
                   "при этом назван отвеченным")

        # ② ПЕРЕЗАПИСЬ — та самая молчаливая потеря.
        guard, ours, theirs = make_stand(tmp / "b")
        write_file(theirs, "ask.atlas.тема.md", "вопрос", when="2026-08-20T10:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "первый ответ", when="2026-08-20T11:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "второй ответ", when="2026-08-20T14:30:00+0000")
        out = run(guard)
        ok &= case("② ответ переписан — названы число записей и оба часа",
                   "ПЕРЕПИСЫВАЛСЯ" in out and "записей 2" in out
                   and "20.08 14:30" in out and "20.08 11:00" in out,
                   "иначе потеря чужого ответа происходит без отказа и без провала",
                   differ=True)

        # ③ ЧАСЫ В UTC. 🪤 Найдено на СВОЁМ выводе через минуту после первой печати:
        #    строка называла локальное время автора записи без зоны — ровно тот дефект,
        #    за который в этом же прогоне краснеет соседняя проверка.
        guard, ours, theirs = make_stand(tmp / "c")
        write_file(theirs, "ask.atlas.тема.md", "вопрос", when="2026-08-20T10:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "раз", when="2026-08-20T12:00:00+0500")
        write_file(ours, "answer.neigh.тема.md", "два", when="2026-08-20T20:00:00-0700")
        out = run(guard)
        ok &= case("③ часы в UTC, а не в зоне записи",
                   "20.08 07:00 UTC" in out and "21.08 03:00 UTC" in out,
                   "записи сделаны в зонах +05:00 и −07:00; строка обязана называть "
                   "07:00 и 03:00 UTC, иначе она сама несёт дефект «время под UTC»",
                   differ=True)

        # ④ ВНЕ РЕПОЗИТОРИЯ — «не знаю» вместо «однажды». Сводить их значило бы
        #    объявить единственной запись, которой никто не считал.
        guard, ours, theirs = make_stand(tmp / "d", with_repo=False)
        write_file(theirs, "ask.atlas.тема.md", "вопрос")
        write_file(ours, "answer.neigh.тема.md", "ответ")
        out = run(guard)
        ok &= case("④ папка моста вне репозитория — сказано «НЕ ЗНАЮ»",
                   "НЕ ЗНАЮ" in out and "не «записан однажды»" in out,
                   "«не смог посчитать» и «посчитал: один» — разные факты; молчание "
                   "выдало бы второе за первое", differ=True)

        # ⑤ ИСТОРИЯ НЕ ЧИТАЕТСЯ: каталог .git есть, а репозиторий сломан.
        guard, ours, theirs = make_stand(tmp / "e")
        write_file(theirs, "ask.atlas.тема.md", "вопрос", when="2026-08-20T10:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "ответ", when="2026-08-20T11:00:00+0000")
        shutil.rmtree(ours.parents[2] / ".git" / "refs")
        (ours.parents[2] / ".git" / "HEAD").write_text("сломано", encoding="utf-8")
        out = run(guard)
        ok &= case("⑤ история не читается — та же честность, с причиной",
                   "НЕ ЗНАЮ" in out and "код" in out,
                   "неудачное чтение не имеет права выглядеть как удачное с ответом «один»",
                   differ=True)

        # ⑥ ВСТРЕЧНЫЙ: у СОСЕДА своя история, и мы в неё не ходим (no-scan-external-contours).
        #    Его вопрос переписан дважды — числа записей у него мы не называем.
        guard, ours, theirs = make_stand(tmp / "f")
        git(theirs.parents[2], "init", "-q")
        write_file(theirs, "ask.atlas.тема.md", "вопрос", when="2026-08-20T10:00:00+0000")
        write_file(theirs, "ask.atlas.тема.md", "вопрос переписан", when="2026-08-20T15:00:00+0000")
        write_file(ours, "answer.neigh.тема.md", "ответ", when="2026-08-20T16:00:00+0000")
        out = run(guard)
        ok &= case("⑥ ВСТРЕЧНЫЙ: история ЧУЖОГО репозитория не читается",
                   "ПЕРЕПИСЫВАЛСЯ" not in out and "отвечен НАШИМ ответом" in out,
                   "у соседа мы вправе прочесть файлы его исходящей папки, но не его "
                   "историю; без этого случая ② прошёл бы у проверки, лезущей к соседу",
                   differ=True)
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    print()
    print(f"{'✅ СКОЛЬКО РАЗ ОТВЕЧЕНО — ПРИНЯТО' if ok else '🔴 НЕ ПРИНЯТО'} — "
          f"случаев {CASES}, различающих {DIFFER}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
