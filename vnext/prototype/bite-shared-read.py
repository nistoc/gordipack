#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: общие модули читают базу через службу, а без службы не роняют того, кто их позвал.

ПОВОД (карточка 806, пункт ①). Объявление о правке инструмента проверяет почти каждая команда контура: mezo_paths.resolve_db
зовёт lease.check. Рядом стоят функции, которые зовут чужие программы: «нулевой день», «кто координатор», совет об отправке,
напоминание о карточках, машинный слой памяти. Прежде каждая открывала файл базы сама. Теперь его открывает служба, и
обещание «не роняю вызывающего» надо держать заново: отказ службы — SystemExit, обычные ветки его не ловят.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается:
  ① чужое объявление останавливает пишущую команду (код 3, роль и причина в отказе), ожидание за два отказа записано один
    раз; файл базы команда не открывала
  ② читающая команда под чужим объявлением предупреждена и отвечает; файл базы не открывала
  ③ показ объявлений (lease.py status) файла базы не открывает
  ④ службы нет: обслуживающая команда (выгрузка базы) под чужим объявлением работает и одной строкой в потоке ошибок
    говорит, что объявления не проверены; другого в этом потоке нет
  ⑤ клиента службы рядом нет вовсе: то же
  ⑥ поиск службы не зовёт чтение через службу, а подсказка о прежнем месте пути остаётся
  ⑦ пять общих функций по пути к базе отвечают по её данным; файл базы программа не открывала, служба запущена одна
  ⑧ «нулевой день» и «кто координатор» принимают и готовое соединение: чтение через службу и sqlite3
  ⑨ службы нет: функции не роняют вызывающего и называют причину
  ⑩ клиента службы рядом нет: то же
  ⑪ служба умерла сразу после открытия базы: то же
  ⑫ тихое чтение общей функции не глушит отказ, который ждёт сама программа
  ⑬ модулю, который только читает базу, отказ не советует назвать каталог группы: он нужен тем, кто спрашивает его сам
  ⑭ программа спросила путь к базе дважды без службы: строка о непроверенных объявлениях одна

Открытия считает ловушка sys.addaudithook на sqlite3.connect: она подключается к каждому запуску через sitecustomize.

ЗОВУТ ТАК:
    python bite-shared-read.py             случаи
    python bite-shared-read.py --break     и нарочные поломки в копиях модулей (службу не собирает)
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

NO_SERVICE = 69
PROGRAMS = ("track.py", "db-q.py", "lease.py", "backup-db.py", "rule_status.py", "backlog_view.py", "machine_layer.py")
CLIENT_FILES = ("mezo_read.py", "mezo_wall.py")
ME, OTHER = "ALPHA", "BETA"
UNCHECKED = "объявления о правке не проверены: служба контура не ответила"

# Каждое открытие базы самой программой — строка в файле: кто открыл и что
HOOK = '''import os
import sys


def note(event, args):
    if event == "sqlite3.connect":
        with open(os.environ["SHARED_READ_OPENS"], "a", encoding="utf-8") as out:
            out.write(f"{sys._getframe(1).f_code.co_filename}: {args[0]}\\n")


sys.addaudithook(note)
'''

