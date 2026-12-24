#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""bite-strict-syntax.py — приёмка проверки синтаксических предупреждений (карточка #418).

Случаи (различающий = проверка обязана ответить ИНАЧЕ, а не одинаково):
  ① чистый стенд → тихо, код 0, число файлов и длительность напечатаны
  ② подсажено SyntaxWarning (голый обратный слеш в строке) → красный ПОИМЁННО   РАЗЛИЧАЮЩИЙ
  ③ ВСТРЕЧНЫЙ: та же строка сырой формой r"…" → тихо                            РАЗЛИЧАЮЩИЙ
  ④ подсажен SyntaxError → красный: не компилируется — хуже предупреждения      РАЗЛИЧАЮЩИЙ
  ⑤ ОБРАТНЫЙ ХОД: в копии проверки фильтр «error» ослеплён до «ignore» —
     подсадка ② перестаёт краснеть ⇒ красноту даёт ИМЕННО строгий фильтр        РАЗЛИЧАЮЩИЙ
  ⑥ пустой стенд → «0 из 0» НЕ зелёный                                          РАЗЛИЧАЮЩИЙ
  ⑦ живые каталоги: настоящий прогон — числа вслух (критерий ② карточки #418:
     «на чистом дереве молчит, и длительность названа замером»)
  ⑧ карточка #439: ошибка сборки НЕ зовётся предупреждением, совет — про сборку РАЗЛИЧАЮЩИЙ
  ⑨ ВСТРЕЧНЫЙ: предупреждение — прежний совет про экранирование цел
  ⑩ обе подсадки разом — оба счёта, оба совета по происхождению                 РАЗЛИЧАЮЩИЙ
  ⑪ ОБРАТНЫЙ ХОД: различение происхождения ослеплено — ошибка сборки
     прикидывается предупреждением, живая копия различает                        РАЗЛИЧАЮЩИЙ

⛔ Живого контура не касается: подсадки во временном каталоге, живые каталоги только читаются.
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402

TOOL = Path(__file__).resolve().parent / "guard-strict-syntax.py"
CASES = DIFFER = 0
ok = True


def case(title, cond, detail, differ=False):
    global CASES, DIFFER, ok
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if cond else '🔴'} {title}")
    print(f"   {detail}")
    ok &= cond
    return cond


