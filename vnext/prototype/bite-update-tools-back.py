#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-update-tools-back.py — приёмка возврата к прежней версии: update-tools.py --back.

ЧТО СУДИТСЯ. --apply запоминает версию, которую меняет, а --back ставит её обратно: файлы, службу, отпечатки. Рядом
судится час последней записи установщика (meta.template_recorded_at): его двигает каждый --apply.

СТЕНД. Учебный пакет — репозиторий git из трёх версий, лежит во временном каталоге:
  первая   установщик, который --back ещё не знает и о прежней версии не пишет (так устроены выпуски до этой приёмки);
  вторая   испытуемый установщик;
  третья   испытуемый установщик, новый файл, новый шаг схемы, новый файл второго каталога и другая служба; двух
           прежних файлов, по одному в каждом каталоге, в ней нет.
Контур собирается из первой версии и обновляется до третьей; каждый случай получает свою копию этого контура. Настоящая
служба и dotnet не нужны: модуль mezo_wall.py у учебного пакета свой, «сборка» в нём — каталог с одним файлом.
Настоящую установку службы судит bite-wall-install.py.

НАРОЧНЫЕ ПОЛОМКИ — замены в копии установщика; копия кладётся в учебный пакет, и на нём идут разделы, где стоят названные
случаи. Из случаев этих разделов провалиться обязаны ровно названные. Без поломки идут все разделы.

    python <каталог приёмок>/bite-update-tools-back.py