# Программа-проба: лежит рядом с испытуемыми модулями, как настоящая программа
PROBE = r'''# -*- coding: utf-8 -*-
import json, sqlite3, sys
from pathlib import Path
import backlog_view, machine_layer, mezo_paths, rule_status

db, role, part = sys.argv[1], sys.argv[2], sys.argv[3]


def said(call):
    try:
        return call()
    except BaseException as e:
        return f"ВЫЛЕТЕЛО: {type(e).__name__}"


if part == "killed":                         # служба умирает, как только открыла базу
    import mezo_read
    opened = mezo_read.connect

    def connect(*args, **kwargs):
        connection = opened(*args, **kwargs)
        connection._service.process.kill()
        connection._service.process.wait()
        return connection
    mezo_read.connect = connect
if part in ("answers", "killed"):
    result = {
        "нулевой день": said(lambda: mezo_paths.is_zero_day(db)),
        "координатор": said(lambda: list(mezo_paths.find_coordinator(db))),
        "совет": said(lambda: rule_status.send_advice_for(__file__, db=db)),
        "карточки": said(lambda: "\n".join(backlog_view.reminder_block(db, role))),
        "слой": said(lambda: "\n".join(machine_layer.machine_block(db, role))),
        "прежнее место": said(lambda: mezo_paths.local_path("mirror_repo", __file__).hint),
        "служб": len(sys.modules["mezo_read"]._services) if "mezo_read" in sys.modules else 0,
    }
elif part == "given":
    import mezo_read
    result = [[mezo_paths.is_zero_day(c), list(mezo_paths.find_coordinator(c)), c.execute("SELECT 1").fetchone()[0]]
              for c in (mezo_read.connect(db, __file__), sqlite3.connect(db))]
elif part == "search":
    import mezo_read, mezo_wall
    reads, opened = [], mezo_read.connect

    def connect(*args, **kwargs):
        reads.append(args)
        return opened(*args, **kwargs)
    mezo_read.connect = connect
    try:
        found = str(mezo_wall.locate(__file__))
    except mezo_wall.WallError as e:
        found = f"отказ: {e}"
    # строка прежнего файла путей кладётся после поиска: при ней базу о ключе не спросили бы и по ошибке
    Path(__file__).with_name("local.paths").write_text("container=C:/прежнее/место\n", encoding="utf-8")
    result = {"найдено": found, "чтений": len(reads), "прежнее место": mezo_paths.local_path("container", __file__).hint}
elif part == "folder":
    here = Path(__file__)
    result = [mezo_paths._нужен_каталог_группы(here.with_name(n)) for n in ("rule_status.py", "machine_layer.py", "db-q.py")]
elif part == "twice":
    result = [mezo_paths.resolve_db(None, __file__) is not None for _ in range(2)]
elif part == "loud":
    import mezo_read
    own = mezo_read.connect(db, __file__)
    mezo_paths.find_coordinator(db)
    own._service.process.kill()
    own._service.process.wait()
    own.execute("SELECT 1")
    result = None
print(json.dumps(result, ensure_ascii=False))
'''


