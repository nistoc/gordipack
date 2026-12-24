#!/usr/bin/env python3
"""ПРИЁМКА признака «напечатанная команда ведёт в пустоту» (guard-command-targets.py).

Повод — карточка #161 (заявка CORE 2026-08-10). Проверяемое свойство: признак краснеет,
когда в источнике или в §launcher напечатан вызов НЕСУЩЕСТВУЮЩЕГО файла, и молчит, когда
файл есть. Обе половины обязательны: сторож, который всегда молчит, выглядит как зелёный.

⚠️ ИСПЫТЫВАЕМ НА КОПИИ. Живую базу и живые слепки не трогаем: приёмка, мутирующая предмет,
однажды съест чью-то работу. Копия делается из ТОГО ЖЕ файла, что и живая, — иначе
проверялась бы не та вещь (класс «испытываем не то, что чиним»).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # пути машины ВЫВОДЯТСЯ, не впечатаны (карточка #208)
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)
import mezo_stand  # копия живой базы — ТОЛЬКО через snapshot_db (карточка #505/#659)

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = mezo_target.script("guard-command-targets.py")
LIVE_DB = mezo_paths.live_db()

CASES = []
SKIPPED = []
# ②③④ строят мёртвую цель абсолютным путём от корня контура. Признак узнаёт только путь с буквой диска
# (PATH_RE), а вне Windows этот путь её не несёт — признак его не видит, и случаи там не поставить.
# Распознавание путей POSIX в признаке замерено по всем *.md, *.py, *.ps1, *.json пакета и не принято:
# все новые совпадения оказались не вызовами команд, а хвостами «…/x.py» и склейками строк.
NOT_SET_OFF_WINDOWS = ("②", "③", "④")


def case(name, ok, detail=""):
    if os.name != "nt" and name.startswith(NOT_SET_OFF_WINDOWS):
        SKIPPED.append(name.split()[0])
        print(f"⚪ {name}\n   не поставлен: вне Windows путь от корня контура без буквы диска — "
              f"признак узнаёт только путь с ней")
        return
    CASES.append((name, ok, detail))
    print(("✅ " if ok else "🔴 ") + name + (f"\n   {detail}" if detail else ""))


def run_guard(db, prompts):
    r = subprocess.run([sys.executable, str(GUARD), "--db", str(db), "--prompts", str(prompts)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    if not GUARD.exists():
        print(f"🔴 НЕ ЗАПУСТИЛАСЬ: признака нет по пути {GUARD}")
        return 2

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        seq = [0]

        def fresh_db():
            """Своя копия на случай, которому нужна ЧИСТАЯ база.

            🪤 Поймано первым же прогоном этой приёмки 2026-08-10 13:39 UTC: случаи ⑤ и ⑥
            краснели ЗАКОННО, но не по своей причине — случай ④ дописывал мёртвый путь
            в ту же копию, и она оставалась испорченной. Прибор был прав, а приёмка лгала
            о том, ЧТО именно проверено. Состояние, протекающее между случаями, — это
            тот же класс «испытываем не то, что чиним», только внутри самой проверки.
            """
            seq[0] += 1
            p = tmp / f"mezosync-{seq[0]}.db"
            mezo_stand.snapshot_db(LIVE_DB, p)
            return p

        db = fresh_db()
        prompts_clean = tmp / "prompts_clean"
        prompts_clean.mkdir()
        (prompts_clean / "ok.md").write_text(
            f"Зови так:\n    python {GUARD}\n", encoding="utf-8")

        # ① КОНТРОЛЬНАЯ ПАРА: на неиспорченном материале прибор МОЛЧИТ.
        # Без неё краснота дальше не доказывает ничего — прибор мог бы краснеть всегда.
        code, out = run_guard(db, prompts_clean)
        case("① контроль: цели на месте — проверка прошла", code == 0 and "🔴 ЦЕЛИ НЕТ" not in out,
             f"код {code}")

        # ② ИСТОЧНИК зовёт несуществующий файл — прибор КРАСНЕЕТ и НАЗЫВАЕТ путь.
        prompts_bad = tmp / "prompts_bad"
        prompts_bad.mkdir()
        # ровно та поломка из заявки #161: путь строится от корня, чтобы у чужого
        # читателя он указывал в ЕГО контур, а не в мою машину
        ghost = str(mezo_paths.container_root() / "atlas.core" / "askgate.ps1")
        (prompts_bad / "bad.md").write_text(
            f"Прогони гейт:\n    {ghost} -Full\n", encoding="utf-8")
        code, out = run_guard(db, prompts_bad)
        case("② источник зовёт пустоту — проверка проваливается и называет путь",
             code == 1 and "🔴 ЦЕЛИ НЕТ" in out and "askgate.ps1" in out, f"код {code}")

        # ③ ФОРМА БЕЗУПРЕЧНА, ЦЕЛИ НЕТ — то, на чём слеп признак «форма вызова».
        # Путь абсолютный, без относительных сегментов: старый сторож молчал бы законно.
        code, out = run_guard(db, prompts_bad)
        case("③ путь абсолютен и всё равно пуст — свойство отличается от «формы вызова»",
             "🔴 ЦЕЛИ НЕТ" in out and ":\\" in out.replace("/", "\\"))

        # ④ §LAUNCHER — зона PROTO ⇒ КРАСНОЕ, прочие секции — зона роли ⇒ жёлтое.
        # Разный цвет и есть смысл признака: вечно-красный сторож обесценивается.
        # 🩹 ДОГОН (карточка #667, приёмка пакета на пустом новом контуре): прежде случай
        # ПРАВИЛ существующую память роли CORE (UPDATE ... WHERE role='CORE'). На свежей
        # выгрузке пакета в phoenix есть ровно ОДНА строка — COORD/identity — секций
        # launcher/state у CORE (и ни у кого) ещё нет, UPDATE молча меняет НОЛЬ строк,
        # признак честно находит ноль мёртвых целей, и случай краснеет НЕ по своей причине
        # (та же находка нашлась ПУСТОТОЙ, а не трассой — класс «подставной случай проще
        # живого»). Приёмка заводит СВОЮ фикстуру — роль, которой ни на одном контуре
        # не бывает, явными секциями launcher/state, — и больше не зависит от того, что
        # именно сохранила CORE.
        db = fresh_db()          # ⚠️ этот случай ПОРТИТ базу — дальше идут свои копии
        FIXTURE_ROLE = "BITECMDTARGET"
        con = sqlite3.connect(db)
        con.execute(
            "INSERT INTO phoenix (role, section, body) VALUES (?, 'launcher', ?) "
            "ON CONFLICT(role, section) DO UPDATE SET body = excluded.body",
            (FIXTURE_ROLE, f"приёмка bite-command-targets: подставная память\n    {ghost} -Full\n"))
        con.execute(
            "INSERT INTO phoenix (role, section, body) VALUES (?, 'state', ?) "
            "ON CONFLICT(role, section) DO UPDATE SET body = excluded.body",
            (FIXTURE_ROLE, f"приёмка bite-command-targets: подставная память\n    {ghost} -Full\n"))
        con.commit()
        con.close()
        code, out = run_guard(db, prompts_clean)
        case("④ launcher с ошибкой, прочая секция с предупреждением — зоны различены",
             code == 1 and f"🔴 ЦЕЛИ НЕТ [{FIXTURE_ROLE}/launcher]" in out
             and f"🟡 цели нет [{FIXTURE_ROLE}/state]" in out, f"код {code}")

        # ⑤ СТРОКА-ПРЕДОСТЕРЕЖЕНИЕ НЕ ОБВИНЯЕТСЯ. Роль, записавшая урок «⛔ не зови так:
        # <мёртвый путь>», не должна получать красное ЗА ПРАВИЛЬНО ЗАПИСАННЫЙ УРОК —
        # на этом классе уже обжёгся признак «форма вызова» (карточка #50).
        prompts_lesson = tmp / "prompts_lesson"
        prompts_lesson.mkdir()
        (prompts_lesson / "lesson.md").write_text(
            f"⛔ НЕ зови так — файла нет: {ghost} -Full\n"
            f"Пометка о снятии: {ghost} -Full звали до переезда\n", encoding="utf-8")
        code, out = run_guard(fresh_db(), prompts_lesson)
        case("⑤ урок про мёртвый путь и строка с пометкой о снятии прощены, а не обвинены", code == 0, f"код {code}")

        # ⑤б то же, когда снятое названо обычными словами, без знака и без «НЕ»
        prompts_retired = tmp / "prompts_retired"
        prompts_retired.mkdir()
        (prompts_retired / "retired.md").write_text(f"Пометка о снятии: {ghost} -Full\n", encoding="utf-8")
        code, out = run_guard(fresh_db(), prompts_retired)
        case("⑤б «пометка о снятии» рядом с мёртвым путём — не вызов", code == 0, f"код {code}")

        # ⑥ МАСКА — не путь. Находка BASELINE: `guard-*.py` не может «существовать».
        prompts_mask = tmp / "prompts_mask"
        prompts_mask.mkdir()
        (prompts_mask / "mask.md").write_text(
            f"Прогони все: python {mezo_paths.container_root()}/vnext-tools/guard-*.py\n",
            encoding="utf-8")
        code, out = run_guard(fresh_db(), prompts_mask)
        case("⑥ маска набора файлов не считается мёртвой целью", code == 0, f"код {code}")

        # ⑦ ЖИВОЙ МАТЕРИАЛ НЕ ТРОНУТ — иначе приёмка сама стала бы источником порчи.
        live_ok = LIVE_DB.exists() and LIVE_DB.stat().st_size > 0
        case("⑦ живая база цела: испытана КОПИЯ", live_ok)

    bad = [n for n, ok, _ in CASES if not ok]
    print("-" * 78)
    if bad:
        print(f"🔴 ПРОВЕРКА НЕ ПРИНЯТА — не держатся: {', '.join(bad)}")
        return 1
    if SKIPPED:
        # принята с пропуском — код 2, как у прочих приёмок с непоставленными случаями
        print(f"✅ ПРОВЕРКА ПРИНЯТА — случаев {len(CASES)}, не проверено {len(SKIPPED)} "
              f"({' '.join(SKIPPED)}): на этой системе не поставить")
        return 2
    print(f"✅ ПРОВЕРКА ПРИНЯТА — случаев {len(CASES)}, из них различающих 6")
    return 0


if __name__ == "__main__":
    sys.exit(main())