"""
from __future__ import annotations

import concurrent.futures
import json
import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402
import mezo_target  # noqa: E402

TOOL = mezo_target.script("update-tools.py")
OLD_HOUR = "2026-01-01 00:00 UTC"

FAKE_WALL = '''"""Учебная служба: «сборка» — каталог с файлом stamp, в нём отпечаток исходника."""
import hashlib, os, pathlib
DIGEST_SHORT, CURRENT_NAME, SDK_MAJOR, GUARD_PREFIX = 16, "current.txt", 10, "gordi_wall_guard_"
GUARD_TABLES = %r


class WallError(RuntimeError):
    pass


def source_digest(service):
    return hashlib.sha256((pathlib.Path(service) / "GordiWall" / "GordiWall.csproj").read_bytes().strip()).hexdigest()


def verify_folder(folder, digest=None):
    stamp = pathlib.Path(folder) / "stamp"
    if not stamp.is_file() or stamp.read_text() != digest:
        raise WallError("сборки нет")
    return {"commit": None}


def find_dotnet_sdk():
    if os.environ.get("STAND_NO_SDK"):
        raise WallError("dotnet SDK нет")
    return "dotnet", "10.0"


def install(service, wall_dir, commit=None, log=print):
    digest = source_digest(service)
    folder = pathlib.Path(wall_dir) / digest[:DIGEST_SHORT]
    if not (folder / "stamp").is_file():
        find_dotnet_sdk()
        folder.mkdir(parents=True)
        (folder / "stamp").write_text(digest)
        log("СЛУЖБА СОБРАНА ЗАНОВО")
    (pathlib.Path(wall_dir) / CURRENT_NAME).write_text(folder.name)
    return folder / "stamp"


def client_sees(folder, exe):
    pass


def guard_state(conn):
    bare = [t for t in GUARD_TABLES if not conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'trigger' AND "
                                                        "name GLOB ?", (GUARD_PREFIX + t + "_*",)).fetchone()[0]]
    state = "off" if len(bare) == len(GUARD_TABLES) else "broken" if bare else "on"
    return state, [], "отказ записи ПОВРЕЖДЁН: нет триггеров на " + ", ".join(bare)
'''
KNOWS_THE_TABLE_NAME = '''

def guard_expected():
    return {GUARD_PREFIX + "rules_insert": "SELECT RAISE(ABORT, 'нельзя') WHERE stand_asks('rules') IS NOT 1"}
'''
SET_RULE = '''import sqlite3, sys
conn = sqlite3.connect(sys.argv[sys.argv.index("--db") + 1])
if conn.execute("SELECT count(*) FROM sqlite_master WHERE name = 'unreadable_for_old'").fetchone()[0] and VERSION < 3:
    sys.exit("прежний инструмент не понимает новую базу")
'''


def old_installer(text: str) -> str:
    """Установщик до этого выпуска: ключа --back нет, прежняя версия не записывается, и слова "--back" в тексте нет вовсе —
    по нему новый установщик узнаёт, что подсказать."""
    for was, now in (('ap.add_argument("--back",', 'ap.add_argument("--absent-key", dest="back",'),
                     ('PREVIOUS_KEY = "template_previous"', 'PREVIOUS_KEY = "not_written_by_old_installer"')):
        if text.count(was) != 1:
            mezo_stand.refuse(f"учебного прежнего установщика не собрать: «{was}» в update-tools.py не ровно один раз")
        text = text.replace(was, now)
    return text.replace('"--back"', '"--absent-key"')


def versions(tool: str) -> list[dict]:
    """Файлы пакета по версиям; None — в этой версии файла больше нет."""
    first = {
        "scripts/update-tools.py": old_installer(tool),
        "scripts/alpha.py": "A = 1\n",
        "scripts/own.py": "OWN = 1\n",
        "scripts/draft.py": "D = 1\n",
        "scripts/set-rule.py": "VERSION = 1\n" + SET_RULE,
        "scripts/save-phoenix.py": 'SAVE = "UPDATE phoenix SET body = ?"\n',
        "scripts/mezo_wall.py": FAKE_WALL % (("rules",),),
        "scripts/migrations/20260101-first.py": "# первый шаг\n",
        "vnext/prototype/beta.py": "B = 1\n",
        "vnext/prototype/old-draft.py": "O = 1\n",
        "vnext/service/GordiWall/GordiWall.csproj": "<служба первая/>\n",
    }
    second = {
        "scripts/update-tools.py": tool,
        "scripts/alpha.py": "A = 2\n",
        "scripts/set-rule.py": "VERSION = 2\n" + SET_RULE,
        "vnext/service/GordiWall/GordiWall.csproj": "<служба вторая/>\n",
    }
    third = {
        "scripts/alpha.py": "A = 3\n",
        "scripts/own.py": "OWN = 3\n",
        "scripts/draft.py": None,
        "scripts/newcomer.py": "N = 3\n",
        "scripts/clean-words.py": "print('учебный счёт слов')\n",
        "scripts/set-rule.py": "VERSION = 3\n" + SET_RULE,
        "scripts/save-phoenix.py": "# раздел пишет служба\n",
        "scripts/mezo_wall.py": FAKE_WALL % (("rules", "phoenix"),) + KNOWS_THE_TABLE_NAME,
        "scripts/migrations/20260303-third.py": "# третий шаг\n",
        "vnext/prototype/beta.py": "import gamma\nB = 3\n",
        "vnext/prototype/gamma.py": "G = 3\n",
        "vnext/prototype/old-draft.py": None,
        "vnext/service/GordiWall/GordiWall.csproj": "<служба третья/>\n",
    }
    return [first, second, third]


class Contour:
    """Контур стенда: <root>/.mezosync с базой и скриптами, <root>/second — второй каталог установки."""

    def __init__(self, root: pathlib.Path, commits: list[str]):
        self.root, self.commits = root, commits
        self.mez = root / ".mezosync"
        self.scripts, self.db, self.wall = self.mez / "scripts", self.mez / "mezosync.db", self.mez / "wall"

    def run(self, *args, sdk: bool = True, tool: pathlib.Path | None = None) -> tuple[int, str]:
        extra = {} if sdk else {"STAND_NO_SDK": "1"}
        env = mezo_stand.stand_env(self.root, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", **extra)
        r = subprocess.run([sys.executable, str(tool or self.scripts / "update-tools.py"), "--db", str(self.db), *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def sql(self, text: str, *args) -> list:
        conn = sqlite3.connect(str(self.db))
        try:
            rows = conn.execute(text, args).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def meta(self, key: str):
        rows = self.sql("SELECT value FROM meta WHERE key = ?", key)
        return rows[0][0] if rows else None

    def minute(self) -> str:
        return self.sql("SELECT strftime('%Y-%m-%d %H:%M', 'now')")[0][0] + " UTC"

    def set_meta(self, key: str, value: str) -> None:
        self.sql("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", key, value)

    def files(self) -> dict:
        """Файлы обоих каталогов: имя → текст с приведёнными окончаниями строк."""
        return {p.relative_to(self.root).as_posix(): p.read_bytes().replace(b"\r\n", b"\n")
                for top in (self.scripts, self.root / "second") for p in sorted(top.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts}

    def copy(self, name: str) -> "Contour":
        shutil.copytree(self.root, self.root.parent / name)
        return Contour(self.root.parent / name, self.commits)


def git(repo: pathlib.Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=stand", "-c", "user.email=stand@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        mezo_stand.refuse(f"учебный пакет не собрался (git {args[0]}): {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def build_world(home: pathlib.Path, tool: str) -> tuple[Contour, list, dict]:
    """Учебный пакет и контур, прошедший путь первая → вторая → третья. Возвращает контур на третьей версии, ответы трёх
    обновлений и файлы контура, какими они были на второй версии."""
    pack = home / "pack"
    pack.mkdir(parents=True)
    git(pack, "init", "-q")
    commits = []
    for number, files in enumerate(versions(tool), 1):
        for rel, text in files.items():
            if text is None:
                (pack / rel).unlink()
                continue
            (pack / rel).parent.mkdir(parents=True, exist_ok=True)
            (pack / rel).write_bytes(text.encode("utf-8"))
        git(pack, "add", "-A")
        git(pack, "commit", "-q", "-m", f"версия {number}")
        commits.append(git(pack, "rev-parse", "HEAD")[:12])

    c = Contour(home / "contour", commits)
    c.scripts.mkdir(parents=True)
    (c.root / "second").mkdir()
    (c.root / "second" / "beta.py").write_bytes(b"B = 1\n")
    (c.root / "second" / "old-draft.py").write_bytes(b"O = 1\n")
    (c.mez / "local").mkdir()
    (c.mez / "local" / "paths.json").write_text(json.dumps({"prototype_install_dir": "second", "mirror_repo": "mirror"}))
    conn = sqlite3.connect(str(c.db))
    conn.executescript("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);"
                       "CREATE TABLE rules (rule_key TEXT); CREATE TABLE phoenix (role TEXT); CREATE TABLE roles (role TEXT);"
                       "CREATE TABLE schema_migrations (version TEXT);"
                       "INSERT INTO schema_migrations VALUES ('20260101-first');")
    conn.close()
    mezo_stand.copy_tool(TOOL, c.scripts, service_address=False)
    starter = home / "starter"          # первую версию ставит испытуемый: у пустого контура своего установщика ещё нет
    mezo_stand.copy_tool(TOOL, starter, service_address=False)
    (starter / "update-tools.py").write_text(tool, encoding="utf-8", newline="\n")
    said = [c.run("--source", str(pack), "--rev", commits[0], "--overwrite-unknown", "--apply",
                  tool=starter / "update-tools.py")]
    said.append(c.run("--rev", commits[1], "--apply"))
    at_second = c.copy("at-second")
    (c.scripts / "own.py").write_bytes(b"OWN = 'contour'\n")
    before = c.files()
    c.set_meta("template_recorded_at", OLD_HOUR)
    said.append(c.run("--rev", commits[2], "--apply"))
    c.sql("INSERT INTO schema_migrations VALUES ('20260303-third')")
    c.at_second = at_second
    return c, said, before


def lines_with(out: str, *parts: str) -> list[str]:
    return [ln for ln in out.splitlines() if all(p in ln for p in parts)]


class World:
    """Собранный стенд и ответы случаев: имя случая → (прошёл, что не сошлось)."""

    def __init__(self, home: pathlib.Path, tool: str):
        self.ready, self.said, self.before = build_world(home, tool)
        self.first, self.second, self.third = self.ready.commits
        self.record = json.loads(self.ready.meta("template_previous") or "{}")
        self.got: dict = {}

    def case(self, name: str, **checks) -> None:
        failed = [what for what, ok in checks.items() if not ok]
        self.got[name] = (not failed, "; ".join(failed))


def never_updated_by_this_installer(w: World) -> None:
    c = w.ready.at_second
    files = c.files()
    code, out = c.run("--back", "--apply")
    w.case("нет записи", обновления_прошли=[r[0] for r in w.said] == [0, 0, 0], отказ=code == 2 and "НЕ ВОЗВРАЩАЮ" in out,
           команда="--rev <commit>" in out, файлы_целы=c.files() == files)


def plain_plan(w: World) -> None:
    c = w.ready.at_second.copy("plain-plan")
    c.set_meta("template_recorded_at", OLD_HOUR)
    files = c.files()
    code, out = c.run("--rev", w.third)
    w.case("план без --back ничего не пишет", код=code == 0, брать_есть_что=bool(lines_with(out, "newcomer.py", "появится")),
           файлы=c.files() == files, час=c.meta("template_recorded_at") == OLD_HOUR, версия=c.meta("template_commit") == w.second)


def there_and_back(w: World) -> None:
    c, record = w.ready.copy("record"), w.record
    w.case("запись", прежняя=record.get("commit") == w.second, сменившая=record.get("replaced_by") == w.third,
           служба=record.get("wall_digest") not in (None, c.meta("wall_digest")),
           подсказка=bool(lines_with(w.said[2][1], "↩️", w.second, "--back")))
    w.case("час двигает --apply", час=c.meta("template_recorded_at") not in (None, OLD_HOUR))

    c.set_meta("template_recorded_at", OLD_HOUR)
    files = c.files()
    code, out = c.run("--back", sdk=False)
    w.case("план ничего не пишет", код=code == 0, файлы=c.files() == files, час=c.meta("template_recorded_at") == OLD_HOUR,
           версия=c.meta("template_commit") == w.third)
    w.case("что остаётся", файл=bool(lines_with(out, "newcomer.py", "остаётся как есть")),
           второй_каталог=bool(lines_with(out, "gamma.py", "остаётся как есть", "второй каталог")),
           правила=bool(lines_with(out, "Назад не идут", "правила свода", "навыки")))
    w.case("шаг схемы назван", шаг=bool(lines_with(out, "⚠️ Шаги схемы", "20260303-third")),
           первый_не_назван=not lines_with(out, "⚠️ Шаги схемы", "20260101-first"))

    code, out = c.run("--back", "--apply", sdk=False)
    now = c.files()
    leftovers = {"second/gamma.py", ".mezosync/scripts/newcomer.py", ".mezosync/scripts/clean-words.py",
                 ".mezosync/scripts/migrations/20260303-third.py"}
    current = (c.wall / "current.txt").read_text()
    w.case("назад", код=code == 0, файлы_прежние={k: v for k, v in now.items() if k not in leftovers} == w.before,
           лишние_целы=leftovers <= set(now), своя_правка=now[".mezosync/scripts/own.py"] == b"OWN = 'contour'\n",
           версия=c.meta("template_commit") == w.second, служба=current == (record.get("wall_digest") or "")[:16],
           зеркало=bool(lines_with(out, "Зеркало", "--sync")))
    w.case("программа новой версии не зовётся", после_обновления="учебный счёт слов" in w.said[2][1],
           после_возврата="учебный счёт слов" not in out, сказано=bool(lines_with(out, "🔤", "clean-words.py нет")))

    code, out = c.run("--back", "--apply", sdk=False)
    again, plan = c.run("--rev", w.third)
    w.case("снова вперёд", код=code == 0 and again == 0, файлы=c.files() == files, версия=c.meta("template_commit") == w.third,
           служба=(c.wall / "current.txt").read_text() == c.meta("wall_digest")[:16],
           своя_правка_одна=[ln.split()[1] for ln in lines_with(plan, "ПРАВЛЕН У ТЕБЯ")] == ["own.py"],
           брать_нечего=not lines_with(plan, "обновится") and not lines_with(plan, "появится"))


def same_version_again(w: World) -> None:
    c = w.ready.copy("again")
    c.set_meta("template_recorded_at", OLD_HOUR)
    remembered = c.meta("template_previous")
    before = c.minute()
    code, _ = c.run("--rev", w.third, "--apply")
    w.case("повтор той же версии", код=code == 0, час=before <= c.meta("template_recorded_at") <= c.minute(),
           запись_прежняя=c.meta("template_previous") == remembered)
    c.set_meta("template_recorded_at", OLD_HOUR)
    before = c.minute()
    code, _ = c.run("--rev", w.third, "--record-only")
    w.case("--record-only пишет час", код=code == 0, час=before <= c.meta("template_recorded_at") <= c.minute())


def guarded_table(w: World) -> None:
    c = w.ready.copy("guarded")
    c.sql("CREATE TRIGGER gordi_wall_guard_rules_insert BEFORE INSERT ON rules BEGIN SELECT 1; END")
    c.sql("CREATE TRIGGER gordi_wall_guard_roles_insert BEFORE INSERT ON roles BEGIN SELECT 1; END")
    harmless, _ = c.run("--back")       # об отказе на rules вторая версия знает, а в roles сама не пишет
    c.sql("CREATE TRIGGER gordi_wall_guard_phoenix_insert BEFORE INSERT ON phoenix BEGIN SELECT 1; END")
    c.set_meta("template_recorded_at", OLD_HOUR)
    files = c.files()
    code, out = c.run("--back", "--apply")
    w.case("отказ записи на новой таблице", прочие_не_мешают=harmless == 0, код=code == 1,
           таблица=bool(lines_with(out, "НЕ СТАВЛЮ", "таблицах phoenix,")),
           команда="20261203-wall-write-guard.py --remove" in out, файлы=c.files() == files,
           час_на_месте=c.meta("template_recorded_at") == OLD_HOUR)


def refusal_by_table_name(w: World) -> None:
    c = w.ready.copy("by-name")
    c.sql("CREATE TRIGGER gordi_wall_guard_rules_insert BEFORE INSERT ON rules BEGIN "
          "SELECT RAISE(ABORT, 'нельзя') WHERE stand_asks('rules') IS NOT 1; END")
    known, _ = c.run("--rev", w.third)          # третья версия имя таблицы понимает
    files = c.files()
    code, out = c.run("--back", "--apply")
    w.case("прежняя служба не поймёт отказа", своей_версии_не_мешает=known == 0, код=code == 1, файлы=c.files() == files,
           слова=bool(lines_with(out, "НЕ СТАВЛЮ", "таблицах rules,", "имени таблицы не понимает")))


def refusal_damaged_by_a_step(w: World) -> None:
    c = w.ready.copy("damaged")
    c.sql("CREATE TRIGGER gordi_wall_guard_rules_insert BEFORE INSERT ON rules BEGIN SELECT 1; END")
    code, out = c.run("--rev", w.third, "--apply")
    c.sql("CREATE TRIGGER gordi_wall_guard_phoenix_insert BEFORE INSERT ON phoenix BEGIN SELECT 1; END")
    whole, _ = c.run("--rev", w.third, "--apply")
    w.case("шаг схемы унёс триггеры таблицы", код=code == 1, целый_не_мешает=whole == 0,
           слова=bool(lines_with(out, "ФАЙЛЫ ПОСТАВЛЕНЫ, НО", "phoenix", "20261203-wall-write-guard.py")))


def service_build(w: World) -> None:
    c = w.ready.copy("no-build")
    files = c.files()
    gone = mezo_stand.remove_tree(c.wall / (w.record.get("wall_digest") or "нет")[:16])
    code, out = c.run("--back", "--apply")
    w.case("сборки службы нет", убрана=gone, код=code == 1, слова="НЕ ВОЗВРАЩАЮ" in out and f"--rev {w.second}" in out,
           не_собрана="СОБРАНА ЗАНОВО" not in out, файлы=c.files() == files)

    c = w.ready.copy("other-build")
    c.set_meta("template_previous", json.dumps({**w.record, "wall_digest": "0" * 64}))
    code, out = c.run("--back", "--apply")
    w.case("сборка службы не та", код=code == 1, слова="НЕ ВОЗВРАЩАЮ" in out, версия=c.meta("template_commit") == w.third)


def base_too_new(w: World) -> None:
    c = w.ready.copy("unreadable")
    c.sql("CREATE TABLE unreadable_for_old (x)")
    code, out = c.run("--back", "--apply")
    w.case("прежние инструменты базу не читают", код=code == 1,
           причина=bool(lines_with(out, "НЕ РАБОТАЕТ", "не понимает новую базу")), команда=bool(lines_with(out, "↩️", w.third)))


def installer_without_the_key(w: World) -> None:
    c = w.ready.copy("to-first")
    code, out = c.run("--rev", w.first, "--apply")
    hint = "".join(lines_with(out, "↩️"))
    forward, _ = c.run("--rev", w.third, "--apply")
    w.case("прежний установщик не знает --back", код=code == 0, подсказка=f"--rev {w.third}" in hint and "--back" not in hint,
           вперёд=forward == 0 and c.meta("template_commit") == w.third)


def record_of_another_version(w: World) -> None:
    c = w.ready.copy("other-version")
    c.set_meta("template_commit", w.first)
    code, out = c.run("--back")
    w.case("запись не об этой версии", код=code == 2 and "НЕ ВОЗВРАЩАЮ" in out)


def gone_from_the_pack(w: World) -> None:
    c, said = w.ready.copy("gone"), w.said[2][1]
    here, there = c.scripts / "draft.py", c.root / "second" / "old-draft.py"

    def recorded() -> list:
        return sorted(key for key in json.loads(c.meta("template_files_sha")) if key.endswith("draft.py"))

    w.case("ушедший из пакета файл остаётся у контура", на_месте=here.is_file() and there.is_file(), в_записи=len(recorded()) == 2,
           назван=bool(lines_with(said, "draft.py", "остаётся как есть")),
           второй_каталог=bool(lines_with(said, "old-draft.py", "остаётся как есть", "второй каталог")),
           о_снятии_ни_слова=not lines_with(said, "сняты с учёта"))
    here.unlink(missing_ok=True)
    there.unlink(missing_ok=True)
    code, out = c.run("--rev", w.third, "--apply")
    again, repeat = c.run("--rev", w.third, "--apply")
    w.case("убранный руками снят с учёта", код=code == 0 and again == 0, запись=not recorded(),
           назван=bool(lines_with(out, "сняты с учёта: 2", "draft.py", "old-draft.py (второй каталог)")),
           второй_раз_ни_слова=not lines_with(repeat, "сняты с учёта"), сами_не_вернулись=not here.exists() and not there.exists())


def with_rev(w: World) -> None:
    code, out = w.ready.run("--back", "--rev", w.first)
    w.case("вместе с --rev", код=code == 1 and "--back" in out)


# раздел → его случаи: по ним поломка узнаёт, какие разделы гнать
SECTIONS = {
    never_updated_by_this_installer: {"нет записи"},
    plain_plan: {"план без --back ничего не пишет"},
    there_and_back: {"запись", "час двигает --apply", "план ничего не пишет", "что остаётся", "шаг схемы назван", "назад",
                     "программа новой версии не зовётся", "снова вперёд"},
    same_version_again: {"повтор той же версии", "--record-only пишет час"},
    guarded_table: {"отказ записи на новой таблице"},
    refusal_by_table_name: {"прежняя служба не поймёт отказа"},
    refusal_damaged_by_a_step: {"шаг схемы унёс триггеры таблицы"},
    service_build: {"сборки службы нет", "сборка службы не та"},
    base_too_new: {"прежние инструменты базу не читают"},
    installer_without_the_key: {"прежний установщик не знает --back"},
    record_of_another_version: {"запись не об этой версии"},
    with_rev: {"вместе с --rev"},
    gone_from_the_pack: {"ушедший из пакета файл остаётся у контура", "убранный руками снят с учёта"},
}


def run_cases(home: pathlib.Path, tool: str, needed: set | None = None) -> dict:
    """Случаи на одном тексте установщика: все или только разделы, где стоят названные."""
    world = World(home, tool)
    for section, names in SECTIONS.items():
        if needed is None or names & needed:
            section(world)
            if not names <= set(world.got):
                mezo_stand.refuse(f"раздел {section.__name__} не дал случаев: {sorted(names - set(world.got))}")
    return world.got


# имя: (что заменить — каждый образец ровно один раз, случаи, которые обязаны провалиться)
BREAKS = {
    "прежний commit не записан": ([('{"commit": known,', '{"commit": None,')],
                                  {"запись", "план ничего не пишет", "что остаётся", "шаг схемы назван", "назад",
                                   "программа новой версии не зовётся", "снова вперёд", "отказ записи на новой таблице",
                                   "прежняя служба не поймёт отказа", "сборки службы нет",
                                   "сборка службы не та", "прежние инструменты базу не читают"}),
    "сменившая версия не сверяется": ([(' and same_version(found.get("replaced_by"), installed)', "")],
                                      {"запись не об этой версии"}),
    "час не записан": ([('meta_updates.append(("template_recorded_at", now))', "pass")],
                       {"час двигает --apply", "повтор той же версии"}),
    "план без --back ставит": ([("        if not a.apply:", "        if a.back and not a.apply:")],
                               {"план без --back ничего не пишет"}),
    "оставшиеся файлы не названы": ([("        for rel in left_behind:", "        for rel in []:")], {"что остаётся"}),
    "ушедший файл обновление удаляет": ([("            shutil.copy2(src_index[rel], dest_of(rel))\n",
                                          "            shutil.copy2(src_index[rel], dest_of(rel))\n"
                                          "        for rel in [] if a.back else left_behind:\n            dest_of(rel).unlink()\n")],
                                        {"ушедший из пакета файл остаётся у контура", "убранный руками снят с учёта"}),
    "второй каталог при снятии забыт": ([("                   if (second_dir is not None or not is_second_rel(rel)) and not dest_of",
                                          "                   if not is_second_rel(rel) and not dest_of")],
                                        {"убранный руками снят с учёта"}),
    "строка убранного файла остаётся": ([(" if pathlib.Path(key) not in removed}", "}")], {"убранный руками снят с учёта"}),
    "шаги схемы не названы": ([("        if steps_ahead:", "        if False:")], {"шаг схемы назван"}),
    "отказ записи не замечен": ([("        if refusing:", "        if False:")],
                                {"отказ записи на новой таблице", "прежняя служба не поймёт отказа"}),
    "имя таблицы в отказе не замечено": ([("    if by_name and not any(", "    if False and not any(")],
                                        {"прежняя служба не поймёт отказа"}),
    "повреждённый отказ не замечен": ([("        if damaged:", "        if False:")], {"шаг схемы унёс триггеры таблицы"}),
    "программы версии не читаны": ([('any(re.search(rf"\\b(?:INTO|UPDATE|DELETE\\s+FROM)\\s+{re.escape(table)}\\b", text) '
                                     'for text in texts)', "texts")], {"отказ записи на новой таблице"}),
    "лежащая сборка не узнана": ([('            return {**out, "kind": "kept",', '            {**out, "kind": "kept",')],
                                 {"план ничего не пишет", "назад", "программа новой версии не зовётся", "снова вперёд",
                                  "отказ записи на новой таблице", "прежняя служба не поймёт отказа",
                                  "прежние инструменты базу не читают"}),
    "сборка службы не сверена": ([('            if wall["kind"] != "skip" and not same_build:', "            if False:")],
                                 {"сборки службы нет", "сборка службы не та"}),
    "отпечаток службы не сверен": ([(' and wall["digest"] == previous.get("wall_digest")', "")], {"сборка службы не та"}),
    "чтение базы не проверено": ([("trouble = reads_the_base(tools, db) if a.back else None", "trouble = None")],
                                 {"прежние инструменты базу не читают"}),
    "программа новой версии зовётся": ([('    if not (src_dir / "scripts" / counter.name).exists():\n        # В этой',
                                         "    if False:\n        # В этой")], {"программа новой версии не зовётся"}),
    "подсказка всегда --back": ([("""again = "--back" if '"--back"' in (tools / HERE_NAME).read_text(encoding="utf-8") """
                                  """else f"--rev {replaced}\"""", 'again = "--back"')],
                                {"прежний установщик не знает --back"}),
}


