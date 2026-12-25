# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ ПИСАТЕЛЕЙ МИМО СЛУЖБЫ: vnext/tools/guard-wall-writers.py.

ЧТО ПРОВЕРЯЕТ. Проверка по тексту судит дерево пакета: программа .py с SQL-записью в таблицу, которую пишет только служба, обязана
стоять в перечне vnext/tools/wall-writers.txt; перечень не должен отставать; имя функции отказа и вызов register_writer(
встречаются только в названных местах; «писатель перечня» зовёт register_writer( и пишет только в разрешённые ему таблицы.
Приёмка гоняет настоящую проверку на МАЛЕНЬКОМ дереве-образце на стенде (все случаи, кроме ①, строятся на нём), а случай ① —
на самом пакете.

СЛУЧАИ
  ① настоящий пакет: проверка отвечает кодом 0 и итогом первой и последней строкой
  ② образец без отступлений — код 0
  ③ новый файл с UPDATE rules вне перечня — находка, код 1, файл назван
  ④ писатель перечня без register_writer( — находка, код 1
  ⑤ строка перечня без файла — находка, код 1
  ⑥ новый файл с REPLACE INTO owner_words вне перечня — находка (проверка видит и эту форму записи)
  ⑦ встречный: слова «UPDATE rules» только в докстроке и комментарии — НЕ находка
  ⑧ имя функции отказа вне названных мест — находка
  ⑨ перечень не читается как «путь · вид» — код 2 (не запустилась), а не «прошла»
  ⑩ рабочая программа пишет в карточки и не названа — находка; названа видом «прототип» — чисто; названа, а записи в файле
     нет — перечень отстал; приёмка с такой же записью не судится
  ⑪ писатель перечня пишет в таблицу под отказом, которой ему SANCTIONED_WRITERS не даёт, — находка, таблица названа
  ⑫ новая программа пишет в память ролей, в реестр ролей и в таблицу, на которой отказа нет, а пишет её только служба
     (SERVICE_ONLY_TABLES), — находка, все три таблицы названы
  ⑬ манифест контура (таблица meta): пишет неназванная программа — находка; у названной в списке ключей появился лишний —
     находка с этим ключом; названная пишет мимо сверки со списком — находка со строкой; без отступлений — чисто

НАРОЧНАЯ ПОЛОМКА (в КОПИИ проверки; якорь замены обязан найтись ровно один раз)
  П1 поиск не видит REPLACE INTO → обязан провалиться ⑥
  П2 сверка «писатель перечня зовёт register_writer(» выключена → ④
  П3 сверка «имя функции отказа только в названных местах» выключена → ⑧
  П4 рабочие программы не судятся → ⑩
  П5 сверка «писатель пишет только в разрешённые ему таблицы» выключена → ⑪
  П6 таблицы SERVICE_ONLY_TABLES не судятся → ⑫
  П7 неназванная программа, пишущая в meta, пропущена → ⑬
  П8 список ключей программы с разрешённым не сличён → ⑬
  П9 запись в meta мимо сверки со списком не ищется → ⑬

КОДЫ ВЫХОДА: 1 — есть провал; 2 — провалов нет, но что-то не измерено; 0 — всё измерено и прошло.

    python vnext/prototype/bite-wall-writers.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

PACK = HERE.parent.parent
TOOL = PACK / "vnext" / "tools" / "guard-wall-writers.py"
LIST = PACK / "vnext" / "tools" / "wall-writers.txt"
if not TOOL.is_file() or not LIST.is_file():
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет {TOOL.name} или {LIST.name} в {PACK / 'vnext' / 'tools'} — мерить нечем")
    sys.exit(mezo_stand.finish(2))

FAILED = 0
CASES = 0
CAUGHT = []


def case(num, title, ok, detail):
    global FAILED, CASES
    CASES += 1
    FAILED += not ok
    print(f"{'✅' if ok else '🔴'} {num} {title}\n   {detail}")
    return ok


def run_tool(tool, root, list_path=None):
    args = [sys.executable, "-X", "utf8", str(tool), "--root", str(root)]
    if list_path is not None:
        args += ["--list", str(list_path)]
    done = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def build_sample(root: Path):
    """Образец дерева: настоящие mezo_wall.py и все писатели перечня; список — только их строки из настоящего перечня."""
    rows = [ln for ln in LIST.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    writers = [ln.split(" · ")[0] for ln in rows if ln.endswith(" · писатель перечня")]
    for rel in ("scripts/mezo_wall.py", *writers):
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PACK / rel, dst)
    (root / "vnext" / "tools").mkdir(parents=True, exist_ok=True)
    (root / "vnext" / "tools" / "wall-writers.txt").write_text(
        "".join(ln + "\n" for ln in rows if ln.split(" · ")[0] in writers), encoding="utf-8", newline="\n")


def sample_copy(base: Path, name: str) -> Path:
    dst = base / name
    shutil.copytree(base / "sample", dst)
    return dst


def main() -> int:
    global FAILED
    stand = mezo_stand.new("bite-wall-writers-")
    try:
        build_sample(stand / "sample")

        # ① настоящий пакет
        rc, out = run_tool(TOOL, PACK)
        lines = [ln for ln in out.splitlines() if ln.strip()]
        case("①", "настоящий пакет: код 0, итог первой и последней строкой",
             rc == 0 and len(lines) >= 2 and lines[0] == lines[-1] and lines[0].startswith("✅"),
             f"код {rc}; первая строка «{lines[0][:110] if lines else ''}»; последняя совпадает с первой: {bool(lines) and lines[0] == lines[-1]}")

        # ② образец без отступлений
        rc, out = run_tool(TOOL, stand / "sample")
        case("②", "образец без отступлений — код 0", rc == 0, f"код {rc}: {out.strip().splitlines()[0][:140] if out.strip() else 'вывода нет'}")

        # ③ новый файл с UPDATE rules вне перечня
        r = sample_copy(stand, "c3")
        (r / "scripts" / "newtool.py").write_text('import sqlite3\ncon = sqlite3.connect("x")\ncon.execute("UPDATE rules SET body = 1")\n',
                                                  encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        said = "scripts/newtool.py пишет мимо службы в rules, а в перечне его нет"
        case("③", "новый файл с UPDATE rules вне перечня — находка, файл и таблица названы", rc == 1 and said in out,
             f"код {rc} (ждём 1); слова «{said}» {'есть' if said in out else 'НЕТ'}")

        # ④ писатель перечня без register_writer(
        r = sample_copy(stand, "c4")
        f = r / "scripts" / "remove-rows.py"
        text = f.read_text(encoding="utf-8")
        n = text.count("register_writer(")
        f.write_text(text.replace("register_writer(", "register_nothing("), encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        case("④", "писатель перечня без register_writer( — находка", n >= 1 and rc == 1 and "не зовёт mezo_wall.register_writer(" in out,
             f"вызовов в копии было {n}; код {rc} (ждём 1); слова о писателе {'есть' if 'не зовёт mezo_wall.register_writer(' in out else 'НЕТ'}")

        # ⑤ строка перечня без файла
        r = sample_copy(stand, "c5")
        lst = r / "vnext" / "tools" / "wall-writers.txt"
        lst.write_text(lst.read_text(encoding="utf-8") + "scripts/нет-такого-файла.py · стенд\n", encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        case("⑤", "строка перечня без файла — находка", rc == 1 and "строка перечня без файла" in out and "нет-такого-файла.py" in out,
             f"код {rc} (ждём 1); слова {'есть' if 'строка перечня без файла' in out else 'НЕТ'}")

        # ⑥ REPLACE INTO вне перечня
        r6 = sample_copy(stand, "c6")
        (r6 / "scripts" / "other.py").write_text('def go(con):\n    con.execute("REPLACE INTO owner_words (text_verbatim) VALUES (1)")\n',
                                                 encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r6)
        ok6 = rc == 1 and "scripts/other.py" in out
        case("⑥", "новый файл с REPLACE INTO owner_words вне перечня — находка", ok6,
             f"код {rc} (ждём 1); файл назван {'да' if 'scripts/other.py' in out else 'НЕТ'}")

        # ⑦ слова только в докстроке и комментарии
        r = sample_copy(stand, "c7")
        (r / "scripts" / "talk.py").write_text('"""Здесь рассказано, что UPDATE rules SET body делает служба."""\n# DELETE FROM owner_words — только в комментарии\n'
                                               'X = 1\n', encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        case("⑦", "слова «UPDATE rules» только в докстроке и комментарии — не находка", rc == 0, f"код {rc} (ждём 0): {out.strip().splitlines()[0][:120]}")

        # ⑧ имя функции отказа вне названных мест
        r = sample_copy(stand, "c8")
        (r / "scripts" / "sneaky.py").write_text('NAME = "gordi_wall_writes_only"\n', encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        case("⑧", "имя функции отказа вне названных мест — находка", rc == 1 and "scripts/sneaky.py" in out,
             f"код {rc} (ждём 1); файл назван {'да' if 'scripts/sneaky.py' in out else 'НЕТ'}")

        # ⑨ перечень не читается
        r = sample_copy(stand, "c9")
        (r / "vnext" / "tools" / "wall-writers.txt").write_text("это не путь и не вид\n", encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        case("⑨", "перечень не читается как «путь · вид» — код 2, а не «прошла»", rc == 2 and "НЕ ЗАПУСТИЛАСЬ" in out,
             f"код {rc} (ждём 2); слова «НЕ ЗАПУСТИЛАСЬ» {'есть' if 'НЕ ЗАПУСТИЛАСЬ' in out else 'НЕТ'}")

        # ⑩ запись программы в карточки
        feed_sql = 'def go(con):\n    con.execute("UPDATE backlog SET title = 1")\n'
        r10 = sample_copy(stand, "c10")
        (r10 / "scripts" / "cards.py").write_text(feed_sql, encoding="utf-8", newline="\n")
        (r10 / "scripts" / "bite-cards.py").write_text(feed_sql, encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r10)
        r = sample_copy(stand, "c10-named")
        shutil.copyfile(r10 / "scripts" / "cards.py", r / "scripts" / "cards.py")
        lst = r / "vnext" / "tools" / "wall-writers.txt"
        lst.write_text(lst.read_text(encoding="utf-8") + "scripts/cards.py · прототип\n", encoding="utf-8", newline="\n")
        rc_named, _out = run_tool(TOOL, r)
        (r / "scripts" / "cards.py").write_text("X = 1\n", encoding="utf-8", newline="\n")
        rc_stale, out_stale = run_tool(TOOL, r)
        case("⑩", "программа пишет в карточки: не названа — находка, названа — чисто, записи нет — отстал, приёмка не судится",
             rc == 1 and "scripts/cards.py" in out and "bite-cards.py" not in out and rc_named == 0
             and rc_stale == 1 and "перечень отстал" in out_stale,
             f"не названа: код {rc} (ждём 1), файл назван {'да' if 'scripts/cards.py' in out else 'НЕТ'}, приёмка названа "
             f"{'ДА' if 'bite-cards.py' in out else 'нет'}; названа: код {rc_named} (ждём 0); записи нет: код {rc_stale} (ждём 1)")

        # ⑪ писатель перечня и чужая для него таблица
        r = sample_copy(stand, "c11")
        f = r / "vnext" / "prototype" / "fix-relative-invocations.py"
        f.write_text(f.read_text(encoding="utf-8") + '\n\ndef stray(con):\n    con.execute("INSERT INTO messages (body_md) VALUES (1)")\n',
                     encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        said11 = "fix-relative-invocations.py пишет в messages, а в SANCTIONED_WRITERS эта таблица ему не разрешена"
        case("⑪", "писатель перечня пишет в таблицу, которой ему не дали, — находка", rc == 1 and said11 in out,
             f"код {rc} (ждём 1); слова «{said11}» {'есть' if said11 in out else 'НЕТ'}")

        # ⑫ память, права ролей и таблица без отказа, которую пишет только служба
        r = sample_copy(stand, "c12")
        (r / "scripts" / "rolemaker.py").write_text(
            'def go(con):\n    con.execute("INSERT INTO role_rights (role) VALUES (1)")\n    con.execute("DELETE FROM phoenix")\n'
            '    con.execute("INSERT OR REPLACE INTO role_skill (role) VALUES (1)")\n', encoding="utf-8", newline="\n")
        rc, out = run_tool(TOOL, r)
        said12 = "scripts/rolemaker.py пишет мимо службы в phoenix, role_rights, role_skill"
        case("⑫", "новая программа пишет в память, права ролей и навыки ролей — находка, все три таблицы названы",
             rc == 1 and said12 in out, f"код {rc} (ждём 1); слова «{said12}» {'есть' if said12 in out else 'НЕТ'}")

        # ⑬ манифест контура: программа, её ключи и место записи
        installer = "scripts/update-tools.py"
        real = (PACK / installer).read_text(encoding="utf-8")
        meta_sql = 'def go(con):\n    con.execute("INSERT INTO meta (key, value) VALUES (1, 2)")\n'
        trees = {"clean": (installer, real), "stranger": ("scripts/stranger.py", meta_sql),
                 "extra-key": (installer, real.replace("MANIFEST_KEYS = (", 'MANIFEST_KEYS = ("extra_key", ', 1)),
                 "loose": (installer, real + "\n\n" + meta_sql)}
        said13 = {"stranger": "scripts/stranger.py пишет в meta", "extra-key": "extra_key",
                  "loose": f"запись в meta без сверки с MANIFEST_KEYS, строки {len(real.splitlines()) + 4}"}
        got13 = {}
        for name, (rel, text) in trees.items():
            r = sample_copy(stand, f"c13-{name}")
            (r / rel).write_text(text, encoding="utf-8", newline="\n")
            got13[name] = run_tool(TOOL, r)
        case("⑬", "манифест: чужая программа, лишний ключ, запись мимо сверки — находки; без отступлений — чисто",
             got13["clean"][0] == 0 and all(got13[n][0] == 1 and word in got13[n][1] for n, word in said13.items()),
             "; ".join(f"{n}: код {rc}" + ("" if n == "clean" else f", слова {'есть' if said13[n] in out else 'НЕТ'}")
                       for n, (rc, out) in got13.items()))

        # нарочные поломки — в КОПИИ проверки; у каждой свой случай, обязанный провалиться
        src = TOOL.read_text(encoding="utf-8")
        # (имя, якорь в проверке, замена, образец дерева, слово, которое поломанная проверка обязана НЕ назвать, случай)
        breaks = [
            ("П1", r"|\bREPLACE\s+INTO|", "|", stand / "c6", "scripts/other.py", "⑥", "поиск не видит REPLACE INTO"),
            ("П2", 'if REGISTER_CALL not in path.read_text(encoding="utf-8"):', "if False:", stand / "c4",
             "не зовёт mezo_wall.register_writer(", "④", "сверка (4) выключена: писатель перечня без register_writer("),
            ("П3", "if (FN_NAME in text or REGISTER_CALL in text) and relpath not in writers \\", "if False \\", stand / "c8",
             "scripts/sneaky.py", "⑧", "сверка (3) выключена: имя функции отказа вне названных мест"),
            ("П4", "        if is_program(relpath):", "        if False:", stand / "c10", "scripts/cards.py", "⑩",
             "рабочие программы не судятся"),
            ("П5", "        if foreign:\n", "        if False:\n", stand / "c11", said11, "⑪",
             "сверка с таблицами SANCTIONED_WRITERS выключена"),
            ("П6", "write_re(refused + service_only)", "write_re(refused)", stand / "c12", "role_skill", "⑫",
             "таблицы, которые пишет только служба без отказа, не судятся"),
            ("П7", "        if relpath not in MANIFEST_PROGRAMS:\n", "        if relpath not in MANIFEST_PROGRAMS:\n            continue\n",
             stand / "c13-stranger", said13["stranger"], "⑬", "неназванная программа, пишущая в meta, пропущена"),
            ("П8", "        if set(keys or ()) != set(MANIFEST_PROGRAMS[relpath]):", "        if False:", stand / "c13-extra-key",
             said13["extra-key"], "⑬", "список ключей программы с разрешённым не сличён"),
            ("П9", "        if loose:\n", "        if False:\n", stand / "c13-loose", said13["loose"], "⑬",
             "запись в meta мимо сверки со списком не ищется"),
        ]
        for name, anchor, repl, sample, word, num, what in breaks:
            if src.count(anchor) != 1:
                print(f"🔴 {name} поломка не применилась: якорь найден {src.count(anchor)} раз (ждали 1)")
                CAUGHT.append((name, False, False))
                FAILED += 1
                continue
            broken = stand / f"tool-{name}" / TOOL.name
            broken.parent.mkdir(parents=True, exist_ok=True)
            broken.write_text(src.replace(anchor, repl), encoding="utf-8", newline="\n")
            rc, out = run_tool(broken, sample)
            caught = not (rc == 1 and word in out)         # тот же образец, что у своего случая: поломанная проверка его не находит
            CAUGHT.append((name, caught, True))
            print(f"{'✅' if caught else '🔴'} {name} ЛОВИТСЯ СЛУЧАЕМ {num} ({what})\n   в поломанной копии на образце случая {num}: код {rc}, "
                  f"находка {'названа (поломка не сработала)' if word in out else 'не названа — случай ' + num + ' провалился бы'}")
    finally:
        mezo_stand.release(stand)  # уборка отложена до исхода прогона
    caught = sum(1 for _, c, _ in CAUGHT if c)
    ok = FAILED == 0 and caught == len(CAUGHT)
    word = "✅ ПРОВЕРКА ПИСАТЕЛЕЙ ПРИНЯТА" if ok else "🔴 ПРОВЕРКА ПИСАТЕЛЕЙ НЕ ПРИНЯТА"
    print(f"\n{word} — случаев {CASES}, нарочных поломок поймано {caught} из {len(CAUGHT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
