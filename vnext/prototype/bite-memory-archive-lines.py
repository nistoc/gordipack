#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# PLANTS: phoenix
"""ПРИЁМКА: любой раздел памяти разгружается строками (memory-archive.py --move-lines), а кусок архива отдаётся
дословно (--show).

ПОВОД. Инструмент режет раздел по заголовкам, чертам и абзацам, и блок кода между «```» не делит. Раздел, где одна пара
оград держит 190 000 знаков, уносился только целиком — вместе с тем, что роль обязана знать при пробуждении. А кусок из
архива печатался с отступом: вернуть его в память можно было, только убрав отступы рукой.

ЧТО СУДИТСЯ — на стенде, живая база читается ради схемы:
  ① --preview: у каждого блока его строки, и под этими номерами в файле из save-phoenix.py --read --out лежит ровно он;
     номер версии — тот же, что у --read
  ② из блока в 190 000 знаков внутри одной пары оград уносятся два отрезка: сумма сходится, остаток и куски — те самые
     строки, оград в остатке чётное число, тема куска — его первая содержательная строка
  ③ ограда «```» без пары в отрезке — отказ с номером строки (открыта внутри · закрывает открытую выше), база не тронута
  ④ версия раздела не та либо не названа — отказ, база не тронута
  ⑤ --show отдаёт кусок знак в знак — и в файл, и на экран; вставленный обратно, он сохраняется обычным путём
  ⑥ номер куска другой роли и номер, которого нет, — отказ словами, файла не появляется
  ⑦ отрезки пересекаются · выходят за раздел · забирают его весь — отказ, база не тронута
  ⑧ чужая рука строки не уносит

    python bite-memory-archive-lines.py             случаи
    python bite-memory-archive-lines.py --break     и нарочные поломки: замены в копии memory-archive.py
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

ARCHIVE = HERE / "memory-archive.py"
SAVE = mezo_target.script("save-phoenix.py")
ROLE, NEIGHBOUR, SECTION = "ZZLINES", "ZZOTHER", "state"
SEAT = ("--section", SECTION)
BLOCK_CHARS = 190_000

# поломка · случай, который обязан упасть · что заменить в копии · чем
BREAKS = [
    ("номера строк — счётом splitlines", "①", 'spans.append((body.count("\\n", 0, start) + 1,',
     "spans.append((len(body[:start].splitlines()) + 1,"),
    ("в кусок не попадает его первая строка", "②", '"".join(lines[first - 1:last]))]', '"".join(lines[first:last]))]'),
    ("ограда без пары не проверяется", "③", "    if len(inside) % 2 == 0:\n", "    if True:\n"),
    ("версия раздела не сверяется", "④", "    if version != expected:\n", "    if False:\n"),
    ("кусок отдаётся без последнего перевода строки", "⑤", "    _, section, topic, chars, when, body = row\n",
     '    _, section, topic, chars, when, body = row\n    body = body.rstrip("\\n")\n'),
    ("нет куска — а код как у успеха", "⑥", '        sys.exit(f"⛔ В архиве роли {role} куска',
     '        return print(f"⛔ В архиве роли {role} куска'),
    ("раздел можно унести весь", "⑦", "    if not any(text.strip() for topic, text in layout if topic is None):\n", "    if False:\n"),
    ("строки уносит чужая рука", "⑧", "        if actor != role:\n", "        if a.move and actor != role:\n"),
]


def section_text() -> str:
    """Раздел с одной парой оград на весь журнал: внутри пустые строки и знак U+2028 — строкой его считает Python, но
    не редактор и не этот инструмент."""
    log, n = [], 0
    while sum(map(len, log)) < BLOCK_CHARS:
        n += 1
        log.append(f"запись {n:04}: сверка прошла, расхождений нет, журнал приложен к карточке работы\n" + "\n" * (n % 7 == 0))
    log[9] = "запись 0010: сверка\u2028прошла\n"
    return ("# Состояние\nдействует: запись реестра 7\n\n```\n" + "".join(log) + "```\n\n"
            "## Дальше\nследующий шаг — сверка\n\n```\nкоманда раз\n```\nпоследняя строка раздела\n")


def rows(db: Path, sql: str, *args) -> list:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


class Bench:
    """Свой контур стенда: роль с большим разделом и соседка с одним куском в архиве. tool — испытуемая программа."""

    def __init__(self, root: Path, tool: Path):
        self.root, self.tool, self.said = root, tool, []
        self.db = root / ".mezosync" / "mezosync.db"
        self.db.parent.mkdir(parents=True)
        mezo_stand.empty_db(mezo_paths.live_db(), self.db)
        mezo_stand.seed_roles(self.db, [ROLE, NEIGHBOUR])
        source = root / "раздел.md"
        source.write_text(section_text(), encoding="utf-8", newline="")
        done = self.save("--file", source)
        if done.returncode:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: раздел стенда не сохранён — код {done.returncode}: "
                              f"{(done.stderr or done.stdout).strip()[-500:]}")
        con = sqlite3.connect(self.db)
        con.execute("INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) "
                    "VALUES (?, ?, 'чужое', 'кусок соседки', 13, '2026-01-01T00:00:00', ?)", (NEIGHBOUR, SECTION, NEIGHBOUR))
        con.commit()
        con.close()
        self.clean = root / "как-посеяно.db"
        mezo_stand.snapshot_db(self.db, self.clean)

    def call(self, program: Path, *args, hand=ROLE, text=True):
        done = subprocess.run([sys.executable, "-X", "utf8", str(program), "--db", str(self.db), *map(str, args)],
                              env=mezo_stand.stand_env(self.root, MEZO_ROLE=hand), cwd=self.root, capture_output=True, timeout=180)
        out, err = done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
        self.said.append(out + err)
        if text:
            done.stdout, done.stderr = out.replace("\r\n", "\n"), err.replace("\r\n", "\n")
        return done

    def save(self, *args):
        return self.call(SAVE, "--role", ROLE, *SEAT, *args)

    def archive(self, *args, role=ROLE, **more):
        return self.call(self.tool, "--role", role, *args, **more)

    def read(self) -> tuple[str, int]:
        """Текст раздела и номер версии — тем же путём, каким их берёт роль."""
        target = self.root / "прочитано.md"
        done = self.save("--read", "--out", target)
        m = re.search(r"версия id=(\d+)", done.stdout)
        if done.returncode or not m:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: раздел стенда не прочитан — {done.stdout[-300:]}{done.stderr[-300:]}")
        return target.read_bytes().decode("utf-8"), int(m.group(1))

    def state(self) -> list:
        """Всё, что перенос мог бы изменить."""
        return [rows(self.db, "SELECT role, section, body, saved_at FROM phoenix ORDER BY 1, 2"),
                rows(self.db, "SELECT id, role, section, body FROM phoenix_history ORDER BY id"),
                rows(self.db, "SELECT id, role, section, topic, body FROM phoenix_archive ORDER BY id")]


def told(done) -> str:
    return f"код {done.returncode} · {(done.stdout + done.stderr).strip()[-500:]}"


def judge(root: Path, tool: Path, show: bool = True) -> tuple[list[str], str]:
    """Прогнать случаи → (номера не прошедших, всё сказанное программами)."""
    failed: list[str] = []

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail}" if detail and not ok else ""))

    bench = Bench(root, tool)
    text, version = bench.read()
    lines = [line + "\n" for line in text.split("\n")[:-1]]          # раздел стенда кончается переводом строки

    # ① номера строк и версия
    seen = bench.archive(*SEAT, "--preview")
    spans = [(int(a), int(b)) for a, b in re.findall(r"└ строки (\d+)–(\d+) ·", seen.stdout)]
    sizes = [int(n) for n in re.findall(r"^ *\d+\. \S+ +(\d+)б  ", seen.stdout, re.M)]
    whole = [n for pair in spans for n in range(pair[0], pair[1] + 1)] == list(range(1, len(lines) + 1))
    exact = [len("".join(lines[a - 1:b])) for a, b in spans] == sizes
    case("①", "--preview: у блока его строки, номер версии — как у --read", bool(spans) and whole and exact
         and f"версия раздела: {version}\n" in seen.stdout and f"--expect-version {version}\n" in seen.stdout,
         f"строки {spans}, знаков {sizes}, подряд и без пропусков: {whole}, знаки сходятся: {exact} · {told(seen)}")
    big = max(range(len(spans)), key=lambda i: sizes[i]) if spans else 0
    if not spans or sizes[big] < BLOCK_CHARS:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: блока в {BLOCK_CHARS} знаков на стенде не вышло — {sizes}: {told(seen)}")
    fences = [n for n, line in enumerate(lines, 1) if line == "```\n"]

    # ③ ④ ⑦ ⑧ — отказы; раздел и архив до и после обязаны совпасть до знака
    def refused(number: str, name: str, *args, words: tuple[str, ...], hand=ROLE) -> None:
        before = bench.state()
        done = bench.archive(*SEAT, "--move-lines", *args, hand=hand)
        same = bench.state() == before
        if not same:            # не отказал — следующие случаи судят прежний раздел, а не обрывки этого
            mezo_stand.snapshot_db(bench.clean, bench.db)      # не копией файла: журнал WAL прошлого случая остался бы рядом
        case(number, name, done.returncode == 1 and same and all(w in done.stderr for w in words),
             f"база прежняя: {same} · {told(done)}")

    pinned = ("--expect-version", version)
    refused("③", "ограда открыта в отрезке и не закрыта", f"1-{fences[0] + 20}", *pinned,
            words=("НЕ ПЕРЕНЕСЕНО НИЧЕГО", f"открыта на строке {fences[0]} ", f"до строки {fences[1]},"))
    refused("③", "первая ограда отрезка закрывает открытую выше", f"{fences[1] - 5}-{fences[1] + 2}", *pinned,
            words=(f"на строке {fences[1]} закрывает открытую выше, на строке {fences[0]}",))
    refused("④", "версия раздела другая", "10-20", "--expect-version", version + 1, words=("НЕ ПЕРЕНЕСЕНО НИЧЕГО", f"версия {version}"))
    refused("④", "версия не названа", "10-20", words=("--expect-version",))
    refused("⑦", "отрезки пересекаются", "10-20", "20-30", *pinned, words=("строка 20 названа дважды",))
    refused("⑦", "отрезок длиннее раздела", f"10-{len(lines) + 1}", *pinned, words=(f"строк {len(lines)},",))
    refused("⑦", "отрезок забирает весь раздел", f"1-{len(lines)}", *pinned, words=("не осталось бы ни слова",))
    refused("⑧", "чужая рука", "10-20", *pinned, hand=NEIGHBOUR, words=(NEIGHBOUR, "Роль разгружает СВОЮ память сама"))

    # ② два отрезка из середины блока; первый начат пустой строкой — тема берётся со следующей
    first = next(n for n in range(fences[0] + 100, len(lines)) if lines[n - 1] == "\n")
    cuts = [(first, first + 400), (first + 600, first + 900)]
    taken = ["".join(lines[a - 1:b]) for a, b in cuts]
    topics = [next(line.strip() for line in piece.split("\n") if line.strip())[:70] for piece in taken]
    left = "".join(line for n, line in enumerate(lines, 1) if not any(a <= n <= b for a, b in cuts))
    done = bench.archive(*SEAT, "--move-lines", *(f"{a}-{b}" for a, b in cuts), *pinned)
    pieces = rows(bench.db, "SELECT id, topic, body FROM phoenix_archive WHERE role = ? ORDER BY id", ROLE)
    now = rows(bench.db, "SELECT body FROM phoenix WHERE role = ? AND section = ?", ROLE, SECTION)[0][0]
    case("②", "блок в 190 000 знаков внутри одной пары оград делится, и сумма сходится",
         done.returncode == 0 and "✅ ПЕРЕНЕСЕНО" in done.stdout and [p[2] for p in pieces] == taken and now == left
         and len(now) + sum(len(p[2]) for p in pieces) == len(text) and now.count("```") % 2 == 0
         and [p[1] for p in pieces] == topics,
         f"кусков {len(pieces)}, темы {[p[1] for p in pieces]}, остаток верен: {now == left} · {told(done)}")

    # ⑤ кусок знак в знак: файлом, на экран и обратно в память
    if pieces:
        number, _topic, piece = pieces[0]
        target = root / "кусок.md"
        to_file = bench.archive("--show", number, "--out", target)
        got = target.read_bytes() if target.exists() else b""
        on_screen = bench.archive("--show", number, text=False).stdout
        case("⑤", "--show отдаёт кусок знак в знак — в файл и на экран", to_file.returncode == 0
             and got == piece.encode("utf-8") == on_screen,
             f"в файле {len(got)} байт, на экране {len(on_screen)}, в архиве {len(piece.encode('utf-8'))} · {told(to_file)}")
        rest, fresh = bench.read()
        restored = rest.split("\n")
        restored = "\n".join(restored[:first - 1]) + "\n" + got.decode("utf-8") + "\n".join(restored[first - 1:]) + "возвращено\n"
        back = root / "обратно.md"
        back.write_text(restored, encoding="utf-8", newline="")
        done = bench.save("--file", back, "--expect-version", fresh)
        now = rows(bench.db, "SELECT body FROM phoenix WHERE role = ? AND section = ?", ROLE, SECTION)[0][0]
        case("⑤", "кусок вставлен на своё место и сохранён обычным путём", done.returncode == 0 and now == restored and piece in now
             and "".join(lines[:cuts[1][0] - 1]) in now, told(done))
    else:
        case("⑤", "--show отдаёт кусок знак в знак — в файл и на экран", False, "куска в архиве нет: перенос случая ② не прошёл")

    # ⑥ чужой и несуществующий номер
    alien = rows(bench.db, "SELECT id FROM phoenix_archive WHERE role = ?", NEIGHBOUR)[0][0]
    for name, number in (("номер куска другой роли", alien), ("номера нет", 9999)):
        target = root / f"нет-{number}.md"
        done = bench.archive("--show", number, "--out", target)
        case("⑥", f"{name} — отказ словами, файла нет", done.returncode == 1 and f"куска #{number} нет" in done.stderr
             and "кусок соседки" not in done.stdout + done.stderr and not target.exists(), told(done))
    return failed, "\n".join(bench.said)


def run_breaks(root: Path) -> list[str]:
    """Каждая поломка роняет ровно свой случай — и роняет его судом, а не трассировкой и не потерей службы."""
    missed = []
    source = ARCHIVE.read_text(encoding="utf-8")
    for n, (name, expected, old, new) in enumerate(BREAKS, 1):
        if source.count(old) != 1:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки «{name}» стоит в memory-archive.py {source.count(old)} раз, "
                              f"нужен один")
        tool = mezo_stand.copy_tool(ARCHIVE, root / f"поломка-{n}")
        tool.write_text(source.replace(old, new), encoding="utf-8", newline="\n")
        failed, said = judge(root / f"стенд-{n}", tool, show=False)
        noise = [word for word in ("Traceback", "служба не найдена") if word in said]
        # без переноса случая ② судить кусок (⑤) не на чем: у поломки ② он падает следом
        allowed = {expected} | ({"⑤"} if expected == "②" else set())
        ok = expected in failed and set(failed) <= allowed and not noise
        print(f"{'✅' if ok else '🔴'} поломка {n} «{name}»: упал {expected}"
              + ("" if ok else f" — нет: упали {sorted(set(failed)) or 'никакие'}, лишнее в выводе: {noise or 'нет'}"))
        if not ok:
            missed.append(str(n))
    return missed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--break", dest="breaks", action="store_true", help="прогнать и нарочные поломки")
    a = ap.parse_args()
    root = mezo_stand.new("bite-archive-lines-")
    failed, _said = judge(root / "стенд", ARCHIVE)
    missed = run_breaks(root) if a.breaks and not failed else []
    if a.breaks and failed:
        print("⚠️ поломки не прогнаны: случаи не прошли и без них")
    verdict = "ПРИНЯТО" if not failed and not missed else f"НЕ ПРИНЯТО: случаи {sorted(set(failed))}, поломки {missed}"
    print(f"\nИТОГ: {verdict}")
    return 1 if failed or missed else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