def broken(text: str, name: str) -> str:
    for was, now in BREAKS[name][0]:
        if text.count(was) != 1:
            mezo_stand.refuse(f"поломка «{name}»: образец встретился {text.count(was)} раз, нужен один: {was}")
        text = text.replace(was, now)
    return text


def main() -> int:
    print(f"⚖️ испытуется: {mezo_target.label()}")
    text = TOOL.read_text(encoding="utf-8")
    texts = {None: text, **{name: broken(text, name) for name in BREAKS}}
    home = mezo_stand.new("bite-ut-back-")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        runs = {name: pool.submit(run_cases, home / f"w{number}", tool, BREAKS[name][1] if name else None)
                for number, (name, tool) in enumerate(texts.items())}
    failed = 0
    for name, (ok, why) in runs[None].result().items():
        failed += not ok
        print(f"{'✅' if ok else '🔴'} {name}" + ("" if ok else f" — не сошлось: {why}"))
    for name, (_, expected) in BREAKS.items():
        fallen = {title for title, (ok, _) in runs[name].result().items() if not ok}
        failed += fallen != expected
        print(f"{'✅' if fallen == expected else '🔴'} нарочная поломка «{name}»: "
              + (f"поймана, случаев {len(fallen)}" if fallen == expected else
                 f"ждали провала {sorted(expected)}, провалились {sorted(fallen)}"))
    total = len(runs[None].result()) + len(BREAKS)
    print(f"ИТОГ: прошло {total - failed} из {total}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
