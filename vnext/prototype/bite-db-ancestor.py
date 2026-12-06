# -*- coding: utf-8 -*-
r"""
bite-db-ancestor.py — приёмка карточки #799: файл базы у каталога-предка — своя база инструмента или посторонняя.

ЗАЧЕМ. 17.11.2026 копия базы стенда, положенная командой cp в корень временной папки системы, семь часов была
«корнем мезосинка» для копий инструментов в стендах всех ролей: корень временной папки — общий предок стендов,
и инструмент из стенда без своей базы, поднимаясь по каталогам вверх, находил этот файл. По содержимому он от
своей базы не отличался ничем. Теперь своя база узнаётся по МЕСТУ инструмента: он лежит рядом с ней или под её
каталогом scripts (mezo_paths.db_owns_script; та же мерка — mezo_wall._db_owns_script). Файл выше — посторонний:
поиск его пропускает и называет в отказе. Проверка общего прогона guard-stray-db.py называет такой файл у корня
временной папки сразу.

ИСПЫТУЕМЫЕ КАТАЛОГИ — два, потому что mezo_paths.py и mezo_wall.py лежат в пакете двумя побайтно равными копиями,
и вторая едет во второй каталог установки:
  · каталог scripts — MEZO_SCRIPTS_ROOT, если он назван (общий прогон приёмок по копии); иначе каталог
    инструментов этой раскладки: <пакет>/scripts рядом с vnext/prototype или <контейнер>/.mezosync/scripts
    рядом с vnext-tools;
  · его двойник — <пакет>/vnext/prototype рядом с этим каталогом scripts; нет такого — каталог этой приёмки.
Живой контур и его база не ищутся и не открываются: испытуемые файлы копируются в стенд.

Мир опыта (свой на каждый испытуемый каталог, всё в одном стенде mezo_stand):
    <мир>/anc/mezosync.db .................. посторонний файл: настоящая база, не пустая
    <мир>/anc/s1/scripts/ .................. проба без своей базы                         — случай ①
    <мир>/anc/s2/mezosync.db + scripts/ .... своя база стенда                             — случай ②
    <мир>/anc/s3/mezosync.db + scripts/migrations/                                       — случай ③, первая проба
    <мир>/anc/s4/mezosync.db + проба рядом                                               — случай ③, вторая проба
    <мир>/anc/s5/scripts/ .................. проба поиска службы (mezo_wall.locate)       — случай ④
Проба — маленький файл рядом с копией mezo_paths.py (у пробы службы — ещё mezo_wall.py: из соседей ему нужен только
mezo_paths, его зовёт locate). Печатает найденный корень или отказ. Дочерние запуски — python -X utf8, в среде нет
MEZO_CONTAINER, MEZO_TEMPLATE, MEZO_SCRIPTS_ROOT.

Случаи (①–④ — на копиях из ОБОИХ испытуемых каталогов, каталог назван в строке случая):
  ① посторонний непустой mezosync.db у предка, своей базы нет → отказ (код не 0); в выводе «посторонний файл»,
     его путь, размер в байтах и час изменения UTC; каталог предка корнем не назван
  ② то же, но у стенда своя база → корень — каталог стенда
  ③ контроли законных раскладок: проба в scripts/migrations → корень — каталог стенда; проба рядом с базой →
     корень — её каталог
  ④ mezo_wall.locate в стенде без службы при постороннем файле у предка → отказ не называет каталог постороннего
     файла контуром (нет «служба сюда не установлена» с путём <предок>/wall) и доходит до общего «службу не нашёл»
  ⑤ guard-stray-db.py --root <подставной каталог>: непустой файл (прямо в корне и в .mezosync) → код 1 и строка
     с путём, размером в байтах и часом UTC; файл нулевой длины → код 0; файла нет → код 0; каталога нет → код 2.
     На настоящей временной папке случай не строится
  ⑥ НАРОЧНЫЕ ПОЛОМКИ — на копиях из каталога scripts в стенде, исходники не тронуты; замена текста делается,
     только если место найдено ровно одно:
     (а) тело db_owns_script в копии mezo_paths.py — «return True»: сценарий ① даёт прежнее поведение (корень —
         каталог постороннего файла), сценарии ② и ③ — прежние ответы. Поломка роняет ровно ①
     (б) то же для _db_owns_script в копии mezo_wall.py: ④ проваливается — предок снова назван контуром
         («служба сюда не установлена» с путём <предок>/wall)
     (в) копия guard-stray-db.py, которая не заносит найденный файл в находки, отвечает «чисто»: ⑤ проваливается
  ⑦ копии равны: mezo_paths.py и mezo_wall.py в каталоге scripts и в его двойнике — сперва каждый файл
     удостоверен существующим (нет — провал словами «файла нет»), затем сличено содержимое; концы строк не в счёт,
     как у vnext/tools/guard-pack-pairs.py в рабочем дереве

⚖️ Границы. Вид <каталог>/.mezosync/mezosync.db у предков (container_root и вторая ветка mezo_wall.locate) здесь
не испытывается: правило карточки — только для файла прямо в каталоге-предке. Если у предков самого стенда
(временная папка и каталоги над ней) лежит база контура или файл путей, случаи ① и ④ отвечают «не проверено»
с тем, что нашлось, а не провалом: опыт тогда поставлен не на том мире.
КОДЫ: 0 — все случаи прошли · 1 — есть провал · 2 — опыт не поставлен (нет испытуемых файлов, место поломки найдено
не ровно один раз) или часть случаев не проверена.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402

PAIR = ("mezo_paths.py", "mezo_wall.py")                   # две копии в пакете: scripts/ и vnext/prototype/
GUARD = "guard-stray-db.py"                                # только в scripts/
DROP_ENV = ("MEZO_CONTAINER", "MEZO_TEMPLATE", "MEZO_SCRIPTS_ROOT", "PYTHONPATH")
STAMP = datetime(2026, 11, 17, 3, 4, tzinfo=timezone.utc)  # час изменения подставных файлов базы
STAMP_WORDS = "2026-11-17 03:04 UTC"
ROOT_MARK = "КОРЕНЬ="
OK = FAIL = SKIP = 0


def case(name, verdict, detail=""):
    """verdict: True — прошёл, False — провал, None — не проверен (опыт не поставлен)."""
    global OK, FAIL, SKIP
    print(("✅" if verdict is True else "⏭" if verdict is None else "🔴"), name)
    if detail:
        print(f"   {detail}")
    OK += verdict is True
    FAIL += verdict is False
    SKIP += verdict is None


def refuse(words):
    print(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: {words}")
    print("   Это отказ приёмки, а не её провал: код 2.")
    raise SystemExit(mezo_stand.finish(2))


def posix(path) -> str:
    return Path(path).resolve().as_posix()


def same_dir(printed, expected) -> bool:
    return printed is not None and os.path.normcase(printed) == os.path.normcase(posix(expected))


def label(d: Path) -> str:
    """Имя испытуемого каталога для строки случая: scripts · vnext/prototype · .mezosync/scripts · vnext-tools."""
    return f"{d.parent.name}/{d.name}" if d.parent.name in (".mezosync", "vnext") else d.name


def tested_dirs():
    """(каталог scripts, его двойник, как найден каталог scripts)."""
    named = os.environ.get("MEZO_SCRIPTS_ROOT")
    if named:
        places = [(Path(named), "копия, названная MEZO_SCRIPTS_ROOT")]
    else:
        places = ([(HERE.parent.parent / "scripts", "каталог scripts пакета")] if HERE.parent.name == "vnext" else [])
        places.append((HERE.parent / ".mezosync" / "scripts", "каталог инструментов контура"))
    need = (*PAIR, GUARD)
    scripts = next(((d.resolve(), what) for d, what in places if all((d / n).is_file() for n in need)), None)
    if scripts is None:
        refuse("испытуемых файлов нет вместе ни в одном месте: " + " · ".join(p.as_posix() for p, _ in places)
               + f" (нужны {', '.join(need)})")
    twin = scripts[0].parent / "vnext" / "prototype"
    return scripts[0], (twin if twin.is_dir() else HERE), scripts[1]


SCRIPTS, TWIN, FOUND_AS = tested_dirs()
STAND = mezo_stand.new("bite-db-ancestor-")


def text_of(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def make_db(path: Path) -> Path:
    """Настоящая база SQLite, не пустая, с известным часом изменения."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    try:
        con.execute("CREATE TABLE IF NOT EXISTS probe (note TEXT)")
        con.execute("INSERT INTO probe VALUES ('копия базы для приёмки карточки #799')")
        con.commit()
    finally:
        con.close()
    ts = STAMP.timestamp()
    os.utime(path, (ts, ts))
    return path


