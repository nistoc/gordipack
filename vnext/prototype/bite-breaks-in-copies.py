# -*- coding: utf-8 -*-
r"""bite-breaks-in-copies.py — приёмка: нарочные поломки ставятся в копии, файлы пакета прогон не трогает (карточка 839, ②).

═══ ЧТО СУДИМ
Десять приёмок прежде вносили нарочную поломку в сам испытуемый файл и возвращали прежний текст либо клали
испорченную копию рядом с ним. В контуре это рабочий инструмент ролей: прерванный прогон оставлял его испорченным,
соседний прогон в ту же минуту судил чужую поломку. Теперь поломка живёт на стенде (mezo_stand.broken_copy,
mezo_stand.copy_tool).

① Каждая приёмка перечня идёт в режиме, который ставит поломки. До и после прогона сверяются все файлы каталогов, где
   лежат она и испытуемые: перечень имён, время изменения и размер, время изменения самих каталогов. Перезапись прежним
   текстом видна по времени файла, файл «положили и убрали» — по времени каталога.
② Прогон обязан ДОЙТИ до поломки: в выводе ищется строка, которую приёмка печатает только после неё. Без этой строки
   «файлы целы» ничего не значит — случай называется «не проверен». У шести самопроверок с ключом --selftest судится
   и код: их не запускает больше никто.
③ Сама сверка различает: на каталоге стенда она молчит о нетронутом и называет перезапись прежним текстом, файл,
   который положили и убрали, и новый файл.
④ mezo_stand.broken_copy: копия отвечает новым текстом, подключает соседа по имени и находит тот же контур, что сам
   инструмент на своём месте; после блока каталога копии нет, переменная MEZO_CONTAINER прежняя, инструмент не тронут.
⑤ Поломка в копии службы, а собрать копию нечем (сборка подменена отказом): приёмка выходит кодом 2 и называет причину. Нарочная
   поломка: у приёмки, которая отказа сборки не ждёт, случай обязан это увидеть.

    python bite-breaks-in-copies.py                 # все
    python bite-breaks-in-copies.py bite-task.py    # только названные

⚖️ ГРАНИЦА. Сверяются каталоги целиком, поэтому чужая правка в ту же минуту даст провал: он назовёт файл — посмотрите,
чей он. Кэш Python в счёт не идёт: у запущенных приёмок он выключен.

Выход: 0 — файлы целы, до поломок дошли все · 1 — файл пакета тронут, самопроверка не прошла или сверка не различает ·
2 — файлы целы, но до поломки дошли не все (названы).
"""
import argparse
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths  # noqa: E402
import mezo_stand  # noqa: E402
import mezo_target  # noqa: E402 — какой каталог scripts испытывают приёмки

# (приёмка, ключи режима с поломкой, строка вывода, которая печатается только после поставленной поломки, код,
#  которым прогон обязан кончиться; None — кода здесь не судим: он зависит от службы и от данных базы)
RUNS = [
    ("bite-task.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-thread.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-cursor.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-addressee.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-db-q.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-memory-volume.py", ["--selftest"], "нарочных поломок поймано", 0),
    ("bite-empty-data-reasons.py", [], "⑤ поломка «rights-always-empty» проваливает случай", None),
    ("bite-rights-registry.py", [], "порча «prose-active» проваливает СВОЙ случай", None),
    ("bite-memory-history-fold.py", ["--break", "rebirth"], "ПОРЧА «rebirth» ВЗВЕДЕНА", None),
    # база стенда: приёмке нужна сохранённая память STUD, раздел state, а на свежем контуре её нет
    ("bite-phoenix-service-blocks.py", ["--break", "none", "--db", "<база с памятью>"], "ПОРЧА: проверка снята", None),
]
# Приёмки, чья поломка живёт в копии службы: ключи и замена в тексте перед запуском (пусто — как есть)
SERVICE_RUNS = [
    ("bite-memory-read.py", ["--break"], "enumerate(BREAKS, 1)", "enumerate((), 1)"),      # из поломок — только поломка службы
    ("bite-sleeping-addressee.py", [], "", ""),
    ("bite-interview-gates.py", [], "", ""),
    ("bite-tool-brevity.py", [], "", ""),
    ("bite-overdue-claim.py", [], "", ""),
]
UNAWARE = ("bite-sleeping-addressee.py", [], "except mezo_stand.BrokenServiceRefused as e:", "except ZeroDivisionError as e:")
NOTHING_TO_BUILD = "на стенде службу собрать нечем"
WITHOUT_BUILD = f'''import sys
from pathlib import Path
path, old, new, *keys = sys.argv[1:]
sys.argv = [path, *keys]
sys.path.insert(0, str(Path(path).parent))
import mezo_stand


def refuse(*_args, **_kwargs):
    raise mezo_stand.BrokenServiceRefused("{NOTHING_TO_BUILD}")


mezo_stand.build_broken_service = refuse
text = Path(path).read_text(encoding="utf-8")
if old and text.count(old) != 1:
    sys.exit(f"образец «{{old}}» найден {{text.count(old)}} раз")
exec(compile(text.replace(old, new) if old else text, path, "exec"), {{"__name__": "__main__", "__file__": path}})
'''
TIMEOUT_S = 900

