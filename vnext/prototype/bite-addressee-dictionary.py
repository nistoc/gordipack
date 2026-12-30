# -*- coding: utf-8 -*-
r"""ПРИЁМКА словаря адресатов Э-Б: живые write-message.py и read-messages.py — карточка #258.

🩸 ЧЕМ ОПЛАЧЕНО (замер живого поля 26.08): писатель делит имена только по запятой —
8 склеек «CHROME CORE STUD» одной строкой лежат в живом поле, и отбор «только моё»
эти записки не показывает НИКОМУ из склеенных; 25 строк «ALL» — самодельный обход
отсутствующего «всем», невидимый для --to-me. Молчащий отказ читался как успех.

Песочница = ПОДСТАВНАЯ база: схема живой без строк (этап Э6, карточка #680). Форма, в которой
дефект существует (см. 08-addressee-dictionary.md Р4½), — это СХЕМА; роли приёмка сажает сама (mezo_stand.seed_roles).

Случаи (различающий = обязан ответить ИНАЧЕ, а не одинаково):
  ① «A B C» через ПРОБЕЛ → три строки поля, склейки нет                 РАЗЛИЧАЮЩИЙ
  ② «A,B» через запятую → две строки                                    КОНТРОЛЬ
  ③ неизвестное имя → ОТКАЗ ДО записи, словарь назван, записки НЕТ      РАЗЛИЧАЮЩИЙ
  ④ «все» → свойство записки (broadcast=1), строки-адресата нет         РАЗЛИЧАЮЩИЙ
  ⑤ живой ЧИТАТЕЛЬ на той же базе: --to-me широковещательную
    НЕ показывает и НЕ падает                                           РАЗЛИЧАЮЩИЙ
  ⑥ ОБРАТНЫЙ ХОД: словарь отключён → случай ③ зеленеет у сломанной      РАЗЛИЧАЮЩИЙ
  ⑧ Э-Г (карточка #260): critical БЕЗ основания → отказ, записки НЕТ    РАЗЛИЧАЮЩИЙ
  ⑨ Э-Г: critical С основанием → записан, основание ПЕРВОЙ строкой      КОНТРОЛЬ

⛔ Живой базы не пишет: всё — на подставной базе.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии

HERE = pathlib.Path(__file__).resolve().parent
# ⚡ ПЕРЕНАЦЕЛЕНО НА ЖИВОГО ПИСАТЕЛЯ 2026-08-27 (карточка #258, вторая половина сдана):
# словарь адресатов перенесён из прототипа в живой инструмент, и приёмка обязана
# испытывать ТО, ЧТО РАБОТАЕТ, а не то, что было черновиком. Черновики писателя и разового переноса
# адресатов из пакета убраны вместе со случаями ⑦а–⑦в; номера остальных случаев прежние.
WRITER = mezo_target.script("write-message.py")
READER = mezo_target.script("read-messages.py")
LIVE_DB = mezo_paths.live_db()
CASES = DIFFER = 0


def case(title, verdict, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def run_tool(script, *args):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [p for p in (str(HERE), env.get("PYTHONPATH", "")) if p])
    r = subprocess.run([sys.executable, str(script), *args],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300, env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def addressees(db, mid):
    con = sqlite3.connect(f"file:{pathlib.Path(db).as_posix()}?mode=ro", uri=True)
    rows = con.execute("SELECT role, kind FROM message_addressee WHERE message_id=?"
                       " ORDER BY role", (mid,)).fetchall()
    con.close()
    return rows


def refuse_without_service() -> None:
    """Выдачи без ключа (--to-me, --index, --pass-by-index, обе половины --wake) с выпуска 21.12 делает служба — тело
    feed-write, подкоманды read-to-me и read-index. У места испытуемого читающего её нет — отказ мерить кодом 2
    (mezo_stand.refuse), а не провал: иначе каждый такой вызов ответил бы кодом 69. Нет mezo_wall.py рядом с
    читающим — выпуск до службы, выдачи без ключа в самом читающем."""
    wall_py = pathlib.Path(READER).parent / "mezo_wall.py"
    if not wall_py.is_file():
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("mezo_wall_tested", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    try:
        wall.locate(READER)
    except wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: выдачи без ключа (--to-me, --index, --wake) делает служба, а у {READER} "
                          f"её нет: {e}\n   Это отказ мерить, а не провал: код 2.")


def main() -> int:
    ok = True
    refuse_without_service()
    d = pathlib.Path(tempfile.mkdtemp(prefix="bite-addr-"))
    try:
        db = d / "sand.db"
        mezo_stand.empty_db(LIVE_DB, db)
        # 🩹 ДОГОН (пустой свежий контур пакета, карточка #667): словарь адресатов
        # (write-message.py) отказывает имени, которого нет в таблице roles. Случаи ①②⑤ пишут
        # CORE/STUD намеренно, как ЖИВЫЕ имена (это контроль ⑥⑧, а не предмет случая), и без
        # них упали бы отказом словаря ДО того, как признак (разбор пробела/запятой) вообще
        # начнёт работать.
        # Подставная база (Э6, карточка #680): реестр ролей пуст вовсе — сажаем и пишущую роль
        # PROTO, и адресата COORD; отметка прочитанного с нуля нужна читателю случая ⑤ (CORE).
        mezo_stand.seed_roles(db, ["PROTO", "COORD", "CORE", "STUD"])
        # ① пробелы — разделитель.
        code, output = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                            "--body", "проба Р1", "--to", "COORD CORE STUD")
        mid = int(output.split("#")[1].split()[0]) if "OK #" in output else 0
        rows = addressees(db, mid) if mid else []
        ok &= case("① «COORD CORE STUD» через пробел → ТРИ строки поля, склейки нет",
                   code == 0 and len(rows) == 3 and all(" " not in r for r, _ in rows),
                   f"код {code}; строки: {rows} — живой писатель здесь молча клал ОДНУ склейку",
                   differ=True)

        # ② запятая — как раньше.
        code, output = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                            "--body", "проба Р1-контроль", "--to", "COORD,CORE")
        mid = int(output.split("#")[1].split()[0]) if "OK #" in output else 0
        ok &= case("② «COORD,CORE» через запятую → две строки",
                   code == 0 and len(addressees(db, mid)) == 2,
                   f"код {code}; прежняя форма не сломана — иначе починка учит новой беде",
                   differ=True)

        # ③ неизвестное имя — отказ ДО записи.
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        notes_before = con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        con.close()
        code3, output3 = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                              "--body", "проба Р3", "--to", "COODR")
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        notes_written = con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        con.close()
        ok &= case("③ имя «COODR» (опечатка) → ОТКАЗ до записи, словарь назван, записки НЕТ",
                   code3 == 5 and "ОТКАЗ" in output3 and "Словарь:" in output3
                   and notes_written == notes_before,
                   f"код {code3}; нота-призрак не родилась: было {notes_before} нот, осталось столько же",
                   differ=True)

        # ④ «все» — свойство записки.
        code, output = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                            "--body", "проба Р4", "--to", "все", "--cc", "ВЛАДЕЛЕЦ")
        mid = int(output.split("#")[1].split()[0]) if "OK #" in output else 0
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        bc = con.execute("SELECT broadcast FROM messages WHERE id=?", (mid,)).fetchone()
        broadcast_rows = con.execute("SELECT COUNT(*) FROM message_addressee WHERE message_id=?"
                                  " AND role IN ('ВСЕ','ALL')", (mid,)).fetchone()[0]
        con.close()
        ok &= case("④ «--to все» → broadcast=1 у записки, строки-адресата «ВСЕ» нет",
                   code == 0 and bc and bc[0] == 1 and broadcast_rows == 0,
                   f"код {code}; «всем» — свойство ноты; ВЛАДЕЛЕЦ лёг строкой: {addressees(db, mid)}",
                   differ=True)

        # ⑤ живой читатель на той же базе.
        # 🩹 ДОГОН (пустой свежий контур пакета, карточка #667): CORE там не значится
        # читателем (read_cursors пуст кроме COORD) — ридер честно отказывает незнакомой
        # роли без --register. На уже знакомой роли (живой контур) --register не делает
        # ничего, кроме как пропускает ветку регистрации молча, — проверено прогоном.
        code5, output5 = run_tool(READER, "--db", str(db), "--role", "CORE", "--to-me",
                                  "--register")
        ok &= case("⑤ живой read-messages --to-me на песочнице: не падает, «всем»-ноту не выдаёт",
                   code5 == 0 and "проба Р4" not in output5,
                   f"код {code5}; свойство «всем» не ломает читателя, широковещательное"
                   " не выдаётся за личное", differ=True)

        # ⑥ ОБРАТНЫЙ ХОД: словарь отключён → случай ③ зеленеет у сломанной.
        original_text = WRITER.read_text(encoding="utf-8")
        # ⚠️ ЯКОРЬ ОБНОВЛЁН 27.08 (работа по карточке #330): в писателе появилось различение
        # живых и ЗАКРЫТЫХ ролей, и переменная «словарь» стала «живые». Приёмка сказала об
        # этом вслух — «якоря нет, он менялся, правь приёмку» — вместо того чтобы зазеленеть
        # на непроверенной ветке. Ровно так обратный ход и обязан себя вести.
        break_patch = original_text.replace("if r not in alive_roles:", "if False:", 1)
        if break_patch == original_text:
            ok &= case("⑥ ОБРАТНЫЙ ХОД: словарь отключён", False,
                       "⛔ НЕ ЗАПУСТИЛСЯ: якоря словаря в писателе нет — он менялся, правь приёмку")
        else:
            weak_path = d / "прежний.py"
            weak_path.write_text(break_patch, encoding="utf-8")
            shutil.copy(HERE / "mezo_paths.py", d / "mezo_paths.py")
            # Службу копия ищет от своего каталога и по контуру. В клоне пакета служба лежит в его дереве, и без
            # адреса сломанная копия отказала бы кодом 69 — провал случая вместо работы словаря.
            lost = mezo_stand.give_service(WRITER.parent, d)
            if lost:
                mezo_stand.refuse(f"⛔ НЕ ПРОВЕРЕНО: {lost}")
            # копия живёт вне контейнера ⇒ live_db() в её заголовке не найдёт маркера;
            # контейнер отдаём средой — иначе копия падает НА ИМПОРТЕ, и «красный»
            # у сломанной был бы смертью копии, а не работой словаря (поймано прогоном)
            # PYTHONPATH на каталог ЖИВОГО писателя: он импортирует соседей (dryrun,
            # urgency, refs_check…), которых во временном каталоге нет. Без этого копия
            # умирает НА ИМПОРТЕ — и её ненулевой код читался бы как «словарь сработал».
            # 🩸 Ровно это и вышло при первом прогоне после переноса: обратный ход был
            # зелёным по виду и пустым по существу, пока случай не начал печатать ПРИЧИНУ.
            env = dict(os.environ, MEZO_CONTAINER=str(mezo_paths.container_root(__file__)),
                       PYTHONPATH=str(WRITER.parent))
            r6 = subprocess.run([sys.executable, str(weak_path), "--db", str(db), "--role",
                                 "PROTO", "--body", "проба Р3 слабой", "--to", "COODR"],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=300, env=env)
            code6 = r6.returncode
            _tail = ((r6.stdout or "") + (r6.stderr or "")).strip().splitlines()
            _why = _tail[0][:90] if _tail else "(молча)"
            # ⚠️ Печатаем ПРИЧИНУ отказа слабой копии. Без неё «слабая тоже отказала»
            # читается как работа словаря, хотя копия могла умереть на чём угодно —
            # и тогда обратный ход доказывает не то, ради чего заведён.
            ok &= case("⑥ ОБРАТНЫЙ ХОД: словарь отключён — случай ③ ПРОХОДИТ у сломанной",
                       code6 == 0 and code3 == 5,
                       f"слабая {code6} против настоящей {code3} — различает именно СЛОВАРЬ."
                       f" Слабая сказала: {_why}",
                       differ=True)
        def notes_count(_db):
            _c = sqlite3.connect(f"file:{pathlib.Path(_db).as_posix()}?mode=ro", uri=True)
            n = _c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            _c.close()
            return n

        # ⑧ Э-Г: critical без основания — отказ ДО записи, нот не прибыло.
        before8 = notes_count(db)
        code8, output8 = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                              "--body", "проба Э-Г критик", "--priority", "critical")
        ok &= case("⑧ critical БЕЗ --basis → отказ, записки НЕТ, отказ учит (high не требует)",
                   code8 == 4 and notes_count(db) == before8
                   and "это high" in output8 and "--basis" in output8,
                   f"код {code8}; нот было {before8}, стало {notes_count(db)}; замер в отказе:"
                   " 86 из 89 живых critical основание уже несли", differ=True)

        # ⑨ Э-Г: critical с основанием — записан, основание первой строкой тела.
        code9, output9 = run_tool(WRITER, "--db", str(db), "--role", "PROTO",
                              "--body", "проба Э-Г критик два", "--priority", "critical",
                              "--basis", "слово владельца 26.08 13:58 UTC")
        import sqlite3 as _sq
        _c = _sq.connect(f"file:{pathlib.Path(db).as_posix()}?mode=ro", uri=True)
        body9 = _c.execute("SELECT body_md FROM messages WHERE writer_role='PROTO'"
                           " ORDER BY id DESC LIMIT 1").fetchone()[0]
        _c.close()
        ok &= case("⑨ critical С --basis → записан, основание ПЕРВОЙ строкой тела",
                   code9 == 0 and body9.startswith("[основание critical: слово владельца"),
                   f"код {code9}; первая строка: {body9.splitlines()[0][:70]}", differ=True)
    finally:
        mezo_stand.remove_tree(d)

    print()
    print(f"{'✅ СЛОВАРЬ АДРЕСАТОВ ПРИНЯТ' if ok else '🔴 НЕ ПРИНЯТО'} — случаев {CASES},"
          f" различающих {DIFFER}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
