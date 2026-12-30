# -*- coding: utf-8 -*-
r"""ПРИЁМКА обзора пробуждения (--wake) — карточка #258, вторая половина.

🩸 ЧЕМ ОПЛАЧЕНО (замер 26.08): пробуждение роли читало ТЕЛА всего долга. У @RCC это
4942 КБ ≈ 1.2 млн токенов — БОЛЬШЕ ЛЮБОГО ОКНА: пробуждение было невыполнимо, и роль
узнавала об этом, уже начав читать.

Случаи (различающий = обязан ответить ИНАЧЕ, а не одинаково):
  ① обзор показывает ОБЕ половины: тела обращённого лично И указатель остального  РАЗЛИЧАЮЩИЙ
  ② отметка прочитанного НЕ двинута — обзор не есть чтение ленты                   РАЗЛИЧАЮЩИЙ
  ③ ключа подтверждения НЕ выдано: нечем случайно объявить ленту прочитанной        РАЗЛИЧАЮЩИЙ
  ④ обзор ДЕШЕВЛЕ тел на роли с долгом — числом, а не обещанием                     РАЗЛИЧАЮЩИЙ
  ⑤ ОБРАТНЫЙ ХОД: выключить вторую половину → указателя в выводе НЕТ                РАЗЛИЧАЮЩИЙ
  ⑥ КОНТРОЛЬ: обычное чтение телами ключ ВЫДАЁТ — значит ③ говорит о режиме,
    а не о том, что ключей не бывает вовсе                                          КОНТРОЛЬ

⛔ Живой базы НЕ ПИШЕТ: работает на ПОДСТАВНОЙ базе (схема живой без строк — этап Э6, карточка #680).
Долг ленты сажает сам (seed_debt): до Э6 роль с долгом и сам долг брались из ленты ЭТОГО контура.
"""
from __future__ import annotations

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
READER = mezo_target.script("read-messages.py")
LIVE = mezo_paths.live_db()
CASES = DIFFER = 0


