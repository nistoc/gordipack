#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПРИЁМКА: проверки контура читают базу через службу, а без службы говорят «не проверено», а не «всё в порядке».

ПОВОД (карточка 806, пункт ①). Файл базы открывает служба, проверки спрашивают её. Проверка, которой служба не ответила, не
знает ничего: её «чисто» было бы ложью, а трассировка читалась бы как находка. Поэтому у отказа свои слова и свой код (69), и
общий прогон отличает «не проверено» от «не прошла».

ЧТО СУДИТСЯ — на стенде со своей базой, живой базы приёмка не касается. Таблица CHECKS: проверка · ключи · код · слово ответа.
  ① служба есть: каждая проверка отвечает по данным стенда (код и слово из таблицы) и файл его базы не открывает
  ② службы нет: каждая говорит «не проверено: служба не ответила — <причина>», код 69 — и с ключом --soft; ответа «в порядке»
    и трассировки нет ни у одной. verify-install.py судит саму службу, поэтому у него это находка: код 1, причина в итоге
  ③ общий прогон без службы: код 69, причина названа один раз, ни одна проверка не запускалась
  ④ общий прогон, когда служба не ответила его проверкам: «не проверено», причина один раз, имена — среди непрошедших; спор
    памяти с базой он называет одной строкой на роль и от него не проваливается
  ⑤ своё чтение общего прогона — одна служба, файл базы контура он не открывает
  ⑥ разбор ссылок в тексте судит текст: службы нет — ответ тот же, пропадает только память о показанных подсказках

Открытия базы и запуски программ считает ловушка sys.addaudithook: она подключается к каждому запуску через sitecustomize.
Своё право открыть файл — у снимка базы (mezo_stand.py: формы вызова запускаются на копии) и у guard-wall.py (судит службу).

ЗОВУТ ТАК:
    python bite-checks-read.py             случаи
    python bite-checks-read.py --break     и нарочные поломки в копиях проверок (службу не собирает)
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

# В дереве пакета испытуются его же проверки, а база строится из его схемы: контура рядом может не быть (задание Windows в CI).
# В контуре — установленные проверки и схема его базы.
PACK = HERE.parents[1]
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
SCRIPTS = PACK / "scripts" if SCHEMAS else mezo_target.scripts_root()
NO_SERVICE = 69
NOT_CHECKED = "не проверено: служба не ответила — "
ME, OTHER = "ALPHA", "BETA"
DB = ("--db", "{db}")

