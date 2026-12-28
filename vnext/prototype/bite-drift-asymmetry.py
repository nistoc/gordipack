# -*- coding: utf-8 -*-
r"""ПРИЁМКА: guard-scripts-drift судит пару копий АСИММЕТРИЧНО.

Повод — замер @PROTO (записка #3471). Моя прошлая редакция кричала на ОБЕ стороны одинаково,
и это привело к настоящей поломке: увидев красное, он перенёс 14 файлов из шаблона в рабочий
каталог — девять из них там не работают вовсе. Откатил сам.
🎯 Зеркало ради молчания сторожа кладёт потребителю падающие инструменты, и сторож доволен.

ВЕРНОЕ СВОЙСТВО:
    🔴 есть у ПОТРЕБИТЕЛЯ, нет в ШАБЛОНЕ → при раскатке НЕ ДОЕДЕТ
    🔴 есть в обоих, содержимое разное   → дрейф
    ✅ есть только в ШАБЛОНЕ             → НОРМА (шаблон полнее по построению)

⚡ Э4 (карточка #678, Ш3, 2026-10-09): шаблон — клон ПАКЕТА, единственного источника; переноса
«контур → пакет» нет. Первая строка теперь звучит «СОЗДАНО МИМО ПАКЕТА» (совета «перенеси» больше нет),
а расхождение отсылает к плану update-tools.py — он по отпечаткам установки отличает правку мимо
пакета от клона, который новее установленного. Случаи ①②④ судят новые слова, ③б — новый.
Отказ --to-template судит bite-to-template.py.

⚠️ Приёмка гоняет сторожа ПО ВРЕМЕННЫМ каталогам — это стало возможно только после того,
как пути стали аргументами. До того его «зелёное» приходилось принимать на веру: проверка,
которого нельзя натравить на копию, нельзя и проверить.
"""
import pathlib
import shutil
import subprocess
import sys
import mezo_paths  # пути машины выводятся, не впечатаны (#153)
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

GUARD = str(mezo_target.script("guard-scripts-drift.py"))
cases, bad = [], 0


def check(name, ok, detail=""):
    global bad
    cases.append((name, ok, detail))
    if not ok:
        bad += 1


