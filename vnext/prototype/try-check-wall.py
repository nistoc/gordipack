# -*- coding: utf-8 -*-
"""Разовый запуск, в пакет не входит: общая приёмка службы на двух свежих контурах, наполненных командами самого пакета."""
import json, os, sqlite3, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand
PACK = Path(__file__).resolve().parents[2]
root = Path(mezo_stand.new("try-check-wall-"))
contours = []


def tool(scripts, name, *args):
    """Команда контура: записать её обычным путём. Отказ — остановка: на пустом контуре часть случаев судить нечем."""
    done = subprocess.run([sys.executable, "-X", "utf8", str(Path(scripts) / name), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if done.returncode:
        print(done.stdout[-3000:], done.stderr[-3000:]); sys.exit(f"контур не наполнен: {name} — код {done.returncode}")
    return done.stdout


def fill(made):
    """Память двух ролей длиннее порога раздела, записки длиннее предела показа, карточки, слово владельца, чужой commit пакета."""
    db, scripts = made / "mezosync.db", made / "scripts"
    themes = ("приёмка службы", "поиск записей", "карточка задачи", "отправка выпуска", "перенос раздела", "проверка установки")
    blocks = []
    for n in range(60):
        blocks.append(f"### {n + 1:02d}. {themes[n % 6].capitalize()} — 2026-11-{n % 28 + 1:02d} 10:{n % 60:02d} UTC\n"
                      f"Запись {n + 1} о теме «{themes[n % 6]}», слово для поиска и память о ней; карточка #{100 + n}.\n"
                      + ("Обычная строка записи: что сделано, чем проверено, где лежит вывод. " * 9).strip() + "\n")
    text = made.parent / "state.md"
    text.write_text("## Состояние\n\n" + "\n".join(blocks), encoding="utf-8", newline="\n")
    for role in ("PROTO", "COORD"):
        tool(scripts, "save-phoenix.py", "--db", db, "--role", role, "--section", "state", "--file", text, "--actor", role)
    note = made.parent / "note.md"
    for n in range(8):
        note.write_text(f"Записка {n + 1} пробного контура.\n\n" + ("Строка записки, по которой судят показ частями. " * 20), encoding="utf-8", newline="\n")
        for writer, reader in (("CORE", "PROTO"), ("CORE", "COORD")):
            tool(scripts, "write-message.py", "--db", db, "--role", writer, "--to", reader, "--file", note, "--again", f"проба {n + 1} для {reader}")
    body, done_when = made.parent / "card.md", made.parent / "done.md"
    body.write_text("Карточка пробного контура.", encoding="utf-8"); done_when.write_text("Случаи приёмки прошли.", encoding="utf-8")
    for n in range(2):
        tool(scripts, "backlog.py", "--db", db, "add", "--role", "PROTO", "--actor", "PROTO", "--title", f"Проба {n + 1}",
             "--body-file", body, "--done-when-file", done_when)
    con = sqlite3.connect(db)
    con.execute("PRAGMA trusted_schema=ON")      # слово владельца команда берёт из журнала чата, здесь его нет: сеем прямо
    for count in (0, 1):                         # прежний отказ зовёт функцию без аргумента, новый — с именем таблицы
        con.create_function("gordi_wall_writes_only", count, lambda *table: 1)
    con.execute("INSERT INTO owner_words (said_at, chat, text_verbatim, source_file, source_line, verified_by, heard_by, noted_at) VALUES "
                "('2026-12-25 07:00:00', 'проба', 'слово владельца для пробы', 'проба.jsonl', 1, 'проба', 'PROTO', '2026-12-25 07:00:00')")
    con.execute("UPDATE meta SET value = 'abcdef012345' WHERE key = 'template_commit'")      # пакет контура — не commit сборки службы
    con.commit()
    print("наполнено:", made.parent.name, {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                                          for t in ("phoenix_records", "messages", "backlog", "owner_words")})
    con.close()


for name in ("atlas", "atlas-stand"):
    made = root / name / ".mezosync"
    done = subprocess.run([sys.executable, str(PACK / "scripts/init-group.py"), "--name", name, "--path", str(made), "--domain", "data-platform",
                           "--roles", "coord", "core", "proto"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        print(done.stdout[-3000:], done.stderr[-3000:]); sys.exit("контур не собран")
    con = sqlite3.connect(made / "mezosync.db")      # init-group.py часа установки не пишет — его пишет обновление
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('template_recorded_at', '2026-12-25 07:00 UTC')")
    con.commit(); con.close()
    fill(made)
    contours.append({"id": name, "title": name, "storage": (made / "mezosync.db").as_posix(),
                     "tools": {"runtime": (made / "scripts").as_posix(), "vnext": (PACK / "vnext/prototype").as_posix()}})
manifest = root / "gordi-contours.json"
manifest.write_text(json.dumps({"manifest": "gordi-contours/1", "python": sys.executable, "limits": {"timeout_seconds": 120, "max_output_chars": 60000},
                                "contours": contours}, ensure_ascii=False, indent=1), encoding="utf-8")
bad = 0
built = subprocess.run(["dotnet", "build", str(PACK / "vnext/service/GordiWall"), "-c", "Release", "-o", str(root / "svc"), "--nologo"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")      # из git: в сборке стоит commit
if built.returncode:
    print(built.stdout[-3000:]); sys.exit("служба не собрана")
exe = root / "svc" / ("gordi-wall" + (".exe" if os.name == "nt" else ""))
for key in sys.argv[1:] or ["--only-e3p2", "--only-e3p4", "--only-e3p5"]:
    done = subprocess.run([sys.executable, str(PACK / "vnext/service/acceptance/check-wall.py"), "--contours", str(manifest), "--exe", str(exe),
                           "--out", str(root / key.strip("-"))], capture_output=True, text=True, encoding="utf-8", errors="replace") if key == "--all" else \
        subprocess.run([sys.executable, str(PACK / "vnext/service/acceptance/check-wall.py"), key, "--contours", str(manifest), "--exe", str(exe),
                        "--out", str(root / key.strip("-"))], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(f"═══ check-wall.py {key}: код {done.returncode}\n{done.stdout}\n{done.stderr[-3000:]}")
    bad = bad or done.returncode
sys.exit(bad)
