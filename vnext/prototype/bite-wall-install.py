# -*- coding: utf-8 -*-
r"""ПРИЁМКА УСТАНОВКИ СЛУЖБЫ В КОНТУР (шаг 7б).

ЧТО СТЕРЕЖЁТ. Тонкие клиенты (set-rule.py, owner-word.py) без службы не работают, поэтому каждый путь, которым
файлы попадают в контур, обязан поставить и службу: сборщик контура (init-group.py), установщик обновлений
(update-tools.py --apply) и копирование инструмента на стенд (mezo_stand.copy_tool). Приёмка судит КОНТУР,
который получает потребитель, а не файлы в пакете.

СЛУЧАИ
  ① свежий контур: служба стоит (current.txt, цела сборка, meta.wall_digest равен отпечатку исходников),
     set-rule.py --list отвечает, owner-word.py — если сборщик его ставит;
  ② план обновления на том же источнике называет службу «стоит» и выходит кодом 0;
  ③ переход (файлы поставил прежний установщик — каталог wall переименован, ключа в meta нет): клиент отвечает
     кодом 69 с подсказкой, проверка наличия службы проваливается словами о службе, update-tools.py --apply
     при нуле забираемых файлов ставит службу и пишет meta, после этого клиент работает и проверка проходит;
  ④ нет dotnet и нет готовой сборки в источнике: план печатает отказ и выходит кодом 1; --apply отказывает,
     файлы каталога скриптов не тронуты, current.txt не появился;
  ⑤ verify-install.py на свежем контуре проходит; после порчи файла сборки проваливается и называет файл;
  ⑥ copy_tool: скопированный на стенд set-rule.py работает (wall-origin.txt — две строки), тот же каталог,
     скопированный в другое место вместе с wall-origin.txt, отказывает кодом 69; инструменту без службы файл
     адреса не пишется;
  ⑦ второй каталог (vnext-tools, ключ prototype_install_dir): прежний owner-word.py без службы и mezo_paths.py;
     после record-only и ОДНОГО update-tools.py --apply во втором каталоге есть mezo_wall.py, owner-word.py стал
     клиентом, owner-word.py list отвечает кодом 0;
  ⑧ служба поставлена, но wall-origin.txt рядом со скриптами ведёт на другую копию сборки: проверка наличия
     службы проваливается словами «найдут другую»; без этого файла — проходит.

  ⑨ источник назван полным commit через --rev (git archive из локальной папки-репозитория), службы в контуре нет:
     update-tools.py --apply собирает её, и описание сборки (wall-build.json) называет РОВНО этот commit;
  ⑩ источник — папка как есть, без --rev: установка проходит, commit в описании сборки НЕ назван (рабочая копия
     может отличаться от HEAD, называть его значило бы назвать неправду);
  ⑪ в источнике, названном полным commit, лежит готовая сборка БЕЗ commit: план её не обещает (называет dotnet
     SDK), установка её не берёт, собирает из исходников и называет в описании названный commit. План и
     установка судят готовую сборку одним условием;
  ⑫ каталог временных файлов длиной 215 знаков (файл базы самопроверки выходит длиннее 260): самопроверка
     службы сходится там же, где базу открывает Python. Мерка — сам Python: если на машине он базу по такому
     пути не открывает (длинные пути выключены), случай отвечает «не измерено», а не «прошёл»;
  ⑬ среда «без dotnet», которой случай ④ изображает машину без dotnet: в каталоге PATH, где лежат и dotnet, и
     другая программа (на Linux это /usr/bin: там и dotnet, и git), пропадает только dotnet, сосед находится.

  КАТАЛОГ ГОТОВЫХ СБОРОК ИЗ ПЕРЕМЕННОЙ MEZO_WALL_READY_BUILD (⑭–⑲). Каждая сторона случая — отдельный прогон
  «mezo_wall.py build» на источнике без готовой сборки в дереве (pack-b) со своим каталогом готовых сборок
  (свой каталог из tempfile) и своим каталогом установки. Вместо dotnet в PATH стоит подставная программа:
  вызовы она записывает в файл, на «--list-sdks» называет SDK 10, а «build» проваливает кодом 7. Поэтому у
  прогона три различимых исхода: взята готовая (код 0, вызовов dotnet нет) · не подошла (строка с причиной,
  потом начатая и проваленная сборка) · не смотрелась (о переменной ни слова, потом сборка). Образец готовой
  сборки — настоящая сборка службы (готовая из pack-a или поставленная в контур c7) с commit X в описании и
  лишним файлом zz-ready-note.txt, названным в описании: его порча службу не роняет, а сверку проваливает.
  ⑭ переменная названа, сборка годна, commit X назван установке — взята копией; строка журнала называет
     переменную и каталог, dotnet не вызван, описание поставленной сборки называет X, каталог готовых сборок
     не тронут (ни один файл не изменён, не добавлен и не переписан);
  ⑮ переменной нет / в ней одни пробелы — каталог не смотрится и не называется, хотя он и есть текущий
     каталог прогона, и в нём лежит годная сборка;
  ⑯ отпечаток не тот: в описании сборки другой отпечаток / каталога с этим отпечатком нет (есть другой) —
     не подошла, причина названа, дальше сборка;
  ⑰ каталог повреждён: файл описания изменён / пропал — не подошла, причина называет файл;
  ⑱ commit не тот: сборка с X, установке назван Y — не подошла, названы оба;
  ⑲ commit не назван — взята; затем каталог готовых сборок убирается (mezo_stand.remove_tree), а поставленная
     сборка проходит «mezo_wall.py check»: взята копией, а не ссылкой.

  АДРЕС ИСХОДНИКА (⑳–㉕). ⑳ и ㉑ спрашивают contour_info у настоящих сборок из ⑨ и ⑪ — новых сборок не делают. ㉒–㉔ —
  прогон «mezo_wall.py build --commit» с тем же подставным dotnet: он откладывает файлы, которые установка кладёт рядом
  с копией исходников, и видно, что сборке передано. ㉕ зовёт fetch() из update-tools.py без установки.
  ⑳ у источника есть origin с логином и паролем: служба из ⑨ называет адрес, а логина и пароля в ответе нет;
  ㉑ у источника нет origin: служба из ⑪ называет commit и говорит «адрес origin неизвестен»;
  ㉒ HEAD каталога исходников равен названному commit: сборке переданы commit и origin, уже без логина и пароля;
  ㉓ исходники лежат внутри ЧУЖОГО репозитория (HEAD другой): commit передан, адреса чужого репозитория нет;
  ㉔ исходники без git, адрес лежит рядом с ними файлом, в среде — GIT_DIR чужого репозитория: передан адрес из файла
     без логина и пароля, а GIT_DIR до сборки не доходит;
  ㉕ папка с --rev: рядом с распакованными исходниками службы лежит origin папки, на диске без логина и пароля; у папки
     без origin адреса нет.

НАРОЧНЫЕ ПОЛОМКИ (приёмка сама делает копию с правкой и показывает, что случай проваливается):
  (a) установка не пишет current.txt (копия mezo_wall.py) → ① проваливается;
  (b) update-tools.py, который при ошибке установки службы всё равно копирует файлы (копия) → ④ проваливается;
  (c) update-tools.py, который судит, нужен ли второму каталогу mezo_wall.py, по установленным файлам, а не по
      источнику (копия) → ⑦ проваливается: модуль приезжает на запуск позже клиента;
  (d) guard-wall.py без сличения пути клиента (копия: вызов client_sees заменён на pass) → ⑧ проваливается;
  (e) update-tools.py, который зовёт установку службы с commit=None, а не с полным commit выпуска (копия) → ⑨
      проваливается, ⑩ остаётся целым;
  (f) update-tools.py, чей план не сверяет commit готовой сборки (копия) → ⑪ проваливается: план обещает
      готовую сборку, а установка её не берёт. Заодно это контроль самого случая ⑪: будь готовая сборка в
      источнике не цела, сломанный план тоже назвал бы dotnet SDK, и поломка осталась бы непойманной;
  (g) служба, собранная без объявления длинных путей (копия исходников без строки ApplicationManifest в
      GordiWall.csproj) → ⑫ проваливается, а в коротком каталоге та же сборка цела. Только на Windows: вне её
      объявление процесса не действует, и поломка называется «не измерена»;
  (h) среда «без dotnet» строится прежним способом — каталог PATH с dotnet выкидывается целиком → ⑬
      проваливается: сосед потерян. Так в первом прогоне CI на Linux из PATH пропал git, и случай ④ провалился
      не по своему предмету.
  Поломки (i)–(r) — копия mezo_wall.py с одной правкой (реестр READY_BREAKS); каждая обязана провалить РОВНО
  названные случаи из ⑭–⑲. У каждой границы — поломка на каждую сторону:
  (i) переменная не читается ............................. ⑭ ⑯ ⑰ ⑱ ⑲ (сторона «названа»);
  (j) пустая переменная не отсекается — это текущий каталог .. ⑮ (сторона «нет»);
  (k) отпечаток не сверяется ............................... ⑯;   (l) годный отпечаток отвергается .... ⑭ ⑰ ⑱ ⑲;
  (m) файлы не сверяются ................................... ⑰;   (n) целый файл считается изменённым .. ⑭ ⑰ ⑱ ⑲;
  (o) commit не сверяется .................................. ⑱;   (p) commit сверяется и когда не назван . ⑲;
  (q) названный и равный commit отвергается ................ ⑭;
  (r) ссылка на каталог вместо копии ....................... ⑭ ⑲ (каталог готовых сборок переписан, а без него
      поставленная сборка не живёт). Где ссылку на каталог не сделать, поломка называется «не измерена».
  Поломки адреса, каждая проваливает РОВНО названные случаи из ㉒–㉕:
  (s) установка снова не передаёт сборке адрес .............. ㉒ ㉔;
  (t) HEAD каталога исходников с commit не сверяется ......... ㉓ ㉔ (назван чужой адрес, а файл рядом не читается);
  (u) update-tools.py не кладёт адрес рядом с распаковкой .... ㉕;
  (v) установка не убирает из адреса логин и пароль .......... ㉒ ㉔;
  (w) update-tools.py пишет логин и пароль на диск ........... ㉕;
  (x) GIT_DIR остаётся в среде сборки ........................ ㉔.

ГРАНИЦА. Пакет копируется ЦЕЛИКОМ с диска (не по git ls-files): правки рабочего дерева, ещё не закоммиченные, тоже
испытываются. Служба собирается только там, где готовой сборки нет или она не годится: в случаях ⑨–⑪ и поломках
(e), (f), (g) — из исходников (нужен dotnet SDK); в прежних случаях берётся готовая. В случаях ⑭–⑲, ㉒–㉕ и поломках
(i)–(x) настоящей сборки нет вовсе: там, где готовая не взята, сборку начинает подставной dotnet.
Живого контура приёмка не касается: всё во временном каталоге стенда.

    python vnext/prototype/bite-wall-install.py
"""
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

