# -*- coding: utf-8 -*-
"""Собрать schema/mezosync_<версия>.sql ИЗ ЖИВОЙ БАЗЫ, а не переписать руками.

🪤 Рукописная схема — это вторая копия правды, и она расходится молча. Ровно поэтому
шаблон отстал: его v2 писалась руками 18.07, живая база ушла вперёд на пять сосудов,
и никто не заметил, потому что сверять было нечем.
⇒ Схема шаблона ГЕНЕРИРУЕТСЯ из структуры живой базы. Данные не берутся вовсе —
только CREATE-выражения.

⚡ НОМЕР ВЕРСИИ ТОЖЕ СПРАШИВАЕТСЯ У БАЗЫ, А НЕ ВПЕЧАТАН (правка 2026-08-10). Прежняя
   редакция держала «v3» строкой в пути и в шапке — и в день объявления рубежа v4 молча
   ПЕРЕЗАПИСАЛА исторический файл v3 содержимым v4-схемы (спас git). Класс мой же,
   записанный в собственный слепок: впечатанное число врёт уверенно — имя и число
   берутся из источника, а не пишутся рядом.

⛔ Что НЕ попадает: сами данные, служебные таблицы sqlite, автоиндексы.
⚠️ Что попадает и это НАМЕРЕННО: ВСЕ таблицы контура, включая заведённые сегодня.
   Шаблон обязан уметь собрать контур, равный живому, — иначе он собирает вчерашний.
"""
import argparse
import io
import sqlite3
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent.parent / "prototype"))
import mezo_paths  # пути машины выводятся, не впечатаны (#153)

SCHEMA_DIR = _P(__file__).resolve().parent.parent.parent / "schema"
# Триггеры отказа записи мимо службы (mezo_wall.GUARD_PREFIX) в файл схемы НЕ идут: попав туда, они родили бы каждый новый
# контур с отказом ДО посева правил, и сборка сломалась бы на первой же записи. Литерал, а не импорт mezo_wall: сборщик
# схемы не должен зависеть от службы. Значение держит приёмка vnext/prototype/bite-wall-guard.py (случай ㉒).
GUARD_TRIGGER_PREFIX = "gordi_wall_guard_"

HEAD = """-- mezosync {ver} — СХЕМА КОНТУРА. СОБРАНА ИЗ ЖИВОЙ БАЗЫ, НЕ НАПИСАНА РУКОЙ.
--
-- ⚖️ Этот файл ГЕНЕРИРУЕТСЯ (vnext/tools/gen-schema.py) из структуры живой базы;
--    номер версии взят из её журнала шагов (представление schema_version) в момент сборки.
--    Править файл руками — значит завести расхождение заново: рукописная v2 в своё
--    время отстала от живой базы на пять сосудов, и заметить это было нечем.
-- ⚠️ Если сверх отметки версии есть шаги (steps_after_milestone > 0), сборка честно скажет
--    об этом здесь: схема тогда НОВЕЕ объявленной версии.
-- Что входит в версию — спрашивай журнал: SELECT * FROM schema_migrations.
--
{tail_note}"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="собрать файл схемы из структуры базы")
    ap.add_argument("--db", help="база-источник (по умолчанию — живая база этого контура)")
    ap.add_argument("--out-dir", help="каталог для файла схемы (по умолчанию — schema/ пакета)")
    a = ap.parse_args(argv)
    live = str(mezo_paths.real_db(a.db or mezo_paths.live_db()))
    out_dir = _P(a.out_dir) if a.out_dir else SCHEMA_DIR
    src = sqlite3.connect(f"file:{live.replace(chr(92), '/')}?mode=ro", uri=True)
    src.execute("PRAGMA query_only=ON")
    # версия — у БАЗЫ, не у автора. Витрины может не быть (старый контур) — тогда
    # честное 'v0-unversioned', а не выдуманный номер.
    try:
        ver, _steps, after = src.execute("SELECT * FROM schema_version").fetchone()
        ver = ver or "v0-unversioned"
    except sqlite3.OperationalError:
        ver, after = "v0-unversioned", 0
    rows = src.execute(
        "SELECT type, name, sql FROM sqlite_master "
        "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
        "ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name").fetchall()
    guard = [n for t, n, _s in rows if t == "trigger" and n.startswith(GUARD_TRIGGER_PREFIX)]
    rows = [r for r in rows if not (r[0] == "trigger" and r[1].startswith(GUARD_TRIGGER_PREFIX))]
    src.close()
    if guard:
        print(f"ℹ️ из файла схемы исключены триггеры отказа записи мимо службы ({len(guard)} шт., приставка "
              f"{GUARD_TRIGGER_PREFIX}): иначе каждый новый контур рождался бы с отказом до посева правил; "
              f"их включает последним действием сборка контура")

    parts, counts = [], {}
    for typ, name, sql in rows:
        counts[typ] = counts.get(typ, 0) + 1
        s = sql.strip()
        # Идемпотентность — требование правила migration-safety: сборка не должна падать
        # на повторе, иначе «собери контур ещё раз» станет разрушающим действием.
        for a, b in (("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS "),
                     ("CREATE VIEW ", "CREATE VIEW IF NOT EXISTS "),
                     ("CREATE INDEX ", "CREATE INDEX IF NOT EXISTS "),
                     ("CREATE UNIQUE INDEX ", "CREATE UNIQUE INDEX IF NOT EXISTS ")):
            if s.upper().startswith(a) and "IF NOT EXISTS" not in s.upper()[:60]:
                s = b + s[len(a):]
                break
        parts.append(s.rstrip(";") + ";")

    out = out_dir / f"mezosync_{ver}.sql"
    tail = ("-- 🔴 ВНИМАНИЕ: сверх отметки версии {n} шагов — схема НОВЕЕ объявленной версии.\n--\n"
            .format(n=after) if after else "")
    body = HEAD.format(ver=ver, tail_note=tail)
    body += "-- собрано: " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())) + "\n\n"
    body += "\n\n".join(parts) + "\n"
    io.open(out, "w", encoding="utf-8", newline="\n").write(body)
    print(f"✅ {out}")
    print(f"   версия из базы: {ver} · сверх отметки версии {after} · {counts} · {len(body)} знаков")


if __name__ == "__main__":
    main()