PROBE_ROOT = ("import mezo_paths\n"
              f"print('{ROOT_MARK}' + mezo_paths.mezo_root(__file__).as_posix())\n")
PROBE_WALL = ("import mezo_wall\n"
              "try:\n"
              "    print('СЛУЖБА=' + mezo_wall.locate(__file__).as_posix())\n"
              "except mezo_wall.WallError as e:\n"
              "    print('ОТКАЗ: ' + str(e))\n"
              "    raise SystemExit(1)\n")


def build_world(base: Path, paths_text: str, wall_text: str) -> dict:
    """Мир опыта под base; paths_text и wall_text — тексты копий mezo_paths.py и mezo_wall.py."""
    anc = base / "anc"
    make_db(anc / "mezosync.db")

    def place(d: Path, probe: str, with_wall=False) -> Path:
        d.mkdir(parents=True, exist_ok=True)
        (d / "mezo_paths.py").write_bytes(paths_text.encode("utf-8"))
        if with_wall:
            (d / "mezo_wall.py").write_bytes(wall_text.encode("utf-8"))
        p = d / "probe.py"
        p.write_bytes(probe.encode("utf-8"))
        return p

    world = {"anc": anc,
             "s1": place(anc / "s1" / "scripts", PROBE_ROOT),
             "s2": place(anc / "s2" / "scripts", PROBE_ROOT),
             "s3": place(anc / "s3" / "scripts" / "migrations", PROBE_ROOT),
             "s4": place(anc / "s4", PROBE_ROOT),
             "s5": place(anc / "s5" / "scripts", PROBE_WALL, with_wall=True)}
    for s in ("s2", "s3", "s4"):
        make_db(anc / s / "mezosync.db")
    return world