PACK = HERE.parent.parent
if not (PACK / "scripts" / "init-group.py").exists() or not (PACK / "scripts" / "mezo_wall.py").exists():
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {PACK} нет scripts/init-group.py или scripts/mezo_wall.py — мерить нечем")
    sys.exit(mezo_stand.finish(2))

CASES = 0
FAILED = 0
CAUGHT = []          # (имя поломки, поймана ли своим случаем)


def case(title, verdict, detail):
    global CASES, FAILED
    CASES += 1
    FAILED += not verdict
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def run(args, env, cwd, timeout=600):
    """(код, весь вывод одной строкой). Вывод читается как UTF-8."""
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, env=env,
                          cwd=str(cwd), timeout=timeout, stdin=subprocess.DEVNULL)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def make_pack(dst: Path, with_build: bool) -> Path:
    """Плоская копия пакета с диска: без .git, bin/obj, __pycache__; wall-build — по желанию."""
    skip = ["__pycache__", "pack-rules.db", ".git", "bin", "obj"] + ([] if with_build else ["wall-build"])
    for name in ("rules", "schema", "scripts", "templates", "vnext"):
        if (PACK / name).is_dir():
            shutil.copytree(PACK / name, dst / name, ignore=shutil.ignore_patterns(*skip))
    return dst


def load_wall(pack: Path):
    spec = importlib.util.spec_from_file_location(f"mezo_wall_of_{abs(hash(str(pack)))}", pack / "scripts" / "mezo_wall.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def build_contour(pack: Path, root: Path, env):
    """init-group.py ИЗ pack в root/.mezosync (команда сборки — как в CI). Возвращает (код, вывод, каталог .mezosync)."""
    root.mkdir(parents=True, exist_ok=True)
    mez = root / ".mezosync"
    rc, out = run([pack / "scripts" / "init-group.py", "--name", "ci", "--path", mez, "--domain", "data-platform",
                   "--roles", "coord", "core", "stud", "taxo"], env, root)
    return rc, out, mez


def meta_get(mez: Path, key: str):
    try:
        con = sqlite3.connect(f"file:{mez / 'mezosync.db'}?mode=ro", uri=True)
        try:
            row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return None
    return row[0] if row else None


def contour_env(mez: Path):
    """Среда запуска инструментов ЭТОГО контура: MEZO_CONTAINER — его корень (иначе инструмент ищет базу не там)."""
    return mezo_stand.stand_env(mez.parent, PYTHONUTF8="1")


def judge_service_stands(pack: Path, mez: Path, env):
    """Случай ①: стоит ли служба в контуре и работает ли клиент. Возвращает (ли всё сошлось, подробности)."""
    env = contour_env(mez)
    wall = load_wall(pack)
    want = wall.source_digest(pack / "vnext" / "service")
    notes, good = [], True
    current = mez / "wall" / wall.CURRENT_NAME
    if not current.is_file():
        return False, f"нет {current.as_posix()}"
    name = current.read_text(encoding="utf-8").strip()
    notes.append(f"current.txt={name}")
    if name != want[:wall.DIGEST_SHORT]:
        good = False
        notes.append(f"ждали {want[:wall.DIGEST_SHORT]}")
    try:
        wall.verify_folder(mez / "wall" / name, want)
        notes.append("каталог цел")
    except wall.WallError as e:
        good = False
        notes.append(f"каталог не цел: {e}")
    got = meta_get(mez, "wall_digest")
    notes.append(f"meta.wall_digest {'равен' if got == want else 'НЕ равен'} отпечатку исходников")
    good &= got == want
    rc, out = run([mez / "scripts" / "set-rule.py", "--list"], env, mez)
    notes.append(f"set-rule --list: код {rc}, {len(out.splitlines())} строк")
    good &= rc == 0 and bool(out.strip())
    owner = mez / "scripts" / "owner-word.py"
    if owner.is_file():
        rc2, _ = run([owner, "list"], env, mez)
        notes.append(f"owner-word list: код {rc2}")
        good &= rc2 == 0
    else:
        notes.append("owner-word.py сборщик в контур НЕ ставит (его не зовёт ни один скрипт пакета по имени) — "
                     "пропущено")
    return good, "; ".join(notes)


def py_hashes(tools: Path) -> dict:
    return {p.relative_to(tools).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(tools.rglob("*.py")) if "__pycache__" not in p.parts}


DOTNET_NAMES = ("dotnet", "dotnet.exe", "dotnet.cmd")


def is_plain_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def link_file(src: Path, dst: Path) -> None:
    """Имя dst ведёт к файлу src: ссылка; где ссылку создать нельзя (Windows без права на ссылки) — жёсткая
    ссылка, а где нельзя и её — копия."""
    for make in (os.symlink, os.link, shutil.copy2):
        try:
            make(src, dst)
            return
        except OSError:
            continue
    raise OSError(f"не создать ни ссылку, ни копию: {dst}")


def env_without_dotnet(env, shadow_root: Path, shadow: bool = True):
    """Среда, в которой команды dotnet нет, а всё прочее из PATH на месте. Каталог PATH с dotnet заменяется
    теневым: в нём ссылки на все файлы каталога, кроме dotnet. Выкидывать каталог целиком нельзя: на Linux dotnet
    виден и как /usr/bin/dotnet, и вместе с /usr/bin из PATH уходит git — установщик падает на вызове git, а не
    отвечает отказом «службу поставить нечем» (так провалился случай ④ в первом прогоне CI на Linux).
    shadow=False — прежний способ, каталог выкидывается целиком; он оставлен только для поломки (h)."""
    keep = []
    for n, d in enumerate(env.get("PATH", "").split(os.pathsep)):
        if not d or not any((Path(d) / name).exists() for name in DOTNET_NAMES):
            keep.append(d)
            continue
        if not shadow:
            continue
        twin = Path(shadow_root) / f"path-{n}"
        twin.mkdir(parents=True, exist_ok=True)
        for item in sorted(Path(d).iterdir()):
            if item.name.lower() in DOTNET_NAMES or not is_plain_file(item):
                continue
            link_file(item, twin / item.name)
        keep.append(str(twin))
    return dict(env, PATH=os.pathsep.join(keep))


def last_line(text: str) -> str:
    """Последняя непустая строка вывода, не длиннее 200 знаков."""
    lines = [ln.strip() for ln in text.replace("\r", "").splitlines() if ln.strip()]
    return lines[-1][:200] if lines else "вывода нет"


def refused(rc: int, out: str) -> str:
    """Чем установщик объяснил отказ: без этой строки нехватка памяти на машине неотличима от дефекта."""
    if rc == 0:
        return ""
    line = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("⛔")), last_line(out))
    return f"; установщик сказал: «{line[:300]}»"


def case7(mez: Path, pack: Path, tool_name: str):
    """Случай ⑦ на контуре mez установщиком tool_name (лежит в mez/scripts): второй каталог vnext-tools с прежним
    owner-word.py без службы; один запуск --apply обязан привезти и mezo_wall.py, и нового клиента."""
    import json
    root = mez.parent
    second = root / "vnext-tools"
    second.mkdir(exist_ok=True)
    (second / "owner-word.py").write_text('print("прежний owner-word без службы")\n', encoding="utf-8", newline="\n")
    shutil.copy2(pack / "vnext" / "prototype" / "mezo_paths.py", second / "mezo_paths.py")
    paths_file = mez / "local" / "paths.json"
    paths_file.parent.mkdir(exist_ok=True)
    data = json.loads(paths_file.read_text(encoding="utf-8")) if paths_file.is_file() else {}
    data["prototype_install_dir"] = "vnext-tools"
    paths_file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    cenv = contour_env(mez)
    tool = mez / "scripts" / tool_name
    rc_rec, _ = run([tool, "--source", pack, "--record-only"], cenv, mez)
    rc_ap, out_ap = run([tool, "--source", pack, "--apply"], cenv, mez)
    owner = second / "owner-word.py"
    text = owner.read_text(encoding="utf-8")
    rc_ow, _ = run([owner, "list"], cenv, mez)
    took = next((ln.strip() for ln in out_ap.splitlines() if "Забрано файлов" in ln), "«Забрано файлов» нет")
    has_mod = (second / "mezo_wall.py").is_file()
    good = rc_rec == 0 and rc_ap == 0 and has_mod and "import mezo_wall" in text and rc_ow == 0
    return good, (f"record-only: код {rc_rec}; apply: код {rc_ap}, {took[:50]}; во втором каталоге mezo_wall.py "
                  f"{'есть' if has_mod else 'НЕТ'}, owner-word.py {'стал клиентом' if 'import mezo_wall' in text else 'остался прежним'}; "
                  f"owner-word list: код {rc_ow} (ждём 0)")


def case8(mez: Path, wall_mod, other_exe: Path, guard_name: str, check_removed: bool):
    """Случай ⑧ на контуре mez проверкой guard_name (лежит в mez/scripts): рядом со скриптами лежит wall-origin.txt,
    ведущий на ДРУГУЮ копию сборки. Проверка обязана провалиться словами «найдут другую»; после того как файл
    убран (переименован в сторону), проходит."""
    scripts = mez / "scripts"
    wall_mod.write_origin(scripts, other_exe)
    rc1, out1 = run([scripts / guard_name], contour_env(mez), mez)
    (scripts / "wall-origin.txt").rename(scripts / f"wall-origin.parked-for-{guard_name}.off")   # не удаляем
    good = rc1 == 1 and "найдут другую" in out1
    det = f"с чужим wall-origin.txt: код {rc1} (ждём 1), слова «найдут другую» {'есть' if 'найдут другую' in out1 else 'нет'}"
    if check_removed:
        rc2, _ = run([scripts / guard_name], contour_env(mez), mez)
        good = good and rc2 == 0
        det += f"; без него: код {rc2} (ждём 0)"
    return good, det


