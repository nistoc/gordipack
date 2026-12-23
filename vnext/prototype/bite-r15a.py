# -*- coding: utf-8 -*-
"""
bite-r15a.py — R15a: инструмент координации не зависит от рабочего каталога.

⚠️ ПЕРЕПИСАН 2026-07-26 09:50 UTC. Прежняя версия болела тем же классом, что и `bite-r16`
до починки, только мягче — и я назвал это сам, до чужого замечания:
  · секция «ДО: абсолютный скрипт, относительный `--db`» брала копию ЖИВОГО скрипта из
    песочницы. После врезки R15a (COORD, `7b6b106`) эта копия УЖЕ пропатчена, и укус
    печатал **верный отказ с ЛОЖНЫМ объяснением**: «⇒ путь резолвится ОТ CWD», тогда как
    он резолвился от корня мезосинка. Наблюдение было настоящим, вывод — вчерашним.
  · «ПОСЛЕ» проверялось на моём прототипе, хотя механизм давно живёт в рабочем скрипте.
📌 Класс (общий с `bite-r16`): **укус, сравнивающий с baseline из песочницы, устаревает
   в момент врезки — копии живых скриптов уже «после».**

РЕЖИМЫ РАЗВЕДЕНЫ:
    verify   (по умолчанию) — РЕГРЕССИЯ по свойствам целевого скрипта. Про «до» не знает.
    demo     --baseline P   — ДЕМОНСТРАЦИЯ боли; предусловие проверяется, иначе rc=2.
    selftest                — доказывает, что укус УМЕЕТ КРАСНЕТЬ (мутанты `mezo_paths`).

Живой субстрат не открывается: всё на временных копиях. Предусловие не выполнено — rc=2.

СТЕНД (с 18.12.2026). База стенда — подставная: схема базы контура без её строк
(mezo_stand.empty_db) и роль PROTO в реестре (mezo_stand.seed_roles). База контура открывается
только на чтение и один раз за прогон. Пишущий инструмент едет на стенд вместе со всеми соседями
по импортам (mezo_stand.copy_tool), а не поимённым списком из двух файлов: с 15.08 инструмент
зовёт dryrun, стенд без него падал на импорте, и все пять свойств судились как нарушенные —
четыре месяца приёмка не исполнялась, и этого никто не видел. Испытуемая копия по умолчанию —
mezo_target.script("write-message.py"), прежде бралась копия из давней песочницы в домашнем
каталоге. Подпроцессы идут со средой стенда без MEZO_CONTAINER: с этой переменной свойство S1
выполнялось бы и без поиска базы от себя (см. run() и нарочную поломку M3).

САМОПРОВЕРКА сперва прогоняет приёмку БЕЗ поломки. Не прошла — код 1 и строка «самопроверка
невозможна»: на прогоне, где не выполняется ни одно свойство, каждая нарочная поломка выглядела
бы пойманной, и самопроверка печатала «ПРОЙДЕНА».
"""
import argparse
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — какая копия пишущего инструмента испытывается по умолчанию
import mezo_paths  # noqa: E402 — путь базы контура: с неё берётся СХЕМА подставной базы

ROLE = "PROTO"


def die(reason, *details):
    print(f"⛔ ПРИЁМКА НЕ ПОСТАВЛЕНА: {reason}")
    for d in details:
        print("   ·", d)
    sys.exit(mezo_stand.finish(2))