# проверка · ключи · код при службе · слово ответа (оно берётся из данных стенда)
CHECKS = (
    ("check-dangling-refs.py", ("--scan-messages", "--last", "50", "--strict"), 1, "#1     ALPHA"),
    ("check-dangling-refs.py", ("--scan-cards", "--last", "50"), 0, "#1     ALPHA"),
    ("check-false-signature.py", ("--root", "{root}/small", *DB), 1, "признак «stand_flag» — в базе нет ни таблицы, ни колонки"),
    ("check-phoenix-invariant.py", DB, 1, "РАЗДЕЛ БЕЗ ИСТОРИИ [ALPHA/plan]"),
    ("check-retired-mechanism.py", (*DB, "--root", "{root}", "--only", "no-push-without-owner"), 0, "правила «no-push-without-owner» здесь не было"),
    ("check-retold-numbers.py", DB, 1, "[ALPHA·state:1]"),
    ("check-rule-basis.py", DB, 0, "ЖИВЫХ ПРАВИЛ ........................... 2"),
    ("check-rules-mirror.py", (*DB, "--file", "{root}/sync.rules.md"), 1, "rule-one:  файл v1 · база v2"),
    ("check-stale-urgency.py", DB, 1, "записка #2"),
    ("viewer_probe.py", ("{db}",), 0, "ok"),
    ("guard-command-targets.py", (*DB, "--role", ME), 0, "цели нет [ALPHA/state]"),
    ("guard-cursor-segments.py", DB, 1, "отметка #4 · без записи 2: 1..2"),
    ("guard-launcher-forms.py", (*DB, "--scripts-root", "{scripts}"), 1, "ALPHA·state"),
    ("guard-mechanism-unused.py", (), 1, "Записок всего .. 4"),
    ("guard-memory-facts.py", (*DB, "--soft"), 0, "⚠️ ALPHA: строк памяти, с которыми спорит база: 1"),
    ("guard-memory-section-refs.py", (*DB, "--soft"), 0, "ALPHA: найден 0 · в архиве 0 · без адресата 2"),
    ("guard-phoenix-time.py", (*DB, "--since-hours", "24"), 1, "ALPHA/plan"),
    ("guard-phoenix-time.py", (*DB, "--selftest"), 0, "ГАРД ЧУВСТВИТЕЛЕН"),
    ("guard-phoenix-volume.py", DB, 0, "ℹ️ [ALPHA · state]"),
    ("guard-printed-forms.py", (*DB, "--no-run", "--scripts", "{root}/small", "--artifacts", "{root}/small", "--canon", "{root}/CLAUDE.md",
                                "--tasks-dir", "{root}/small"), 1, "rule-one"),
    ("guard-printed-names.py", ("--dir", "{root}/small"), 1, "такого имени в базе НЕТ"),
    ("guard-relative-invocations.py", DB, 1, "phoenix/ALPHA/state"),
    ("guard-rights-registry.py", DB, 1, "[ALPHA · identity"),
    ("guard-role-sessions-live.py", (*DB, "--soft", "--session-store", "{root}/small"), 0, "роль ALPHA: session_id «local_stand»"),
    ("guard-role-standard.py", (*DB, "--role", ME), 1, "ALPHA    секций 3"),
    ("guard-role-standard.py", ("--selftest",), 0, "ГАРД ЧУВСТВИТЕЛЕН"),
    ("guard-rule-expiry.py", DB, 1, "rule-one: СОБЫТИЕ НАСТУПИЛО"),
    ("guard-schema-contract.py", DB, 1, "фактических 3 ['identity', 'plan', 'state']"),
    ("guard-section-lag.py", DB, 1, "[ALPHA · plan]  отставание"),
    ("guard-section-lag.py", ("--selftest",), 0, "САМОПРОВЕРКА ПРОЙДЕНА"),
    ("guard-seed-rules.py", (*DB, "--seed", "{root}/seed.sql"), 1, "живых активных 2"),
    ("guard-shift-end.py", (*DB, "--soft"), 0, "ролей смотрено 1"),
    ("guard-skills-fresh.py", (*DB, "--skills", "{root}/.claude/skills"), 1, "⚪ rule-one"),
    ("guard-stale-commands.py", (*DB, "--role", ME), 1, "заявлено 11, на самом деле 13"),
    ("guard-stub-expectations.py", (), 1, "page.tsx:2 — задача закрыта"),
    ("guard-write-without-read.py", DB, 1, "ALPHA: непрочитанных 0"),
    ("sieve-role-memory.py", (*DB, "--role", ME), 0, "роль ALPHA · разделов 3"),
    ("verify-install.py", DB, 3, "записи установки нет"),
)
SELFTESTS = ("--selftest", "--self-test")
# соседи, которых проверки грузят по пути или по имени во время работы: copy_tool видит только обычные import
BESIDE = ("phoenix_lag.py", "rule_status.py", "improve.py", "guard-wall.py", "read-phoenix.py", "write-message.py", "update-tools.py")
# Программы-заглушки на время случая: код и печать. ① — общий прогон, чьё число проверок сверяет guard-stale-commands.py;
# ④ — две проверки общего прогона, которым служба не ответила.
COUNTED = {"guard-all.py": (0, "print('✅ ГАРД ПРОШЁЛ (13 проверок)')")}
SILENT = {name: (NO_SERVICE, f"import sys; sys.stderr.write({NOT_CHECKED + 'служба замолчала'!r} + chr(10))")
          for name in ("guard-utc.py", "guard-scripts-drift.py")}
