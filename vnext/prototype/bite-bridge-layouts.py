# -*- coding: utf-8 -*-
r"""bite-bridge-layouts.py — приёмка карточки #684: письма соседа со вторым устройством папки моста.

ПОВОД. 05.10 три письма контура onto к PROTO лежали в его папке C:/github/.onto/bridges/atlas-onto/,
а чтение ленты печатало «письма соседей в мосте: нового нет» — первое письмо (стоп приёмки Э3)
пролежало ≈2,5 ч. Причины две (sync_backoff.py): обход знал только устройство
<контейнер>/<репо>/.mezosync/bridges/<папка>, а у onto папки моста лежат в корне контура —
<контейнер>/bridges/<папка>; и строка «нового нет» не называла, у каких соседей смотрела, — сосед,
которого нет в cross_links, был невидим.

Случаи (стенд — новая база с таблицами meta, cross_links, messages, roles; соседи — папки стенда):
  ① письмо в папке второго устройства (bridges/atlas-onto) с адресатом PROTO названо поимённо:
     час · onto → PROTO (тебе) · имя файла. Сосед — из cross_links, а не из имени папки
     (в «atlas-onto» наше имя первое, и прежний разбор назвал бы соседом «atlas»)
  ② строка о мосте называет соседей обхода: «соседи в обходе: tapas, onto»
  ②-встречный: соседей в cross_links нет — строка так и говорит, а не молчит
  ③ первое устройство не тронуто: tapas.archs/.mezosync/bridges/tapas-atlas — «tapas → PROTO (тебе)»
  ④ папка второго устройства другому контуру (bridges/aia-onto): «контур aia», не «тебе»

Нарочные поломки (копия sync_backoff.py с одним местом в прежнем виде; якорь не нашёлся —
«НЕ ЗАПУСТИЛАСЬ», не молчание):
  Р① обход без второго устройства       → ① и ④ проваливаются (писем из папок onto нет в строке)
  Р② сосед второго устройства — по имени папки → ① и ④ проваливаются (соседом названа «atlas» или «aia»,
     письмо PROTO — «контур onto»)
  Р③ перечня соседей в строке нет        → ② проваливается

Соседа onto нельзя было завести вовсе: bridge-groups.py читал имя группы из базы соседа, а открывать
чужую базу запрещает правило no-scan-external-contours. Случаи bridge-groups.py (испытуемый — из
каталога mezo_target; сосед на стенде — каталог без файла базы):
  ⑤ --target-group onto: сосед записан в cross_links, файл базы соседа не появился (не открывали)
  ⑥ --target-group с --bidirectional — отказ кодом 2, ничего не записано (это запись в чужую базу)
  ⑦ без --target-group и без базы соседа — отказ кодом 2 (прежде «❌» выходил кодом 0)
  Р④ имя соседа читается из его базы      → ⑤ проваливается
  Р⑤ отказ выходит кодом 0                → ⑥ и ⑦ проваливаются

СЛУЖБА. bridge-groups.py — тонкий клиент: проверки, отказы и запись делает тело «bridge-groups» службы
(vnext/service/GordiWall/BridgeGroupsBody.cs). Случаи ⑤–⑦ зовут клиента из каталога mezo_target, и он находит службу
сам (mezo_wall.locate: wall-origin.txt рядом с ним · сборка в дереве пакета · каталог контура). Службы нет —
⑤–⑦ и поломки Р④ Р⑤ печатают «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО — …», а всё прочее прошло — итог «ПРИНЯТО —
пройдено N, не проверено M; код 2» (пропуск объявлен mezo_stand.accepted_with_skips). Приёмка службу не собирает,
кроме копии с поломками ниже.
Поломки Р④ и Р⑤ живут в КОПИИ исходников службы: обе вкладываются в одну копию BridgeGroupsBody.cs вместе с помощником
BiteBroken (SWITCH_HELPER), копию собирает mezo_stand.build_broken_service — сборка одна; клиенту из копии каталога
испытуемого её подставляет mezo_stand.point_client_to. Каждая поломка включается своим значением переменной среды
BITE_BRIDGE_GROUPS_BREAK (клиент передаёт среду службе). Без переменной копия обязана пройти ⑤–⑦, как чистая служба, —
это сверяет контрольный прогон; не прошла — провал приёмки. Образец поломки службы не нашёлся или нашёлся не один раз —
«НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы тоже); копия с поломками не собралась — так же.

⛔ Живую базу приёмка не открывает: база стенда создаётся с нуля.
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402
import mezo_target  # noqa: E402
import mezo_wall  # noqa: E402 — двойник scripts/mezo_wall.py: поиск службы испытуемого клиента

CASES = 0
OK = True
SKIPS: list = []

SERVICE_DIR = Path(__file__).resolve().parent.parent / "service" / "GordiWall"
GROUPS_FILE = "BridgeGroupsBody.cs"
SWITCH_ENV = "BITE_BRIDGE_GROUPS_BREAK"   # какая поломка копии службы включена


class NotRun(Exception):
    """Приёмка не смогла начаться — не «сломано» и не «в порядке»."""


def case(title, verdict, detail):
    global CASES, OK
    CASES += 1
    OK &= bool(verdict)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")


def skipped(title, why):
    """Случай, который мерить не на чем: третий исход, не «прошёл» и не «провалился»."""
    SKIPS.append(title.split()[0])
    print(f"⚪ {title}")
    print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {why}")


def weakened(src: Path, dest_dir: Path, anchor: str, replacement: str) -> Path:
    """Копия инструмента с одним местом в прежнем виде. Якорь обязан встретиться ровно раз."""
    text = src.read_text(encoding="utf-8")
    found = text.count(anchor)
    if found != 1:
        raise NotRun(f"⛔ НЕ ЗАПУСТИЛАСЬ: поломку некуда вложить — образец найден {found} раз в {src.name}:"
                     f" {anchor[:70]!r}")
    out = mezo_stand.copy_tool(src, dest_dir)      # с соседями и адресом службы: базу инструмент читает через неё
    out.write_text(text.replace(anchor, replacement), encoding="utf-8")
    return out


def load(path: Path, name: str):
    """Модуль из файла; соседи (backlog и др.) ищутся в каталоге испытуемых скриптов."""
    scripts = str(mezo_target.script("sync_backoff.py").parent)
    if scripts not in sys.path:
        sys.path.append(scripts)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def letter(folder: Path, name: str, head: str, mtime: float) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / name
    f.write_text(head + "\n\nтело письма\n", encoding="utf-8")
    os.utime(f, (mtime, mtime))


def stand(root: Path, tag: str, neighbours: bool = True) -> Path:
    """Контур стенда и два соседа: tapas (первое устройство) и onto (второе). → путь базы."""
    c = root / tag
    db = c / ".mezosync" / "mezosync.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(str(db))
    con.executescript("""
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO meta VALUES ('group_name', 'atlas');
        CREATE TABLE roles (role TEXT PRIMARY KEY);
        INSERT INTO roles VALUES ('PROTO'), ('COORD');
        CREATE TABLE messages (id INTEGER PRIMARY KEY, writer_role TEXT, body_md TEXT, priority TEXT);
        CREATE TABLE cross_links (id INTEGER PRIMARY KEY AUTOINCREMENT, source_group TEXT NOT NULL,
            target_group TEXT NOT NULL, target_db_path TEXT NOT NULL, description TEXT,
            last_sync_at TEXT, UNIQUE(source_group, target_group));
    """)
    if neighbours:
        for group in ("tapas", "onto"):
            n = root / f"{tag}-{group}"
            (n / ".mezosync").mkdir(parents=True)
            con.execute("INSERT INTO cross_links (source_group, target_group, target_db_path)"
                        " VALUES ('atlas', ?, ?)", (group, str(n / ".mezosync" / "mezosync.db")))
    con.commit()
    con.close()
    return db


def run(tool: Path, root: Path, tag: str, neighbours: bool = True) -> str:
    """Два чтения: первое ставит отметку, затем соседи кладут письма, второе их называет."""
    sb = load(tool, f"sb_{tag}")
    db = stand(root, tag, neighbours)
    first = sb.news_line(db, "PROTO")
    if "первое чтение" not in first:
        raise NotRun(f"⛔ НЕ ЗАПУСТИЛАСЬ: первое чтение не поставило отметку: {first!r}")
    later = time.time() + 120
    if neighbours:
        letter(root / f"{tag}-onto" / "bridges" / "atlas-onto", "2026-10-08-to-proto-probe.md",
               "Контур .onto, роль COORD — PROTO контура Atlas: проба\n\nКому: PROTO контура Atlas."
               " От кого: COORD контура .onto.", later)
        letter(root / f"{tag}-onto" / "bridges" / "aia-onto", "2026-10-08-to-aia-probe.md",
               "Контур .onto — контуру AIA\n\nКому: PROTO контура AIA.", later + 1)
        letter(root / f"{tag}-tapas" / "tapas.archs" / ".mezosync" / "bridges" / "tapas-atlas",
               "2026-10-08-tapas-probe.md", "Кому: PROTO контура Atlas.", later + 2)
    return sb.news_line(db, "PROTO")


def verdicts(out: str) -> dict:
    lines = out.splitlines()
    onto = [ln for ln in lines if "2026-10-08-to-proto-probe.md" in ln]
    aia = [ln for ln in lines if "2026-10-08-to-aia-probe.md" in ln]
    tapas = [ln for ln in lines if "2026-10-08-tapas-probe.md" in ln]
    return {
        "①": (bool(onto) and "onto → PROTO (тебе)" in onto[0], onto[0].strip() if onto else "письма onto в строке нет"),
        "②": (bool(lines) and "соседи в обходе: tapas, onto" in lines[0],
              lines[0].strip() if lines else "строки нет"),
        "③": (bool(tapas) and "tapas → PROTO (тебе)" in tapas[0], tapas[0].strip() if tapas else "письма tapas нет"),
        "④": (bool(aia) and "контур aia" in aia[0] and "(тебе)" not in aia[0],
              aia[0].strip() if aia else "письма в aia-onto нет в строке"),
    }


def groups_verdicts(tool: Path, root: Path, tag: str, switch: str | None = None) -> dict:
    """bridge-groups.py --target-group: сосед заводится без открытия его базы (⑤–⑦). switch — значение
    BITE_BRIDGE_GROUPS_BREAK для копии службы с поломками; без него переменная вызывающего снимается."""
    db = stand(root, tag, neighbours=False)
    neigh = root / f"{tag}-neigh"
    neigh_db = neigh / ".mezosync" / "mezosync.db"
    neigh.mkdir(parents=True)
    env = mezo_stand.stand_env(root / tag, PYTHONIOENCODING="utf-8")
    env.pop(SWITCH_ENV, None)
    if switch:
        env[SWITCH_ENV] = switch

    def go(*extra):
        r = subprocess.run([sys.executable, str(tool), "--source-db", str(db), "--target-db", str(neigh_db),
                            *extra], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=120)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def rows():
        con = sqlite3.connect(str(db))
        found = [g for (g,) in con.execute("SELECT target_group FROM cross_links ORDER BY id")]
        con.close()
        return found

    c6, o6 = go("--target-group", "onto", "--bidirectional")
    rows6 = rows()
    c7, o7 = go()
    c5, o5 = go("--target-group", "onto", "--description", "проба")
    rows5 = rows()
    said5 = "" if c5 == 0 else f"; вывод: {o5.strip()[-200:]}"
    return {
        "⑤": (c5 == 0 and rows5 == ["onto"] and not neigh_db.exists(),
              f"код {c5}; соседи в cross_links: {rows5}; файл базы соседа появился: {neigh_db.exists()}{said5}"),
        "⑥": (c6 == 2 and "не сочетается" in o6 and rows6 == [],
              f"код {c6}; отказ словами: {'не сочетается' in o6}; соседей записано: {len(rows6)}"),
        "⑦": (c7 == 2 and "Не найдена target БД" in o7,
              f"код {c7} (ждём 2); отказ словами: {'Не найдена target БД' in o7}"),
    }


GROUPS_TITLES = {
    "⑤": "⑤ bridge-groups --target-group заводит соседа, не открывая его базу",
    "⑥": "⑥ --target-group с --bidirectional — отказ кодом 2, ничего не записано",
    "⑦": "⑦ без имени рукой и без базы соседа — отказ кодом 2, а не 0",
}

# Помощник копии службы: какая поломка включена. Вкладывается в копию BridgeGroupsBody.cs перед Exists.
SWITCH_ANCHOR = "    /// <summary>Path.exists() у Python: есть файл или каталог с таким путём. База, уехавшая на новое место, тоже есть.</summary>\n"
SWITCH_HELPER = (
    GROUPS_FILE, SWITCH_ANCHOR,
    "    /// <summary>Нарочная поломка приёмки bite-bridge-layouts.py: включена переменной среды.</summary>\n"
    "    private static bool BiteBroken(string name) =>\n"
    "        Environment.GetEnvironmentVariable(\"BITE_BRIDGE_GROUPS_BREAK\") == name;\n"
    "\n" + SWITCH_ANCHOR)

# Поломки тела bridge-groups: (метка, что, случаи, образец в BridgeGroupsBody.cs, замена, значение переключателя).
# Все вкладываются в ОДНУ копию исходников; каждая действует, только когда BITE_BRIDGE_GROUPS_BREAK равна её значению.
GROUPS_BREAKS = [
    ("Р④", "имя соседа читается из его базы", ("⑤",),
     "            targetName = a.TargetGroup;\n",
     "            targetName = BiteBroken(\"target-name-from-base\") ? GroupName(a.TargetDb) : a.TargetGroup;\n",
     "target-name-from-base"),
    ("Р⑤", "отказ выходит кодом 0", ("⑥", "⑦"),
     "    public static int Run(JsonElement request, BodyOutput io)\n    {\n",
     "    public static int Run(JsonElement request, BodyOutput io)\n"
     "    {\n"
     "        var code = RunChecked(request, io);\n"
     "        return code == 2 && BiteBroken(\"refusal-exit-zero\") ? 0 : code;\n"
     "    }\n"
     "\n"
     "    private static int RunChecked(JsonElement request, BodyOutput io)\n"
     "    {\n",
     "refusal-exit-zero"),
]

BREAKS = [
    ("Р①", "обход без второго устройства", ("①", "④"),
     'BRIDGE_LAYOUTS = ("*/.mezosync/bridges/*", "bridges/*")',
     'BRIDGE_LAYOUTS = ("*/.mezosync/bridges/*",)'),
    ("Р②", "сосед второго устройства — по имени папки", ("①", "④"),
     "        if d in owners:\n", "        if False:\n"),
    ("Р③", "перечня соседей в строке нет", ("②",),
     "{bridge_word} ({looked_word})", "{bridge_word}"),
]


def service_edits() -> list:
    """Правки копии исходников службы: помощник и обе поломки. Образец не один раз — «НЕ ЗАПУСТИЛАСЬ»."""
    path = SERVICE_DIR / GROUPS_FILE
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
    edits = [SWITCH_HELPER] + [(GROUPS_FILE, anchor, repl) for _t, _w, _c, anchor, repl, _s in GROUPS_BREAKS]
    for _name, anchor, _repl in edits:
        found = text.count(anchor)
        if found != 1:
            raise NotRun(f"⛔ НЕ ЗАПУСТИЛАСЬ: поломку службы некуда вложить — образец найден {found} раз в"
                         f" {GROUPS_FILE}: {anchor.strip().splitlines()[0][:70]!r}")
    return edits


def real_service(tool: Path) -> tuple:
    """Служба, которую найдёт сам клиент: (путь, "") или (None, причина)."""
    try:
        return Path(mezo_wall.locate(tool)), ""
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"


def main() -> int:
    tool = mezo_target.script("sync_backoff.py")
    print(f"⚖️ испытуется: {tool}")
    root = mezo_stand.new("bite-684-bridge-")
    try:
        out = run(tool, root, "main")
        v = verdicts(out)
        case("① письмо в папке второго устройства (bridges/atlas-onto) названо: onto → PROTO (тебе)", *v["①"])
        case("② строка о мосте называет соседей обхода", *v["②"])
        case("③ первое устройство не тронуто: tapas → PROTO (тебе)", *v["③"])
        case("④ папка второго устройства другому контуру (aia-onto) — «контур aia», не «тебе»", *v["④"])
        empty = run(tool, root, "none", neighbours=False)
        head = empty.splitlines()[0] if empty else ""
        case("②-встречный: соседей в cross_links нет — строка так и говорит",
             "соседей в cross_links нет" in head, head.strip())
        bg = mezo_target.script("bridge-groups.py")
        print(f"⚖️ испытуется: {bg}")
        edits = service_edits()
        exe, why = real_service(bg)
        print(f"   служба: {'настоящая — ' + str(exe) if exe else why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")
        if exe is None:
            for title in GROUPS_TITLES.values():
                skipped(title, why)
        else:
            gv = groups_verdicts(bg, root, "groups")
            for key, title in GROUPS_TITLES.items():
                case(title, *gv[key])
        if not OK:
            # поломки меряют чувствительность случаев на ИСПРАВНОМ обходе; испытуемый, не прошедший
            # их сам (например, прежний обход одного устройства), — «НЕ ПРИНЯТО», а не «не запустилась»
            print("\n⚪ нарочные поломки не гонялись: испытуемый сам не прошёл случаи выше")
            print(f"🔴 ПИСЬМА СОСЕДЕЙ ДВУХ УСТРОЙСТВ — НЕ ПРИНЯТО — случаев {CASES}")
            return 1
        for tag, what, target, anchor, repl in BREAKS:
            broken = weakened(tool, root / f"break-{tag}", anchor, repl)
            bv = verdicts(run(broken, root, f"b{tag[-1]}"))
            fell = [k for k, (ok, _) in bv.items() if not ok]
            case(f"{tag} {what} — проваливаются ровно {', '.join(target)}",
                 fell == list(target), f"провалились: {', '.join(fell) or 'ничего'} · {bv[target[0]][1]}")
        if exe is None:
            for tag, what, target, *_rest in GROUPS_BREAKS:
                skipped(f"{tag} {what} — проваливаются ровно {', '.join(target)}", why)
        else:
            # одна сборка копии службы со всеми поломками; клиент — копия испытуемого, служба ему подставлена
            try:
                broken_exe = mezo_stand.build_broken_service(bg, edits, root / "broken-service")
                client = mezo_stand.copy_tool(bg, root / "broken-client")
                mezo_stand.point_client_to(client.parent, broken_exe)
            except mezo_stand.BrokenServiceRefused as e:
                raise NotRun(f"⛔ НЕ ЗАПУСТИЛАСЬ: копия службы с нарочными поломками не построена: {e}."
                             " Это не «поймана» и не «прошла».") from e
            cv = groups_verdicts(client, root, "gc")
            fell = [k for k, (ok, _) in cv.items() if not ok]
            if fell:
                case("контроль: копия службы с поломками без переключателя проходит ⑤–⑦, как чистая служба",
                     False, f"провалились: {', '.join(fell)} · {cv[fell[0]][1]}")
            else:
                print("   контроль: копия службы с поломками без переключателя прошла ⑤–⑦, как чистая служба")
            for tag, what, target, _anchor, _repl, switch in GROUPS_BREAKS:
                bv = groups_verdicts(client, root, f"g{tag[-1]}", switch=switch)
                fell = [k for k, (ok, _) in bv.items() if not ok]
                case(f"{tag} {what} — проваливаются ровно {', '.join(target)}",
                     fell == list(target), f"провалились: {', '.join(fell) or 'ничего'} · {bv[target[0]][1]}")
    except NotRun as exc:
        print(exc)
        return 2
    print()
    if OK and SKIPS:
        print(f"✅ ПИСЬМА СОСЕДЕЙ ДВУХ УСТРОЙСТВ — ПРИНЯТО — пройдено {CASES}, не проверено {len(SKIPS)}; код 2")
        print(f"⚪ не проверено {len(SKIPS)}: {' · '.join(SKIPS)}")
        mezo_stand.accepted_with_skips()
        return 2
    print(f"{'✅' if OK else '🔴'} ПИСЬМА СОСЕДЕЙ ДВУХ УСТРОЙСТВ — {'ПРИНЯТО' if OK else 'НЕ ПРИНЯТО'} — случаев {CASES}")
    return 0 if OK else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