def run(script, args, cwd):
    """Подпроцесс — со средой стенда (mezo_stand.stand_env), из которой УБРАНА MEZO_CONTAINER.
    Среда стенда нужна, чтобы инструмент не унаследовал переменные вызывающего. Но сама она ставит
    MEZO_CONTAINER на стенд, а корень пишущий ищет сперва по своему расположению и, не найдя, —
    по этой переменной. С ней свойство S1 («нашёл базу от себя») выполнялось бы и у инструмента,
    который от себя базу не ищет вовсе: ту же базу стенда он нашёл бы по переменной. Поэтому
    переменная снимается, а нарочная поломка M3 держит это место под проверкой.
    Корень стенда выводится из места копии инструмента: <стенд>/.mezosync/scripts/<инструмент>."""
    root = Path(script).parents[2]
    env = mezo_stand.stand_env(root)
    env.pop("MEZO_CONTAINER", None)
    p = subprocess.run([sys.executable, str(script), *args], cwd=str(cwd), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def notes(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    n, = con.execute("SELECT COUNT(*) FROM messages").fetchone()
    con.close()
    return n


def sample_db(root):
    """Подставная база на весь прогон: схема базы контура без её строк и роль PROTO в реестре.
    Стенды свойств берут КОПИЮ этого файла. База контура читается один раз; не нашлась —
    отказ словами с кодом 2 (mezo_paths.live_db_for_check)."""
    src = mezo_paths.live_db_for_check(__file__, "приёмка bite-r15a.py")
    db = mezo_stand.empty_db(src, root / "mezosync.db")
    mezo_stand.seed_roles(db, [ROLE])
    return db


def stage(sample, target, bait=False):
    """Стенд: копия подставной базы + пишущий инструмент со всеми соседями + ЧУЖОЙ рабочий каталог.

    bait=True кладёт в чужой каталог ПРИМАНКУ — валидную БД по тому же относительному
    пути. Это ядро F20: относительный `--db`, случайно совпавший с реальным файлом,
    не падает и не создаёт фантом — он МОЛЧА пишет в ДРУГУЮ живую БД и отвечает «OK».
    Именно так 26.07 моя тестовая нота ушла в боевую ленту (#2691, надгробие #2693).
    """
    root = mezo_stand.new("bite-r15a-")
    mezo = root / ".mezosync"
    mezo.mkdir(parents=True)
    shutil.copy2(sample, mezo / "mezosync.db")
    # Инструмент едет на стенд со ВСЕМИ соседями по импортам (разбор импортов, без перечня рукой):
    # перечень из двух файлов отстал от инструмента 15.08, и стенд падал на импорте.
    dest = mezo_stand.copy_tool(target, mezo / "scripts")
    foreign = root / "foreign-cwd"
    foreign.mkdir()
    baitdb = None
    if bait:
        baitdb = foreign / "mezosync.db"
        shutil.copy2(sample, baitdb)
    return mezo / "mezosync.db", dest, foreign, baitdb


def verify(target, sample):
    """РЕГРЕССИЯ: свойства целевого скрипта. Каждое — на своём стенде."""
    print(f"[регрессия R15a] цель: {target}")
    v, names = [], []

    # S1 — без --db: БД находится от расположения СКРИПТА,CWD ни при чём
    db, sc, foreign, _ = stage(sample, target)
    before = notes(db)
    rc, out = run(sc, ["--role", ROLE, "--body", "[укус R15a] без --db"], cwd=foreign)
    ok = rc == 0 and notes(db) == before + 1
    v.append(ok); names.append("S1")
    print(f"S1 без --db из ЧУЖОГО каталога: rc={rc} · нот {before}→{notes(db)} "
          f"→ {'✅ нашёл БД от себя' if ok else '🔴 не нашёл'}")

    # S2 — относительный --db резолвится ОТ КОРНЯ МЕЗОСИНКА, не от CWD
    db, sc, foreign, _ = stage(sample, target)
    before = notes(db)
    rc, out = run(sc, ["--db", "mezosync.db", "--role", ROLE,
                       "--body", "[укус R15a] относительный --db"], cwd=foreign)
    ok = rc == 0 and notes(db) == before + 1
    v.append(ok); names.append("S2")
    print(f"S2 относительный --db из чужого каталога: rc={rc} · нот {before}→{notes(db)} "
          f"→ {'✅ резолвится от корня' if ok else '🔴 резолвится от CWD'}")

    # S3 — несуществующая БД: ГРОМКО и с названной причиной, без тихого фантома
    db, sc, foreign, _ = stage(sample, target)
    rc, out = run(sc, ["--db", "нет-такой.db", "--role", ROLE, "--body", "x"], cwd=foreign)
    named = ("не найдена" in out) and ("CWD" in out or "текущего каталога" in out)
    phantom = list(foreign.glob("*.db")) + list(db.parent.glob("нет-такой.db"))
    ok = rc != 0 and named and not phantom
    v.append(ok); names.append("S3")
    print(f"S3 несуществующая БД: rc={rc} · причина названа: {'да' if named else 'НЕТ'} · "
          f"фантомов создано {len(phantom)} "
          f"→ {'✅ громкий отказ' if ok else '🔴 тихий фантом или немой отказ'}")

    # S4 — ЯДРО F20: приманка в чужом каталоге НЕ должна перехватить запись
    db, sc, foreign, bait = stage(sample, target, bait=True)
    b_before, d_before = notes(bait), notes(db)
    rc, out = run(sc, ["--db", "mezosync.db", "--role", ROLE,
                       "--body", "[укус R15a] проверка приманки"], cwd=foreign)
    b_after, d_after = notes(bait), notes(db)
    ok = rc == 0 and b_after == b_before and d_after == d_before + 1
    v.append(ok); names.append("S4")
    print(f"S4 ПРИМАНКА в чужом каталоге (F20): своя БД {d_before}→{d_after} · "
          f"чужая {b_before}→{b_after} "
          f"→ {'✅ писал в свою' if ok else '🔴 НОТА УШЛА В ЧУЖУЮ ЖИВУЮ БД'}")

    # S5 — абсолютный --db работает как раньше (обратная совместимость)
    db, sc, foreign, _ = stage(sample, target)
    before = notes(db)
    rc, out = run(sc, ["--db", str(db), "--role", ROLE,
                       "--body", "[укус R15a] абсолютный --db"], cwd=foreign)
    ok = rc == 0 and notes(db) == before + 1
    v.append(ok); names.append("S5")
    print(f"S5 абсолютный --db: rc={rc} · нот {before}→{notes(db)} "
          f"→ {'✅ как раньше' if ok else '🔴 сломана совместимость'}")

    ok_all = all(v)
    print(f"\n{'✅ R15a ДЕРЖИТСЯ' if ok_all else '🔴 R15a ДЕРЖИТСЯ НЕ ЦЕЛИКОМ'} — "
          f"{sum(v)}/{len(v)} свойств"
          + ("" if ok_all else f" · провалено: {[n for n, x in zip(names, v) if not x]}"))
    print("⚠️ ГРАНИЦА: запуск САМОГО скрипта относительным путём (`python .mezosync/scripts/x.py`)")
    print("   этим не лечится и лечиться не может — интерпретатор ищет файл до старта кода.")
    print("   Вторая половина — гард формы вызова (R15b), он правит ИСТОЧНИК формы.")
    verify.last = dict(zip(names, v))
    return 0 if ok_all else 1


MUTANTS = {
    # M1 — вернуть резолв ОТ CWD: ровно то, что было до R15a.
    "M1-резолв-от-CWD": ([
        ("        db = (root / DB_NAME) if p is None else (root / p)",
         "        db = (root / DB_NAME) if p is None else p"),
    ], ("S2", "S4")),
    # M2 — снять громкий отказ: путь не существует ⇒ тихо поедем дальше и создадим фантом.
    "M2-тихий-фантом": ([
        ("    if must_exist and not db.exists():", "    if False and not db.exists():"),
    ], ("S3",)),
    # M3 — выключить поиск базы по своему расположению (обход предков пуст): корню остаётся
    # только среда. Ловится, лишь пока run() снимает MEZO_CONTAINER: с переменной в среде S1
    # выполнялось бы. Образец — заголовок обхода: он стоит в mezo_paths.py один раз.
    "M3-нет-поиска-от-себя": ([
        ("    for cand in (p, *p.parents):", "    for cand in ():"),
    ], ("S1",)),
}


def selftest(target, sample):
    """Доказываем чувствительность: портим mezo_paths и требуем красного по нужным свойствам."""
    # Сперва прогон БЕЗ поломки. Суд ниже («код не 0 и ожидаемое свойство ложно») на прогоне,
    # где не выполняется ни одно свойство, верен сам собой — тогда судить поломки не на чем.
    print(f"{'='*72}\n[прогон без поломки] обязан пройти — иначе судить поломки не на чем\n{'='*72}")
    if verify(target, sample) != 0:
        print(f"\n{'='*72}\n🔴 ПРИЁМКА НЕ ПРОХОДИТ БЕЗ ПОЛОМКИ — самопроверка невозможна: "
              "на таком прогоне каждая нарочная поломка выглядела бы пойманной")
        return 1
    dep = target.parent / "mezo_paths.py"
    if not dep.exists():
        die(f"нет mezo_paths.py рядом с {target}", "нарочные поломки накладываются на него")
    src = dep.read_text(encoding="utf-8")
    tmp = mezo_stand.new("bite-r15a-mutants-")
    all_ok = True
    for name, (edits, expect) in MUTANTS.items():
        print(f"\n{'='*72}\n[нарочная поломка {name}] ожидаем 🔴 по {', '.join(expect)}\n{'='*72}")
        mutated = src
        for needle, repl in edits:
            if needle not in mutated:
                die(f"нарочная поломка {name} не накладывается: якорь не найден в {dep}",
                    "код изменился — нарочную поломку надо перепривязать, иначе самопроверка лжёт",
                    f"якорь: {needle.strip()[:70]}")
            mutated = mutated.replace(needle, repl, 1)
        # Копия с поломкой — тоже со всеми соседями: без них она падала бы на импорте,
        # и провал зависимости выглядел бы пойманной поломкой.
        mdir = tmp / name
        broken = mezo_stand.copy_tool(target, mdir)
        (mdir / "mezo_paths.py").write_text(mutated, encoding="utf-8")
        rc = verify(broken, sample)
        got = getattr(verify, "last", {})
        good = rc != 0 and all(got.get(e) is False for e in expect)
        all_ok &= good
        print(f"\n⇒ поломка {name}: rc={rc}, "
              f"{{{', '.join(f'{e}={got.get(e)}' for e in expect)}}} — "
              f"{'✅ приёмка ЧУВСТВИТЕЛЬНА' if good else '🔴 ПРИЁМКА СЛЕПА: порча не поймана'}")
    print(f"\n{'='*72}\n{'✅ САМОПРОВЕРКА ПРОЙДЕНА' if all_ok else '🔴 САМОПРОВЕРКА ПРОВАЛЕНА'} "
          f"— приёмка {'ловит' if all_ok else 'НЕ ловит'} все {len(MUTANTS)} известные порчи")
    return 0 if all_ok else 1


def demo(baseline, sample):
    """ДЕМОНСТРАЦИЯ боли. Предусловие «baseline действительно ДО» ПРОВЕРЯЕТСЯ."""
    db, sc, foreign, bait = stage(sample, baseline, bait=True)
    b_before, d_before = notes(bait), notes(db)
    rc, out = run(sc, ["--db", "mezosync.db", "--role", ROLE, "--body", "[demo]"], cwd=foreign)
    if notes(bait) == b_before and notes(db) == d_before + 1:
        die("указанный baseline УЖЕ несёт R15a — это не «до»-версия",
            "относительный --db резолвился от корня, приманка не сработала",
            "возьми версию ДО применения: git show <коммит-до>:scripts/write-message.py",
            "или гоняй регрессию: bite-r15a.py verify")
    print("── ДО (baseline): относительный --db из чужого каталога")
    print(f"   rc={rc} · своя БД {d_before}→{notes(db)} · ЧУЖАЯ {b_before}→{notes(bait)}")
    print("   ⇒ вот F20 целиком: запись ушла не туда, а инструмент ответил честным «OK».")
    print("\n📌 Это ДЕМОНСТРАЦИЯ, а не приёмка. Приёмка — `bite-r15a.py verify`.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="verify", choices=["verify", "demo", "selftest"])
    ap.add_argument("--target", default=None,
                    help="проверяемый пишущий (по умолчанию — mezo_target.script('write-message.py'))")
    ap.add_argument("--baseline", default=None, help="ДО-версия (только для demo)")
    a = ap.parse_args()
    # Ключ --sandbox снят 18.12.2026: он называл источником стендов давнюю песочницу в домашнем
    # каталоге (база и копия инструмента из неё). Источник теперь один — подставная база
    # (sample_db), испытуемая копия — mezo_target либо --target.
    target = Path(a.target).resolve() if a.target else mezo_target.script("write-message.py")
    if not target.exists():
        die(f"нет целевого скрипта: {target}")
    print(f"испытан: {f'копия: {target.parent}' if a.target else mezo_target.label()}")
    sample = sample_db(mezo_stand.new("bite-r15a-sample-"))
    if a.mode == "verify":
        return verify(target, sample)
    if a.mode == "selftest":
        return selftest(target, sample)
    if not a.baseline:
        die("demo требует --baseline <ДО-версия write-message.py>",
            "именно этого не хватало прежней версии приёмки: точка отсчёта бралась молча "
            "из песочницы и после вставки оказывался уже почищенным")
    bp = Path(a.baseline).resolve()
    if not bp.exists():
        die(f"нет baseline: {bp}")
    return demo(bp, sample)


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