def run(script, *args):
    """Дочерний запуск: среда стенда, из неё убраны переменные, ведущие к контуру или копии."""
    env = mezo_stand.stand_env(STAND, PYTHONIOENCODING="utf-8")
    for name in DROP_ENV:
        env.pop(name, None)
    p = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, cwd=str(STAND), timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def root_of(out: str):
    return next((line[len(ROOT_MARK):].strip() for line in out.splitlines() if line.startswith(ROOT_MARK)), None)


def first_line(out: str) -> str:
    return next((line.strip() for line in out.splitlines() if line.strip()), "вывод пуст")[:200]


# ── суд над миром: одни и те же функции для исправных копий и для нарочных поломок ─────────────────

def judge1(w):
    """(вердикт, слова, найденный корень). Вердикт None — у предков стенда нашёлся иной корень."""
    rc, out = run(w["s1"])
    f = w["anc"] / "mezosync.db"
    note = f"посторонний файл {posix(f)} ({f.stat().st_size} байт, изменён {STAMP_WORDS})"
    root = root_of(out)
    if rc == 0 and root is not None and not same_dir(root, w["anc"]):
        return None, f"у предков стенда нашёлся иной корень: {root} — опыт не на том мире", root
    ok = rc != 0 and root is None and note in out
    return ok, (f"код {rc}; строка о постороннем файле с размером и часом UTC — {'есть' if note in out else 'НЕТ'}; "
                + (f"корнем назван {root}" if root else "корень не назван")
                + ("" if ok else f"; первая строка: {first_line(out)}")), root