MAY_OPEN = ("mezo_stand.py", "guard-wall.py")

# Каждое открытие базы и каждый запуск программы — строка в файле: какая программа, событие, чей код, что
HOOK = '''import os
import sys


def note(event, args):
    if event in ("sqlite3.connect", "subprocess.Popen"):
        what = args[0] if event == "sqlite3.connect" else args[1]
        what = what if isinstance(what, (str, bytes)) or hasattr(what, "__fspath__") else " ".join(map(str, what))
        with open(os.environ["CHECKS_READ_TRACE"], "a", encoding="utf-8") as out:
            out.write("\\t".join((os.path.basename(sys.argv[0]), event, os.path.basename(sys._getframe(1).f_code.co_filename),
                                 os.fsdecode(what))) + "\\n")


sys.addaudithook(note)
'''

# check-viewer-readonly.py спрашивает базу после ответов Перископа; здесь зовётся сама её сверка целости файла
VIEWER_PROBE = '''import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("viewer", Path(__file__).with_name("check-viewer-readonly.py"))
viewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(viewer)
print(viewer.integrity(Path(sys.argv[1])))
'''
SMALL_TOOL = '''import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--mark", help="ставит признак stand_flag=1 на записи")
print(ap.parse_args().mark)
'''


def tested(name: str) -> Path:
    """Испытуемая проверка: звено лежит рядом с приёмкой, инструмент — в испытуемом каталоге скриптов."""
    beside = HERE / name
    return beside if beside.is_file() else SCRIPTS / name