class Stand:
    """Стенд: каталог контура с копиями испытуемых модулей, своя база, ловушка открытий."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / ".mezosync" / "scripts"
        self.db = root / ".mezosync" / "mezosync.db"
        self.opens = root / "opens.txt"
        self.away = root / "away"                # сюда уезжает клиент службы, когда случай его лишает
        self.away.mkdir(parents=True)
        for name in PROGRAMS:
            mezo_stand.copy_tool(mezo_target.script(name), self.scripts)
        (self.scripts / "shared_probe.py").write_text(PROBE, encoding="utf-8", newline="\n")
        (root / "hook").mkdir()
        (root / "hook" / "sitecustomize.py").write_text(HOOK, encoding="utf-8", newline="\n")
        mezo_stand.empty_db(mezo_paths.live_db(), self.db)
        mezo_stand.seed_roles(self.db, [ME, OTHER])
        con = sqlite3.connect(self.db)
        con.execute("UPDATE roles SET lifecycle_reason = 'Координатор стенда' WHERE role = ?", (OTHER,))
        con.execute("INSERT INTO messages (writer_role, body_md) VALUES (?, '@ALPHA записка стенда')", (OTHER,))
        con.execute("INSERT INTO rules (rule_key, body) VALUES ('gitlab-push-frozen', 'отправка заморожена')")
        con.execute("INSERT INTO backlog (role, title, done_when) VALUES (?, 'карточка стенда', 'проверено')", (ME,))
        con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('mirror_repo', 'C:/прежнее/место')")
        con.commit()
        con.close()
        self.origin = (self.scripts / "wall-origin.txt").read_text(encoding="utf-8")

    def announce(self, tools: str) -> None:
        """Одно живое объявление чужой роли на названные инструменты, ожиданий нет."""
        con = sqlite3.connect(self.db)
        con.execute("DELETE FROM tool_leases")
        con.execute("DELETE FROM tool_lease_waits")
        if tools:
            con.execute("INSERT INTO tool_leases (id, role, tools, reason, until_utc) "
                        "VALUES (7, ?, ?, 'правка стенда', datetime('now', '+30 minutes'))", (OTHER, tools))
        con.commit()
        con.close()

    def service(self, state: str) -> None:
        """state: «есть» · «нет» — адрес службы ведёт в никуда · «без клиента» — рядом нет и файлов клиента."""
        gone = self.scripts.as_posix()
        text = self.origin if state == "есть" else f"{(self.root / 'нет' / 'gordi-wall').as_posix()}\n{gone}\n"
        (self.scripts / "wall-origin.txt").write_text(text, encoding="utf-8", newline="\n")
        for name in CLIENT_FILES:
            here, there = self.scripts / name, self.away / name
            if state == "без клиента" and here.exists():
                here.replace(there)
            elif state != "без клиента" and there.exists():
                there.replace(here)

    def run(self, script: str, *args: str, where: Path | None = None, container=True) -> subprocess.CompletedProcess:
        self.opens.write_text("", encoding="utf-8")
        env = mezo_stand.stand_env(self.root, PYTHONPATH=str(self.root / "hook"), SHARED_READ_OPENS=str(self.opens),
                                   PYTHONDONTWRITEBYTECODE="1", MEZO_ROLE=ME)
        for name in ("MEZO_LEASE_TEST", "MEZO_LEASE_BYPASS", *(() if container else ("MEZO_CONTAINER",))):
            env.pop(name, None)
        return subprocess.run([sys.executable, "-X", "utf8", str((where or self.scripts) / script), *args], env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    def opened(self) -> str:
        return self.opens.read_text(encoding="utf-8").strip()

    def probe(self, part: str, **kw):
        """→ (ответ пробы или None, запуск)."""
        done = self.run("shared_probe.py", str(self.db), ME, part, **kw)
        try:
            return json.loads(done.stdout), done
        except ValueError:
            return None, done


def judge(stand: Stand, only=None, show=True) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail[:1200]}" if detail and not ok else ""))

    def wanted(number: str) -> bool:
        return only is None or number in only

    def tail(done) -> str:
        return f"код {done.returncode} · вывод: {done.stdout.strip()[-300:]} · ошибки: {done.stderr.strip()[-500:]}"

    if wanted("①"):
        stand.announce("track.py db-q.py")
        first, opened = stand.run("track.py", "triage"), stand.opened()
        second = stand.run("track.py", "triage")
        con = sqlite3.connect(stand.db)
        waits = con.execute("SELECT lease_id, role, tool FROM tool_lease_waits").fetchall()
        con.close()
        case("①", "чужое объявление останавливает пишущую команду, ожидание записано один раз, файл базы не открыт",
             first.returncode == second.returncode == 3 and OTHER in first.stderr and "правка стенда" in first.stderr
             and "ожидание записано" in first.stderr and waits == [(7, ME, "track.py")] and not opened,
             f"{tail(first)} · ожидания {waits} · открытия: {opened or 'нет'}")
    if wanted("②"):
        stand.announce("track.py db-q.py")
        done = stand.run("db-q.py", "SELECT 40 + 2")
        case("②", "читающая команда предупреждена и отвечает, файл базы не открыт",
             done.returncode == 0 and "42" in done.stdout and "В РАБОТЕ у роли " + OTHER in done.stderr and not stand.opened(),
             f"{tail(done)} · открытия: {stand.opened() or 'нет'}")
    if wanted("③"):
        stand.announce("track.py")
        done = stand.run("lease.py", "status")
        case("③", "показ объявлений файла базы не открывает",
             done.returncode == 0 and "#7" in done.stdout and "живых 1" in done.stdout and not stand.opened(),
             f"{tail(done)} · открытия: {stand.opened() or 'нет'}")

    for number, state, name in (("④", "нет", "службы нет"), ("⑤", "без клиента", "клиента службы рядом нет")):
        if not wanted(number):
            continue
        stand.service(state)
        out = str(stand.root / "dump.sql")
        stand.announce("backup-db.py")
        done = stand.run("backup-db.py", "--out", out)
        stand.service("есть")
        case(number, f"{name}: обслуживающая команда под чужим объявлением работает и говорит, что объявления не проверены",
             done.returncode == 0 and "Дамп:" in done.stdout and done.stderr.splitlines() == [UNCHECKED], tail(done))

    if wanted("⑥"):
        # место без признаков контура и пакета: поиск доходит до mezo_paths.container_root, а тот — до прежних мест пути
        lone = stand.root.parent / "lone" / "tools"
        if not lone.exists():
            for name in PROGRAMS:
                mezo_stand.copy_tool(stand.scripts / name, lone, service_address=False)
            (lone / "shared_probe.py").write_text(PROBE, encoding="utf-8", newline="\n")
            con = sqlite3.connect(stand.db)
            con.execute("VACUUM INTO ?", (str(lone.parent / "mezosync.db"),))
            con.close()
        for name in ("mezo_paths.py", *CLIENT_FILES):
            (lone / name).write_bytes((stand.scripts / name).read_bytes())
        (lone / "local.paths").unlink(missing_ok=True)
        got, done = stand.probe("search", where=lone, container=False)
        case("⑥", "поиск службы не зовёт чтение через службу, подсказка о прежнем месте пути на месте",
             got is not None and got["чтений"] == 0 and got["найдено"].startswith("отказ: службу не нашёл")
             and "--apply" in (got["прежнее место"] or ""), f"{got} · {tail(done)}")

    if wanted("⑦"):
        got, done = stand.probe("answers")
        got = got or {}
        bad = [name for name, ok in {
            "нулевой день": got.get("нулевой день") is False,
            "координатор": got.get("координатор") == [OTHER, [OTHER], None],
            "совет": "заморожена словом владельца" in str(got.get("совет")),
            "карточки": "ТВОИХ НЕЗАКРЫТЫХ КАРТОЧЕК: 1" in str(got.get("карточки")),
            "слой": "ТВОИ ОТКРЫТЫЕ КАРТОЧКИ: 1" in str(got.get("слой")) and "НЕ СОБРАН" not in str(got.get("слой")),
            "прежнее место": "--apply" in str(got.get("прежнее место")),
            "служба одна": got.get("служб") == 1,
            "файл базы не открыт": not stand.opened()}.items() if not ok]
        case("⑦", "общие функции отвечают по данным базы, файл базы программа не открывала, служба одна", not bad,
             f"{', '.join(bad)} · {got} · открытия: {stand.opened() or 'нет'} · {tail(done)}")
    if wanted("⑧"):
        got, done = stand.probe("given")
        case("⑧", "готовое соединение принято — и чтение через службу, и sqlite3 — и не закрыто",
             got == [[False, [OTHER, [OTHER], None], 1]] * 2, f"{got} · {tail(done)}")

    for number, state, part, name in (("⑨", "нет", "answers", "службы нет"),
                                      ("⑩", "без клиента", "answers", "клиента службы рядом нет"),
                                      ("⑪", "есть", "killed", "служба умерла сразу после открытия базы")):
        if not wanted(number):
            continue
        stand.service(state)
        got, done = stand.probe(part)
        stand.service("есть")
        got = got or {}
        silent = "служба контура не ответила"
        bad = [key for key, ok in {
            "нулевой день": got.get("нулевой день") is False,
            "координатор": got.get("координатор") == [None, [], silent],
            "совет": silent in str(got.get("совет")),
            "карточки": "НЕ ПОКАЗАН" in str(got.get("карточки")) and silent in str(got.get("карточки")),
            "слой": "НЕ СОБРАН" in str(got.get("слой")) and silent in str(got.get("слой")),
            "прежнее место": "не проверено" in str(got.get("прежнее место")) and silent in str(got.get("прежнее место")),
            "поток ошибок пуст": done.stderr == ""}.items() if not ok]
        case(number, f"{name}: общие функции не роняют вызывающего и называют причину", done.returncode == 0 and not bad,
             f"{', '.join(bad)} · {got} · {tail(done)}")

    if wanted("⑫"):
        _, done = stand.probe("loud")
        case("⑫", "тихое чтение общей функции не глушит отказ самой программы",
             done.returncode == NO_SERVICE and "замолчала" in done.stderr and "Traceback" not in done.stderr, tail(done))
    if wanted("⑬"):
        got, done = stand.probe("folder")
        case("⑬", "чтение базы не делает каталог группы нужным модулю", got == [False, False, True], f"{got} · {tail(done)}")
    if wanted("⑭"):
        stand.service("нет")
        got, done = stand.probe("twice")
        stand.service("есть")
        case("⑭", "путь к базе спрошен дважды без службы: строка о непроверенных объявлениях одна",
             got == [True, True] and done.stderr.splitlines() == [UNCHECKED], f"{got} · {tail(done)}")
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · модуль · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("объявление читает файл базы само", "lease.py", "con = mezo_read.connect(db, script_file, timeout=3, quiet=True)",
     'con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=3)', "②"),
    ("ожидание не записывается", "lease.py", 'con.mark("lease-wait", lease=lease_id, role=role_name, tool=tool)', "pass", "①"),
    ("показ объявлений читает файл базы сам", "lease.py", 'if a.cmd == "status":\n        con = mezo_read.connect(db, __file__)\n', 'if a.cmd == "status":\n        con = sqlite3.connect(db)\n', "③"),
    ("без службы проверка объявления печатает и отказ службы", "lease.py", "script_file, timeout=3, quiet=True)", "script_file, timeout=3)", "④"),
    ("без службы проверка объявления роняет команду", "lease.py", "    except mezo_read.NoService:\n        return _say", "    except mezo_read.NoService:\n        raise\n        _say", "④"),
    ("без службы проверка объявления молчит", "lease.py", "    except mezo_read.NoService:\n        return _say_unchecked()", "    except mezo_read.NoService:\n        return", "④"),
    ("без клиента службы проверка объявления молчит", "lease.py", "    except ImportError:\n        return _say_unchecked()", "    except ImportError:\n        return", "⑤"),
    ("строка о непроверенных объявлениях не одна на программу", "lease.py", "    _unchecked_said = True\n", "", "⑭"),
    ("поиск службы спрашивает базу", "mezo_paths.py", '_LEGACY_META_KEYS = ("mirror_repo",', '_LEGACY_META_KEYS = ("container", "mirror_repo",', "⑥"),
    ("отказ службы в mezo_paths не пойман", "mezo_paths.py", "_NO_SERVICE = (ImportError, SystemExit)", "_NO_SERVICE = (ImportError,)", "⑨"),
    ("отсутствие клиента в mezo_paths не поймано", "mezo_paths.py", "_NO_SERVICE = (ImportError, SystemExit)", "_NO_SERVICE = (SystemExit,)", "⑩"),
    ("непроверенное прежнее место умолчано", "mezo_paths.py", '        unread = "служба контура не ответила"\n', "        return None\n", "⑨"),
    ("совет об отправке роняет вызывающего", "rule_status.py", "except (ImportError, SystemExit):   # SystemExit — mezo_read", "except ImportError:   # mezo_read", "⑪"),
    ("напоминание о карточках роняет вызывающего", "backlog_view.py", "except (ImportError, SystemExit) as e:", "except ImportError as e:", "⑨"),
    ("машинный слой роняет вызывающего", "machine_layer.py", "except (ImportError, SystemExit) as e:", "except ImportError as e:", "⑪"),
    ("громкость отказа общая на все соединения", "mezo_read.py", "        self._service.lead = self._lead\n        answer", "        answer", "⑫"),
    ("клиент чтения входит в поиск нужды", "mezo_paths.py", 'seen = {tool.stem, own, "mezo_read"}', "seen = {tool.stem, own}", "⑬"),
)


def breaks(stand: Stand) -> int:
    survived = []
    for name, file, old, new, expected in BREAKS:
        path = stand.scripts / file
        whole = path.read_bytes()
        text = whole.decode("utf-8").replace("\r\n", "\n")
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {name} — образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
        try:
            failed = judge(stand, only={expected}, show=False)
        finally:
            path.write_bytes(whole)
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}")
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - len(survived)} из {len(BREAKS)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копиях модулей")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("shared-read-")
    contour = root / "contour"
    (contour / ".mezosync" / "scripts").mkdir(parents=True)
    lost = mezo_stand.give_service(mezo_target.scripts_root(), contour / ".mezosync" / "scripts")
    if lost:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {lost}\n   Это ОТКАЗ мерить, а не провал: код 2.")
        mezo_stand.release(root)
        return 2
    stand = Stand(contour)
    failed = judge(stand)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: общие модули читают базу через службу, а без неё не роняют того, кто их позвал")
    return breaks(stand) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