def case4(tools_script: Path, pack_b: Path, mez: Path, env):
    """Случай ④ на данном update-tools: возвращает (сошлось ли, подробности). Источник — pack_b без готовой сборки."""
    # теневые каталоги PATH кладутся рядом с контурами стенда (над корнем контура), а не внутрь контура
    shadow_root = mez.parent.parent / f"path-without-dotnet-{abs(hash(str(tools_script)))}"
    env4 = env_without_dotnet(contour_env(mez), shadow_root)
    wall = mez / "wall"
    parked = mez / f"wall-parked-{abs(hash(str(tools_script)))}"
    if wall.exists():
        wall.rename(parked)                  # имитация: службы в контуре нет
    tools = mez / "scripts"
    before = py_hashes(tools)
    rc_plan, out_plan = run([tools_script, "--source", pack_b], env4, mez)
    rc_apply, out_apply = run([tools_script, "--source", pack_b, "--apply"], env4, mez)
    after = py_hashes(tools)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    cur = (wall / "current.txt").exists()
    # Каталог со службой возвращается на место: ниже он нужен ⑥ и другим случаям. Пустой каталог wall, который
    # мог появиться при неудачной установке, переименовывается в сторону (удалять ничего нельзя).
    if parked.exists() and not cur:
        if wall.exists():
            wall.rename(mez / f"wall-empty-{parked.name}")
        parked.rename(wall)
    good = (rc_plan == 1 and "⛔ служба" in out_plan and rc_apply != 0 and not changed and not cur
            and "служба не поставлена" in out_apply)
    detail = (f"план: код {rc_plan} (ждём 1), «⛔ служба» {'есть' if '⛔ служба' in out_plan else 'нет'}; "
              f"--apply: код {rc_apply} (ждём ≠0), «служба не поставлена» "
              f"{'есть' if 'служба не поставлена' in out_apply else 'нет'}; изменённых файлов скриптов: "
              f"{len(changed)}{' ' + str(changed[:3]) if changed else ''}; current.txt "
              f"{'ПОЯВИЛСЯ' if cur else 'нет'}")
    # ждущих слов нет — значит, инструмент остановился не на отказе службы; его последняя строка называет, на чём
    if "⛔ служба" not in out_plan:
        detail += f"; последняя строка плана: «{last_line(out_plan)}»"
    if "служба не поставлена" not in out_apply:
        detail += f"; последняя строка --apply: «{last_line(out_apply)}»"
    return good, detail


def case13(base: Path, shadow: bool):
    """Случай ⑬ (shadow=True) и его поломка (h) (shadow=False): в одном каталоге PATH лежат dotnet и другая
    программа — так на Linux, где это /usr/bin. В среде «без dotnet» команда dotnet не находится, а сосед
    находится. Судится сама среда, которой случай ④ изображает машину без dotnet."""
    suffix = ".cmd" if os.name == "nt" else ""
    both = base / "bin-with-dotnet"
    both.mkdir(parents=True, exist_ok=True)
    for name in ("dotnet" + suffix, "mezo-neighbour" + suffix):
        stub = both / name
        stub.write_text("@exit /b 0\n" if os.name == "nt" else "#!/bin/sh\nexit 0\n", encoding="utf-8", newline="\n")
        stub.chmod(0o755)
    plain = base / "bin-plain"
    plain.mkdir(exist_ok=True)
    before = os.pathsep.join([str(both), str(plain)])
    after = env_without_dotnet({"PATH": before}, base / "shadow", shadow=shadow)["PATH"]
    seen = shutil.which("dotnet", path=before) is not None and shutil.which("mezo-neighbour", path=before) is not None
    dotnet_after = shutil.which("dotnet", path=after)
    neighbour_after = shutil.which("mezo-neighbour", path=after)
    good = seen and dotnet_after is None and neighbour_after is not None
    return good, (f"до: dotnet и сосед {'находятся' if seen else 'НЕ находятся — мерить нечем'}; в среде «без dotnet»: "
                  f"dotnet {'не находится' if dotnet_after is None else 'НАХОДИТСЯ'}, "
                  f"сосед {'находится' if neighbour_after else 'ПОТЕРЯН'}")