def roots_234(w):
    """Корни сценариев ②, ③ (две пробы) — как их напечатали пробы."""
    return {k: root_of(run(w[k])[1]) for k in ("s2", "s3", "s4")}


def judge23(w, roots):
    anc = w["anc"]
    ok2 = same_dir(roots["s2"], anc / "s2")
    ok3 = same_dir(roots["s3"], anc / "s3") and same_dir(roots["s4"], anc / "s4")
    return ok2, ok3


def judge4(w):
    """(вердикт, слова, назван ли предок контуром). Вердикт None — отказ не тот и не другой."""
    rc, out = run(w["s5"])
    wall_dir = posix(w["anc"]) + "/wall"
    named = f"{wall_dir}/" in out or out.rstrip().endswith(wall_dir)
    general = "службу не нашёл" in out
    if not general and not named:
        return None, f"код {rc}; ни общего отказа, ни имени предка — у предков стенда, видимо, есть иной признак: " \
                     f"{first_line(out)}", named
    ok = rc != 0 and general and not named
    return ok, (f"код {rc}; общий отказ «службу не нашёл» — {'есть' if general else 'НЕТ'}; каталог предка "
                f"{'НАЗВАН контуром' if named else 'контуром не назван'}"
                + ("" if ok else f"; первая строка: {first_line(out)}")), named


# ── ⑤ подставные корни для guard-stray-db.py: строятся один раз, судятся исправной копией и поломкой ──

ROOTS5 = STAND / "stray"
FULL5 = make_db(ROOTS5 / "full" / "mezosync.db")
DOT5 = make_db(ROOTS5 / "dot" / ".mezosync" / "mezosync.db")
(ROOTS5 / "empty").mkdir(parents=True)
EMPTY5 = ROOTS5 / "empty" / "mezosync.db"
EMPTY5.write_bytes(b"")
NONE5 = ROOTS5 / "none"
NONE5.mkdir()
GONE5 = ROOTS5 / "gone"                                    # не создаётся: каталога нет


def judge5(guard: Path):
    parts, ok = [], True
    for f, root in ((FULL5, FULL5.parent), (DOT5, DOT5.parent.parent)):
        rc, out = run(guard, "--root", str(root), "--db", str(FULL5))
        line = f"⚠️ посторонний файл базы {posix(f)} · {f.stat().st_size} байт · изменён {STAMP_WORDS}"
        good = rc == 1 and line in out
        ok &= good
        where = "в корне" if f is FULL5 else "в .mezosync"
        parts.append(f"непустой {where}: код {rc}, строка с путём, размером и часом {'есть' if line in out else 'НЕТ'}")
    for root, what in ((EMPTY5.parent, "файл 0 байт"), (NONE5, "файла нет")):
        rc, out = run(guard, "--root", str(root))
        good = rc == 0 and "чисто" in out and posix(root) in out
        ok &= good
        parts.append(f"{what}: код {rc}" + ("" if good else f" ({first_line(out)})"))
    rc, out = run(guard, "--root", str(GONE5))
    good = rc == 2
    ok &= good
    parts.append(f"каталога нет: код {rc}" + ("" if good else f" ({first_line(out)})"))
    return ok, " · ".join(parts)


# ── нарочные поломки: место замены обязано найтись ровно одно ────────────────────────────────────

def broken(text: str, func: str, anchor: str, replacement: str, what: str) -> str:
    start = text.find(f"def {func}(")
    end = text.find("\ndef ", start + 1) if start != -1 else -1
    count = text.count(anchor)
    inside = start != -1 and start < text.find(anchor) < (end if end != -1 else len(text))
    if count != 1 or not inside:
        refuse(f"место нарочной поломки {what} найдено {count} раз"
               + ("" if inside or count != 1 else f", и оно не в теле {func}")
               + f" (нужно ровно одно в теле {func}) — поломка била бы мимо")
    return text.replace(anchor, replacement, 1)


ANCHOR_A = ("    try:\n"
            "        rel = Path(script_dir).resolve().relative_to(Path(root).resolve())\n"
            "    except (ValueError, OSError):\n"
            "        return False\n"
            "    return not rel.parts or rel.parts[0] == TOOLS_DIR_NAME\n")