def case(title, verdict, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def run_tool(script, *argv, stand):
    # среда стенда (карточка #613): MEZO_CONTAINER — корень стенда (каталог копии базы), номер
    # чата испытуемому не передаётся. Прежде ридер получал среду вызывающего: --db вёл в копию,
    # а то, что ридер ищет по корню контура (обход писем соседей, sync_backoff.py), — в живой контур.
    r = subprocess.run([sys.executable, str(script), *argv], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300,
                       env=mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8"))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def mark(db, role):
    con = sqlite3.connect(f"file:{pathlib.Path(db).as_posix()}?mode=ro", uri=True)
    row = con.execute("SELECT last_read_id FROM read_cursors WHERE reader_role=?", (role,)).fetchone()
    con.close()
    return row[0] if row else None


def with_debt(db):
    """Роль, у которой долг больше сотни: на пустом долге мерить экономию нечего."""
    con = sqlite3.connect(f"file:{pathlib.Path(db).as_posix()}?mode=ro", uri=True)
    lines = con.execute(
        "SELECT c.reader_role, (SELECT COUNT(*) FROM messages m"
        " WHERE m.id > c.last_read_id"
        "  AND m.writer_role <> c.reader_role) AS n"
        " FROM read_cursors c ORDER BY n DESC LIMIT 1").fetchall()
    con.close()
    return lines[0] if lines else (None, 0)


# Свой долг ленты (Э6, карточка #680): роль-читатель ZZWAKE, писатель COORD. Записок 60 по ≈2 КБ —
# телами больше 50 000 байт (порог ④); лично ZZWAKE обращены 4 (первая половина обзора), прочие —
# без адресата (указатель второй половины).
WAKE_READER, WAKE_WRITER = "ZZWAKE", "COORD"
WAKE_NOTES, WAKE_PERSONAL = 60, (5, 20, 35, 50)


def seed_debt(db) -> None:
    mezo_stand.seed_roles(db, [WAKE_READER, WAKE_WRITER])
    con = sqlite3.connect(str(db))
    with con:
        for n in range(1, WAKE_NOTES + 1):
            body = (f"# записка подставной базы {n} — долг ленты для обзора пробуждения\n\n"
                    + "тело записки приёмки обзора пробуждения, строка для объёма. " * 18)
            mid = con.execute("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority)"
                              " VALUES (?, datetime('2026-10-01 00:00:00', ?), ?, '[]', 'normal')",
                              (WAKE_WRITER, f"+{n} minutes", body)).lastrowid
            if n in WAKE_PERSONAL:
                con.execute("INSERT INTO message_addressee (message_id, role, kind, linked_by)"
                            " VALUES (?, ?, 'to', 'field')", (mid, WAKE_READER))
    con.close()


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
    d = pathlib.Path(tempfile.mkdtemp(prefix="bite-wake-"))
    try:
        db = d / "sand.db"
        mezo_stand.empty_db(LIVE, db)
        seed_debt(db)
        role, debt = with_debt(db)
        if not role or debt < 20:
            print(f"⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: в подставной базе нет роли с долгом ≥20 (лучшая: "
                  f"{role} с {debt}). Молчать об этом нельзя — вышел бы успех")
            return 2

        before = mark(db, role)
        code, output = run_tool(READER, "--db", str(db), "--role", role, "--wake", stand=d)
        after = mark(db, role)

        ok &= case("① обзор показывает ОБЕ половины: тела личного И указатель остального",
                   code == 0 and "ТЕЛА ОБРАЩЁННОГО ЛИЧНО" in output
                   and "УКАЗАТЕЛЬ ПО ВСЕМУ ОСТАЛЬНОМУ" in output and "📇 УКАЗАТЕЛЬ" in output,
                   f"код {code}; роль {role}, долг {debt}. Одна половина без другой — "
                   f"это не обзор: либо тела без охвата, либо охват без важного", differ=True)

        ok &= case("② отметка прочитанного НЕ двинута",
                   before == after,
                   f"было {before}, стало {after} — обзор не есть чтение ленты, и механизм "
                   f"не должен позволять спутать одно с другим", differ=True)

        ok &= case("③ ключа подтверждения НЕ выдано",
                   "--ack" not in output and "Токен разрезан" not in output,
                   "иначе роль погасила бы долг, увидев ЗАГОЛОВКИ: писавшим было бы "
                   "сказано «дошло» про тела, которых никто не читал", differ=True)

        _, bodies = run_tool(READER, "--db", str(db), "--role", role, "--limit", "500", stand=d)
        a, b = len(bodies.encode("utf-8")), len(output.encode("utf-8"))
        ok &= case("④ обзор ДЕШЕВЛЕ тел на роли с долгом — числом",
                   b < a and a > 50000,
                   f"телами {a} байт, обзором {b} байт — экономия {100 * (1 - b / a):.0f} %. "
                   f"⚖️ на ПУСТОМ долге обзор дороже, и это названо в его замере", differ=True)

        # ⑤ ОБРАТНЫЙ ХОД: выключаем ВТОРУЮ половину обзора.
        intact = READER.read_text(encoding="utf-8")
        CHUNK = '("УКАЗАТЕЛЬ ПО ВСЕМУ ОСТАЛЬНОМУ ДОЛГУ", ["--index"])'
        if intact.count(CHUNK) != 1:
            ok &= case("⑤ ОБРАТНЫЙ ХОД: выключить вторую половину", False,
                       f"⛔ якорь второй половины найден {intact.count(CHUNK)} раз — "
                       f"ослабление НЕ состоялось, а молчание тут читалось бы как успех",
                       differ=True)
        else:
            weak = d / "читатель-слабый.py"
            weak.write_text(intact.replace(CHUNK, '("ВТОРАЯ ПОЛОВИНА ВЫКЛЮЧЕНА ПРИЁМКОЙ", [])'),
                              encoding="utf-8")
            # Слабой копии во временной папке — адрес службы испытуемого места: без него обе её половины отвечали бы
            # кодом 69, и указателя у неё не было бы по причине, к обратному ходу не относящейся
            why = mezo_stand.give_service(READER.parent, d)
            if why:
                mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {why}\n   Это отказ мерить, а не провал: код 2.")
            # среда стенда (карточка #613) — та же, что у run_tool, плюс каталог настоящего
            # ридера для импортов ослабленной копии
            env = mezo_stand.stand_env(d, PYTHONPATH=str(READER.parent), PYTHONIOENCODING="utf-8")
            r5 = subprocess.run([sys.executable, str(weak), "--db", str(db),
                                 "--role", role, "--wake"], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=300, env=env)
            weak_output = (r5.stdout or "") + (r5.stderr or "")
            tail = weak_output.strip().splitlines()
            ok &= case("⑤ ОБРАТНЫЙ ХОД: вторая половина выключена → указателя в выводе НЕТ",
                       "📇 УКАЗАТЕЛЬ" not in weak_output and "📇 УКАЗАТЕЛЬ" in output,
                       f"у ослабленного указателя нет, у целого есть — разница и есть "
                       f"вторая половина. Слабый сказал: "
                       f"{(tail[0][:70] if tail else '(молча)')}", differ=True)

        code6, output6 = run_tool(READER, "--db", str(db), "--role", role, "--limit", "3", stand=d)
        ok &= case("⑥ КОНТРОЛЬ: обычное чтение телами ключ ВЫДАЁТ",
                   "--ack" in output6,
                   "без этого случая ③ мог бы проходить просто оттого, что ключей "
                   "не бывает вовсе — а он про РЕЖИМ, а не про механизм")
    finally:
        mezo_stand.remove_tree(d)

    print()
    print(f"{'✅ ОБЗОР ПРОБУЖДЕНИЯ ПРИНЯТ' if ok else '🔴 НЕ ПРИНЯТО'} — случаев {CASES}, "
          f"различающих {DIFFER}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