FAILED: list[str] = []
UNCHECKED: list[str] = []
CASES = 0


def case(name: str, ok: bool, detail: str = "") -> None:
    global CASES
    CASES += 1
    if not ok:
        FAILED.append(name)
    print(("✅ " if ok else "🔴 ") + name + (f"\n     {detail}" if detail else ""), flush=True)


def state(folders) -> dict:
    """Файлы каталогов (без вложенных): путь → (время изменения, размер); сам каталог → (время изменения, None)."""
    seen = {}
    for folder in folders:
        seen[str(folder)] = (os.stat(folder).st_mtime_ns, None)
        for entry in os.scandir(folder):
            if entry.is_file(follow_symlinks=False):
                info = os.stat(entry.path)
                seen[entry.path] = (info.st_mtime_ns, info.st_size)
    return seen


def touched(before: dict, after: dict) -> list[str]:
    """Что изменилось между двумя состояниями — словами."""
    words = []
    for path in sorted(before.keys() | after.keys()):
        name = Path(path).name
        if path not in after:
            words.append(f"{name}: пропал")
        elif path not in before:
            words.append(f"{name}: появился")
        elif before[path] != after[path]:
            words.append(f"{name}: перечень файлов каталога менялся" if after[path][1] is None
                         else f"{name}: переписан")
    return words


def judge_comparison(stand: Path) -> None:
    """③ Сверка различает — на своём каталоге стенда."""
    folder = stand / "folder"
    folder.mkdir()
    tool = folder / "tool.py"
    tool.write_text("print(1)\n", encoding="utf-8")
    before = state([folder])
    tool.read_text(encoding="utf-8")
    case("③ нетронутый каталог — сверка молчит", touched(before, state([folder])) == [])

    def after_change(change) -> list[str]:
        start = state([folder])
        time.sleep(0.05)   # у файловых систем шаг времени изменения — до сотых долей секунды
        change()
        return touched(start, state([folder]))

    text = tool.read_bytes()
    said = after_change(lambda: tool.write_bytes(text))
    case("③ перезапись прежним текстом — сверка называет файл", "tool.py: переписан" in said, "; ".join(said))

    def put_and_remove() -> None:
        extra = folder / "~broken-tool.py"
        extra.write_text("print(2)\n", encoding="utf-8")
        extra.unlink()

    said = after_change(put_and_remove)
    case("③ файл положили и убрали — сверка называет каталог",
         said == ["folder: перечень файлов каталога менялся"], "; ".join(said))
    said = after_change(lambda: (folder / "left.py").write_text("print(3)\n", encoding="utf-8"))
    case("③ новый файл — сверка называет его", "left.py: появился" in said, "; ".join(said))


def judge_helper(stand: Path) -> None:
    """④ Помощник broken_copy — на своём инструменте в своём подставном контуре."""
    home = stand.resolve() / "home"      # Temp бывает задан коротким именем Windows, а инструмент печатает полный путь
    tools = home / ".mezosync" / "scripts"
    tools.mkdir(parents=True)
    (home / ".mezosync" / "mezosync.db").write_bytes(b"base")
    (tools / "near.py").write_text('WORD = "сосед"\n', encoding="utf-8")
    tool = tools / "tool.py"
    text = 'import os\nimport near\nprint("прежний", near.WORD, os.environ.get("MEZO_CONTAINER"))\n'
    tool.write_text(text, encoding="utf-8")
    start = state([tools])
    named = os.environ.pop("MEZO_CONTAINER", None)      # контур инструмент находит сам, вверх от своего места
    try:
        with mezo_stand.broken_copy(tool, text.replace("прежний", "новый")) as copied:
            r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(copied)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=dict(os.environ))
        after = os.environ.get("MEZO_CONTAINER")
    finally:
        if named is not None:
            os.environ["MEZO_CONTAINER"] = named
    said = (r.stdout or r.stderr).strip()
    case("④ копия отвечает новым текстом, видит соседа и тот же контур", said == f"новый сосед {home}", said[-300:])
    changed = touched(start, state([tools]))
    case("④ после блока: копии нет, переменная контура прежняя, инструмент не тронут",
         not copied.exists() and after is None and changed == [], "; ".join(changed))