ANCHOR_B = ("    try:\n"
            "        rel = script_dir.relative_to(root)\n"
            "    except ValueError:\n"
            "        return False\n"
            "    return not rel.parts or rel.parts[0] == \"scripts\"\n")
ANCHOR_C = "        found.append((f, fst.st_size, _utc(fst.st_mtime)))\n"

paths_good = text_of(SCRIPTS / "mezo_paths.py")
wall_good = text_of(SCRIPTS / "mezo_wall.py")
guard_good = text_of(SCRIPTS / GUARD)
paths_bad = broken(paths_good, "db_owns_script", ANCHOR_A,
                   "    return True  # нарочная поломка (а): любая база у предка — «своя»\n", "(а) в mezo_paths.py")
wall_bad = broken(wall_good, "_db_owns_script", ANCHOR_B,
                  "    return True  # нарочная поломка (б): любая база у предка — «своя»\n", "(б) в mezo_wall.py")
guard_bad = broken(guard_good, "find_stray", ANCHOR_C,
                   "        pass  # нарочная поломка (в): найденный файл в находки не идёт\n", "(в) в guard-stray-db.py")

print(f"испытуемые каталоги: {SCRIPTS.as_posix()} ({FOUND_AS}) и его двойник {TWIN.as_posix()}")

# ── ①–④ на копиях из обоих каталогов ─────────────────────────────────────────────────────────────
GOOD = {}                                                  # каталог → (вердикты, корни ②③) — опора для поломок
for index, source in enumerate((SCRIPTS, TWIN)):
    tag = f"[{label(source)}]"
    missing = [n for n in PAIR if not (source / n).is_file()]
    if missing:
        for name in ("①", "②", "③", "④"):
            case(f"{name} {tag} не поставлен", None, f"файла нет: {', '.join(missing)} в {source.as_posix()}")
        continue
    world = build_world(STAND / f"world-{index}", text_of(source / "mezo_paths.py"), text_of(source / "mezo_wall.py"))
    v1, words1, _root1 = judge1(world)
    case(f"① {tag} посторонний файл у предка, своей базы нет: отказ, файл назван с размером и часом UTC, "
         "предок корнем не назван", v1, words1)
    roots = roots_234(world)
    v2, v3 = judge23(world, roots)
    case(f"② {tag} у стенда своя база: корень — каталог стенда, посторонний файл у предка не мешает", v2,
         f"корень {roots['s2']}")
    case(f"③ {tag} законные раскладки: проба в scripts/migrations — корень найден; проба рядом с базой — "
         "корень её каталог", v3, f"migrations → {roots['s3']} · рядом с базой → {roots['s4']}")
    v4, words4, _named4 = judge4(world)
    case(f"④ {tag} поиск службы: посторонний файл у предка контуром не назван, отказ — общий «службу не нашёл»",
         v4, words4)
    GOOD[source] = ((v1, v2, v3, v4), roots, world["anc"])

# ── ⑤ проверка общего прогона ─────────────────────────────────────────────────────────────────────
guard_copy = STAND / "guard-good" / GUARD
guard_copy.parent.mkdir()
guard_copy.write_bytes(guard_good.encode("utf-8"))
v5, words5 = judge5(guard_copy)
case("⑤ guard-stray-db.py --root: непустой файл (в корне и в .mezosync) — код 1 с путём, размером и часом UTC; "
     "пустой и отсутствующий — код 0; нет каталога — код 2", v5, words5)

# ── ⑥ нарочные поломки на копиях из каталога scripts ─────────────────────────────────────────────
(g1, g2, g3, g4), good_roots, good_anc = GOOD.get(SCRIPTS, ((None,) * 4, {}, None))


def from_anc(root, anc):
    """Корень относительно каталога-предка своего мира: миры разные, ответы сличаются по месту в мире."""
    if root is None or anc is None:
        return None
    try:
        return Path(root).relative_to(Path(posix(anc))).as_posix()
    except ValueError:
        return f"вне мира: {root}"


