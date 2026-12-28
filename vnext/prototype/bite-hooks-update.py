#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-hooks-update.py — приёмка строк hook при обновлении контура (update-tools.py).

    python vnext/prototype/bite-hooks-update.py

ЧТО СУДИТСЯ. Строки .claude/settings.json идут вместе с файлами версии: обновление ставит и меняет их, возврат к версии без
hook снимает, снятое руками не возвращается без --restore-hooks, выключенный обработчик (--hook-off) обновлением не включается.
Обработчик, которого в прежней версии нет, при возврате уходит из папки: иначе он отказывал бы командам и дальше.

СТЕНД. Учебный пакет — репозиторий git из четырёх версий, контур и служба — устройством bite-update-tools-back.py:
  первая   установщик, который о строках hook не знает, и ни одного обработчика (так устроены прежние выпуски);
  вторая   испытуемый установщик, настоящие mezo_hooks.py и entry.py, обработчики pipe_output (Bash) и ending (Stop);
  третья   pipe_output слушает и PowerShell;
  четвёртая   новый обработчик python_stdin отказывает любой команде Bash.
В настройках контура с начала стоят прежняя строка пакета и чужая команда. Сами правила сведения судит bite-hooks-install.py.

Поломки — в BREAKS: замена в установщике и случай, который обязан её заметить; под поломкой повторяется только он.

ИСХОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — испытывать нечего.
"""
from __future__ import annotations

import calendar
import importlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402

back = importlib.import_module("bite-update-tools-back")        # учебный пакет, служба и контур — одним устройством
SCRIPTS = back.TOOL.parent
FOREIGN = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo чужое"}]}
OLD_LINE = {"matcher": "Bash",
            "hooks": [{"type": "command", "command": 'python "$CLAUDE_PROJECT_DIR/vnext-tools/hook-pipe-tool-output.py"'}]}
START = {"model": "opus", "hooks": {"PreToolUse": [OLD_LINE, FOREIGN]}}


def handler(events: dict, reply: dict | None = None) -> str:
    return f"EVENTS = {events!r}\n\n\ndef handle(event, contour):\n    return {reply!r}\n"


def knows_no_hooks(tool: str) -> str:
    """Установщик прежнего выпуска: раздела о строках hook в нём нет."""
    head, _, rest = tool.partition("        # HOOK КОНТУРА.")
    tail = rest[rest.index("        if not a.apply:"):]
    return head + "        hooks_plan = None\n\n" + tail


def versions(tool: str) -> list[dict]:
    own = {name: (SCRIPTS / name).read_text(encoding="utf-8") for name in ("mezo_hooks.py", "hooks/entry.py")}
    first = {"scripts/update-tools.py": knows_no_hooks(tool), "scripts/alpha.py": "A = 1\n",
             "scripts/set-rule.py": "VERSION = 1\n" + back.SET_RULE, "scripts/mezo_wall.py": back.FAKE_WALL % (("rules",),),
             "vnext/service/GordiWall/GordiWall.csproj": "<служба/>\n"}
    second = {"scripts/update-tools.py": tool, **{f"scripts/{name}": text for name, text in own.items()},
              "scripts/hooks/pipe_output.py": handler({"PreToolUse": "Bash"}), "scripts/hooks/ending.py": handler({"Stop": ""})}
    third = {"scripts/hooks/pipe_output.py": handler({"PreToolUse": "Bash|PowerShell"})}
    fourth = {"scripts/hooks/python_stdin.py": handler({"PreToolUse": "Bash"}, {"deny": "учебный отказ"})}
    return [first, second, third, fourth]


class Contour(back.Contour):
    @property
    def path(self) -> Path:
        return self.root / ".claude" / "settings.json"

    def settings(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def write(self, settings: dict) -> None:
        self.path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def ours(self, event: str) -> list[str | None]:
        """Отборы наших строк события."""
        return [g.get("matcher") for g in self.settings()["hooks"].get(event, []) if "entry.py" in str(g)]

    def denies(self) -> bool:
        """Откажет ли контур команде Bash: событие подаётся командой, стоящей в его настройках."""
        [hook] = [g["hooks"][0] for g in self.settings()["hooks"]["PreToolUse"] if "entry.py" in str(g)]
        event = {"hook_event_name": "PreToolUse", "session_id": "chat-1", "tool_name": "Bash", "tool_input": {"command": "ls"}}
        r = subprocess.run([sys.executable, *hook["args"][:3], str(self.scripts / "hooks" / "entry.py")], input=json.dumps(event).encode(),
                           capture_output=True, timeout=120, env=mezo_stand.stand_env(self.root))
        if r.returncode:
            raise ValueError(f"входная программа вышла с кодом {r.returncode}: {r.stderr.decode('utf-8', 'replace')[-300:]}")
        return b'"deny"' in r.stdout

    def record(self) -> dict:
        return json.loads(self.meta("template_hooks") or "{}")

    def copy(self, name: str) -> "Contour":
        made = back.Contour.copy(self, name)
        return Contour(made.root, self.commits)


def build(home: Path, tool: str) -> tuple[Contour, list]:
    """Контур первой версии, обновлённый до второй ПРЕЖНИМ установщиком: файлы приехали, строк ещё нет."""
    pack = home / "pack"
    pack.mkdir(parents=True)
    back.git(pack, "init", "-q")
    commits = []
    for files in versions(tool):
        for rel, text in files.items():
            (pack / rel).parent.mkdir(parents=True, exist_ok=True)
            (pack / rel).write_bytes(text.encode("utf-8"))
        back.git(pack, "add", "-A")
        back.git(pack, "commit", "-q", "-m", f"версия {len(commits) + 1}")
        commits.append(back.git(pack, "rev-parse", "HEAD")[:12])
    c = Contour(home / "contour", commits)
    c.scripts.mkdir(parents=True)
    (c.root / "vnext-tools").mkdir()
    (c.root / "vnext-tools" / "hook-pipe-tool-output.py").write_text("print()\n", encoding="utf-8")     # его зовёт OLD_LINE
    c.path.parent.mkdir()
    c.write(START)
    c.sql("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    mezo_stand.copy_tool(back.TOOL, c.scripts, service_address=False)
    (c.scripts / "update-tools.py").write_text(knows_no_hooks(tool), encoding="utf-8", newline="\n")
    said = [c.run("--source", str(pack), "--rev", commits[0], "--overwrite-unknown", "--apply"), c.run("--rev", commits[1], "--apply")]
    return c, said


def after_the_old_installer(w: Contour, said: list, home: Path):
    untouched = w.settings() == START
    c = w.copy("first-time")
    before = c.path.read_bytes()
    plan = c.run("--rev", c.commits[1])
    unwritten = c.path.read_bytes() == before and not c.record()
    code, out = c.run("--rev", c.commits[1], "--apply")
    kept = [p.read_bytes() for p in c.mez.glob("released/*/settings.json")]
    checks = {"два обновления прошли": [s[0] for s in said] == [0, 0], "прежний установщик настроек не тронул": untouched,
              "план назвал и не записал": plan[0] == 0 and "PreToolUse: строка пакета поставлена" in plan[1] and unwritten,
              "код": code == 0, "строки стоят": (c.ours("PreToolUse"), c.ours("Stop")) == (["Bash"], [None]),
              "прежняя строка ушла, чужая цела": c.settings()["hooks"]["PreToolUse"][0] == FOREIGN and "hook-pipe" not in str(c.settings()),
              "прочие ключи": c.settings()["model"] == "opus", "запись": [*c.record().get("put", {})] == ["PreToolUse", "Stop"],
              "копия прежнего файла": kept == [before]}
    return checks, out


def new_version_updates(w: Contour, said: list, home: Path):
    c = w.copy("new-version")
    began, first = time.time(), c.path.read_bytes()
    c.run("--rev", c.commits[1], "--apply")
    second = c.path.read_bytes()
    time.sleep(1.1)                 # каталог копии зовётся часом до секунды
    code, out = c.run("--rev", c.commits[2], "--apply")
    updated, settled = c.ours("PreToolUse"), c.path.read_bytes()
    again, _ = c.run("--rev", c.commits[2], "--apply")
    kept = sorted(c.mez.glob("released/*/settings.json"))
    folders = [p.parent.name for p in kept]
    hours = [calendar.timegm(time.strptime(name, "%Y%m%d-%H%M%SZ")) for name in folders if re.fullmatch(r"\d{8}-\d{6}Z", name)]
    return {"код": (code, again) == (0, 0), "строка новой версии за одно обновление": updated == ["Bash|PowerShell"],
            "повтор файла не меняет": c.path.read_bytes() == settled,
            "копия на каждое изменение": [p.read_bytes() for p in kept] == [first, second],
            f"каталоги копий — час UTC: {folders}": len(hours) == 2 and all(began - 1 <= hour <= time.time() for hour in hours)}, out


def removed_by_hand(w: Contour, said: list, home: Path):
    c = w.copy("removed")
    c.run("--rev", c.commits[1], "--apply")
    settings = c.settings()
    del settings["hooks"]["Stop"]
    c.write(settings)
    code, out = c.run("--rev", c.commits[2], "--apply")
    stays = (c.ours("Stop") == []
             and "Stop: строку пакета сняли руками — не возвращаю; вернуть: update-tools.py --restore-hooks --apply" in out)
    c.set_meta("template_source", str(home / "нет такого источника"))
    plan, plan_out = c.run("--restore-hooks")
    unwritten = c.ours("Stop") == [] and "[ПЛАН]" in plan_out
    restored, out2 = c.run("--restore-hooks", "--apply")
    return {"коды": (code, plan, restored) == (0, 0, 0), "обновление не вернуло и назвало": stays, "план не записал": unwritten,
            "--restore-hooks вернул без источника": c.ours("Stop") == [None],
            "версия прежняя": c.meta("template_commit") == c.commits[2]}, out + out2


def version_without_hooks(w: Contour, said: list, home: Path):
    checks, told = {}, ""
    for way in (["--rev", w.commits[0]], ["--back"]):       # версию называют или берут прежнюю из записи контура
        c = w.copy(f"to-first{way[0]}")
        c.run("--rev", c.commits[1], "--apply")
        code, out = c.run(*way, "--apply")
        now = c.settings()
        left = now["hooks"].get("PreToolUse", [])
        got = {"код": code == 0, "версия первая": c.meta("template_commit") == c.commits[0],
               "строк пакета нет": "entry.py" not in json.dumps(now), "прежняя возвращена": OLD_LINE in left,
               "чужая цела": FOREIGN in left and now["model"] == "opus", "запись пуста": not c.record().get("put")}
        checks |= {f"{way[0]}: {what}": ok for what, ok in got.items()}
        told += out if not all(got.values()) else ""
        c = w.copy(f"to-first-lost{way[0]}")                # файл прежней строки из контура убрали: вернуть её значило бы запереть команды
        c.run("--rev", c.commits[1], "--apply")
        lost = c.root / "vnext-tools" / "hook-pipe-tool-output.py"
        lost.rename(lost.with_suffix(".gone"))
        code, out = c.run(*way, "--apply")
        got = {"код": code == 0, "строки нет": OLD_LINE not in c.settings()["hooks"].get("PreToolUse", []),
               "файл назван": "НЕ возвращена" in out and "/vnext-tools/hook-pipe-tool-output.py" in out}
        checks |= {f"{way[0]}, файла нет: {what}": ok for what, ok in got.items()}
        told += out if not all(got.values()) else ""

    c = w.copy("one-less")
    newcomer, own = (c.scripts / "hooks" / f"{name}.py" for name in ("python_stdin", "own"))
    own.write_text(handler({"Stop": ""}), encoding="utf-8")         # обработчик самого контура
    c.run("--rev", c.commits[3], "--apply")
    denied, text = c.denies(), newcomer.read_bytes()
    code, out = c.run("--back", "--apply")
    kept = c.mez.glob("released/*/hooks/python_stdin.py")
    known = json.loads(c.meta("template_files_sha"))
    checks |= {"новый обработчик отказывал": denied, "после возврата команда проходит": code == 0 and not c.denies(),
               "он лежит в копии": [p.read_bytes() for p in kept] == [text] and not newcomer.exists(),
               "он назван": "обработчики hook, которых в версии" in out and out.count("python_stdin.py") == 2,
               "проверка установки его не ждёт": "hooks/python_stdin.py" not in known and "hooks/ending.py" in known,
               "обработчик контура на месте": own.is_file()}
    code, out2 = c.run("--back", "--apply")
    checks["снова вперёд — снова отказывает"] = code == 0 and c.denies()
    return checks, told + out + out2


def switched_off(w: Contour, said: list, home: Path):
    c = w.copy("off")
    c.run("--rev", c.commits[1], "--apply")
    code, out = c.run("--hook-off", "ending", "--apply")
    gone = c.ours("Stop") == [] and c.record().get("off") == ["ending"]
    updated, _ = c.run("--rev", c.commits[2], "--apply")
    still = c.ours("Stop") == [] and c.ours("PreToolUse") == ["Bash|PowerShell"]
    on, _ = c.run("--hook-on", "ending", "--apply")
    back_on = c.ours("Stop") == [None]
    stranger, words = c.run("--hook-off", "нет-такого", "--apply")
    refused = stranger == 2 and "pipe_output" in words and c.record()["off"] == []
    both, _ = c.run("--hook-off", "ending", "--hook-off", "pipe_output", "--apply")
    none_left = (c.ours("Stop"), c.ours("PreToolUse")) == ([], [])
    one, _ = c.run("--hook-on", "ending", "--apply")
    return {"коды": (code, updated, on, both, one) == (0, 0, 0, 0, 0), "выключен": gone, "обновление не включило": still,
            "включён": back_on, "незнакомое имя — отказ": refused, "выключены оба": none_left,
            "включён один из двух": (c.record()["off"], c.ours("Stop"), c.ours("PreToolUse")) == (["pipe_output"], [None], [])}, out


def switched_by_name_over_an_edited_line(w: Contour, said: list, home: Path):
    """У события два обработчика: выключенный называется в самой строке. Правленая руками остаётся, и «выключен» было бы неправдой."""
    c = w.copy("edited")
    c.run("--rev", c.commits[1], "--apply")
    (c.scripts / "hooks" / "second.py").write_text(handler({"Stop": ""}), encoding="utf-8")
    settings = c.settings()
    for group in settings["hooks"]["Stop"]:
        for hook in group["hooks"]:
            hook["timeout"] = 90
    c.write(settings)
    before = c.path.read_bytes()
    checks, told = {}, ""
    for key, name, start in (("--hook-off", "ending", []), ("--hook-on", "second", ["second"])):
        c.set_meta("template_hooks", json.dumps({**c.record(), "off": start}))
        code, out = c.run(key, name, "--apply")
        way = f"--restore-hooks {key} {name} --apply"
        checks[f"{key}: код 1, событие и команда названы"] = (code == 1 and "меняли руками (Stop)" in out and out.rstrip().endswith(way)
                                                             and "✅" not in out)
        checks[f"{key}: файл и запись прежние"] = c.path.read_bytes() == before and c.record()["off"] == start
        told += out
    settings["hooks"].pop("Stop")
    c.write(settings)
    c.set_meta("template_hooks", json.dumps({**c.record(), "off": ["second"]}))
    on_removed, out = c.run("--hook-on", "second", "--apply")
    off_removed, _ = c.run("--hook-off", "ending", "--apply")
    checks["строка снята: включить — отказ, выключить — можно"] = (on_removed, off_removed) == (1, 0) and "(Stop)" in out
    restored, out = c.run("--restore-hooks", "--hook-off", "ending", "--hook-on", "second", "--apply")
    line = c.settings()["hooks"]["Stop"][0]["hooks"][0]["args"]
    checks["напечатанная команда выключает и включает"] = restored == 0 and line[-1] == "ending" and c.record()["off"] == ["ending"]
    return checks, told + out


def unreadable_settings(w: Contour, said: list, home: Path):
    c = w.copy("unreadable")
    c.path.write_text('{"model": "opus",', encoding="utf-8")
    code, out = c.run("--rev", c.commits[2], "--apply")
    return {"обновление прошло": code == 0 and c.meta("template_commit") == c.commits[2],
            "файл цел": c.path.read_text(encoding="utf-8") == '{"model": "opus",',
            "сказано": "⚠️ hook контура останутся как есть" in out, "записи нет": not c.record()}, out


CASES = {
    "①": ("первое обновление прежним установщиком строк не ставит, повтор --apply — ставит; прежняя строка заменена", after_the_old_installer),
    "②": ("новая версия меняет строку за одно обновление; копия прежних настроек — на каждое изменение, в каталоге с часом UTC",
          new_version_updates),
    "③": ("снятая руками названа и не возвращена; --restore-hooks возвращает её без источника", removed_by_hand),
    "④": ("версия без hook, названная или взятая --back: строки пакета сняты, прежняя возвращена, чужая цела; файла прежней нет — строка не "
          "ставится, а файл назван; обработчик, которого в прежней версии нет, уходит в копию и команд не останавливает, при новом "
          "обновлении возвращается", version_without_hooks),
    "⑤": ("выключенный обработчик обновлением не включается; включают один — другой остаётся выключен", switched_off),
    "⑥": ("негодный файл настроек обновления не останавливает и остаётся как был", unreadable_settings),
    "⑦": ("строку меняли руками: выключить или включить по имени — отказ с готовой командой, а не «записано»",
          switched_by_name_over_an_edited_line),
}
# имя → (что заменить в установщике, на что, случай, который обязан это заметить)
BREAKS = {
    "строки не ставятся": ("if hooks_plan and write_hooks(hooks, hooks_plan, db):", "if False:", "①"),
    "строки считаны по прежним файлам": ('hooks.plan(tools, src_dir / "scripts" / "hooks", hooks_record)',
                                         'hooks.plan(tools, tools / "hooks", hooks_record)', "②"),
    "прежнее состояние не прочитано": ('hooks_record = json.loads(got.get("template_hooks") or "{}")', "hooks_record = {}", "③"),
    "план возврата пишет": ('    if not a.apply:\n        print("[ПЛАН] Ничего', '    if False:\n        print("[ПЛАН] Ничего', "③"),
    "версия без hook не принята": ("    if not path.is_file():\n        return mezo_hooks\n", "", "④"),
    "выключение не записано": ("| set(a.hook_off))", "| set())", "⑤"),
    "негодный файл роняет обновление": ("        except hooks.SettingsRefused as e:", "        except KeyError as e:", "⑥"),
    "при --back строки не снимаются": ("if hooks_plan and write_hooks(hooks, hooks_plan, db):",
                                       "if hooks_plan and not a.back and write_hooks(hooks, hooks_plan, db):", "④"),
    "обработчик новой версии остаётся работать": ('leaving = [rel for rel in left_behind if rel.parts[0] == "hooks"]', "leaving = []", "④"),
    "обработчик новой версии удалён без копии": ("shutil.move(dest_of(rel), keep_dir / rel)", "dest_of(rel).unlink()", "④"),
    "ушедший обработчик не назван": ("        if leaving:\n", "        if False:\n", "④"),
    "ушедший обработчик остался в записи установки": (" if pathlib.Path(key) not in leaving}", "}", "④"),
    "вместе с ним уходит обработчик контура": ('rel for rel in left_behind if rel.parts[0] == "hooks"',
                                               'rel for rel in (p.relative_to(tools) for p in tools.glob("hooks/*.py"))'
                                               ' if rel not in src_index', "④"),
    "вперёд обработчик не возвращается": ("                new_files.append(rel)\n", "                a.back or new_files.append(rel)\n", "④"),
    "при --back о пропавшем файле молчит": (".join(hooks_plan.words)", ".join([] if a.back else hooks_plan.words)", "④"),
    "включение одного включает всех": ("- set(a.hook_on))", '- set(record.get("off", []) if a.hook_on else []))', "⑤"),
    "выключение поверх правленой строки «записано»": ("    if held:\n", "    if False:\n", "⑦"),
    "о правленой строке сказано без ключей": ("--restore-hooks {keys} --apply", "--restore-hooks --apply", "⑦"),
    "копии ложатся в один каталог": ('RELEASED_DIR_NAME / time.strftime("%Y%m%d-%H%M%SZ", time.gmtime())',
                                     'RELEASED_DIR_NAME / "hooks"', "②"),
    "час копии местный": ('RELEASED_DIR_NAME / time.strftime("%Y%m%d-%H%M%SZ", time.gmtime())',
                          'RELEASED_DIR_NAME / time.strftime("%Y%m%d-%H%M%SZ", time.localtime())', "②"),
}


def judge(home: Path, tool: str, cases) -> dict[str, tuple[bool, str]]:
    """Случаи на одном тексте установщика. Не то состояние стенда — случай не прошёл, а не трассировка приёмки."""
    w, said = build(home, tool)
    got = {}
    for case in cases:
        try:
            checks, out = CASES[case][1](w, said, home)
            wrong = [what for what, ok in checks.items() if not ok]
            got[case] = (not wrong, "" if not wrong else f"не сошлось: {', '.join(wrong)}\n{out[-700:]}")
        except (KeyError, ValueError, OSError) as e:
            got[case] = (False, f"{type(e).__name__}: {e}")
    return got


def main() -> int:
    os.environ["TZ"] = "XXX-9"      # местное время установщика — на девять часов впереди: на машине с поясом UTC подмены не видно
    text = back.TOOL.read_text(encoding="utf-8")
    print(f"⚖️ испытуется: {back.TOOL}")
    lost = [name for name, (old, *_rest) in BREAKS.items() if text.count(old) != 1]
    if lost:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: текст, который меняет поломка, найден не ровно один раз: {', '.join(lost)}")
    home, failed, caught = mezo_stand.new("bite-hooks-update-"), [], 0
    for case, (ok, why) in judge(home / "clean", text, CASES).items():
        print(f"{'✅' if ok else '🔴'} {case} {CASES[case][0]}" + (f"\n   {why}" if why else ""))
        failed += [] if ok else [case]
    for number, (name, (old, new, case)) in enumerate(BREAKS.items()):
        ok, why = judge(home / f"broken-{number}", text.replace(old, new), [case])[case]
        caught += not ok
        print(f"{'🔴' if ok else '✅'} нарочная поломка «{name}»: случай {case} {'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}"
              + ("" if ok else f"\n   {why.splitlines()[0][:200]}"))
    good = not failed and caught == len(BREAKS)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "") + f" · нарочных поломок поймано {caught} из {len(BREAKS)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    sys.exit(main())