class Stand:
    """Контур на стенде: проверки и их соседи одним каталогом, своя база с известными находками, ловушка открытий."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / ".mezosync" / "scripts"
        self.db = root / ".mezosync" / "mezosync.db"
        self.trace = root / "trace.txt"
        self.scripts.mkdir(parents=True)
        for name in dict.fromkeys([*(row[0] for row in CHECKS), "check-viewer-readonly.py", "guard-all.py", *BESIDE]):
            if name != "viewer_probe.py":
                mezo_stand.copy_tool(tested(name), self.scripts)
        self.write("scripts/viewer_probe.py", VIEWER_PROBE)
        self.origin = (self.scripts / "wall-origin.txt").read_text(encoding="utf-8")
        (root / "hook").mkdir()
        (root / "hook" / "sitecustomize.py").write_text(HOOK, encoding="utf-8", newline="\n")
        self.fill_files()
        self.fill_base()

    def write(self, place: str, text: str) -> None:
        path = self.root / ".mezosync" / place
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def fill_files(self) -> None:
        self.write("local/paths.json", json.dumps({"spa_src": (self.root / "portal").as_posix()}))
        self.write("../portal/page.tsx", "// STUB-EXPECTED: #2\n<Button onClick={() => notify('Демо')} />\n")
        self.write("../small/tool.py", SMALL_TOOL)
        self.write("../pack/scripts/init-group.py", "# корень пакета для проверки форм вызова\n")
        self.write("../CLAUDE.md", "канон стенда\n")
        self.write("../sync.rules.md", "# Свод\n\n### `rule-one` 🔒owner v1\n\nтело первого\n")
        self.write("../seed.sql", "-- ПОСЛЕДНИЙ ДОГОН ПОСЕВА: 2026-01-01 00:00 UTC\n"
                                  "INSERT INTO rules (rule_key, body) VALUES ('rule-one', 'тело посева');\n")
        self.write("../.claude/skills/stand/SKILL.md",
                   "---\nname: stand\ndescription: \"навык стенда\"\n---\nСОБРАНО ИЗ БАЗЫ\n     rule-gone = 2026-01-01 00:00\n")

    def fill_base(self) -> None:
        if SCHEMAS:
            con = sqlite3.connect(self.db)
            con.executescript(SCHEMAS[-1].read_text(encoding="utf-8"))
            con.commit()
            con.close()
        else:
            mezo_stand.empty_db(mezo_paths.live_db(), self.db)
        mezo_stand.seed_roles(self.db, [ME, OTHER])
        con = sqlite3.connect(self.db)
        if "session_id" not in [r[1] for r in con.execute("PRAGMA table_info(role_sessions)")]:
            con.execute("ALTER TABLE role_sessions ADD COLUMN session_id TEXT")
        run = con.execute
        run("UPDATE roles SET lifecycle_reason = 'Координатор стенда' WHERE role = ?", (OTHER,))
        run("INSERT OR REPLACE INTO meta (key, value) VALUES ('group_name', 'stend')")
        for n, (role, body, priority) in enumerate((
                (ME, "записка стенда, смотри #7", "normal"), (OTHER, "срочно", "high"), (ME, "ответ: commit 1a2b3c4 готов", "normal"),
                (ME, "записка без находок", "normal")), 1):
            # минуту назад: check-stale-urgency.py ищет записки старше текущей секунды, а восемь проверок до неё в эту секунду укладываются
            run("INSERT INTO messages (id, writer_role, body_md, priority, timestamp) VALUES (?, ?, ?, ?, datetime('now', '-1 minute'))",
                (n, role, body, priority))
        run("INSERT INTO message_thread (message_id, reply_to) VALUES (3, 2)")
        # память роли с находкой почти для каждой проверки: пересказ чисел, цель без файла, относительный вызов, час не по UTC.
        # Второй путь — с буквой диска: guard-command-targets.py ищет цели только такого вида, и на Linux путь стенда ей не виден
        sections = {"state": f"КАНОН: ролей 9, правил 77\nзови: python {self.scripts.as_posix()}/no-such-tool.py\n"
                             "зови: python C:/no-such-folder/no-such-tool.py\n"
                             f"python {self.scripts.as_posix()}/guard-all.py — 11 проверок\n"
                             "python .mezosync/scripts/guard-all.py\nСМОТРИ раздел «НЕБЫВАЛЫЙ»\n" + "знаки " * 4000,
                    "plan": "план стенда\nжду карточку #1\nобновлено 2026-01-10 10:12 UTC\n",
                    "identity": "§ПРАВА\n| право | запись |\n|---|---|\n| push | ✅ стоячее, запись #99 |\n"}
        for section, body in sections.items():
            run("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, ?, ?, '2026-01-10 09:12:32')", (ME, section, body))
        run("INSERT INTO role_rights (id, role, right_key, kind, authorized_by, granted_at, source_ref) VALUES "
            "(1, ?, 'push', 'standing', 'владелец стенда', '2026-01-01 00:00:00', 'слово на стенде')", (OTHER,))
        run("INSERT INTO cursor_segments (role, from_id, to_id, kind) VALUES (?, 3, 4, 'read')", (ME,))
        run("UPDATE read_cursors SET last_read_id = 4 WHERE reader_role = ?", (ME,))
        run("UPDATE read_cursors SET updated_at = datetime('now', '-2 days')")
        run("INSERT INTO rules (rule_key, body, version, expiry_kind, expiry_cond) VALUES "
            "('rule-one', 'так решил владелец: python .mezosync/scripts/tool.py', 2, 'until_event', 'карточка #1 закрыта')")
        run("INSERT INTO rules (rule_key, body, version) VALUES ('md-to-sqlite-phased-cutover', 'снято', 7)")
        run("INSERT INTO backlog (id, role, title, body_md, status) VALUES (1, ?, 'готовое', 'см. #7', 'done')", (ME,))
        run("INSERT INTO backlog (id, role, title, status) VALUES (2, ?, 'снятая заглушка', 'done')", (ME,))
        run("INSERT INTO role_sessions (role, address, noted_by, session_id) VALUES (?, 'адрес', ?, 'local_stand')", (ME, ME))
        con.commit()
        con.close()

    def service(self, there: bool) -> None:
        text = self.origin if there else f"{(self.root / 'нет' / 'gordi-wall').as_posix()}\n{self.scripts.as_posix()}\n"
        (self.scripts / "wall-origin.txt").write_text(text, encoding="utf-8", newline="\n")

    @contextlib.contextmanager
    def stubs(self, programs: dict):
        """Положить программы-заглушки на место настоящих и вернуть всё как было."""
        kept = {name: (self.scripts / name).read_bytes() for name in programs if (self.scripts / name).exists()}
        try:
            for name, (code, line) in programs.items():
                (self.scripts / name).write_text(f"# -*- coding: utf-8 -*-\n{line}\nraise SystemExit({code})\n", encoding="utf-8", newline="\n")
            yield
        finally:
            for name in programs:
                (self.scripts / name).unlink()
                if name in kept:
                    (self.scripts / name).write_bytes(kept[name])

    @contextlib.contextmanager
    def second_memory(self):
        """Память второй роли, тоже со спорной строкой, — на время случая: прочие проверки сверены по памяти одной роли."""
        def write(sql: str, *values) -> None:
            with contextlib.closing(sqlite3.connect(self.db)) as con, con:
                con.execute(sql, values)

        write("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, 'plan', 'жду карточку #1', '2026-01-10 09:12:32')", OTHER)
        try:
            yield
        finally:
            write("DELETE FROM phoenix WHERE role = ?", OTHER)

    def run(self, name: str, args=()) -> subprocess.CompletedProcess:
        self.trace.write_text("", encoding="utf-8")
        env = mezo_stand.stand_env(self.root, PYTHONPATH=str(self.root / "hook"), CHECKS_READ_TRACE=str(self.trace), MEZO_TEMPLATE=str(self.root / "pack"),
                                   PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        places = {"db": self.db.as_posix(), "root": self.root.as_posix(), "scripts": self.scripts.as_posix()}
        return subprocess.run([sys.executable, "-X", "utf8", str(self.scripts / name), *(a.format(**places) for a in args)],
                              env=env, cwd=self.root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)

    def is_db(self, opened: str) -> bool:
        """База ли стенда названа: путём или ссылкой file:…?mode=ro, коротким именем Temp или полным."""
        path = opened.split("?", 1)[0].removeprefix("file:")
        path = path.lstrip("/") if os.name == "nt" else path
        return os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(self.db))

    def traced(self, event: str, name: str | None = None) -> list[str]:
        """Что записала ловушка: открытия файла базы стенда (кроме MAY_OPEN) или запуски; name — только у этой программы."""
        rows = [line.split("\t", 3) for line in self.trace.read_text(encoding="utf-8").splitlines()]
        rows = [r for r in rows if r[1] == event and (name is None or r[0] == name)]
        if event == "sqlite3.connect":
            rows = [r for r in rows if r[2] not in MAY_OPEN and self.is_db(r[3])
                    and not (r[2] == "mezo_paths.py" and r[3].endswith("immutable=1"))]     # вопрос «указатель ли здесь», данных не читает
        return [f"{r[0]} ({r[2]}): {r[3]}" for r in rows]


def tail(done) -> str:
    return f"код {done.returncode} · вывод: …{done.stdout.strip()[-400:]} · ошибки: …{done.stderr.strip()[-600:]}"
# формы в файлах эта проверка судит до обращения к базе: их «✅» верны и без службы, а код ответа — всё равно «не проверено»
JUDGES_FILES_FIRST = ("guard-printed-forms.py",)


def judge(stand: Stand, only=None, show=True) -> list[str]:
    """Прогнать случаи (only — их имена: «③» или «② имя-проверки»); вернуть имена не прошедших."""
    failed: list[str] = []

    def case(name: str, words: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(name)
        if show:
            print(f"{'✅' if ok else '🔴'} {name} {words}" + (f"\n     {detail[:1500]}" if detail and not ok else ""), flush=True)

    def wanted(name: str) -> bool:
        return only is None or name in only

    for name, args, code, word in CHECKS:
        if not wanted(f"① {name}"):
            continue
        with stand.stubs(COUNTED):
            done = stand.run(name, args)
        opened = stand.traced("sqlite3.connect")
        case(f"① {name}", " ".join(a for a in args if a.startswith("--") and a != "--db") + f" · код {code} · «{word}»",
             done.returncode == code and word in done.stdout and "Traceback" not in done.stderr and not opened,
             f"{tail(done)} · открытия: {opened or 'нет'}")

    stand.service(False)
    for name, args, code, word in CHECKS:
        if not wanted(f"② {name}") or args and args[-1] in SELFTESTS:
            continue
        done = stand.run(name, args)
        said = done.stdout + done.stderr
        judges_service = name == "verify-install.py"
        ok = (done.returncode == 1 and "ИТОГ: РАСХОДИТСЯ — служба: " in done.stdout and "тела файлов не сверены" in done.stdout if judges_service
              else done.returncode == NO_SERVICE and NOT_CHECKED in done.stderr)
        case(f"② {name}", "служба не ответила: " + ("находка" if judges_service else "«не проверено»"),
             ok and ("✅" not in said or name in JUDGES_FILES_FIRST) and "Traceback" not in said, tail(done))
    if wanted("③"):
        done = stand.run("guard-all.py", DB)
        said = done.stdout + done.stderr
        ran = [r for r in stand.traced("subprocess.Popen") if "gordi-wall" not in r]
        case("③", "общий прогон без службы: код 69, причина одна, проверки не запускались",
             done.returncode == NO_SERVICE and said.count("служба не ответила — ") == 1 and "ПРОГОН НЕ СОСТОЯЛСЯ" in done.stdout
             and "✅" not in said and "Traceback" not in said and not ran, f"{tail(done)} · запуски: {ran}")
    stand.service(True)

    if wanted("④") or wanted("⑤"):
        with stand.stubs(SILENT), stand.second_memory():
            done = stand.run("guard-all.py", DB)
        lines = done.stdout.splitlines()
        if wanted("④"):
            disputes = [line for line in lines if "строк памяти, с которыми спорит база" in line]
            case("④", "общий прогон: проверке не ответила служба — «не проверено», причина один раз, имя среди непрошедших; спор памяти с "
                      "базой — строка на роль, прогон от неё не проваливается",
                 done.returncode == 1 and f"⛔ utc — {NOT_CHECKED}служба замолчала" in lines and f"⛔ drift — {NOT_CHECKED}причина та же" in lines
                 and "⛔ не проверено, служба не ответила: 2 — utc, drift" in lines and "НЕ ПРОШЛИ: " in lines[-1]
                 and "utc, drift" in lines[-1] and [line.partition(" — python ")[0] for line in disputes]
                 == [f"   ⚠️ {role}: строк памяти, с которыми спорит база: 1" for role in (ME, OTHER)]
                 and "строки памяти, с которыми спорит база" not in lines[-1], f"{tail(done)} · о споре: {disputes}")
        if wanted("⑤"):
            services = [r for r in stand.traced("subprocess.Popen", "guard-all.py") if "gordi-wall" in r]
            opened = stand.traced("sqlite3.connect", "guard-all.py")
            case("⑤", "своё чтение общего прогона: служба одна, файл базы не открыт", len(services) == 1 and not opened and "Traceback" not in done.stderr,
                 f"служб {len(services)} · открытия: {opened or 'нет'} · {tail(done)}")
    if wanted("⑥"):
        asked = (*DB, "--role", ME, "--text", "смотри #7")
        stand.service(False)
        silent = stand.run("check-dangling-refs.py", asked)
        stand.service(True)
        first, again = stand.run("check-dangling-refs.py", asked), stand.run("check-dangling-refs.py", asked)
        case("⑥", "разбор ссылок в тексте без службы отвечает так же, подсказка печатается целиком",
             silent.returncode == first.returncode == 1 and silent.stdout == first.stdout and silent.stderr == "" and len(again.stdout) < len(first.stdout),
             f"без службы: {tail(silent)}\n     со службой: {tail(first)}")
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("проверка открывает файл базы сама", "guard-rule-expiry.py", "conn = mezo_read.connect(db, __file__, check=True)",
     'conn = __import__("sqlite3").connect(db)', "① guard-rule-expiry.py"),
    ("общий прогон открывает файл базы сам", "guard-all.py", "_CONN = mezo_read.connect(DB, __file__, quiet=True)", "_CONN = sqlite3.connect(DB)", "⑤"),
    ("отказ службы принят за сбой чтения", "guard-memory-section-refs.py", "    except sqlite3.Error as e:", "    except (sqlite3.Error, SystemExit) as e:",
     "② guard-memory-section-refs.py"),
    ("отказ службы и --soft дают «в порядке»", "guard-role-sessions-live.py", "    except sqlite3.OperationalError as e:",
     "    except (sqlite3.OperationalError, SystemExit) as e:", "② guard-role-sessions-live.py"),
    ("без службы срок метки назван неизвестным", "guard-stub-expectations.py", "except (sqlite3.Error, ValueError, OSError) as e:",
     "except (sqlite3.Error, ValueError, OSError, SystemExit) as e:", "② guard-stub-expectations.py"),
    ("отказ проверки сказан общими словами", "guard-cursor-segments.py", "mezo_read.connect(a.db, __file__, check=True)", "mezo_read.connect(a.db, __file__)",
     "② guard-cursor-segments.py"),
    ("слова отказа проверки забыты в клиенте", "mezo_read.py", "NOT_CHECKED if check else NOT_FOUND", "NOT_FOUND", "② guard-phoenix-volume.py"),
    ("отказ службы — «нечем сверять», а не находка", "verify-install.py", "except mezo_read.NoService as refusal:\n",
     "except mezo_read.NoService as refusal:\n        return nothing_to_check(str(refusal))\n", "② verify-install.py"),
    ("общий прогон без службы проходит", "guard-all.py", "    return mezo_read.NO_SERVICE_CODE\n", "    return 0\n", "③"),
    ("общий прогон без службы называет причину дважды", "guard-all.py", "mezo_read.connect(DB, __file__, quiet=True)", "mezo_read.connect(DB, __file__, check=True)", "③"),
    ("«не проверено» читается как находка", "guard-all.py", "    if r.returncode == mezo_read.NO_SERVICE_CODE:\n", "    if False:\n", "④"),
    ("причина повторена у каждой проверки", "guard-all.py", "known = why in [w for _, w in NOT_CHECKED]", "known = False", "④"),
    ("общий прогон не сверяет память с базой", "guard-all.py", '    sub_guard("строки памяти, с которыми спорит база", None, skip,\n'
     '              "--db", str(DB), "--soft", script_path=tool("guard-memory-facts.py"))\n', "", "④"),
    ("спор памяти с базой роняет общий прогон", "guard-all.py", '"--db", str(DB), "--soft", script_path=tool("guard-memory-facts.py"))',
     '"--db", str(DB), script_path=tool("guard-memory-facts.py"))', "④"),
    ("из спорящих ролей названа одна", "guard-all.py", "        for l in lines:\n", "        for l in forward[:1]:\n", "④"),
    ("без службы разбор ссылок в тексте падает", "check-dangling-refs.py", "except (Exception, mezo_read.NoService):", "except Exception:", "⑥"),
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
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}", flush=True)
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - len(survived)} из {len(BREAKS)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копиях проверок")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {SCRIPTS} и звенья рядом с приёмкой ({HERE})")
    root = mezo_stand.new("checks-read-")
    lost = mezo_stand.give_service(SCRIPTS, mezo_stand.new("checks-read-probe-"))
    if lost:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {lost}\n   Это ОТКАЗ мерить, а не провал: код 2.")
        return 2
    stand = Stand(root / "contour")
    failed = judge(stand)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: проверки читают базу через службу, а без неё говорят «не проверено»")
    return breaks(stand) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