def run(rt, tpl):
    """Сторож на ВРЕМЕННЫХ каталогах. Первую пару (рантайм↔репо) уводим туда же,
    чтобы приёмка не трогала ни живой тулкит, ни репозиторий-бэкап."""
    tmp = mezo_stand.new("drift-run-")
    (tmp / "rt").mkdir()
    (tmp / "repo").mkdir()
    (tmp / "rt" / "x.py").write_text("# одинаково\n", encoding="utf-8")
    (tmp / "repo" / "x.py").write_text("# одинаково\n", encoding="utf-8")
    r = subprocess.run([sys.executable, GUARD,
                        "--runtime", str(tmp / "rt"), "--repo", str(tmp / "repo"),
                        "--vnext-runtime", str(rt), "--vnext-template", str(tpl)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=mezo_stand.stand_env(tmp))  # карточка #613: env закреплён за стендом
    mezo_stand.release(tmp)  # уборка отложена до исхода прогона
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def pair(consumer_files, template_files):
    tmp = mezo_stand.new("drift-pair-")
    rt, tpl = tmp / "consumer", tmp / "template"
    rt.mkdir()
    tpl.mkdir()
    for name, body in consumer_files.items():
        (rt / name).write_text(body, encoding="utf-8")
    for name, body in template_files.items():
        (tpl / name).write_text(body, encoding="utf-8")
    return tmp, rt, tpl


# ① 🔴 ЕСТЬ У ПОТРЕБИТЕЛЯ, НЕТ В ШАБЛОНЕ — «не доедет»
tmp, rt, tpl = pair({"a.py": "1\n", "своя.py": "2\n"}, {"a.py": "1\n"})
out, _ = run(rt, tpl)
check("① файл контура, которого нет в пакете — СОЗДАНО МИМО ПАКЕТА, назван поимённо",
      "МИМО ПАКЕТА" in out and "своя.py" in out, out.strip()[-200:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

# ①б файл пакет держал и убрал (это видно в истории клона) — у контура он остался, но мимо пакета не создан
tmp, rt, tpl = pair({"a.py": "1\n", "своя.py": "2\n", "старая.py": "3\n"}, {"a.py": "1\n", "старая.py": "3\n"})
for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "было"], ["rm", "-q", "старая.py"], ["commit", "-q", "-m", "убрано"]):
    subprocess.run(["git", "-C", str(tpl), "-c", "user.name=stand", "-c", "user.email=stand@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], check=True, capture_output=True)
out, _ = run(rt, tpl)
left = [line for line in out.splitlines() if "остались от прежней версии пакета (1)" in line]
check("①б файл, который пакет держал и убрал, назван оставшимся, а не созданным мимо пакета",
      len(left) == 1 and "старая.py" in left[0] and "🔴 старая.py" not in out, out.strip()[-300:])
check("①в свой файл контура рядом с ним — по-прежнему СОЗДАНО МИМО ПАКЕТА",
      "СОЗДАНО МИМО ПАКЕТА (1)" in out and "🔴 своя.py" in out and "своя.py" not in "".join(left), out.strip()[-300:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

# ② ✅ ВСТРЕЧНЫЙ: ТОЛЬКО В ШАБЛОНЕ — НОРМА, и это главный случай правки
tmp, rt, tpl = pair({"a.py": "1\n"}, {"a.py": "1\n", "лишняя.py": "3\n"})
out, _ = run(rt, tpl)
check("② файл только в пакете — НОРМА, а не дефект (встречный к ①)",
      "МИМО ПАКЕТА" not in out and "НОРМА" in out, out.strip()[-200:])
check("② и такой файл НЕ назван виновником поимённо",
      "🔴 лишняя.py" not in out, out.strip()[-200:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

# ③ 🔴 ДРЕЙФ содержимого — по-прежнему красное
tmp, rt, tpl = pair({"a.py": "СТАРОЕ\n"}, {"a.py": "НОВОЕ\n"})
out, _ = run(rt, tpl)
check("③ разное содержимое общего файла — ДРЕЙФ", "РАСХОДЯТСЯ" in out, out.strip()[-200:])
check("③б расхождение отсылает к плану update-tools.py, а не к переносу (Э4)",
      "update-tools.py" in out and "перенос" not in out.lower(), out.strip()[-200:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

# ④ ✅ полное совпадение — тихо, но с НАЗВАННОЙ границей
tmp, rt, tpl = pair({"a.py": "1\n"}, {"a.py": "1\n"})
out, _ = run(rt, tpl)
check("④ совпадение — успех", "создано мимо пакета — ноль" in out, out.strip()[-200:])
check("④ успех САМ называет свою границу (файлы ≠ работоспособность)",
      "ГРАНИЦА" in out and "ПРОГОНОМ" in out, out.strip()[-200:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

# ⑤ отказ мерить: каталога нет — это не «совпадает»
tmp, rt, tpl = pair({"a.py": "1\n"}, {"a.py": "1\n"})
out, _ = run(rt, tpl / "нет-такого")
check("⑤ отсутствующий каталог — сверка НЕ ВЫПОЛНЕНА, а не «чисто»",
      "НЕ ВЫПОЛНЕНА" in out, out.strip()[-200:])
mezo_stand.release(tmp)  # уборка отложена до исхода прогона

print("🔬 ПРИЁМКА: асимметрия пары копий в guard-scripts-drift")
for name, ok, detail in cases:
    print(f"   {'✅' if ok else '🔴'} {name}" + (f"   ← {detail}" if detail and not ok else ""))
print(f"   ИТОГ: {len(cases) - bad}/{len(cases)}")
sys.exit(mezo_stand.finish(1 if bad else 0))