def git_repo_of(folder: Path, exact_bytes: bool = False, origin: str | None = None) -> str:
    """Сделать из папки репозиторий с одним коммитом и вернуть его полный commit (40 знаков).

    В коммит идёт ВСЁ, что лежит в папке, — и то, что прячет общий для машины перечень исключений: на машине
    разработчика он прятал *.exe и *.dll (готовая сборка службы уезжала в коммит без них), а правило
    «*.manifest» спрятало бы объявление процесса службы, и сборка из архива шла бы без него.
    exact_bytes — сверх того git archive обязан отдать файлы байт в байт: .gitattributes «* -text» запрещает
    архиву менять концы строк.
    origin — адрес, который репозиторий назовёт своим; сети он не требует."""
    def git(*args):
        done = subprocess.run(["git", "-c", "user.name=bite", "-c", "user.email=bite@example.invalid",
                               "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *map(str, args)],
                              cwd=str(folder), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode != 0:
            raise RuntimeError(f"git {args[0]} не удался: {(done.stderr or done.stdout).strip()[:300]}")
        return done.stdout.strip()
    git("init", "-q")
    if exact_bytes:
        (folder / ".gitattributes").write_text("* -text\n", encoding="utf-8", newline="\n")
    git("add", "-A", "-f")
    git("commit", "-q", "-m", "источник приёмки")
    if origin:
        git("remote", "add", "origin", origin)
    return git("rev-parse", "HEAD")


def stamp_commit(mez: Path):
    """(commit из описания действующей сборки службы в контуре, пояснение)."""
    import json
    try:
        name = (mez / "wall" / "current.txt").read_text(encoding="utf-8").strip()
        stamp = json.loads((mez / "wall" / name / "wall-build.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, f"описание сборки не прочиталось ({e.__class__.__name__})"
    return stamp.get("commit"), f"commit в описании сборки: {stamp.get('commit')!r}"


def park_wall(mez: Path) -> None:
    """Службы в контуре нет: каталог wall уходит в сторону (удалять ничего нельзя)."""
    wall = mez / "wall"
    if wall.exists():
        wall.rename(mez / f"wall-parked-{time.monotonic_ns()}")


def case9(tool_script: Path, mez: Path, source: Path, sha: str):
    """⑨: --rev <полный commit> → описание сборки называет ровно его."""
    park_wall(mez)
    rc, out = run([tool_script, "--source", source, "--rev", sha, "--apply"], contour_env(mez), mez)
    got, note = stamp_commit(mez)
    return rc == 0 and got == sha, f"--rev {sha[:12]}…: код {rc} (ждём 0); {note}; ждали {sha}{refused(rc, out)}"


def case10(tool_script: Path, mez: Path, source: Path):
    """⑩: папка как есть, без --rev → установка проходит, commit не назван."""
    park_wall(mez)
    rc, out = run([tool_script, "--source", source, "--apply"], contour_env(mez), mez)
    got, note = stamp_commit(mez)
    return rc == 0 and got is None and (mez / "wall" / "current.txt").is_file(), \
        f"папка как есть: код {rc} (ждём 0); {note} (ждём None){refused(rc, out)}"


PLAN_READY = "готовая сборка из источника"            # так план называет готовую сборку
TAKEN_READY = "беру готовую из дерева источника"      # так установка говорит, что взяла её


def case11(tool_script: Path, mez: Path, source: Path, sha: str):
    """⑪: готовая сборка источника без commit, источник назван полным commit → план её не обещает, установка
    не берёт, описание сборки называет названный commit."""
    park_wall(mez)
    env = contour_env(mez)
    _rc_plan, plan = run([tool_script, "--source", source, "--rev", sha], env, mez)
    line = next((s.strip() for s in plan.splitlines() if "служба: отпечаток" in s), "")
    rc, out = run([tool_script, "--source", source, "--rev", sha, "--apply"], env, mez)
    got, note = stamp_commit(mez)
    promised, taken = PLAN_READY in line, TAKEN_READY in out
    good = bool(line) and rc == 0 and not promised and not taken and got == sha
    return good, (f"строка плана: «{line or 'НЕ НАЙДЕНА'}» (готовую сборку "
                  f"{'ОБЕЩАЕТ' if promised else 'не обещает'}); установка: код {rc} (ждём 0), готовую сборку "
                  f"{'ВЗЯЛА' if taken else 'не брала'}; {note}; ждали {sha}{refused(rc, out)}")


DEEP_TEMP_LEN = 215       # длина каталога временных файлов в случае ⑫: файл базы самопроверки выходит длиннее 260 знаков
DEEP_SEGMENT = "seg-0123456789-abcdefghij"
SHORT_TEMP_MAX = 170      # каталог короче этого — «короткий»: база самопроверки в нём заведомо короче 260 знаков
NOT_MEASURED = []         # что на этой машине измерить было не на чем (называется в итоговой строке)


def deep_temp(base: Path) -> Path:
    """Каталог длиной не меньше DEEP_TEMP_LEN знаков внутри base (создаётся)."""
    path = base
    while len(str(path)) < DEEP_TEMP_LEN:
        path = path / DEEP_SEGMENT[:max(1, min(len(DEEP_SEGMENT), DEEP_TEMP_LEN - len(str(path)) - 1))]
    path.mkdir(parents=True, exist_ok=True)
    return path


def python_opens_deep(deep: Path):
    """Открывает ли Python базу по пути на 70 знаков длиннее каталога deep: (да или нет, пояснение).
    Это мерка случая ⑫: служба обязана открывать базу там же, где её открывали прежние скрипты."""
    db = deep / ("p" * 66 + ".db")
    try:
        con = sqlite3.connect(str(db))
        try:
            con.execute("CREATE TABLE t(x)")
            con.commit()
        finally:
            con.close()
    except (sqlite3.Error, OSError) as e:
        return False, f"Python базу по пути {len(str(db))} знаков НЕ открыл ({e.__class__.__name__})"
    return True, f"Python открыл базу по пути {len(str(db))} знаков"


def deep_self_check(pack: Path, exe: Path, temp_dir: Path, env):
    """Самопроверка сборки exe модулем mezo_wall из pack, когда каталог временных файлов — temp_dir.
    Возвращает (код, последняя строка вывода)."""
    code = ("import sys\nsys.path.insert(0, sys.argv[1])\nimport mezo_wall\n"
            "try:\n    mezo_wall.self_check(sys.argv[2])\nexcept mezo_wall.WallError as e:\n"
            "    print(e)\n    sys.exit(1)\nprint('самопроверка службы сошлась')\n")
    env_deep = dict(env, TEMP=str(temp_dir), TMP=str(temp_dir), TMPDIR=str(temp_dir))
    rc, out = run(["-c", code, pack / "scripts", exe], env_deep, pack)
    lines = out.strip().replace("\r", "").splitlines()
    return rc, (lines[-1][:220] if lines else "вывода нет")


# ═══ ⑭–⑲ КАТАЛОГ ГОТОВЫХ СБОРОК ИЗ ПЕРЕМЕННОЙ MEZO_WALL_READY_BUILD ═══
READY_ENV = "MEZO_WALL_READY_BUILD"
READY_TAKEN = f"беру готовую из каталога {READY_ENV}"     # так установка говорит, что взяла готовую
READY_COMMIT = "0123456789abcdef0123456789abcdef01234567"  # commit X в описании образцовой готовой сборки
OTHER_COMMIT = "fedcba9876543210fedcba9876543210fedcba98"  # commit Y, которого у готовой сборки нет
READY_NOTE = "zz-ready-note.txt"         # лишний файл, названный в описании: его порча службу не роняет
CALLS_ENV = "BITE_READY_DOTNET_CALLS"    # файл вызовов подставного dotnet; имя не MEZO_*: сборка их срезает
FAKE_BUILD_FAILED = "сборка не удалась (код 7)"
TAKEN, TAKEN_ALONE, REFUSED, SILENT = "взята", "взята и живёт без исходного каталога", "не подошла", "не смотрелась"

COMMIT_NOTE, URL_NOTE = "build-stamp.txt", "build-source-url.txt"    # их установка кладёт рядом с копией исходников

FAKE_DOTNET = (
    "import os, shutil, sys\n"
    f"calls = os.environ['{CALLS_ENV}']\n"
    "with open(calls, 'a', encoding='utf-8') as f:\n"
    "    f.write(' '.join(sys.argv[1:]) + '\\n')\n"
    "if sys.argv[1:2] == ['--list-sdks']:\n"
    "    print('10.0.100 [fake]')\n"
    "    sys.exit(0)\n"
    f"for note in ('{COMMIT_NOTE}', '{URL_NOTE}'):\n"
    "    if os.path.isfile(os.path.join('..', note)):\n"
    "        shutil.copyfile(os.path.join('..', note), calls + '.' + note)\n"
    "if 'GIT_DIR' in os.environ:\n"
    "    open(calls + '.GIT_DIR', 'w').close()\n"
    "sys.exit(7)\n"
)


def fake_dotnet_env(folder: Path, env) -> dict:
    """Среда, где первым в PATH стоит подставной dotnet (заводится в folder), а замер памяти перед сборкой выключен."""
    folder.mkdir(parents=True)
    body = folder / "fake_dotnet.py"
    body.write_text(FAKE_DOTNET, encoding="utf-8", newline="\n")
    if os.name == "nt":
        (folder / "dotnet.cmd").write_text(f'@"{sys.executable}" "{body}" %*\n', encoding="utf-8", newline="\n")
    else:
        script = folder / "dotnet"
        script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{body}" "$@"\n', encoding="utf-8", newline="\n")
        script.chmod(0o755)
    env = dict(env, PATH=str(folder) + os.pathsep + env.get("PATH", ""), PYTHONUTF8="1",
               MEZO_WALL_MIN_FREE_RAM_GB="0", MEZO_WALL_MIN_COMMIT_ROOM_GB="0")
    env.pop(READY_ENV, None)
    return env

# случай → (название, стороны); сторона — (раскладка каталога готовых сборок, переменная, commit установки,
# ожидаемый исход, слова в строке «не подошла»). Раскладка: good · wrong-digest · other-name · changed · missing.
# Переменная: root — каталог готовых сборок; None — переменной нет; blank — одни пробелы. Текущий каталог прогона —
# всегда каталог готовых сборок: так «пустое значение = текущий каталог» не прячется (поломка (j)).
READY_CASES = {
    "⑭": ("переменная названа, сборка годна, commit тот же — взята копией, dotnet не звался, каталог готовых сборок "
          "не тронут", [("good", "root", READY_COMMIT, TAKEN, [])]),
    "⑮": ("переменной нет или в ней одни пробелы — каталог не смотрится и не называется, хотя он текущий",
          [("good", None, READY_COMMIT, SILENT, []), ("good", "blank", READY_COMMIT, SILENT, [])]),
    "⑯": ("отпечаток не тот — не подошла с причиной, дальше сборка из исходников",
          [("wrong-digest", "root", READY_COMMIT, REFUSED, ["собрана из других исходников"]),
           ("other-name", "root", READY_COMMIT, REFUSED, ["нет каталога {name}", "0000000000000000"])]),
    "⑰": ("каталог повреждён — не подошла, причина называет файл",
          [("changed", "root", READY_COMMIT, REFUSED, [f"файл {READY_NOTE} изменён"]),
           ("missing", "root", READY_COMMIT, REFUSED, [f"нет файла {READY_NOTE}"])]),
    "⑱": ("commit не тот — не подошла, названы оба commit",
          [("good", "root", OTHER_COMMIT, REFUSED, [f"собрана с commit {READY_COMMIT}, а установке назван {OTHER_COMMIT}"])]),
    "⑲": ("commit не назван — взята; каталог готовых сборок убран, а поставленная сборка проходит проверку и "
          "самопроверку: взята копией, а не ссылкой", [("good", "root", None, TAKEN_ALONE, [])]),
}

# поломка → (образец в mezo_wall.py, замена, случаи из ⑭–⑲, которые она обязана провалить)
READY_BREAKS = {
    "(i) переменная не читается": (
        "    given = os.environ.get(READY_ENV, \"\").strip()\n",
        "    given = \"\"  # нарочная поломка: переменная не читается\n", {"⑭", "⑯", "⑰", "⑱", "⑲"}),
    "(j) пустая переменная — текущий каталог": (
        "    if not given:\n        return None\n",
        "    # нарочная поломка: пустая переменная не отсекается\n", {"⑮"}),
    "(k) отпечаток не сверяется": (
        "        stamp = verify_folder(folder, digest)\n",
        "        stamp = verify_folder(folder)  # нарочная поломка: отпечаток не сверяется\n", {"⑯"}),
    "(l) годный отпечаток отвергается": (
        "        stamp = verify_folder(folder, digest)\n",
        "        stamp = verify_folder(folder, digest.upper())  # нарочная поломка: годный отпечаток отвергается\n",
        {"⑭", "⑰", "⑱", "⑲"}),
    "(m) файлы не сверяются": (
        "        if _sha256_file(path) != want:\n",
        "        if False:  # нарочная поломка: файлы не сверяются\n", {"⑰"}),
    "(n) целый файл считается изменённым": (
        "        if _sha256_file(path) != want:\n",
        "        if _sha256_file(path) == want:  # нарочная поломка: целый файл считается изменённым\n",
        {"⑭", "⑰", "⑱", "⑲"}),
    "(o) commit не сверяется": (
        "    if commit is not None and stamp.get(\"commit\") != commit:\n",
        "    if False:  # нарочная поломка: commit не сверяется\n", {"⑱"}),
    "(p) commit сверяется и когда не назван": (
        "    if commit is not None and stamp.get(\"commit\") != commit:\n",
        "    if stamp.get(\"commit\") != commit:  # нарочная поломка: commit сверяется и когда не назван\n", {"⑲"}),
    "(q) названный и равный commit отвергается": (
        "    if commit is not None and stamp.get(\"commit\") != commit:\n",
        "    if commit is not None and stamp.get(\"commit\") != commit.upper():  # нарочная поломка\n", {"⑭"}),
    "(r) ссылка на каталог вместо копии": (
        "            _copy_tree(ready, tmp)\n",
        "            if os.name == \"nt\":  # нарочная поломка: ссылка на каталог вместо копии\n"
        "                import _winapi\n"
        "                _winapi.CreateJunction(str(ready), str(tmp))\n"
        "            else:\n"
        "                os.symlink(ready, tmp, target_is_directory=True)\n", {"⑭", "⑲"}),
}
NEEDS_DIR_LINK = "(r) ссылка на каталог вместо копии"


def tree_snapshot(folder: Path) -> dict:
    """Файл → (sha256, размер, время правки в нс) под folder: так сверяется «каталог только прочитан»."""
    shot = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            st = p.stat()
            shot[p.relative_to(folder).as_posix()] = (hashlib.sha256(p.read_bytes()).hexdigest(), st.st_size,
                                                      st.st_mtime_ns)
    return shot


def read_stamp(folder: Path) -> dict:
    try:
        return json.loads((folder / "wall-build.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def dir_link_possible(base: Path):
    """Можно ли на этой машине сделать ссылку на каталог тем способом, каким её делает поломка (r):
    (да или нет, пояснение). Нельзя — поломка «не измерена», а не «поймана» отказом установки."""
    target, link = base / "target", base / "link"
    target.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(target, link, target_is_directory=True)
    except (OSError, ImportError, AttributeError) as e:
        return False, f"{e.__class__.__name__}: {e}"
    return True, ""


class ReadyStand:
    """Стенд случаев ⑭–⑲: образцовая готовая сборка, подставной dotnet и среда прогона «mezo_wall.py build»."""

    def __init__(self, base: Path, pack_b: Path, sources, env):
        self.base, self.service, self.refusal, self.runs = base, pack_b / "vnext" / "service", None, 0
        base.mkdir(parents=True, exist_ok=True)
        wall = load_wall(pack_b)
        digest = wall.source_digest(self.service)
        self.name = digest[:wall.DIGEST_SHORT]
        source = None
        for candidate in sources:
            try:
                wall.verify_folder(candidate, digest)
                source = candidate
                break
            except wall.WallError:
                continue
        if source is None:
            self.refusal = ("образца готовой сборки для ⑭–⑲ нет — ни одна из целых сборок этого отпечатка не "
                            "нашлась: " + ", ".join(Path(s).as_posix() for s in sources))
            return
        # образец: настоящая сборка, commit X в описании и лишний файл, названный в описании. Описание пишется
        # с другим отступом, чем пишет установка: перепиши она его в каталоге готовых сборок — ⑭ это увидит
        self.master = base / "master" / self.name
        shutil.copytree(source, self.master)
        note = self.master / READY_NOTE
        note.write_text("файл приёмки: его порча службу не роняет, а сверку готовой сборки проваливает\n",
                        encoding="utf-8", newline="\n")
        stamp = read_stamp(self.master)
        stamp["commit"] = READY_COMMIT
        stamp["files"][READY_NOTE] = hashlib.sha256(note.read_bytes()).hexdigest()
        (self.master / "wall-build.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8", newline="\n")
        self.env = fake_dotnet_env(base / "fake-dotnet", env)

    def side(self, wall_py: Path, layout: str, variable, commit, expected: str, words) -> tuple:
        """Одна сторона случая — прогон «mezo_wall.py build» в своём каталоге → (сошлось ли, подробности)."""
        self.runs += 1
        side_dir = Path(tempfile.mkdtemp(prefix=f"side-{self.runs}-", dir=self.base))
        root = Path(tempfile.mkdtemp(prefix="ready-root-", dir=side_dir))   # свой каталог: ⑲ его убирает
        dest, calls = side_dir / "wall", side_dir / "dotnet-calls.txt"
        folder = root / ("0" * 16 if layout == "other-name" else self.name)
        shutil.copytree(self.master, folder)
        if layout == "wrong-digest":
            stamp = read_stamp(folder)
            stamp["digest"] = "0" * 64
            (folder / "wall-build.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8", newline="\n")
        elif layout == "changed":
            with open(folder / READY_NOTE, "ab") as handle:
                handle.write(b"\0")
        elif layout == "missing":
            (folder / READY_NOTE).rename(folder / f"{READY_NOTE}.off")    # для сверки файл пропал, лишний — не в счёт
        env = dict(self.env, **{CALLS_ENV: str(calls)})
        if variable == "root":
            env[READY_ENV] = str(root)
        elif variable == "blank":
            env[READY_ENV] = "   "
        before = tree_snapshot(root)
        rc, out = run([wall_py, "build", "--source", self.service, "--dest", dest]
                      + (["--commit", commit] if commit else []), env, root)
        seen = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
        shown = root.resolve().as_posix()
        said = [ln.strip() for ln in out.splitlines() if READY_ENV in ln]
        built = (len(seen) == 2 and seen[0] == "--list-sdks" and seen[1].startswith("build ")
                 and FAKE_BUILD_FAILED in out)
        untouched = tree_snapshot(root) == before
        notes = [f"код {rc}", f"вызовов подставного dotnet {len(seen)}",
                 # путь каталога готовых сборок длинный и известен — в подробностях он «…», видна причина
                 "о переменной: " + (f"«{'…'.join(said[0].split(shown))[:300]}»" if said else "ни слова")]
        if expected in (TAKEN, TAKEN_ALONE):
            taken = f"сборка {self.name}: {READY_TAKEN} ({shown})" in out
            try:
                current = (dest / "current.txt").read_text(encoding="utf-8").strip()
            except OSError:
                current = ""
            got = read_stamp(dest / self.name).get("commit")
            good = rc == 0 and taken and not seen and current == self.name and got == READY_COMMIT and untouched
            notes += [f"commit в описании поставленной {got!r}", f"каталог готовых сборок {'не тронут' if untouched else 'ИЗМЕНЁН'}"]
            if expected == TAKEN_ALONE:
                removed = mezo_stand.remove_tree(root) and not root.exists()
                rc2, out2 = run([wall_py, "check", "--wall-dir", dest], env, side_dir)
                alive = rc2 == 0 and "самопроверка службы сошлась" in out2
                good = good and removed and alive
                notes += [f"каталог готовых сборок {'убран' if removed else 'НЕ убран'}",
                          f"проверка поставленной без него: код {rc2} — {last_line(out2)}"]
        elif expected == REFUSED:
            head = f"сборка {self.name}: готовая из каталога {READY_ENV} ({shown}) не подошла — "
            line = next((s for s in said if head in s), "")
            want = [w.format(name=self.name) for w in words]
            good = rc == 1 and bool(line) and all(w in line for w in want) and built and untouched
            notes.append(f"сборка {'начата подставным dotnet' if built else 'НЕ начата'}")
        else:
            good = rc == 1 and not said and built
            notes.append(f"сборка {'начата подставным dotnet' if built else 'НЕ начата'}")
        if not good:
            notes.append(f"последняя строка: «{last_line(out)}»")
        return good, f"{layout}, переменная {variable or 'нет'}, commit {commit[:7] if commit else 'не назван'} → " \
                     + "; ".join(notes)

    def run_cases(self, wall_py: Path) -> dict:
        """Все случаи ⑭–⑲ на одной копии mezo_wall.py → {случай: (прошёл, подробности)}."""
        verdicts = {}
        for key, (_title, sides) in READY_CASES.items():
            results = [self.side(wall_py, *one) for one in sides]
            verdicts[key] = (all(good for good, _ in results), " · ".join(detail for _, detail in results))
        return verdicts


def ready_breaks(ready: ReadyStand, wall_py: Path):
    """Поломки (i)–(r): копия mezo_wall.py с одной правкой обязана провалить РОВНО свои случаи из ⑭–⑲.
    Возвращает 2, если образец поломки стоит в испытуемом не ровно один раз (поломка била бы мимо), иначе None."""
    text = wall_py.read_text(encoding="utf-8")
    link_ok, link_note = dir_link_possible(ready.base / "link-probe")
    for name, (anchor, replacement, must_fail) in READY_BREAKS.items():
        if text.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки {name} стоит в mezo_wall.py {text.count(anchor)} раз, "
                  f"а нужен ровно один — поломка била бы мимо")
            return 2
        if name == NEEDS_DIR_LINK and not link_ok:
            NOT_MEASURED.append(f"поломка {name} — ссылку на каталог на этой машине не сделать ({link_note})")
            print(f"⚪ ПОЛОМКА {name} НЕ ИЗМЕРЕНА: ссылку на каталог на этой машине не сделать — {link_note}")
            continue
        broken = Path(tempfile.mkdtemp(prefix="broken-", dir=ready.base)) / "mezo_wall.py"
        broken.write_text(text.replace(anchor, replacement), encoding="utf-8", newline="\n")
        verdicts = ready.run_cases(broken)
        failed = {key for key, (good, _) in verdicts.items() if not good}
        exact = failed == set(must_fail)
        CAUGHT.append((name, exact))
        odd = sorted(failed ^ set(must_fail))
        case(f"{' '.join(sorted(must_fail))} ПОЛОМКА {name} ЛОВИТСЯ РОВНО ЭТИМИ СЛУЧАЯМИ", exact,
             f"провалила: {' '.join(sorted(failed)) or 'ничего'} (ждём {' '.join(sorted(must_fail))})"
             + (f"; {odd[0]} — {verdicts[odd[0]][1][:500]}" if odd else ""))
    return None


# ═══ ⑳–㉕ АДРЕС ИСХОДНИКА В СБОРКЕ ═══
URL_LOGIN, URL_PASSWORD = "bite-login", "bite-password"
# origin источника, как он записан: цифра в схеме и «@» в пароле — ими обходилось прежнее правило, убирающее логин
SOURCE_URL = f"s3+https://{URL_LOGIN}:at@{URL_PASSWORD}@example.invalid/group/pack.git"
SOURCE_URL_SHOWN = "s3+https://example.invalid/group/pack.git"                       # он же без учётных данных
NO_URL_WORDS = "адрес origin неизвестен"


def ask_contour_info(pack: Path, mez: Path, tmp: Path):
    """Ответ contour_info действующей сборки контура mez: (код, весь вывод). Договор — из pack."""
    wall = load_wall(pack)
    name = (mez / "wall" / wall.CURRENT_NAME).read_text(encoding="utf-8").strip()
    tools = {"runtime": str(mez / "scripts"), "vnext": str(mez / "scripts")}
    manifest = tmp / "contours-for-source-url.json"
    manifest.write_text(json.dumps({"manifest": "gordi-contours/1", "python": sys.executable, "limits": {"timeout_seconds": 120},
                                    "contours": [{"id": "stand", "title": "стенд", "storage": str(mez / "mezosync.db"),
                                                  "tools": tools}]}, ensure_ascii=False), encoding="utf-8")
    done = subprocess.run([str(mez / "wall" / name / wall.EXE_NAME), "run", "contour_info", "--contour", "stand",
                           "--contract", str(pack / "vnext" / "service" / "contract" / "gordi-contract.json"),
                           "--contours", str(manifest)], capture_output=True, env=contour_env(mez),
                          stdin=subprocess.DEVNULL, timeout=180)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def judge_contour_info(pack: Path, mez: Path, tmp: Path, sha: str, url_words: str):
    """⑳ ㉑: служба называет commit sha и url_words, а логина и пароля из адреса в ответе нет."""
    try:
        rc, out = ask_contour_info(pack, mez, tmp)
    except OSError as e:
        return False, f"спросить некого: действующей сборки в контуре нет ({e.__class__.__name__})"
    line = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("commit сборки ")), "")
    leaked = [word for word in (URL_LOGIN, URL_PASSWORD) if word in out]
    return rc == 0 and sha in line and url_words in line and not leaked, (
        f"код {rc} (ждём 0); строка сборки: «{line[:400] or 'НЕ НАЙДЕНА, последняя: ' + last_line(out)}»; ждём в ней "
        f"{sha[:12]}… и «{url_words}»; учётных данных в ответе {'НАЙДЕНО: ' + str(leaked) if leaked else 'нет'}")


# случай → (название, есть ли у исходников git — иначе рядом лежит файл с адресом, назван ли его HEAD, адрес для сборки)
URL_CASES = {
    "㉒": ("HEAD каталога исходников равен названному commit: сборке переданы commit и origin без логина и пароля", True, True, SOURCE_URL_SHOWN),
    "㉓": ("исходники внутри чужого репозитория (HEAD другой): адрес чужого репозитория не передан", True, False, ""),
    "㉔": ("исходники без git, адрес лежит рядом файлом: передан он, без логина и пароля", False, False, SOURCE_URL_SHOWN),
}

# поломка → (образец в mezo_wall.py, замена, случаи из ㉒–㉔, которые она обязана провалить)
URL_BREAKS = {
    "(s) адрес сборке не передаётся": (
        "            (tmp / SOURCE_URL_NAME).write_text(_source_url(service_dir, commit) + \"\\n\", encoding=\"utf-8\", newline=\"\\n\")\n",
        "            pass  # нарочная поломка: адрес сборке не передаётся\n", {"㉒", "㉔"}),
    "(t) HEAD с commit не сверяется": (
        "    if git(\"rev-parse\", \"HEAD\") == commit:\n",
        "    if True:  # нарочная поломка: HEAD с commit не сверяется\n", {"㉓", "㉔"}),
    "(v) логин и пароль уходят в файл": (
        "    return re.sub(r\"^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/]*@\", r\"\\1\", url.strip())\n",
        "    return url.strip()  # нарочная поломка: логин и пароль не убираются\n", {"㉒", "㉔"}),
    "(x) GIT_DIR остаётся в среде сборки": (
        " and k.upper() not in (\"GIT_DIR\", \"GIT_WORK_TREE\")}\n", "}\n", {"㉔"}),
}

# поломки update-tools.py, каждую ловит ㉕: имя → (образец, замена)
FETCH_BREAKS = {
    "(u) update-tools.py не кладёт адрес рядом с распаковкой": (
        "                (service / \"build-source-url.txt\").write_text(url + \"\\n\", encoding=\"utf-8\", newline=\"\\n\")\n",
        "                pass  # нарочная поломка: адрес рядом с распаковкой не кладётся\n"),
    "(w) update-tools.py пишет логин и пароль на диск": (
        "url = re.sub(r\"^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/]*@\", r\"\\1\", origin.stdout.decode(\"utf-8\", \"replace\").strip())",
        "url = origin.stdout.decode(\"utf-8\", \"replace\").strip()"),
}


class SourceUrlStand:
    """Стенд случаев ㉒–㉔: исходники службы со своим git и без него, подставной dotnet."""

    def __init__(self, base: Path, pack: Path, env):
        self.base, self.runs = base, 0
        self.env = fake_dotnet_env(base / "fake-dotnet", env)
        self.with_git, self.plain = base / "with-git", base / "plain"
        for root in (self.with_git, self.plain):
            shutil.copytree(pack / "vnext" / "service", root / "service", ignore=shutil.ignore_patterns("wall-build"))
        self.head = git_repo_of(self.with_git, origin=SOURCE_URL)
        self.foreign = base / "foreign"
        self.foreign.mkdir()
        (self.foreign / "note.txt").write_text("чужой репозиторий\n", encoding="utf-8", newline="\n")
        git_repo_of(self.foreign, origin="https://example.invalid/foreign/other.git")
        (self.plain / "service" / URL_NOTE).write_text(SOURCE_URL + "\n", encoding="utf-8", newline="\n")

    def foreign_git(self, has_git: bool) -> dict:
        """У исходников без git в среде стоит GIT_DIR чужого репозитория — так git зовёт свои обработчики."""
        return {} if has_git else {"GIT_DIR": str(self.foreign / ".git")}

    def judge(self, wall_py: Path, has_git: bool, head_named: bool, expected: str):
        self.runs += 1
        calls = self.base / f"dotnet-calls-{self.runs}.txt"
        commit = self.head if head_named else OTHER_COMMIT
        rc, out = run([wall_py, "build", "--source", (self.with_git if has_git else self.plain) / "service",
                       "--dest", self.base / f"wall-{self.runs}", "--commit", commit],
                      dict(self.env, **{CALLS_ENV: str(calls)}, **self.foreign_git(has_git)), self.base)
        got = {}
        for note in (COMMIT_NOTE, URL_NOTE):
            path = Path(f"{calls}.{note}")
            got[note] = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
        leaked = Path(f"{calls}.GIT_DIR").is_file()
        good = (rc == 1 and FAKE_BUILD_FAILED in out and got[COMMIT_NOTE] == commit and got[URL_NOTE] == expected
                and not leaked)
        return good, (f"сборке передано: commit {(got[COMMIT_NOTE] or 'НЕТ')[:12]} (ждём {commit[:12]}), адрес "
                      f"{got[URL_NOTE]!r} (ждём {expected!r})" + ("; GIT_DIR дошёл до сборки" if leaked else "")
                      + ("" if good else f"; последняя строка: «{last_line(out)}»"))

    def run_cases(self, wall_py: Path) -> dict:
        return {key: self.judge(wall_py, has_git, head_named, expected)
                for key, (_title, has_git, head_named, expected) in URL_CASES.items()}


def judge_fetch(tool: Path, with_origin: Path, sha_with: str, without: Path, sha_without: str):
    """㉕: fetch() из tool для папки с --rev → что лежит рядом с распакованными исходниками службы."""
    spec = importlib.util.spec_from_file_location(f"update_tools_{time.monotonic_ns()}", tool)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    got = []
    for source, sha in ((with_origin, sha_with), (without, sha_without)):
        folder, _short, _temporary, _exact = mod.fetch(str(source), sha)
        note = folder / "vnext" / "service" / URL_NOTE
        got.append(note.read_text(encoding="utf-8").strip() if note.is_file() else None)
        mezo_stand.release(folder)
    return got == [SOURCE_URL_SHOWN, None], (f"у папки с origin: {got[0]!r} (ждём {SOURCE_URL_SHOWN!r}); без origin: "
                                             f"{got[1]!r} (ждём None)")


def source_url_cases(base: Path, pack: Path, env, with_origin: Path, sha_with: str, without: Path, sha_without: str):
    """Случаи ㉒–㉕ и поломки (s)–(x). Возвращает 2, если образец поломки стоит не ровно один раз, иначе None."""
    stand = SourceUrlStand(base, pack, env)
    wall_py, tool = pack / "scripts" / "mezo_wall.py", pack / "scripts" / "update-tools.py"
    for key, (good, detail) in stand.run_cases(wall_py).items():
        case(f"{key} {URL_CASES[key][0]}", good, detail)
    good, detail = judge_fetch(tool, with_origin, sha_with, without, sha_without)
    case("㉕ папка с --rev: рядом с распакованными исходниками службы лежит origin папки без логина и пароля; нет origin — нет и адреса",
         good, detail)

    wall_text, tool_text = wall_py.read_text(encoding="utf-8"), tool.read_text(encoding="utf-8")
    for name, (anchor, replacement, must_fail) in URL_BREAKS.items():
        if wall_text.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки {name} стоит в mezo_wall.py {wall_text.count(anchor)} раз, "
                  f"а нужен ровно один — поломка била бы мимо")
            return 2
        broken = Path(tempfile.mkdtemp(prefix="broken-", dir=base)) / "mezo_wall.py"
        broken.write_text(wall_text.replace(anchor, replacement), encoding="utf-8", newline="\n")
        failed = {key for key, (ok, _) in stand.run_cases(broken).items() if not ok}
        CAUGHT.append((name, failed == must_fail))
        case(f"{' '.join(sorted(must_fail))} ПОЛОМКА {name} ЛОВИТСЯ РОВНО ЭТИМИ СЛУЧАЯМИ", failed == must_fail,
             f"провалила: {' '.join(sorted(failed)) or 'ничего'} (ждём {' '.join(sorted(must_fail))})")
    for name, (anchor, replacement) in FETCH_BREAKS.items():
        if tool_text.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в update-tools.py нет ровно одного образца поломки {name} — она била бы мимо")
            return 2
        broken = pack / "scripts" / f"update-tools-broken-{name[1]}.py"
        broken.write_text(tool_text.replace(anchor, replacement), encoding="utf-8", newline="\n")
        good, detail = judge_fetch(broken, with_origin, sha_with, without, sha_without)
        CAUGHT.append((name, not good))
        case(f"㉕ ПОЛОМКА {name} ЛОВИТСЯ СЛУЧАЕМ ㉕", not good,
             f"㉕ на сломанной копии: {'сошлось (ПЛОХО)' if good else 'не сошлось'} — {detail}")
    return None


def main() -> int:
    tmp = mezo_stand.new("bite-wall-")
    env = mezo_stand.stand_env(tmp, PYTHONUTF8="1")
    # каталог готовых сборок вызывающего сюда не проходит: случаи ①–⑬ судят свой каталог, дерево и сборку,
    # а ⑭–⑲ ставят переменную сами
    env.pop(READY_ENV, None)
    try:
        t0 = time.monotonic()
        pack_a = make_pack(tmp / "pack-a", with_build=True)
        pack_b = make_pack(tmp / "pack-b", with_build=False)
        # источник случая ④ отличается от контура одним файлом, чтобы «ничего не забирать» не скрывало поломку (b)
        guard = pack_b / "scripts" / "guard-utc.py"
        guard.write_bytes(guard.read_bytes().rstrip(b"\r\n") + "\n# правка источника для случая 4\n".encode("utf-8"))
        wall_a = load_wall(pack_a)
        digest_a = wall_a.source_digest(pack_a / "vnext" / "service")
        print(f"пакет скопирован за {time.monotonic() - t0:.1f} с; отпечаток службы {digest_a[:16]}")

        # ① свежий контур
        rc1, out1, mez1 = build_contour(pack_a, tmp / "c1", env)
        good1, det1 = judge_service_stands(pack_a, mez1, env)
        case("① свежий контур: служба стоит, клиент отвечает", rc1 == 0 and good1, f"сборка: код {rc1}; {det1}")

        # ② план на том же источнике
        rc2, out2 = run([mez1 / "scripts" / "update-tools.py", "--source", pack_a], contour_env(mez1), mez1)
        line2 = next((ln for ln in out2.splitlines() if ln.startswith("служба:")), "")
        case("② план обновления на том же источнике: «служба: … стоит», код 0",
             rc2 == 0 and line2.endswith("— стоит") and digest_a[:16] in line2,
             f"код {rc2}; строка: «{line2 or 'не найдена'}»")

        # ③ переход
        rc3b, out3b, mez3 = build_contour(pack_a, tmp / "c3", env)
        wall3 = mez3 / "wall"
        wall3.rename(mez3 / "wall-by-old-installer")
        con = sqlite3.connect(str(mez3 / "mezosync.db"))
        con.execute("DELETE FROM meta WHERE key='wall_digest'")
        con.commit()
        con.close()
        rcc, outc = run([mez3 / "scripts" / "set-rule.py", "--list"], contour_env(mez3), mez3)
        rcg, outg = run([mez3 / "scripts" / "guard-wall.py"], contour_env(mez3), mez3)
        rca, outa = run([mez3 / "scripts" / "update-tools.py", "--source", pack_a, "--apply"], contour_env(mez3), mez3)
        took = next((ln for ln in outa.splitlines() if "Забрано файлов" in ln), "")
        rcc2, _ = run([mez3 / "scripts" / "set-rule.py", "--list"], contour_env(mez3), mez3)
        rcg2, outg2 = run([mez3 / "scripts" / "guard-wall.py"], contour_env(mez3), mez3)
        good3 = (rcc == 69 and "update-tools.py --apply" in outc and rcg == 1 and "служба не установлена" in outg
                 and rca == 0 and "Забрано файлов: 0" in outa and meta_get(mez3, "wall_digest") == digest_a
                 and rcc2 == 0 and rcg2 == 0)
        case("③ переход: клиент 69 → проверка проваливается → update-tools --apply при нуле файлов ставит службу",
             good3, f"клиент: код {rcc} (ждём 69), подсказка {'есть' if 'update-tools.py --apply' in outc else 'нет'}; "
                    f"проверка: код {rcg} (ждём 1); apply: код {rca}, «{took.strip()[:40]}»; meta.wall_digest "
                    f"{'записан' if meta_get(mez3, 'wall_digest') == digest_a else 'НЕ записан'}; потом клиент {rcc2}, "
                    f"проверка {rcg2}")

        # ④ нет dotnet и нет готовой сборки в источнике (на контуре c3, он уже перешёл)
        good4, det4 = case4(mez3 / "scripts" / "update-tools.py", pack_b, mez3, env)
        case("④ нет dotnet и готовой сборки: план — отказ кодом 1, --apply отказывает, файлы не тронуты", good4, det4)

        # ⑤ verify-install
        rcv, outv = run([mez1 / "scripts" / "verify-install.py"], contour_env(mez1), mez1)
        stamp = wall_a.verify_folder(mez1 / "wall" / digest_a[:16])
        victim = sorted(stamp["files"])[0]
        with open(mez1 / "wall" / digest_a[:16] / victim, "ab") as handle:
            handle.write(b"\0")
        rcv2, outv2 = run([mez1 / "scripts" / "verify-install.py"], contour_env(mez1), mez1)
        case("⑤ verify-install: свежий контур проходит, порча файла сборки — провал с именем файла",
             rcv == 0 and "самопроверка сошлась" in outv and rcv2 != 0 and victim in outv2,
             f"свежий: код {rcv}; после порчи {victim}: код {rcv2} (ждём ≠0), имя файла в выводе: {victim in outv2}")

        # ⑥ copy_tool (контур c3 — база для --db, там служба стоит)
        stand_a, stand_b, stand_c = tmp / "stand6" / "a", tmp / "stand6" / "b", tmp / "stand6" / "c"
        tool = pack_a / "scripts" / "set-rule.py"
        mezo_stand.copy_tool(tool, stand_a)
        origin = stand_a / "wall-origin.txt"
        lines = origin.read_text(encoding="utf-8").splitlines() if origin.is_file() else []
        db3 = mez3 / "mezosync.db"
        rc6, out6 = run([stand_a / "set-rule.py", "--list", "--db", db3], env, tmp)
        shutil.copytree(stand_a, stand_b)
        rc6b, out6b = run([stand_b / "set-rule.py", "--list", "--db", db3], env, tmp)
        mezo_stand.copy_tool(pack_a / "scripts" / "guard-utc.py", stand_c)
        case("⑥ copy_tool: на стенде работает; копия в другое место вместе с wall-origin.txt — отказ 69; "
             "инструменту без службы адрес не пишется",
             len(lines) == 2 and rc6 == 0 and bool(out6.strip()) and rc6b == 69 and not (stand_c / "wall-origin.txt").exists(),
             f"wall-origin.txt строк {len(lines)} (ждём 2); на стенде код {rc6}; в другом месте код {rc6b} (ждём 69); "
             f"у guard-utc.py адрес {'НЕ записан' if not (stand_c / 'wall-origin.txt').exists() else 'ЗАПИСАН'}")

        # ⑦ второй каталог: клиент и модуль службы приезжают ОДНИМ запуском (свежий контур c7)
        rc7b, _, mez7 = build_contour(pack_a, tmp / "c7", env)
        good7, det7 = case7(mez7, pack_a, "update-tools.py")
        case("⑦ второй каталог: owner-word.py и mezo_wall.py приезжают одним запуском --apply", rc7b == 0 and good7,
             f"сборка контура c7: код {rc7b}; {det7}")

        # ⑧ служба поставлена, но клиент из каталога скриптов найдёт другую (тот же контур c7, службу уже поставил ⑦)
        wall7 = load_wall(pack_a)
        name7 = (mez7 / "wall" / "current.txt").read_text(encoding="utf-8").strip()
        other_dir = tmp / "other-wall"
        shutil.copytree(mez7 / "wall" / name7, other_dir / name7)
        other_exe = other_dir / name7 / wall7.EXE_NAME
        good8, det8 = case8(mez7, wall7, other_exe, "guard-wall.py", True)
        case("⑧ служба поставлена, но клиент из каталога скриптов найдёт другую: проверка наличия службы проваливается",
             good8, f"контур c7 (после ⑦, служба стоит); копия сборки лежит в {other_dir.as_posix()}; {det8}")

        # ⑨ ⑩ полный commit выпуска доходит до описания сборки только там, где его знают точно
        pack_g = make_pack(tmp / "pack-g", with_build=False)
        sha_g = git_repo_of(pack_g, origin=SOURCE_URL)
        rc11b, _, mez11 = build_contour(pack_a, tmp / "c11", env)
        tools11 = mez11 / "scripts" / "update-tools.py"
        good9, det9 = case9(tools11, mez11, pack_g, sha_g)
        case("⑨ источник назван полным commit через --rev: описание сборки называет ровно его",
             rc11b == 0 and good9, f"сборка контура c11: код {rc11b}; {det9}")
        good20, det20 = judge_contour_info(pack_g, mez11, tmp, sha_g, SOURCE_URL_SHOWN)
        case("⑳ служба из ⑨ называет origin источника, а логина и пароля из него в ответе нет", good20, det20)
        good10, det10 = case10(tools11, mez11, pack_g)
        case("⑩ источник — папка как есть: установка проходит, commit в описании не назван", good10, det10)

        # ⑪ готовая сборка без commit в источнике, названном полным commit: план и установка судят её одинаково
        pack_h = make_pack(tmp / "pack-h", with_build=True)
        sha_h = git_repo_of(pack_h, exact_bytes=True)
        good11, det11 = case11(tools11, mez11, pack_h, sha_h)
        case("⑪ готовая сборка источника без commit при названном commit: план её не обещает, установка не берёт",
             good11, det11)
        good21, det21 = judge_contour_info(pack_h, mez11, tmp, sha_h, NO_URL_WORDS)
        case("㉑ у источника нет origin: служба из ⑪ называет commit и говорит «адрес origin неизвестен»", good21, det21)

        # ⑫ глубокий каталог временных файлов: служба открывает базу там же, где её открывает Python
        # (сборка контура c7: службу там поставил ⑦, сборку ⑧ не трогал)
        exe12 = mez7 / "wall" / name7 / wall7.EXE_NAME
        try:
            deep = deep_temp(tmp / "deep")
            py_ok, py_note = python_opens_deep(deep)
        except OSError as e:
            deep, py_ok = None, False
            py_note = f"каталог длиной {DEEP_TEMP_LEN} знаков не создался ({e.__class__.__name__})"
        if py_ok and not exe12.is_file():
            case("⑫ каталог временных файлов длиной 215 знаков: самопроверка службы сходится там же, где базу "
                 "открывает Python", False, f"сборки службы в контуре c7 нет ({exe12.as_posix()}) — испытывать нечего")
        elif py_ok:
            rc12, tail12 = deep_self_check(pack_a, exe12, deep, env)
            case("⑫ каталог временных файлов длиной 215 знаков: самопроверка службы сходится там же, где базу "
                 "открывает Python", rc12 == 0,
                 f"каталог {len(str(deep))} знаков; {py_note}; служба: код {rc12} (ждём 0) — {tail12}")
        else:
            NOT_MEASURED.append("случай ⑫ и поломка (g) — длинный путь на этой машине закрыт и для Python")
            print(f"⚪ ⑫ НЕ ИЗМЕРЕНО: {py_note} — сравнивать службу не с чем")

        # ⑬ среда «без dotnet» случая ④: сосед dotnet по каталогу PATH остаётся находимым
        good13, det13 = case13(tmp / "case13", shadow=True)
        case("⑬ среда без dotnet: в каталоге PATH, где лежат dotnet и другая программа, пропадает только dotnet",
             good13, det13)

        # ⑭–⑲ каталог готовых сборок из переменной MEZO_WALL_READY_BUILD
        ready_wall = pack_b / "scripts" / "mezo_wall.py"
        ready = ReadyStand(tmp / "ready", pack_b,
                           [pack_a / "vnext" / "service" / "wall-build" / digest_a[:wall_a.DIGEST_SHORT],
                            mez7 / "wall" / name7], env)
        if ready.refusal:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {ready.refusal}")
            return 2
        for key, (good, detail) in ready.run_cases(ready_wall).items():
            case(f"{key} {READY_CASES[key][0]}", good, detail)

        # ㉒–㉕ адрес исходника: что передано сборке, и поломки (s)–(x)
        if source_url_cases(tmp / "source-url", pack_b, env, pack_g, sha_g, pack_h, sha_h) == 2:
            return 2

        # ── нарочные поломки
        # (a) установка не пишет current.txt
        pack_x = make_pack(tmp / "pack-x", with_build=True)
        mw = pack_x / "scripts" / "mezo_wall.py"
        text = mw.read_text(encoding="utf-8")
        marker = "def _write_current(wall_dir: Path, name: str) -> None:\n"
        if text.count(marker) != 1:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в mezo_wall.py не найден якорь _write_current — поломка (a) била бы мимо")
            return 2
        mw.write_text(text.replace(marker, marker + "    return\n"), encoding="utf-8", newline="\n")
        rcx, outx, mezx = build_contour(pack_x, tmp / "cx", env)
        goodx, detx = judge_service_stands(pack_x, mezx, env)
        caught_a = not (rcx == 0 and goodx)
        CAUGHT.append(("(a) установка не пишет current.txt", caught_a))
        case("① ПОЛОМКА (a) (установка не пишет current.txt) ЛОВИТСЯ СЛУЧАЕМ ①", caught_a,
             f"сборка с поломкой: код {rcx}; суждение ①: {'сошлось (ПЛОХО)' if goodx else 'не сошлось'} — {detx}")

        # (b) update-tools копирует файлы, даже когда служба не поставлена
        broken = mez3 / "scripts" / "update-tools-broken.py"
        src = (mez3 / "scripts" / "update-tools.py").read_text(encoding="utf-8")
        # якорь — конец печати отказа; следующая строка — выход с кодом 1
        idx = src.find("служба не поставлена: {e}")
        ret = src.find("return 1", idx)
        if idx < 0 or ret < 0 or ret - idx > 600:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в update-tools.py не найден отказ установки службы — поломка (b) била бы мимо")
            return 2
        broken.write_text(src[:ret] + "pass" + src[ret + len("return 1"):], encoding="utf-8", newline="\n")
        goodb, detb = case4(broken, pack_b, mez3, env)
        CAUGHT.append(("(b) update-tools копирует файлы при отказе службы", not goodb))
        case("④ ПОЛОМКА (b) (при отказе службы файлы всё равно копируются) ЛОВИТСЯ СЛУЧАЕМ ④", not goodb,
             f"суждение ④ на сломанной копии: {'сошлось (ПЛОХО)' if goodb else 'не сошлось'} — {detb}")

        # (c) update-tools ищет соседей файла второго каталога в установленном тексте, а не в тексте источника
        rc9b, _, mez9 = build_contour(pack_a, tmp / "c9", env)
        src_c = (mez9 / "scripts" / "update-tools.py").read_text(encoding="utf-8")
        anchor_c = "imported_modules(linked_dir / name)"
        if src_c.count(anchor_c) != 1:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в update-tools.py нет ровно одного якоря поломки (c) — она била бы мимо")
            return 2
        (mez9 / "scripts" / "update-tools-broken-c.py").write_text(
            src_c.replace(anchor_c, "imported_modules(second_dir / name)"), encoding="utf-8", newline="\n")
        goodc, detc = case7(mez9, pack_a, "update-tools-broken-c.py")
        CAUGHT.append(("(c) второй каталог судится по установленным файлам", not goodc))
        case("⑦ ПОЛОМКА (c) (модуль службы во второй каталог судится по установленному тексту) ЛОВИТСЯ СЛУЧАЕМ ⑦",
             not goodc, f"суждение ⑦ на сломанной копии (новый контур c9): {'сошлось (ПЛОХО)' if goodc else 'не сошлось'} — {detc}")

        # (d) проверка наличия службы не сличает путь клиента
        guard_src = (mez7 / "scripts" / "guard-wall.py").read_text(encoding="utf-8")
        anchor_d = "wall.client_sees(scripts_dir, exe)"
        if guard_src.count(anchor_d) != 1:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в guard-wall.py нет ровно одного якоря поломки (d) — она била бы мимо")
            return 2
        (mez7 / "scripts" / "guard-wall-broken-d.py").write_text(
            guard_src.replace(anchor_d, "pass"), encoding="utf-8", newline="\n")
        goodd, detd = case8(mez7, wall7, other_exe, "guard-wall-broken-d.py", False)
        CAUGHT.append(("(d) проверка службы не сличает путь клиента", not goodd))
        case("⑧ ПОЛОМКА (d) (проверка наличия службы не зовёт сличение пути клиента) ЛОВИТСЯ СЛУЧАЕМ ⑧",
             not goodd, f"суждение ⑧ на сломанной копии: {'сошлось (ПЛОХО)' if goodd else 'не сошлось'} — {detd}")

        # (e) update-tools зовёт установку службы с commit=None, а не с полным commit выпуска
        src_e = tools11.read_text(encoding="utf-8")
        anchor_e = 'wmod.install(wall["service"], wall_dir, commit=exact)'
        if src_e.count(anchor_e) != 1:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в update-tools.py нет ровно одного якоря поломки (e) — она била бы мимо")
            return 2
        broken_e = mez11 / "scripts" / "update-tools-broken-e.py"
        broken_e.write_text(src_e.replace(anchor_e, 'wmod.install(wall["service"], wall_dir, commit=None)'),
                            encoding="utf-8", newline="\n")
        good9e, det9e = case9(broken_e, mez11, pack_g, sha_g)
        good10e, det10e = case10(broken_e, mez11, pack_g)
        caught_e = (not good9e) and good10e
        CAUGHT.append(("(e) update-tools не называет службе полный commit", caught_e))
        case("⑨ ПОЛОМКА (e) (установка службы зовётся с commit=None) ЛОВИТСЯ СЛУЧАЕМ ⑨, а ⑩ остаётся целым", caught_e,
             f"⑨ на сломанной копии: {'сошлось (ПЛОХО)' if good9e else 'не сошлось'} — {det9e}; "
             f"⑩ на ней: {'цел' if good10e else 'ПРОВАЛИЛСЯ'} — {det10e}")

        # (f) план update-tools не сверяет commit готовой сборки
        anchor_f = '        if commit is None or ready.get("commit") == commit:'
        if src_e.count(anchor_f) != 1:
            print("⛔ НЕ ЗАПУСТИЛАСЬ: в update-tools.py нет ровно одного якоря поломки (f) — она била бы мимо")
            return 2
        broken_f = mez11 / "scripts" / "update-tools-broken-f.py"
        broken_f.write_text(src_e.replace(anchor_f, "        if True:  # поломка (f): commit готовой сборки не сверяется"),
                            encoding="utf-8", newline="\n")
        good11f, det11f = case11(broken_f, mez11, pack_h, sha_h)
        CAUGHT.append(("(f) план update-tools не сверяет commit готовой сборки", not good11f))
        case("⑪ ПОЛОМКА (f) (план не сверяет commit готовой сборки) ЛОВИТСЯ СЛУЧАЕМ ⑪", not good11f,
             f"⑪ на сломанной копии: {'сошлось (ПЛОХО)' if good11f else 'не сошлось'} — {det11f}")

        # (g) служба собрана без объявления длинных путей
        if py_ok and os.name != "nt":
            NOT_MEASURED.append("поломка (g) — вне Windows объявление процесса не действует")
            print("⚪ ПОЛОМКА (g) НЕ ИЗМЕРЕНА: вне Windows объявление процесса не действует, ломать нечего")
        elif py_ok:
            anchor_g = "    <ApplicationManifest>app.manifest</ApplicationManifest>\n"
            try:
                exe_g = mezo_stand.build_broken_service(pack_a / "scripts" / "set-rule.py",
                                                        [("GordiWall.csproj", anchor_g, "")], tmp / "broken-g")
            except mezo_stand.BrokenServiceRefused as e:
                print(f"⛔ НЕ ЗАПУСТИЛАСЬ: поломка (g) не построена — {e}")
                return 2
            rc12g, tail12g = deep_self_check(pack_a, exe_g, deep, env)
            short = tmp / "short-temp"
            short.mkdir(exist_ok=True)
            if len(str(short)) <= SHORT_TEMP_MAX:
                rc12s, _tail12s = deep_self_check(pack_a, exe_g, short, env)
                short_ok = rc12s == 0
                short_note = f"в коротком каталоге ({len(str(short))} знаков) та же сборка: код {rc12s} (ждём 0)"
            else:
                short_ok = True
                short_note = (f"встречный не измерен: каталог стенда сам длиной "
                              f"{len(str(short))} знаков")
                NOT_MEASURED.append(f"встречная проверка поломки (g) в коротком каталоге — каталог стенда сам "
                                    f"длиной {len(str(short))} знаков")
            caught_g = rc12g != 0 and short_ok
            CAUGHT.append(("(g) служба без объявления длинных путей", caught_g))
            case("⑫ ПОЛОМКА (g) (служба собрана без объявления длинных путей) ЛОВИТСЯ СЛУЧАЕМ ⑫, а в коротком "
                 "каталоге сборка цела", caught_g,
                 f"⑫ на сломанной сборке: код {rc12g} (ждём ≠0) — {tail12g}; {short_note}")

        # (h) среда «без dotnet» строится прежним способом: каталог PATH с dotnet выкидывается целиком
        good13h, det13h = case13(tmp / "case13-h", shadow=False)
        caught_h = good13 and not good13h
        CAUGHT.append(("(h) среда без dotnet выкидывает каталог PATH целиком", caught_h))
        case("⑬ ПОЛОМКА (h) (каталог PATH с dotnet выкидывается целиком) ЛОВИТСЯ СЛУЧАЕМ ⑬", caught_h,
             f"суждение ⑬ прежним способом: {'сошлось (ПЛОХО)' if good13h else 'не сошлось'} — {det13h}")

        # (i)–(r) поломки каталога готовых сборок: каждая — копия mezo_wall.py с одной правкой
        if ready_breaks(ready, ready_wall) == 2:
            return 2
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    caught = sum(1 for _, c in CAUGHT if c)
    ok = FAILED == 0 and caught == len(CAUGHT)
    print()
    unmeasured = f"; не измерено: {'; '.join(NOT_MEASURED)}" if NOT_MEASURED else ""
    print(f"{'✅ УСТАНОВКА СЛУЖБЫ ПРИНЯТА' if ok else '🔴 УСТАНОВКА СЛУЖБЫ НЕ ПРИНЯТА'} — случаев {CASES}, "
          f"нарочных поломок поймано своим случаем {caught} из {len(CAUGHT)}{unmeasured}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