def memory_db(stand: Path) -> Path:
    """База стенда по схеме контура с одним разделом памяти — для приёмки, которой нужен сохранённый раздел."""
    db = mezo_stand.empty_db(mezo_paths.live_db_for_check(__file__, "приёмка поломок в копии"), stand / "memory.db")
    mezo_stand.seed_roles(db, ["STUD"])
    con = sqlite3.connect(db)
    body = "## §1 СОСТОЯНИЕ\n\n" + "\n".join(f"- строка памяти стенда {n}" for n in range(1, 40)) + "\n"
    con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES ('STUD', 'state', ?,"
                " '2026-10-01 12:00:00')", (body,))
    con.commit()
    con.close()
    return db


def judge_run(name: str, keys: list, proof: str, expected, folders, env: dict) -> None:
    """①② Один прогон с поломкой: файлы целы, до поломки дошли."""
    label = " ".join([name, *keys[:2]])
    before = state(folders)
    try:
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(HERE / name), *keys], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env, timeout=TIMEOUT_S)
        code, out = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        code, out = None, ""
    changed = touched(before, state(folders))
    if changed:
        case(f"① {label} — файлы пакета не тронуты", False, "; ".join(changed))
    elif code is None:
        case(f"① {label} — прогон не уложился в {TIMEOUT_S} с", False)
    elif "Traceback (most recent call last)" in out:
        case(f"① {label} — прогон упал с ошибкой Python", False, out.strip().splitlines()[-1][:200])
    elif proof not in out:
        UNCHECKED.append(name)
        last = next((line for line in reversed(out.splitlines()) if line.strip()), "вывод пуст")
        print(f"⚪ ② {label} — НЕ ПРОВЕРЕНО: до поломки прогон не дошёл (код {code})\n     {last.strip()[:200]}",
              flush=True)
    elif expected is not None and code != expected:
        case(f"② {label} — самопроверка кончилась кодом {code}, а должна {expected}", False, out.strip()[-300:])
    else:
        case(f"① {label} — файлы пакета не тронуты, до поломки прогон дошёл (код {code})", True)


def without_build(stand: Path, env: dict, name: str, keys: list, old: str, new: str) -> tuple[bool, str]:
    """Прогон приёмки, которой собрать копию службы нечем → (код 2 и причина названа, что было)."""
    launcher = stand / "without_build.py"
    launcher.write_text(WITHOUT_BUILD, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", str(launcher), str(HERE / name), old, new, *keys], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return False, f"не уложилась в {TIMEOUT_S} с"
    return r.returncode == 2 and NOTHING_TO_BUILD in r.stdout, f"код {r.returncode}: {(r.stdout + r.stderr).strip()}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Приёмка: нарочные поломки ставятся в копии, файлы пакета не трогаются.")
    ap.add_argument("names", nargs="*", help="только эти приёмки перечня")
    a = ap.parse_args()
    known = {run[0] for run in (*RUNS, *SERVICE_RUNS)}
    if set(a.names) - known:
        mezo_stand.refuse("⛔ НЕ ЗАПУСТИЛАСЬ: в перечне нет " + ", ".join(sorted(set(a.names) - known))
                          + "\n   есть: " + ", ".join(sorted(known)))
    stand = mezo_stand.new("bite-breaks-in-copies-")
    judge_comparison(stand)
    judge_helper(stand)
    scripts = Path(mezo_target.scripts_root()).resolve()
    folders = list(dict.fromkeys([HERE, scripts]))
    print("   сверяются каталоги: " + " · ".join(f.name for f in folders), flush=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    runs = [run for run in RUNS if not a.names or run[0] in a.names]
    for name, keys, proof, expected in runs:
        keys = [str(memory_db(stand)) if key == "<база с памятью>" else key for key in keys]
        judge_run(name, keys, proof, expected, folders, env)
    service_runs = [run for run in SERVICE_RUNS if not a.names or run[0] in a.names]
    for name, keys, old, new in service_runs:
        ok, said = without_build(stand, env, name, keys, old, new)
        case(f"⑤ {name} — копию службы собрать нечем: «не проверено», код 2", ok, "" if ok else said[-400:])
    if service_runs:
        ok, said = without_build(stand, env, *UNAWARE)
        case("⑤ ПОЛОМКА поймана: приёмка, которая отказа сборки не ждёт, кодом 2 не выходит", not ok and "Traceback" in said and "BrokenServiceRefused" in said,
             said[-400:])
    print("-" * 78)
    if FAILED:
        print(f"🔴 НЕ ПРИНЯТО — не держатся: {len(FAILED)} из {CASES}")
        return 1
    if UNCHECKED:
        print(f"⚪ ПРИНЯТО НЕ ПОЛНОСТЬЮ — прошли {CASES} из {CASES}; НЕ ПРОВЕРЕНО {len(UNCHECKED)}: "
              + ", ".join(UNCHECKED))
        mezo_stand.accepted_with_skips()
        return 2
    print(f"✅ ПРИНЯТО — случаев {CASES}, приёмок {len(runs) + len(service_runs)}")
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