wa = build_world(STAND / "break-a", paths_bad, wall_good)
b1, _words_b1, root_b1 = judge1(wa)
roots_a = roots_234(wa)
b2, b3 = judge23(wa, roots_a)
same_23 = bool(good_roots) and all(from_anc(good_roots[k], good_anc) is not None
                                   and from_anc(roots_a[k], wa["anc"]) == from_anc(good_roots[k], good_anc)
                                   for k in ("s2", "s3", "s4"))
if g1 is None:
    case("⑥а НАРОЧНАЯ ПОЛОМКА «любая база у предка своя» (mezo_paths): ① проваливается с прежним поведением, "
         "② и ③ — прежние ответы", None, "случай ① на исправной копии не проверен — сличать не с чем")
else:
    old = same_dir(root_b1, wa["anc"])
    case("⑥а НАРОЧНАЯ ПОЛОМКА «любая база у предка своя» (mezo_paths): ① проваливается с прежним поведением, "
         "② и ③ — прежние ответы", b1 is False and old and b2 and b3 and same_23,
         f"①: корень {root_b1} ({'прежнее поведение — корень у постороннего файла' if old else 'НЕ прежнее поведение'})"
         " · ② и ③: " + ("прежние ответы (" if (b2 and b3 and same_23) else "ответы ИЗМЕНИЛИСЬ (")
         + ", ".join(f"{k} → {from_anc(roots_a[k], wa['anc'])}" for k in ("s2", "s3", "s4")) + ")")

wb = build_world(STAND / "break-b", paths_good, wall_bad)
b4, words_b4, named_b4 = judge4(wb)
if g4 is None:
    case("⑥б НАРОЧНАЯ ПОЛОМКА «любая база у предка своя» (mezo_wall): ④ проваливается", None,
         "случай ④ на исправной копии не проверен — сличать не с чем")
else:
    case("⑥б НАРОЧНАЯ ПОЛОМКА «любая база у предка своя» (mezo_wall): ④ проваливается — предок снова назван "
         "контуром", b4 is False and named_b4, f"на копии с поломкой: {words_b4}")

guard_broken = STAND / "guard-broken" / GUARD
guard_broken.parent.mkdir()
guard_broken.write_bytes(guard_bad.encode("utf-8"))
b5, words_b5 = judge5(guard_broken)
case("⑥в НАРОЧНАЯ ПОЛОМКА «всегда чисто» (guard-stray-db): ⑤ проваливается", v5 is True and b5 is False,
     f"на копии с поломкой: {words_b5}")

# ── ⑦ две копии в пакете равны ───────────────────────────────────────────────────────────────────
pairs = [(SCRIPTS / n, TWIN / n) for n in PAIR]
absent = [p for pair in pairs for p in pair if not p.is_file()]
for a, b in pairs:                                         # сперва — есть ли оба файла пары
    print(f"   {a.name}: {a.as_posix()} — {'есть' if a.is_file() else 'файла нет'} · "
          f"{b.as_posix()} — {'есть' if b.is_file() else 'файла нет'}")
if TWIN == SCRIPTS:
    case("⑦ копии в scripts и в двойнике равны", None, "двойник совпал с каталогом scripts — сличать не с чем")
elif absent:
    case("⑦ копии в scripts и в двойнике равны", False, "файла нет: " + " · ".join(p.as_posix() for p in absent))
else:
    differ = [a.name for a, b in pairs if text_of(a) != text_of(b)]
    case("⑦ копии в scripts и в двойнике равны (концы строк не в счёт)", not differ,
         "обе пары совпали" if not differ else "различаются: " + ", ".join(differ))

print(f"\nИТОГ: {OK}/{OK + FAIL + SKIP}"
      + ("" if not (FAIL or SKIP) else
         " — 🔴 ВЫБОР БАЗЫ У КАТАЛОГА-ПРЕДКА НЕ ПРИНЯТ" if FAIL else f" — ⏭ НЕ ПРОВЕРЕНО {SKIP}"))
raise SystemExit(mezo_stand.finish(mezo_stand.exit_code3(FAIL, SKIP)))