def run(tool, *dirs):
    # Среда стенда (карточка #613): MEZO_CONTAINER — корень стенда (каталог над судимой папкой),
    # номер чата не передаётся. Прежде проверка получала среду вызывающего. Что судить, задаёт
    # --dirs; прогон ⑦ по живым каталогам идёт мимо этой функции и намеренно остаётся живым.
    r = subprocess.run([sys.executable, str(tool), "--dirs", *map(str, dirs)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120,
                       env=mezo_stand.stand_env(Path(dirs[0]).parent))
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main() -> int:
    if not TOOL.exists():
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: проверки нет — {TOOL}")
    d = mezo_stand.new("bite-syntax-")
    stand = d / "tools"
    stand.mkdir()
    (stand / "чистый.py").write_text('print("проверок 24")\n', encoding="utf-8")

    # ── ① чистый стенд ─────────────────────────────────────────────────────────
    out, rc = run(TOOL, stand)
    case("① чистый стенд → тихо, числа напечатаны",
         rc == 0 and "файлов 1" in out and " с" in out,
         f"код {rc} — без этого провал дальше ничего не доказывает")

    # ── ② SyntaxWarning подсажен ───────────────────────────────────────────────
    # подсадка собирается через chr(92): голый обратный слеш обязан родиться
    # у ИСПЫТУЕМОГО файла, а не жить строкой в самой приёмке — её судит та же проверка
    (stand / "zzprobe_warn.py").write_text('s = "' + chr(92) + 'd"' + chr(10), encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("② голый обратный слеш в строке → провал ПОИМЁННО",
         rc == 1 and "zzprobe_warn.py:1" in out and "SyntaxWarning" in out,
         "ровно класс карточки #363: прежде такой файл жил, пока кто-то не наткнётся глазами",
         differ=True)

    # ── ③ встречный: сырая форма ───────────────────────────────────────────────
    (stand / "zzprobe_warn.py").write_text('s = r"' + chr(92) + 'd"' + chr(10), encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("③ ВСТРЕЧНЫЙ: та же строка сырой формой r«…» → тихо",
         rc == 0 and "zzprobe_warn" not in out,
         "иначе проверка объявляла бы ошибкой ЗАКОННУЮ запись образцов поиска по всему контуру",
         differ=True)
    (stand / "zzprobe_warn.py").unlink()

    # ── ④ SyntaxError ──────────────────────────────────────────────────────────
    (stand / "zzprobe_err.py").write_text("def f(:\n", encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("④ SyntaxError → провал: некомпилируемый инструмент хуже предупреждения",
         rc == 1 and "zzprobe_err.py" in out and "SyntaxError" in out,
         "молчание о нём значило бы «проверка синтаксиса пропускает сломанный синтаксис»",
         differ=True)
    (stand / "zzprobe_err.py").unlink()

    # ── ⑤ обратный ход: фильтр ослеплён ────────────────────────────────────────
    blind = d / "guard-blind.py"
    src = TOOL.read_text(encoding="utf-8")
    anchor = 'warnings.simplefilter("error", SyntaxWarning)'
    if src.count(anchor) != 1:
        sys.exit(f"⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: якорь фильтра найден {src.count(anchor)} раз")
    blind.write_text(src.replace(anchor, 'warnings.simplefilter("ignore", SyntaxWarning)'),
                      encoding="utf-8")
    (stand / "zzprobe_warn.py").write_text('s = "' + chr(92) + 'd"' + chr(10), encoding="utf-8")
    out_blind, rc_blind = run(blind, stand)
    out_live, rc_live = run(TOOL, stand)
    case("⑤ ОБРАТНЫЙ ХОД: фильтр ослеплён → та же подсадка перестаёт давать провал",
         rc_blind == 0 and rc_live == 1,
         f"слепая копия код {rc_blind}, живая {rc_live} — разница и есть строгий фильтр; "
         "сойдись они — случай ② проваливался бы по другой причине", differ=True)
    (stand / "zzprobe_warn.py").unlink()

    # ── ⑥ пустой стенд ─────────────────────────────────────────────────────────
    empty_dir = d / "пусто"
    empty_dir.mkdir()
    out, rc = run(TOOL, empty_dir)
    case("⑥ пустой каталог → «0 из 0» НЕ успех",
         rc == 1 and "НОЛЬ" in out,
         "успех на нуле файлов означал бы «проверено и чисто» там, где не проверено ничего",
         differ=True)

    # ── ⑦ живые каталоги — настоящий прогон, числа вслух ───────────────────────
    r = subprocess.run([sys.executable, str(TOOL)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    out_live_dirs = (r.stdout or "") + (r.stderr or "")
    case("⑦ живые каталоги: чисто, и длительность названа числом",
         r.returncode == 0 and "файлов" in out_live_dirs,
         out_live_dirs.strip().splitlines()[0] if out_live_dirs.strip() else "(пусто)")

    # ── карточка #439: слова отказа по ПРОИСХОЖДЕНИЮ находки ───────────────────
    # ⑧ ошибка сборки не зовётся предупреждением, совет — про сборку
    (stand / "zzprobe_err.py").write_text("def f(\n", encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("⑧ карточка #439: ошибка сборки → «НЕ СОБИРАЕТСЯ 1 · предупреждений 0», "
         "совет про сборку, совета про экранирование НЕТ (прогноз: 🔴 1)",
         rc == 1 and "НЕ СОБИРАЕТСЯ 1" in out and "предупреждений 0" in out
         and "не запускается вовсе" in out and "явной формой" not in out,
         "прежний текст звал это предупреждением и советовал экранирование — "
         "самый тяжёлый исход был одет в слова самого лёгкого", differ=True)
    (stand / "zzprobe_err.py").unlink()

    # ⑨ ВСТРЕЧНЫЙ (критерий ①): обычное предупреждение — прежний совет цел
    (stand / "zzprobe_warn.py").write_text('s = "' + chr(92) + 'd"' + chr(10), encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("⑨ ВСТРЕЧНЫЙ: предупреждение → «предупреждений 1 · НЕ СОБИРАЕТСЯ 0», "
         "прежний совет про экранирование цел (прогноз: 🔴 1)",
         rc == 1 and "предупреждений 1" in out and "НЕ СОБИРАЕТСЯ 0" in out
         and "явной формой" in out and "не запускается вовсе" not in out,
         "лечение не смеет портить верный случай: совет для предупреждения был по делу")
    (stand / "zzprobe_warn.py").unlink()

    # ⑩ обе находки разом — оба счёта и ОБА совета, каждый при своей
    (stand / "zzprobe_err.py").write_text("def f(\n", encoding="utf-8")
    (stand / "zzprobe_warn.py").write_text('s = "' + chr(92) + 'd"' + chr(10), encoding="utf-8")
    out, rc = run(TOOL, stand)
    case("⑩ обе подсадки разом → «предупреждений 1 · НЕ СОБИРАЕТСЯ 1» и оба совета "
         "(прогноз: 🔴 2)",
         rc == 1 and "предупреждений 1" in out and "НЕ СОБИРАЕТСЯ 1" in out
         and "явной формой" in out and "не запускается вовсе" in out,
         "совет привязан к происхождению находок, а не к прогону целиком", differ=True)
    (stand / "zzprobe_warn.py").unlink()

    # ⑪ ОБРАТНЫЙ ХОД: различение происхождения ослеплено — счёт «НЕ СОБИРАЕТСЯ» гаснет
    blind2 = d / "guard-blind-origin.py"
    anchor2 = 'kind = "SyntaxError"'
    src2 = TOOL.read_text(encoding="utf-8")
    if src2.count(anchor2) != 1:
        sys.exit(f"⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: якорь происхождения найден {src2.count(anchor2)} раз")
    blind2.write_text(src2.replace(anchor2, 'kind = "SyntaxWarning"'), encoding="utf-8")
    out_b, rc_b = run(blind2, stand)
    out_l, rc_l = run(TOOL, stand)
    case("⑪ ОБРАТНЫЙ ХОД: происхождение ослеплено → ошибка сборки прикинулась "
         "предупреждением; живая копия различает",
         rc_b == 1 and "НЕ СОБИРАЕТСЯ 0" in out_b and "явной формой" in out_b
         and rc_l == 1 and "НЕ СОБИРАЕТСЯ 1" in out_l,
         f"слепая: «НЕ СОБИРАЕТСЯ 0» и совет про экранирование при незакрытой скобке — "
         f"ровно беда карточки #439; различие даёт ИМЕННО повторная компиляция без строгости",
         differ=True)
    (stand / "zzprobe_err.py").unlink()

    print()
    print(f"{'✅ ПРИНЯТО' if ok else '🔴 НЕ ПРИНЯТО'} — случаев {CASES}, различающих {DIFFER}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
