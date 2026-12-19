# -*- coding: utf-8 -*-
"""
bite-stand-keep-last.py — приёмка: mezo_stand.py хранит при провале стенды только ПОСЛЕДНЕГО
прогона того же вызова приёмки (карточка #657, пункт (3); слово владельца «Б1» 02.10.2026 23:47 UTC,
чат OPSSRE; план и два дополнения — комментарии карточки, согласованы с PROTO записками #5422 и #5437;
доделка по возврату PROTO 03.10 01:38 UTC, записка #5452 — случаи ③б ⑤б ⑩б ⑬–㉖; по второму возврату
02:39 UTC, записка #5459 — ⑤в ⑮б ⑲б ㉗–㉙ и вложенные вызовы; по семи мелочам третьей приёмки 03:56 UTC —
⑮в ㉚–㉟, а ① теперь ждёт счёт убранных В строке «СОХРАНЕНЫ»).
Срок хранения — ㊱–㊾ (этап Э6, карточка #680, план COORD e6/stands-coord.md С3; слово владельца
2026-10-12 17:18:27 UTC «2» — в Корзину, автоматически, не чаще раза в час; условия OPSSRE У1–У6,
записка #5832). Корзину в песочнице заменяет её каталог bin (MEZO_STAND_TEST_BIN): живая Корзина
и живая временная папка приёмкой не трогаются.
Прежний провал судится признаками и уходит в Корзину — В1–В8 (часть 3 карточки 806; правило
stand-lives-while-needed): ② назван в открытой карточке · ③ «держу до» · база не прочиталась · ① правка после
метки (правки самого прежнего прогона не держат) · Корзина мала или её нет · в Корзину, а не мимо · чужой контур ·
номер процесса, занятый после метки. Контур случая — маленькая база в песочнице (MEZO_CONTAINER случая);
MEZO_CONTAINER вызывающего подставным скриптам не наследуется. Прежние случаи ожиданий не меняли; у поломок
no-prune и zero-line сменилось место (код переписан), у no-prune и prune-own-line дописаны В-случаи.

Проверяет ЗАПУСКОМ: поднимает подставные скрипты, которые заводят стенды помощником и кончаются
как велено, и смотрит, что осталось на диске. Стенды подставных скриптов ложатся в песочницу
этой приёмки (TEMP/TMP подставлены) — живую временную папку и живую базу она не трогает.

Автор — OPSSRE, приёмщик — PROTO (автор не принимает своё).

    python bite-stand-keep-last.py                      # все случаи на помощнике рядом
    python bite-stand-keep-last.py --helper <путь>      # на другом помощнике (прежнем — для сравнения)
    python bite-stand-keep-last.py --break <имя>        # нарочная поломка; ожидаемые провалы — BREAK_FAILS
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402

MARKER = ".mezo_stand_kept"
PREFIX = "keep-last-p-"
PREFIX_2 = "keep-last-q-"
PREFIX_3 = "keep-last-r-"
PREFIX_OUT = "keep-last-o-"

# Строки помощника, которые судит приёмка. Числа ищутся ЦЕЛЫМ словом (см. said).
SAID_FAIL = "стендов прежнего провала этого вызова убрано:"
SAID_OTHER = "стендов прежнего отказа или падения этого вызова убрано:"
SAID_KEPT = "стенды прежних неудачных прогонов этого вызова сохранены:"
SAID_BUSY = "занято, не тронуто:"
SAID_ANY_PRUNE = "этого вызова убрано"
SAID_OWN = "убрано временных каталогов:"
SAID_NESTED = "лежат внутри стенда вызывающего прогона"
SAID_SWEEP = "→ в Корзину (проверочная, вместо Корзины):"
SAID_SWEEP_ANY = "→ в Корзину"
SAID_SWEEP_BUSY = "занятых не тронуто:"
SAID_SWEEP_ROOM = "Корзина мала, не тронуто:"
SAID_SWEEP_REST = "остатков прежней уборки:"
SWEEP_STAMP = ".mezo_stand_sweep"
HOUR = 3600

_EARLY_MARKER = ("    _prefixes.add(prefix)\n"
                 "    _offer_home(p)\n"
                 "    if _CALL_KEY is not None:\n"
                 "        (p / KEPT_MARKER).write_text(\"\".join(f\"{k}={v}\\n\" for k, v in dict(\n"
                 "            _CALL_KEY, kind=\"%s\", stand=_real(p), at_ts=repr(time.time())).items()),\n"
                 "            encoding=\"utf-8\")\n"
                 "    return p")

# Нарочные поломки: список замен (что заменить в помощнике, на что). Каждая заменяемая строка
# обязана встретиться ровно один раз — иначе помощник менялся, и приёмку надо править, а не гадать.
BREAKS = {
    "name-key": [("    return os.path.normcase(str(p.resolve()))",
                  "    return os.path.normcase(p.name)")],
    "dir-key": [("    return os.path.normcase(str(p.resolve()))",
                 "    return os.path.normcase(str(p.resolve().parent))")],
    "args-ignored": [('        "args": json.dumps([_arg_key(a) for a in sys.argv[1:]], ensure_ascii=True),',
                      '        "args": "",')],
    "args-not-resolved": [("json.dumps([_arg_key(a) for a in sys.argv[1:]], ensure_ascii=True)",
                           "json.dumps(sys.argv[1:], ensure_ascii=True)")],
    "root-ignored": [('        "root": _real(root) if root else "",',
                      '        "root": "",')],
    "cwd-in-key": [('        "root": _real(root) if root else "",',
                    '        "root": _real(root) if root else "",\n        "cwd": _real(os.getcwd()),')],
    "no-marker-check": [("            marker = _read_marker(Path(entry.path) / KEPT_MARKER)",
                         "            marker = _read_marker(Path(entry.path) / KEPT_MARKER) or "
                         "dict(call, kind=\"failed\", stand=_real(entry.path), at_ts=\"0\")")],
    "keep-env-pruned": [('_KIND_GROUPS = {"failed": "failed", "refused": "other", "undeclared": "other"}',
                         '_KIND_GROUPS = {"failed": "failed", "refused": "other", "undeclared": "other", '
                         '"keep_env": "failed"}')],
    "keepenv-run-prunes": [("    if _CALL_KEY is None or kind == _KIND_KEEP_ENV:",
                            "    if _CALL_KEY is None:"),
                           ("    group = _KIND_GROUPS[kind]",
                            "    group = _KIND_GROUPS.get(kind, \"failed\")")],
    "joined-not-resolved": [('    if arg.startswith("-") and "=" in arg:',
                             "    if False:")],
    "no-vanish-check": [("    if _home is not None and not os.path.isdir(_home):",
                         "    if False:")],
    "nested-says-inspect": [("        if _home is not None:",
                             "        if False:")],
    "resolve-at-import": [("_CALL_KEY = _call_key()\n",
                           "_CALL_KEY = _call_key()\n_resolve_home()\n")],
    "race-as-busy": [("        except FileNotFoundError:\n            continue\n        except OSError:",
                      "        except OSError:")],
    "keep-env-counted": [("        previous = _previous_kept(_CALL_KEY, set(_KIND_GROUPS), before=None)",
                          "        previous = _previous_kept(_CALL_KEY, set(_KIND_GROUPS) | {_KIND_KEEP_ENV}, before=None)")],
    # Место сменилось в части 3 карточки 806: прежний провал перед уборкой судится признаками и уходит в Корзину,
    # поэтому поиск прежних стендов стоит отдельной строкой. Прежнее место — «    removed, busy, partial =
    # _remove_previous(_previous_kept(_CALL_KEY, kinds, before=_RUN_STARTED))» → «0, [], []». Смысл тот же:
    # прежних стендов не ищем вовсе
    "no-prune": [("    previous = _previous_kept(_CALL_KEY, kinds, before=_RUN_STARTED)",
                  "    previous = []")],
    "kinds-mixed": [("    kinds = {k for k, g in _KIND_GROUPS.items() if g == group}",
                     "    kinds = set(_KIND_GROUPS)")],
    "start-ignored": [('                    if float(marker.get("at_ts", "")) >= before:',
                       "                    if False:")],
    "marker-at-new": [("    _prefixes.add(prefix)\n    _offer_home(p)\n    return p", _EARLY_MARKER % "failed")],
    "marker-at-new-undeclared": [("    _prefixes.add(prefix)\n    _offer_home(p)\n    return p",
                                  _EARLY_MARKER % "undeclared")],
    "no-stand-check": [('            if marker.get("stand") != _real(entry.path):',
                        "            if False:")],
    "links-followed": [("                if _is_link(entry) or not entry.is_dir(follow_symlinks=False):",
                        "                if not entry.is_dir(follow_symlinks=False):")],
    "no-rename-probe": [("            os.rename(p, probe)",
                         "            probe = p")],
    "release-no-prefix": [("        _prefixes.add(p.name[:-_MKDTEMP_SUFFIX])",
                           "        pass")],
    # Место сменилось в части 3 карточки 806: хвост называет ещё нужных, чужого контура, не взятых Корзиной.
    # Прежнее место — «    if removed or busy or partial:». Смысл тот же: строка уборки и при нуле
    "zero-line": [("    if removed or busy or refused or no_room or no_bin or held:",
                   "    if True:")],
    # ── прежний провал судится признаками и уходит в Корзину (часть 3 карточки 806, случаи В1–В8) ──
    # признаки у прежнего провала не судятся: каждый прежний стенд — к уборке
    # (суд с Р1 возвращает шестой элемент — «узнать не удалось»; якорь и замена дописаны им до прогона)
    "prev-signs-off": [("    movable, needed, foreign, container, unread, unknown = judge_stands(\n"
                        "        previous, run_ended={p: _marker_time(p) for p in previous})",
                        "    movable, needed, foreign, container, unread, unknown = "
                        "previous, [], [], _run_container(), None, []")],
    # прежний провал удаляется насовсем, мимо Корзины, — как до части 3
    "prev-permanent": [("    removed, busy, refused, no_room, no_bin, why_no_bin, test = _previous_to_bin(movable)",
                        "    (removed, busy, refused), no_room, no_bin, why_no_bin, test = "
                        "_remove_previous(movable), [], [], None, False")],
    # правки самого прежнего прогона (до его метки) считаются признаком «им пользуются»
    "prev-own-edits": [("        if run_ended is not None and mtime <= run_ended + KEPT_EDIT_SLACK_S:",
                        "        if False:")],
    # номер процесса из метки не сверяется с часом старта: номер, занятый другим процессом позже, держит стенд
    "prev-pid-reused": [("                if started is not None and started > ended:",
                         "                if False:")],
    # счёт убранных — отдельной строкой до «СОХРАНЕНЫ», как во второй редакции
    "prune-own-line": [('        print(f"\\n📂 Временные рабочие каталоги СОХРАНЕНЫ ({why}) — всего {len(_stands)}{pruned}:")',
                        '        print("🧹" + pruned.lstrip(" ·")) if pruned else None\n'
                        '        print(f"\\n📂 Временные рабочие каталоги СОХРАНЕНЫ ({why}) — всего {len(_stands)}:")')],
    "refuse-as-fail": [('        return "прогон отказался мерить" if _exit_code == 2 else "прогон провалился"',
                        '        return "прогон провалился"')],
    "break-ignored": [("    _expected_break = True",
                       "    _expected_break = False")],
    "break-any-code": [("    return _expected_break and _exit_code == 1",
                        "    return _expected_break")],
    "success-silent": [("        if previous:",
                        "        if False:")],
    "no-home": [("    p = Path(tempfile.mkdtemp(prefix=prefix, dir=_home))",
                 "    p = Path(tempfile.mkdtemp(prefix=prefix))")],
    "home-ignores-temp": [("        return            # вызывающий нарочно дал другую временную папку — его слово главнее",
                           "        pass")],
    # ── срок хранения (этап Э6) ──
    "sweep-age-ignored": [("        if now - changed <= limit_s:\n            continue\n", ""),
                          ("        if now - kept_at > limit_s:", "        if True:")],
    "sweep-nested": [("    if _home is not None or _swept:", "    if _swept:")],
    "sweep-no-stamp": [("    if age is not None and 0 <= age < SWEEP_EVERY_S:\n        return False\n", "")],
    "sweep-any-prefix": [("        unmarked = [p for p in unmarked if p.name.startswith(tuple(known))]\n", "")],
    "sweep-rest-any-prefix": [("        leftovers = [(p, base) for p, base in leftovers if base.startswith(tuple(known))]\n",
                               "")],
    "sweep-links": [("            if _is_link(entry) or not entry.is_dir(follow_symlinks=False):\n"
                     "                continue\n            changed =",
                     "            if not entry.is_dir(follow_symlinks=False):\n"
                     "                continue\n            changed =")],
    "sweep-no-stand-check": [('        if fields is None or fields.get("stand") != _real(path):',
                              "        if fields is None:")],
    "sweep-bad-at-ts": [("        except ValueError:\n            continue\n        if now - kept_at",
                         "        except ValueError:\n            kept_at = 0.0\n        if now - kept_at")],
    "sweep-no-room-check": [("        if sizes[p] <= room:", "        if True:")],
    "sweep-keep-env-spared": [("        if now - kept_at > limit_s:",
                               '        if now - kept_at > limit_s and fields.get("kind") != "keep_env":')],
    "sweep-var-ignored": [('    raw = os.environ.get(MAX_AGE_ENV, "").strip()', '    raw = ""')],
    "sweep-zero-on": [("    return hours if hours > 0 and math.isfinite(hours) else None",
                       "    return hours if math.isfinite(hours) else None")],
}
# Какие случаи ОБЯЗАНЫ провалиться при каждой поломке — записано ДО прогона.
BREAK_FAILS = {
    "name-key": ["③"],
    "dir-key": ["③б"],
    "args-ignored": ["⑪", "⑬", "⑮", "⑮в"],
    "args-not-resolved": ["⑮", "⑮в"],
    "root-ignored": ["⑭"],
    "cwd-in-key": ["⑮б"],
    # До части 3 карточки 806 здесь стояло ["④", "⑲"]. ⑲ снят 2026-12-07 ПОСЛЕ прогонов 19:41 и 19:55 UTC (оба раза
    # поломка дала провал только ④): без сверки метки провал B берёт стенд идущего A за прежний провал, но с части
    # 3 прежний провал перед уборкой судится признаками — стенд A заведён секунды назад, и его держит признак ①
    # «им пользуются» (вывод по коду: B свой вывод случаю не отдаёт). Поломку по-прежнему ловит ④
    "no-marker-check": ["④"],
    "keep-env-pruned": ["⑤", "㉟"],
    "keepenv-run-prunes": ["⑤б"],
    "joined-not-resolved": ["⑮в"],
    "no-vanish-check": ["㉚", "㉜"],
    "nested-says-inspect": ["㉛"],
    "resolve-at-import": ["㉝"],
    "race-as-busy": ["㉞"],
    "keep-env-counted": ["㉟"],
    # В1–В8 дописаны в части 3 карточки 806 ДО их первого прогона: без поиска прежних стендов нет ни суда, ни
    # переноса — каждый новый случай ждёт строку или Корзину. Прежние одиннадцать не менялись
    "no-prune": ["①", "②", "⑦", "⑨", "⑬", "⑭", "⑮б", "⑮в", "㉑", "㉒", "㉔",
                 "В1", "В2", "В3", "В4", "В5", "В6", "В7", "В8"],
    "kinds-mixed": ["⑥", "⑯", "⑰", "⑱"],
    "start-ignored": ["⑳"],
    "marker-at-new": ["⑲"],
    "marker-at-new-undeclared": ["⑲", "⑲б"],
    "no-stand-check": ["㉒"],
    "links-followed": ["㉓"],
    "no-rename-probe": ["㉑", "㉞", "㊶"],
    "release-no-prefix": ["㉔"],
    "zero-line": ["③", "④", "㉓"],
    # В1 дописан в части 3 карточки 806 ДО прогона: он ищет «нужных не тронуто: 1» в самой строке «СОХРАНЕНЫ»
    "prune-own-line": ["①", "В1"],
    # ── часть 3 карточки 806, записано ДО первого прогона В1–В8 ──
    # всё прежнее идёт к уборке: нужный по ② (В1), по ③ (В2), при непрочитанной базе (В3), с правкой после метки
    # (В4), чужого контура (В7), с живым процессом прогона (В8) — не удержан
    "prev-signs-off": ["В1", "В2", "В3", "В4", "В7", "В8"],
    # прежний провал уходит насовсем: каждая вторая половина «в Корзине» (В1 В2 В4 В6 В7 В8) и «Корзины нет —
    # остаётся» (В5) провалены; прежние случаи судят только «прежнего нет на месте» и проходят
    "prev-permanent": ["В1", "В2", "В4", "В5", "В6", "В7", "В8"],
    # правки самого прежнего прогона держат его стенд — прежний провал, повторённый в пределах часа, не убирается
    # никогда: все прежние случаи уборки (как у no-prune, кроме В3, где стенд и так остаётся) и В-случаи с переносом
    "prev-own-edits": ["①", "②", "⑦", "⑨", "⑬", "⑭", "⑮б", "⑮в", "㉑", "㉒", "㉔",
                       "В1", "В2", "В4", "В5", "В6", "В7", "В8"],
    "prev-pid-reused": ["В8"],
    "refuse-as-fail": ["⑨"],
    "break-ignored": ["⑩", "⑩б"],
    "break-any-code": ["㉕"],
    "success-silent": ["⑥"],
    # ㉚ дописан ПОСЛЕ прогона 03.10 14:21 UTC: прогноз не учёл, что ㉚ требует первый стенд внутри дома
    "no-home": ["㉗", "㉙", "㉚"],
    "home-ignores-temp": ["㉘", "㉝"],
    # срок хранения: ④ — каталог без метки лежит до первого прогона, и срок без сверки снял бы его;
    # ㊺ — молодой каталог верхнего уровня уносит вложенный старый.
    # До карточки #844 здесь стояло ["④", "㊱", "㊲", "㊺", "㊼"]. ④ снят 2026-12-07 ДО прогона, по коду: с #844
    # уборка судит признак «им пользуются», а каталог ④ создан секунды назад — его держит признак, даже когда
    # сверка срока выключена поломкой. ㊱ ㊲ ㊺ ㊼ остаются: их молодые каталоги (1–2 ч) старше окна признака (1 ч).
    "sweep-age-ignored": ["㊱", "㊲", "㊺", "㊼"],
    "sweep-nested": ["㊹"],
    "sweep-no-stamp": ["㊽"],
    "sweep-any-prefix": ["㊲"],
    "sweep-rest-any-prefix": ["㊷"],
    "sweep-links": ["㊳"],
    "sweep-no-stand-check": ["㊴"],
    "sweep-bad-at-ts": ["㊵"],
    "sweep-no-room-check": ["㊸"],
    "sweep-keep-env-spared": ["㊻"],
    "sweep-var-ignored": ["㊼", "㊾"],
    "sweep-zero-on": ["㊾"],
}
CASE_IDS = ["①", "②", "③", "③б", "④", "⑤", "⑤б", "⑤в", "⑥", "⑦", "⑧", "⑨", "⑩", "⑩б", "⑪", "⑫",
            "⑬", "⑭", "⑮", "⑮б", "⑮в", "⑯", "⑰", "⑱", "⑲", "⑲б", "⑳", "㉑", "㉒", "㉓", "㉔", "㉕", "㉖",
            "㉗", "㉘", "㉙", "㉚", "㉛", "㉜", "㉝", "㉞", "㉟",
            "㊱", "㊲", "㊳", "㊴", "㊵", "㊶", "㊷", "㊸", "㊹", "㊺", "㊻", "㊼", "㊽", "㊾",
            "В1", "В2", "В3", "В4", "В5", "В6", "В7", "В8"]

OUTCOMES = {
    "ok": ["sys.exit(mezo_stand.finish(0))"],
    "fail": ["sys.exit(mezo_stand.finish(1))"],
    "refuse": ["sys.exit(mezo_stand.finish(2))"],
    "crash": ["raise SystemExit('упало до объявления исхода')"],
    "break_ok": ["mezo_stand.expected_break()", "sys.exit(mezo_stand.finish(1))"],
    "break_refuse": ["mezo_stand.expected_break()", "sys.exit(mezo_stand.finish(2))"],
    "break_then_crash": ["mezo_stand.expected_break()", "raise SystemExit('упало после объявления поломки')"],
    # ждёт файла-сигнала из PROBE_WAIT (не дольше минуты), потом провал — для параллельного случая
    "wait_fail": ["import os, time",
                  "w = os.environ.get('PROBE_WAIT')",
                  "deadline = time.time() + 60",
                  "while w and not os.path.exists(w) and time.time() < deadline: time.sleep(0.05)",
                  "sys.exit(mezo_stand.finish(1))"],
}

# Вложенный вызов (второй возврат PROTO): внешний скрипт заводит стенд и зовёт внутренний,
# передавая ему путь СВОЕГО стенда (как приёмка передаёт живому инструменту --db <свой стенд>).
INNER_CODE = """# -*- coding: utf-8 -*-
import sys
import mezo_stand
r = mezo_stand.new(%r)
(r / 'data.txt').write_text('x', encoding='utf-8')
print('INNER=' + str(r), flush=True)
sys.exit(mezo_stand.finish(1))
""" % PREFIX
OUTER_CODE = """# -*- coding: utf-8 -*-
import os
import subprocess
import sys
from pathlib import Path
import mezo_stand
r = mezo_stand.new(%r)
print('OUTER=' + str(r), flush=True)
env = dict(os.environ)
if len(sys.argv) > 3 and sys.argv[2] == 'redirect':
    env['TMP'] = env['TEMP'] = env['TMPDIR'] = sys.argv[3]
p = subprocess.run([sys.executable, str(Path(__file__).with_name('inner.py')), str(r)], env=env,
                   capture_output=True, text=True, encoding='utf-8', errors='replace')
print(p.stdout + p.stderr, flush=True)
sys.exit(mezo_stand.finish(0 if sys.argv[1] == 'ok' else 1))
""" % PREFIX_OUT

# ㉚ дом исчезает посреди прогона: первый стенд лёг внутрь дома, дом убран, второй new()
VANISH_CODE = """# -*- coding: utf-8 -*-
import os
import shutil
import sys
import mezo_stand
r = mezo_stand.new(%r)
print('STAND=' + str(r), flush=True)
shutil.rmtree(os.environ['MEZO_STAND_HOME'])
r = mezo_stand.new(%r)
(r / 'data.txt').write_text('x', encoding='utf-8')
print('STAND=' + str(r), flush=True)
sys.exit(mezo_stand.finish(1))
""" % (PREFIX, PREFIX)
# ㉝ временную папку сменили ПОСЛЕ import mezo_stand и до первого стенда
RETMP_CODE = """# -*- coding: utf-8 -*-
import os
import sys
import mezo_stand
other = os.environ['PROBE_OTHER_TMP']
for name in ('TMP', 'TEMP', 'TMPDIR'):
    os.environ[name] = other
r = mezo_stand.new(%r)
print('STAND=' + str(r), flush=True)
sys.exit(mezo_stand.finish(1))
""" % PREFIX
# ㉞ гонка уборщиков: каталог прежнего прогона исчез до пробного переименования
RACE_CODE = """# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path
import mezo_stand
gone = Path(os.environ['TMP']) / (%r + 'gone0000')
removed, busy, partial = mezo_stand._remove_previous([gone])
print(f'RACE removed={removed} busy={len(busy)} partial={len(partial)}', flush=True)
sys.exit(mezo_stand.finish(0))
""" % PREFIX

RESULTS: list[tuple[str, bool]] = []


def case(number: str, title: str, ok: bool, detail: str) -> None:
    RESULTS.append((number, bool(ok)))
    print(f"{'✅' if ok else '🔴'} {number} {title}\n   {detail}")


SKIPPED: list[str] = []      # случаи, не поставленные на этой системе (вне Windows — ㉑ и ㊶)


def unmeasured(number: str, title: str, reason: str) -> None:
    """Случай не поставлен: на этой системе его условие не построить. В счёт пройденных и проваленных не идёт."""
    SKIPPED.append(number)
    print(f"⚪ {number} {title}\n   не поставлен: {reason}")


# Занятость стенда в ㉑ и ㊶ ставится открытым файлом: на Windows он не даёт перенести каталог. Вне Windows
# открытый файл переносу не мешает — занятость этим способом не построить (как ⑮ ⑱ ⑲ ㉙ в bite-scratch-folders.py).
NOT_WINDOWS_BUSY = "вне Windows открытый файл не мешает переносу каталога — занятость так не построить"


def said(out: str, phrase: str, n: int) -> bool:
    """Строка с числом n ЦЕЛЫМ словом: «убрано: 1» не находится в «убрано: 10» (находка PROTO)."""
    return re.search(re.escape(phrase) + rf" {n}(?!\d)", out) is not None


def real(path) -> str:
    return os.path.normcase(os.path.realpath(path))


class Lab:
    """Песочница одного случая: каталог временной папки для стендов и каталоги подставных скриптов."""

    def __init__(self, root: Path, name: str, helper: Path):
        self.base = root / name
        self.tmp = self.base / "tmp"
        self.tmp.mkdir(parents=True)
        self.bin = self.base / "bin"
        self.helper = helper

    def put(self, host: str, name: str, code: str) -> Path:
        """Положить скрипт и помощник рядом. Вернуть путь скрипта."""
        host_dir = self.base / host
        host_dir.mkdir(exist_ok=True)
        shutil.copy2(self.helper, host_dir / "mezo_stand.py")
        path = host_dir / name
        path.write_text(code, encoding="utf-8")
        return path

    def script(self, outcome: str, prefixes=(PREFIX,), host: str = "host-a", name: str = "probe.py",
               use_release: bool = False) -> tuple[Path, str]:
        """Положить подставной скрипт с заданным исходом. Вернуть (путь скрипта, его текст)."""
        lines = ["# -*- coding: utf-8 -*-", "import sys", "import tempfile", "from pathlib import Path",
                 "import mezo_stand"]
        for prefix in prefixes:
            if use_release:
                lines.append(f"r = Path(tempfile.mkdtemp(prefix={prefix!r})); mezo_stand.release(r)")
            else:
                lines.append(f"r = mezo_stand.new({prefix!r})")
            lines.append("(r / 'data.txt').write_text('x', encoding='utf-8'); print('STAND=' + str(r), flush=True)")
        lines += OUTCOMES[outcome]
        code = "\n".join(lines) + "\n"
        return self.put(host, name, code), code

    def env(self, env_extra=None) -> dict:
        env = dict(os.environ, PYTHONIOENCODING="utf-8",
                   TMP=str(self.tmp), TEMP=str(self.tmp), TMPDIR=str(self.tmp))
        # стенд самой приёмки (MEZO_STAND_HOME) подставным скриптам не наследуется: вложение
        # испытывается отдельно, случаями ㉗–㉙
        # MEZO_CONTAINER вызывающего — тоже нет (часть 3 карточки 806): уборка прежнего провала судит признаки
        # ② и ③ по базе контура, и подставной скрипт читал бы живую базу вызывающего; контур случаю дают В-случаи
        for name in ("MEZO_KEEP_STANDS", "MEZO_SCRIPTS_ROOT", "PROBE_WAIT", "MEZO_STAND_HOME",
                     "MEZO_STAND_HOME_TEMP", "MEZO_STAND_MAX_AGE_H", "MEZO_STAND_TEST_BIN_MB", "MEZO_CONTAINER"):
            env.pop(name, None)
        # уборка по сроку переносит не в живую Корзину, а в каталог песочницы; срок — по умолчанию
        # помощника (48 ч), даже если приёмку запустили с MEZO_STAND_MAX_AGE_H=0 ради живой папки
        env["MEZO_STAND_TEST_BIN"] = str(self.bin)
        env.update(env_extra or {})
        return env

    def execute(self, path: Path, args=(), cwd: Path | None = None, env_extra=None, via_c_code=None):
        """Запустить скрипт. cwd не задан — из его каталога коротким именем; задан — из него полным путём."""
        if via_c_code is not None:
            cmd = [sys.executable, "-c", via_c_code]
            run_dir = path.parent
        elif cwd is None:
            cmd = [sys.executable, path.name, *args]
            run_dir = path.parent
        else:
            cwd.mkdir(parents=True, exist_ok=True)
            cmd = [sys.executable, str(path), *args]
            run_dir = cwd
        p = subprocess.run(cmd, cwd=run_dir, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=self.env(env_extra))
        return (p.stdout or "") + (p.stderr or ""), p.returncode

    def run(self, outcome: str, prefixes=(PREFIX,), host: str = "host-a", env_extra=None, via_c=False,
            name: str = "probe.py", args=(), cwd: Path | None = None, use_release=False):
        """Запустить подставной скрипт. Вернуть (стенды, вывод, код выхода)."""
        path, code = self.script(outcome, prefixes, host, name, use_release)
        out, rc = self.execute(path, args, cwd, env_extra, via_c_code=code if via_c else None)
        return stands_of(out), out, rc


def stands_of(out: str) -> list[Path]:
    return [Path(m.strip()) for m in re.findall(r"STAND=(.+)", out)]


def first_path(out: str, tag: str) -> Path | None:
    m = re.search(rf"{tag}=(.+)", out)
    return Path(m.group(1).strip()) if m else None


def marker_fields(stand: Path) -> dict | None:
    """Поля метки стенда; None — метки нет."""
    m = stand / MARKER
    if not m.is_file():
        return None
    fields = {}
    for line in m.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep:
            fields[name] = value
    return fields


def marker_kind(stand: Path) -> str | None:
    """Вид исхода из метки стенда; None — метки нет."""
    fields = marker_fields(stand)
    return None if fields is None else fields.get("kind", "")


def make_link(link: Path, target: Path) -> None:
    """Ссылка на каталог: junction на Windows, symlink в остальных системах."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def run_parallel(lab: Lab, b_outcome: str) -> dict:
    """НАСТОЯЩИЕ параллельные прогоны одного вызова: A начат раньше и ждёт сигнала; B начат позже
    и кончается первым (исходом b_outcome); потом кончается A."""
    path, _ = lab.script("wait_fail")
    go = lab.base / "go.signal"
    log_a = lab.base / "a.log"
    with open(log_a, "w", encoding="utf-8") as fa:
        proc_a = subprocess.Popen([sys.executable, path.name], cwd=path.parent, stdout=fa,
                                  stderr=subprocess.STDOUT, env=lab.env({"PROBE_WAIT": str(go)}))
    res = {"sa": None, "sb": None, "alive": False, "marker_while": None}
    try:
        deadline = time.time() + 30
        while time.time() < deadline and res["sa"] is None:
            found = stands_of(log_a.read_text(encoding="utf-8", errors="replace"))
            res["sa"] = found[0] if found else None
            if res["sa"] is None:
                time.sleep(0.05)
        time.sleep(0.05)   # час начала B строго позже часа начала A
        found_b, _, _ = lab.run(b_outcome)
        res["sb"] = found_b[0] if found_b else None
        sa = res["sa"]
        res["alive"] = sa is not None and sa.exists()
        res["marker_while"] = sa is not None and (sa / MARKER).exists()
    finally:
        go.write_text("go", encoding="utf-8")
        proc_a.wait(timeout=90)
    res["rc_a"] = proc_a.returncode
    return res


def apply_break(helper: Path, name: str, dest: Path) -> Path:
    src = helper.read_text(encoding="utf-8")
    for old, new in BREAKS[name]:
        if src.count(old) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: место нарочной поломки «{name}» встречается {src.count(old)} раз "
                  f"вместо одного — помощник менялся, правь приёмку")
            sys.exit(mezo_stand.finish(2))
        src = src.replace(old, new, 1)
    dest.mkdir(parents=True, exist_ok=True)
    broken = dest / "mezo_stand.py"
    broken.write_text(src, encoding="utf-8")
    return broken


def run_cases(root: Path, helper: Path) -> None:
    # ① ВСТРЕЧНЫЙ ИЗ КРИТЕРИЯ КАРТОЧКИ: два провала подряд → остаются стенды только второго;
    #    счёт убранных — В строке «СОХРАНЕНЫ», отдельной строки нет: она вытесняла итог приёмки из
    #    хвоста bite-all (мелочь третьей приёмки PROTO)
    lab = Lab(root, "c1", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), out2, _ = lab.run("fail")
    head = next((ln for ln in out2.splitlines() if "СОХРАНЕНЫ" in ln), "")
    prune_lines = [ln for ln in out2.splitlines() if SAID_ANY_PRUNE in ln]
    in_head = said(head, SAID_FAIL, 1) and len(prune_lines) == 1
    case("①", "два провала одного вызова подряд — остаются стенды только второго, счёт убранных в строке «СОХРАНЕНЫ»",
         not s1.exists() and s2.exists() and marker_kind(s2) == "failed" and in_head,
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()} · метка второго: {marker_kind(s2)} · "
         f"«убрано: 1» в строке «СОХРАНЕНЫ»: {said(head, SAID_FAIL, 1)} · строк со счётом уборки: {len(prune_lines)}")

    # ② два начала имён в одном прогоне — второй провал убирает оба стенда первого
    lab = Lab(root, "c2", helper)
    (a1, b1), _, _ = lab.run("fail", prefixes=(PREFIX, PREFIX_2))
    (a2, b2), out2, _ = lab.run("fail", prefixes=(PREFIX, PREFIX_2))
    case("②", "два начала имён в прогоне — второй провал убрал оба стенда первого",
         not a1.exists() and not b1.exists() and a2.exists() and b2.exists() and said(out2, SAID_FAIL, 2),
         f"первые на месте: {a1.exists()}, {b1.exists()} · вторые на месте: {a2.exists()}, {b2.exists()}")

    # ③ ДРУГОЙ скрипт с тем же именем файла и тем же началом имени (копия пакета у соседа);
    #    оба запущены из ОДНОГО рабочего каталога
    lab = Lab(root, "c3", helper)
    common = lab.base / "common-cwd"
    (sb,), _, _ = lab.run("fail", host="host-b", cwd=common)
    (sa,), out_a, _ = lab.run("fail", host="host-a", cwd=common)
    case("③", "чужой скрипт с тем же именем файла и началом имени — его провал цел, строки уборки нет",
         sb.exists() and sa.exists() and SAID_ANY_PRUNE not in out_a,
         f"стенд другого скрипта на месте: {sb.exists()} · свой на месте: {sa.exists()} · "
         f"строка уборки: {'есть' if SAID_ANY_PRUNE in out_a else 'нет'}")

    # ③б ДРУГОЙ скрипт в ТОМ ЖЕ каталоге с тем же началом имени (живая пара: bite-stale-urgency.py
    #     и bite-urgency-threshold.py — обе new("bite-urgency-"); находка PROTO Д2)
    lab = Lab(root, "c3b", helper)
    (so,), _, _ = lab.run("fail", name="probe2.py")
    (sa,), _, _ = lab.run("fail")
    case("③б", "второй скрипт в том же каталоге с тем же началом имени — его провал цел",
         so.exists() and sa.exists(),
         f"стенд соседнего скрипта на месте: {so.exists()} · свой на месте: {sa.exists()}")

    # ④ каталог того же начала имени БЕЗ метки — так выглядит прогон, который идёт сейчас
    lab = Lab(root, "c4", helper)
    running = lab.tmp / (PREFIX + "running1")
    running.mkdir()
    (running / "data.txt").write_text("x", encoding="utf-8")
    (s,), out, _ = lab.run("fail")
    case("④", "каталог без метки (идущий прогон, старое накопленное) — не тронут, строки уборки нет",
         running.exists() and s.exists() and SAID_ANY_PRUNE not in out,
         f"каталог без метки на месте: {running.exists()} · строка уборки: "
         f"{'есть' if SAID_ANY_PRUNE in out else 'нет'}")

    # ⑤ первый прогон сохранён по MEZO_KEEP_STANDS, второй провалился — первый цел
    lab = Lab(root, "c5", helper)
    (s1,), _, _ = lab.run("fail", env_extra={"MEZO_KEEP_STANDS": "1"})
    (s2,), _, _ = lab.run("fail")
    case("⑤", "сохранённое по MEZO_KEEP_STANDS следующий провал не убирает",
         s1.exists() and s2.exists() and marker_kind(s1) == "keep_env",
         f"первый на месте: {s1.exists()} · метка первого: {marker_kind(s1)} · второй на месте: {s2.exists()}")

    # ⑤б провал, затем прогон с MEZO_KEEP_STANDS=1 — прогон по переменной никого не убирает (находка PROTO Д3)
    lab = Lab(root, "c5b", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, _ = lab.run("fail", env_extra={"MEZO_KEEP_STANDS": "1"})
    case("⑤б", "провал, затем прогон по MEZO_KEEP_STANDS — прежний провал цел",
         s1.exists() and s2.exists() and marker_kind(s2) == "keep_env",
         f"провал на месте: {s1.exists()} · второй на месте: {s2.exists()} · метка второго: {marker_kind(s2)}")

    # ⑤в два прогона по MEZO_KEEP_STANDS подряд — оба целы
    lab = Lab(root, "c5c", helper)
    (s1,), _, _ = lab.run("fail", env_extra={"MEZO_KEEP_STANDS": "1"})
    (s2,), _, _ = lab.run("fail", env_extra={"MEZO_KEEP_STANDS": "1"})
    case("⑤в", "два прогона по MEZO_KEEP_STANDS подряд — оба стенда целы",
         s1.exists() and s2.exists() and marker_kind(s1) == "keep_env" and marker_kind(s2) == "keep_env",
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()}")

    # ⑥ провал и отказ (разные виды — оба хранятся), потом успех с тремя стендами: прежние целы и
    #    посчитаны числом, свои три успех убрал
    lab = Lab(root, "c6", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, _ = lab.run("refuse")
    own, out3, _ = lab.run("ok", prefixes=(PREFIX, PREFIX_2, PREFIX_3))
    case("⑥", "провал и отказ, потом успех с тремя стендами — прежних названо 2, своих убрано 3",
         s1.exists() and s2.exists() and len(own) == 3 and not any(p.exists() for p in own)
         and said(out3, SAID_KEPT, 2) and said(out3, SAID_OWN, 3),
         f"провал и отказ на месте: {s1.exists()}, {s2.exists()} · «сохранены: 2»: {said(out3, SAID_KEPT, 2)} · "
         f"«убрано: 3»: {said(out3, SAID_OWN, 3)}")

    # ⑦ исход не объявлен (падение) дважды — остался только второй
    lab = Lab(root, "c7", helper)
    (s1,), _, _ = lab.run("crash")
    (s2,), out2, _ = lab.run("crash")
    case("⑦", "падение без объявления исхода дважды — остался только второй",
         not s1.exists() and s2.exists() and marker_kind(s2) == "undeclared" and said(out2, SAID_OTHER, 1),
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()} · метка второго: {marker_kind(s2)}")

    # ⑧ python -c: скрипта-файла нет — метки и уборки нет, отказа тоже
    lab = Lab(root, "c8", helper)
    (s,), out, rc = lab.run("fail", via_c=True)
    case("⑧", "python -c без файла скрипта — стенд сохранён без метки, уборки нет, отказа нет",
         s.exists() and marker_kind(s) is None and rc == 1 and "метка не поставлена" in out,
         f"код {rc} · стенд на месте: {s.exists()} · метка: {marker_kind(s)}")

    # ⑨ отказ мерить (код 2) дважды — остался только второй, назван своими словами
    lab = Lab(root, "c9", helper)
    (s1,), _, _ = lab.run("refuse")
    (s2,), out2, rc = lab.run("refuse")
    case("⑨", "отказ мерить (код 2) дважды — остался только второй, назван «отказался мерить»",
         not s1.exists() and s2.exists() and rc == 2 and marker_kind(s2) == "refused"
         and "прогон отказался мерить" in out2 and "прогон провалился" not in out2,
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()} · метка: {marker_kind(s2)} · "
         f"слова: {'отказался мерить' if 'прогон отказался мерить' in out2 else 'НЕ те'}")

    # ⑩ нарочная поломка, ожидание подтвердилось — стенд убран, код выхода прежний
    lab = Lab(root, "c10", helper)
    (s,), out, rc = lab.run("break_ok")
    case("⑩", "поломка с подтверждённым ожиданием — стенд убран, код выхода 1 сохранён",
         not s.exists() and rc == 1 and "ожидание нарочной поломки подтвердилось" in out,
         f"код {rc} · стенд убран: {not s.exists()}")

    # ⑩б провал, затем подтверждённая поломка того же вызова — прежний провал цел (находка PROTO)
    lab = Lab(root, "c10b", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, rc = lab.run("break_ok")
    case("⑩б", "провал, затем подтверждённая поломка — прежний провал цел, стенд поломки убран",
         s1.exists() and not s2.exists() and rc == 1,
         f"код {rc} · провал на месте: {s1.exists()} · стенд поломки убран: {not s2.exists()}")

    # ⑪ подтверждённая поломка, затем провал: метка провала несёт поля ключа и свой путь
    lab = Lab(root, "c11", helper)
    (s1,), _, _ = lab.run("break_ok")
    (s2,), _, rc = lab.run("fail")
    f = marker_fields(s2) or {}
    try:
        at_ts_ok = float(f.get("at_ts", "")) > 0
    except ValueError:
        at_ts_ok = False
    fields_ok = (f.get("kind") == "failed" and f.get("reason") == "прогон провалился"
                 and f.get("stand") == real(s2) and f.get("args") == "[]" and "root" in f and at_ts_ok)
    case("⑪", "поломка, затем провал — стенд провала сохранён, метка несёт ключ, путь и час",
         not s1.exists() and s2.exists() and rc == 1 and fields_ok,
         f"код {rc} · стенд поломки убран: {not s1.exists()} · провал на месте: {s2.exists()} · "
         f"поля метки: {sorted(f)}")

    # ⑫ объявление поломки без finish(): падение после него — сохраняется всегда
    lab = Lab(root, "c12", helper)
    (s,), _, rc = lab.run("break_then_crash")
    case("⑫", "объявил поломку и упал до finish() — стенд сохранён (падение важнее объявления)",
         s.exists(),
         f"код {rc} · стенд на месте: {s.exists()}")

    # ⑬ П1: чистый провал, затем прогоны с --break (кончились кодом 1 без объявления): чистый цел;
    #    тот же --break дважды — остался второй; --break другой поломки — прежний --break цел
    lab = Lab(root, "c13", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, _ = lab.run("fail", args=("--break", "x"))
    (s3,), out3, _ = lab.run("fail", args=("--break", "x"))
    (s4,), _, _ = lab.run("fail", args=("--break", "y"))
    case("⑬", "чистый провал цел после --break · тот же --break дважды — остался второй · --break y не трогает --break x",
         s1.exists() and not s2.exists() and s3.exists() and s4.exists() and said(out3, SAID_FAIL, 1),
         f"чистый: {s1.exists()} · первый --break x убран: {not s2.exists()} · второй --break x: {s3.exists()} · "
         f"--break y: {s4.exists()}")

    # ⑭ П1: тот же скрипт с другим MEZO_SCRIPTS_ROOT — другой вызов; с тем же — тот же
    lab = Lab(root, "c14", helper)
    root_a, root_b = lab.base / "root-a", lab.base / "root-b"
    (s1,), _, _ = lab.run("fail", env_extra={"MEZO_SCRIPTS_ROOT": str(root_a)})
    (s2,), _, _ = lab.run("fail", env_extra={"MEZO_SCRIPTS_ROOT": str(root_b)})
    first_kept = s1.exists()
    (s3,), out3, _ = lab.run("fail", env_extra={"MEZO_SCRIPTS_ROOT": str(root_a)})
    case("⑭", "другой корень MEZO_SCRIPTS_ROOT — прежний провал цел; тот же корень — убран",
         first_kept and not s1.exists() and s2.exists() and s3.exists() and said(out3, SAID_FAIL, 1),
         f"корень A после корня B: {first_kept} · корень A убран вторым A: {not s1.exists()} · "
         f"корень B на месте: {s2.exists()}")

    # ⑮ относительный аргумент-путь из разных каталогов указывает на РАЗНЫЕ файлы — разные вызовы
    lab = Lab(root, "c15", helper)
    cwd1, cwd2 = lab.base / "cwd-1", lab.base / "cwd-2"
    for d, text in ((cwd1, "a"), (cwd2, "b")):
        d.mkdir()
        (d / "arg.txt").write_text(text, encoding="utf-8")
    (s1,), _, _ = lab.run("fail", args=("arg.txt",), cwd=cwd1)
    (s2,), _, _ = lab.run("fail", args=("arg.txt",), cwd=cwd2)
    case("⑮", "одинаковый относительный аргумент-путь из разных каталогов (разные файлы) — прежний провал цел",
         s1.exists() and s2.exists(),
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()}")

    # ⑮б тот же вызов без аргументов из другого рабочего каталога — тот же вызов (каталог в ключ не входит)
    lab = Lab(root, "c15b", helper)
    (s1,), _, _ = lab.run("fail", cwd=lab.base / "cwd-1")
    (s2,), out2, _ = lab.run("fail", cwd=lab.base / "cwd-2")
    case("⑮б", "тот же вызов из другого рабочего каталога — прежний провал убран",
         not s1.exists() and s2.exists() and said(out2, SAID_FAIL, 1),
         f"первый убран: {not s1.exists()} · второй на месте: {s2.exists()}")

    # ⑮в слитная форма «--helper=arg.txt»: из разных каталогов — разные файлы, разные вызовы;
    #     снова из первого — тот же файл, тот же вызов (мелочь третьей приёмки PROTO)
    lab = Lab(root, "c15c", helper)
    cwd1, cwd2 = lab.base / "cwd-1", lab.base / "cwd-2"
    for d, text in ((cwd1, "a"), (cwd2, "b")):
        d.mkdir()
        (d / "arg.txt").write_text(text, encoding="utf-8")
    (s1,), _, _ = lab.run("fail", args=("--helper=arg.txt",), cwd=cwd1)
    (s2,), _, _ = lab.run("fail", args=("--helper=arg.txt",), cwd=cwd2)
    both = s1.exists() and s2.exists()
    (s3,), _, _ = lab.run("fail", args=("--helper=arg.txt",), cwd=cwd1)
    case("⑮в", "слитная форма «--helper=arg.txt»: разные файлы — оба провала целы; тот же файл — прежний убран",
         both and not s1.exists() and s2.exists() and s3.exists(),
         f"после второго каталога оба на месте: {both} · первый убран третьим (тот же файл): {not s1.exists()} · "
         f"второй на месте: {s2.exists()}")

    # ⑯ П2: провал, затем отказ мерить — провал цел (отказ доказывает меньше провала)
    lab = Lab(root, "c16", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, rc = lab.run("refuse")
    case("⑯", "провал, затем отказ мерить (код 2) — провал цел",
         s1.exists() and s2.exists() and rc == 2,
         f"провал на месте: {s1.exists()} · отказ на месте: {s2.exists()}")

    # ⑰ П2: провал, затем падение — провал цел
    lab = Lab(root, "c17", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), _, _ = lab.run("crash")
    case("⑰", "провал, затем падение без объявления исхода — провал цел",
         s1.exists() and s2.exists() and marker_kind(s2) == "undeclared",
         f"провал на месте: {s1.exists()} · падение на месте: {s2.exists()}")

    # ⑱ П2 обратно: отказ мерить, затем провал — провал отказ не убирает
    lab = Lab(root, "c18", helper)
    (s1,), _, _ = lab.run("refuse")
    (s2,), _, _ = lab.run("fail")
    case("⑱", "отказ мерить, затем провал — отказ цел (провал убирает только прежний провал)",
         s1.exists() and s2.exists(),
         f"отказ на месте: {s1.exists()} · провал на месте: {s2.exists()}")

    # ⑲ ⑳ Д1 и П3: B кончается ПРОВАЛОМ, пока A идёт. У идущего A метки НЕТ (иначе B найдёт его);
    #     после конца A стенд B цел
    lab = Lab(root, "c19", helper)
    r = run_parallel(lab, "fail")
    sa, sb = r["sa"], r["sb"]
    a_final = sa is not None and sa.exists() and marker_kind(sa) == "failed"
    case("⑲", "идущий A: метки нет, провал B того же вызова его не тронул; после конца A — сохранён с меткой",
         r["alive"] and r["marker_while"] is False and a_final,
         f"стенд A после провала B: {r['alive']} · метка у идущего A: {r['marker_while']} · "
         f"после конца A с меткой провала: {a_final}")
    case("⑳", "A начат раньше, кончил позже — стенд B, начатого позже, цел",
         sb is not None and sb.exists(),
         f"стенд B после конца A: {sb is not None and sb.exists()} · код A: {r['rc_a']}")

    # ⑲б Д1, остаток (второй возврат PROTO): B кончается ПАДЕНИЕМ, пока A идёт — A цел
    lab = Lab(root, "c19b", helper)
    r = run_parallel(lab, "crash")
    sa = r["sa"]
    a_final = sa is not None and sa.exists() and marker_kind(sa) == "failed"
    case("⑲б", "идущий A не тронут падением B того же вызова; после конца A — сохранён с меткой",
         r["alive"] and a_final,
         f"стенд A после падения B: {r['alive']} · после конца A с меткой провала: {a_final}")

    # ㉑ занятый стенд прежнего провала (в нём открыт файл) не трогается вовсе, а не по частям
    if os.name != "nt":
        unmeasured("㉑", "занятый стенд прежнего провала — цел ЦЕЛИКОМ (метка и файлы), назван «занято»",
                   NOT_WINDOWS_BUSY)
    else:
        lab = Lab(root, "c21", helper)
        (s1,), _, _ = lab.run("fail")
        held = open(s1 / "data.txt", encoding="utf-8")
        try:
            (s2,), out2, _ = lab.run("fail")
        finally:
            held.close()
        case("㉑", "занятый стенд прежнего провала — цел ЦЕЛИКОМ (метка и файлы), назван «занято»",
             s1.exists() and (s1 / MARKER).is_file() and (s1 / "data.txt").is_file() and s2.exists()
             and said(out2, SAID_FAIL, 0) and said(out2, SAID_BUSY, 1),
             f"стенд на месте: {s1.exists()} · метка: {(s1 / MARKER).is_file()} · файл: {(s1 / 'data.txt').is_file()} · "
             f"строка «занято, не тронуто: 1»: {said(out2, SAID_BUSY, 1)}")

    # ㉒ копия стенда рядом («<стенд> - Copy» из Проводника) — метка указывает не на неё
    lab = Lab(root, "c22", helper)
    (s1,), _, _ = lab.run("fail")
    copy = s1.with_name(s1.name + " - Copy")
    shutil.copytree(s1, copy)
    (s2,), out2, _ = lab.run("fail")
    case("㉒", "копия стенда с той же меткой — копия цела, сам прежний провал убран",
         not s1.exists() and copy.exists() and s2.exists() and said(out2, SAID_FAIL, 1),
         f"прежний убран: {not s1.exists()} · копия на месте: {copy.exists()}")

    # ㉓ ссылка (junction) с началом имени стенда на каталог с подходящей меткой — не трогается и не считается
    lab = Lab(root, "c23", helper)
    (s1,), _, _ = lab.run("fail")
    target = lab.base / "link-target"
    os.rename(s1, target)
    marker = target / MARKER
    if not marker.is_file():
        # помощник метку не ставит (редакция до карточки #657) — случай не собрать, это провал, а не падение
        case("㉓", "ссылка на каталог вместо стенда — ссылка и цель целы, строки уборки нет",
             False, "провал не помечен — случай не собран: помощник метку не ставит")
    else:
        marker.write_text(re.sub(r"(?m)^stand=.*$", lambda _m: "stand=" + real(target),
                                 marker.read_text(encoding="utf-8")), encoding="utf-8")
        link = lab.tmp / (PREFIX + "junction1")
        make_link(link, target)
        (s2,), out2, _ = lab.run("fail")
        case("㉓", "ссылка на каталог вместо стенда — ссылка и цель целы, строки уборки нет",
             os.path.lexists(link) and (target / "data.txt").is_file() and s2.exists()
             and SAID_ANY_PRUNE not in out2,
             f"ссылка на месте: {os.path.lexists(link)} · цель цела: {(target / 'data.txt').is_file()} · "
             f"строка уборки: {'есть' if SAID_ANY_PRUNE in out2 else 'нет'}")

    # ㉔ стенд, отданный release() без new() — начало имени выводится, уборка работает
    lab = Lab(root, "c24", helper)
    (s1,), _, _ = lab.run("fail", use_release=True)
    (s2,), out2, _ = lab.run("fail", use_release=True)
    case("㉔", "release() без new() дважды с провалом — остался только второй",
         not s1.exists() and s2.exists() and marker_kind(s2) == "failed" and said(out2, SAID_FAIL, 1),
         f"первый на месте: {s1.exists()} · второй на месте: {s2.exists()} · метка второго: {marker_kind(s2)}")

    # ㉕ expected_break() при коде 2 не действует — отказ мерить сохраняется
    lab = Lab(root, "c25", helper)
    (s,), _, rc = lab.run("break_refuse")
    case("㉕", "объявил поломку, но кончил кодом 2 — стенд сохранён как отказ",
         s.exists() and rc == 2 and marker_kind(s) == "refused",
         f"код {rc} · стенд на месте: {s.exists()} · метка: {marker_kind(s)}")

    # ㉖ метка прежней редакции (без аргументов, корня и часа) — не трогается, её уберёт janitor-stands.py
    lab = Lab(root, "c26", helper)
    (s1,), _, _ = lab.run("fail")
    f = marker_fields(s1) or {}
    (s1 / MARKER).write_text(f"script={f.get('script', '')}\nkind=failed\nreason=прогон провалился\n"
                             f"at=2026-10-02T23:00:00Z\npid=1\n", encoding="utf-8")
    (s2,), _, _ = lab.run("fail")
    case("㉖", "стенд с меткой прежней редакции — не тронут",
         s1.exists() and s2.exists(),
         f"стенд с прежней меткой на месте: {s1.exists()}")

    # ㉗ ВЛОЖЕННЫЕ ВЫЗОВЫ (второй возврат PROTO): внешний дважды зовёт внутренний с путём СВОЕГО стенда,
    #    внутренний кончается провалом, внешний проходит → во временной папке НИ ОДНОГО каталога
    lab = Lab(root, "c27", helper)
    lab.put("host-n", "inner.py", INNER_CODE)
    outer = lab.put("host-n", "outer.py", OUTER_CODE)
    out1, rc1 = lab.execute(outer, ("ok",))
    out2, rc2 = lab.execute(outer, ("ok",))
    o1, i1 = first_path(out1, "OUTER"), first_path(out1, "INNER")
    nested = o1 is not None and i1 is not None and real(i1.parent) == real(o1)
    left = sorted(p.name for p in lab.tmp.iterdir() if p.name.startswith((PREFIX, PREFIX_OUT)))
    case("㉗", "вложенный провал внутри прошедшего внешнего — дважды, и во временной папке не осталось ничего",
         rc1 == 0 and rc2 == 0 and nested and not left,
         f"коды внешнего {rc1}, {rc2} · внутренний лёг внутрь внешнего: {nested} · осталось каталогов: {len(left)}")

    # ㉘ вызывающий нарочно дал внутреннему ДРУГУЮ временную папку — стенд ложится туда, не внутрь
    lab = Lab(root, "c28", helper)
    lab.put("host-n", "inner.py", INNER_CODE)
    outer = lab.put("host-n", "outer.py", OUTER_CODE)
    other = lab.base / "other-tmp"
    other.mkdir()
    out, rc = lab.execute(outer, ("ok", "redirect", str(other)))
    i = first_path(out, "INNER")
    case("㉘", "внутренний с другой временной папкой — его стенд в ней, а не внутри внешнего",
         rc == 0 and i is not None and real(i.parent) == real(other),
         f"код внешнего {rc} · стенд внутреннего в заданной папке: {i is not None and real(i.parent) == real(other)}")

    # ㉙ внешний провалился — вложенный стенд сохранён ВНУТРИ его стенда, для осмотра
    lab = Lab(root, "c29", helper)
    lab.put("host-n", "inner.py", INNER_CODE)
    outer = lab.put("host-n", "outer.py", OUTER_CODE)
    out, rc = lab.execute(outer, ("fail",))
    o, i = first_path(out, "OUTER"), first_path(out, "INNER")
    kept = o is not None and i is not None and o.exists() and i.exists() and real(i.parent) == real(o)
    case("㉙", "внешний провалился — вложенный стенд сохранён внутри его стенда",
         rc == 1 and kept,
         f"код внешнего {rc} · внешний и вложенный на месте, вложенный внутри: {kept}")

    # ── мелочи третьей приёмки PROTO (комментарий карточки 03.10 03:56 UTC) ──
    # ㉚ дом исчез посреди прогона (вызывающий оборвался, его стенд убран): второй new() не падает,
    #    стенд ложится на верхний уровень временной папки
    lab = Lab(root, "c30", helper)
    home = lab.base / "home"
    home.mkdir()
    probe = lab.put("host-a", "probe.py", VANISH_CODE)
    out, rc = lab.execute(probe, env_extra={"MEZO_STAND_HOME": str(home), "MEZO_STAND_HOME_TEMP": str(lab.tmp)})
    st = stands_of(out)
    first_in_home = len(st) > 0 and real(st[0].parent) == real(home)
    second_top = len(st) > 1 and st[1].exists() and real(st[1].parent) == real(lab.tmp)
    case("㉚", "дом исчез посреди прогона — второй стенд на верхнем уровне временной папки, без падения",
         rc == 1 and first_in_home and second_top and "Traceback" not in out,
         f"код {rc} · первый был в доме: {first_in_home} · второй на верхнем уровне: {second_top} · "
         f"падение: {'ДА' if 'Traceback' in out else 'нет'}")

    # ㉛ вложенный провал под прошедшим внешним: вложенный говорит, что его стенд внутри стенда
    #    вызывающего и уйдёт с ним, — «Осмотрите» не обещает
    lab = Lab(root, "c31", helper)
    lab.put("host-n", "inner.py", INNER_CODE)
    outer = lab.put("host-n", "outer.py", OUTER_CODE)
    out, rc = lab.execute(outer, ("ok",))
    case("㉛", "вложенный провал под прошедшим внешним — назван «внутри стенда вызывающего», «Осмотрите» нет",
         rc == 0 and SAID_NESTED in out and "Осмотрите" not in out,
         f"код внешнего {rc} · «внутри стенда вызывающего»: {SAID_NESTED in out} · "
         f"«Осмотрите»: {'есть' if 'Осмотрите' in out else 'нет'}")

    # ㉜ дом назван, но его нет с самого начала — стенд на верхнем уровне, без падения
    lab = Lab(root, "c32", helper)
    st, out, rc = lab.run("fail", env_extra={"MEZO_STAND_HOME": str(lab.base / "no-such-home"),
                                             "MEZO_STAND_HOME_TEMP": str(lab.tmp)})
    top = len(st) == 1 and st[0].exists() and real(st[0].parent) == real(lab.tmp)
    case("㉜", "дома нет с самого начала — стенд на верхнем уровне временной папки, без падения",
         rc == 1 and top and "Traceback" not in out,
         f"код {rc} · стенд на верхнем уровне: {top} · падение: {'ДА' if 'Traceback' in out else 'нет'}")

    # ㉝ временную папку сменили после import mezo_stand — дом решается при первом стенде, а не при
    #    загрузке: стенд в новой папке, не внутри дома
    lab = Lab(root, "c33", helper)
    home = lab.base / "home"
    other = lab.base / "other-tmp"
    home.mkdir()
    other.mkdir()
    probe = lab.put("host-a", "probe.py", RETMP_CODE)
    out, rc = lab.execute(probe, env_extra={"MEZO_STAND_HOME": str(home), "MEZO_STAND_HOME_TEMP": str(lab.tmp),
                                            "PROBE_OTHER_TMP": str(other)})
    st = stands_of(out)
    in_other = len(st) == 1 and real(st[0].parent) == real(other)
    case("㉝", "временную папку сменили после import — стенд в новой папке, а не внутри дома",
         rc == 1 and in_other,
         f"код {rc} · стенд в новой временной папке: {in_other} · "
         f"внутри дома: {len(st) == 1 and real(st[0].parent) == real(home)}")

    # ㉞ гонка уборщиков: каталог прежнего прогона исчез до переименования — это не «занято»
    lab = Lab(root, "c34", helper)
    probe = lab.put("host-a", "probe.py", RACE_CODE)
    out, rc = lab.execute(probe)
    race_ok = "RACE removed=0 busy=0 partial=0" in out
    case("㉞", "каталог исчез до переименования (гонка уборщиков) — не назван ни «занято», ни «не до конца»",
         rc == 0 and race_ok,
         f"код {rc} · {next((ln for ln in out.splitlines() if ln.startswith('RACE')), 'строки RACE нет')}")

    # ㉟ сохранённое по MEZO_KEEP_STANDS, затем успех — строки «сохранены» нет: это не неудачный прогон
    lab = Lab(root, "c35", helper)
    (s1,), _, _ = lab.run("fail", env_extra={"MEZO_KEEP_STANDS": "1"})
    own, out2, rc = lab.run("ok")
    case("㉟", "сохранённое по MEZO_KEEP_STANDS, затем успех — строки «сохранены» нет, свой стенд убран",
         s1.exists() and rc == 0 and SAID_KEPT not in out2 and len(own) == 1 and not own[0].exists(),
         f"код {rc} · сохранённое на месте: {s1.exists()} · строка «сохранены»: "
         f"{'есть' if SAID_KEPT in out2 else 'нет'} · свой убран: {len(own) == 1 and not own[0].exists()}")


def aged(lab: Lab, name: str, hours: float = 72.0, kind: str | None = "failed", at_ts=None, stand=None,
         changed_hours: float | None = None, inside: Path | None = None) -> Path:
    """Стенд, состаренный рукой: каталог с файлом и (kind не None) меткой. Час метки и дата изменения
    каталога — давностью hours (дату можно задать отдельно — changed_hours).
    С карточки #844 уборка по сроку судит признак «им пользуются» (правка ВНУТРИ за последний час, номер
    живого процесса в метке) — поэтому файлы внутри стареют вместе с каталогом, а в метке — номер
    завершившегося процесса: pid=1 на Linux — живой init, и стенд считался бы «идёт прогон»."""
    d = (inside or lab.tmp) / name
    d.mkdir()
    (d / "data.txt").write_text("x", encoding="utf-8")
    when = time.time() - hours * HOUR
    if kind is not None:
        (d / MARKER).write_text(
            f"script=C:/elsewhere/bite-x.py\nargs=[]\nroot=\nkind={kind}\n"
            f"stand={real(d) if stand is None else stand}\nreason=прогон провалился\n"
            f"at=2026-10-10T00:00:00Z\nat_ts={repr(when) if at_ts is None else at_ts}\npid={dead_pid()}\n",
            encoding="utf-8")
    changed = time.time() - (hours if changed_hours is None else changed_hours) * HOUR
    for inner in d.iterdir():
        os.utime(inner, (changed, changed))
    os.utime(d, (changed, changed))
    return d


_DEAD_PID: list = []


def dead_pid() -> int:
    """Номер процесса, который уже завершился (один на прогон приёмки)."""
    if not _DEAD_PID:
        p = subprocess.Popen([sys.executable, "-c", "pass"])
        p.wait()
        _DEAD_PID.append(p.pid)
    return _DEAD_PID[0]


def set_stamp(lab: Lab, hours_ago: float | None) -> None:
    """Отметка уборки по сроку в песочнице: None — убрать, иначе — поставить давностью hours_ago."""
    s = lab.tmp / SWEEP_STAMP
    if hours_ago is None:
        if s.exists():
            s.unlink()
        return
    s.write_text("x", encoding="utf-8")
    when = time.time() - hours_ago * HOUR
    os.utime(s, (when, when))


def in_bin(lab: Lab, d: Path) -> bool:
    """Стенд лежит в каталоге-Корзине песочницы (под своим именем с хвостом «.removing-<номер>»)."""
    return lab.bin.is_dir() and any(x.name.startswith(d.name) for x in lab.bin.iterdir())


def age_link(link: Path, hours: float) -> bool:
    """Состарить САМУ ссылку на каталог, а не цель. os.utime на Windows ссылку не различает
    (follow_symlinks недоступен) — дата ставится через SetFileTime с FILE_FLAG_OPEN_REPARSE_POINT."""
    when = time.time() - hours * HOUR
    if os.name != "nt":
        try:
            os.utime(link, (when, when), follow_symlinks=False)
            return True
        except (NotImplementedError, OSError):
            return False
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.CreateFileW.restype = ctypes.c_void_p
    k.SetFileTime.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    k.SetFileTime.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    # 0x100 FILE_WRITE_ATTRIBUTES · 7 — общий доступ на всё · 3 OPEN_EXISTING ·
    # 0x02000000 FILE_FLAG_BACKUP_SEMANTICS (каталог) | 0x00200000 FILE_FLAG_OPEN_REPARSE_POINT (саму ссылку)
    h = k.CreateFileW(str(link), 0x100, 7, None, 3, 0x02000000 | 0x00200000, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        return False
    ticks = int((when + 11644473600) * 10 ** 7)
    ft = wintypes.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
    ok = k.SetFileTime(h, None, ctypes.byref(ft), ctypes.byref(ft))
    k.CloseHandle(h)
    return bool(ok)


def run_sweep_cases(root: Path, helper: Path) -> None:
    """㊱–㊾: срок хранения (этап Э6). Подставной прогон «ok» с другого места (host-s) — верхний,
    его первый new() переносит в каталог-Корзину песочницы то, что старше срока."""
    # ㊱ с меткой: старше срока — в Корзину; моложе — цел; метка старая, но внутри работали час назад — цел
    lab = Lab(root, "c36", helper)
    old = aged(lab, PREFIX + "old00001")
    young = aged(lab, PREFIX + "young001", hours=1)
    touched = aged(lab, PREFIX + "touch001", changed_hours=1)
    _, out, rc = lab.run("ok", host="host-s")
    case("㊱", "с меткой: 72 ч — в Корзину; 1 ч — цел; метка 72 ч, но каталог менялся час назад — цел",
         rc == 0 and not old.exists() and in_bin(lab, old) and young.exists() and touched.exists()
         and said(out, SAID_SWEEP, 1),
         f"код {rc} · старый в Корзине: {in_bin(lab, old)} · молодой на месте: {young.exists()} · "
         f"менявшийся на месте: {touched.exists()} · «в Корзину: 1»: {said(out, SAID_SWEEP, 1)}")

    # ㊲ без метки: известное начало и старше срока — в Корзину; чужое начало — цело; молодой — цел
    lab = Lab(root, "c37", helper)
    known = aged(lab, PREFIX + "nomark01", kind=None)
    foreign = aged(lab, "keep-last-z-nomark01", kind=None)
    young = aged(lab, PREFIX + "nomark02", hours=1, kind=None)
    _, out, rc = lab.run("ok", host="host-s")
    case("㊲", "без метки: известное начало 72 ч — в Корзину; чужое начало 72 ч — цело; известное 1 ч — цело",
         rc == 0 and not known.exists() and in_bin(lab, known) and foreign.exists() and young.exists()
         and said(out, SAID_SWEEP, 1),
         f"код {rc} · известный в Корзине: {in_bin(lab, known)} · чужой на месте: {foreign.exists()} · "
         f"молодой на месте: {young.exists()}")

    # ㊳ ссылка (junction) с известным началом, сама старше срока, цель с подходящей меткой — не тронута
    lab = Lab(root, "c38", helper)
    target = aged(lab, "link-target", inside=lab.base)
    link = lab.tmp / (PREFIX + "junction2")
    make_link(link, target)
    link_old = age_link(link, 72)
    _, out, rc = lab.run("ok", host="host-s")
    case("㊳", "ссылка на каталог, сама 72 ч, цель с меткой — ссылка и цель целы, строки уборки нет",
         link_old and rc == 0 and os.path.lexists(link) and (target / "data.txt").is_file()
         and SAID_SWEEP_ANY not in out,
         f"ссылку удалось состарить: {link_old} · ссылка на месте: {os.path.lexists(link)} · "
         f"цель цела: {(target / 'data.txt').is_file()} · строка уборки: {'есть' if SAID_SWEEP_ANY in out else 'нет'}")

    # ㊴ метка указывает на другой каталог (копия стенда) · ㊵ час метки не число — оба не тронуты
    lab = Lab(root, "c39", helper)
    elsewhere = aged(lab, PREFIX + "copy0001", stand=real(lab.base / "elsewhere"))
    bad_ts = aged(lab, PREFIX + "badts001", at_ts="вчера")
    _, out, rc = lab.run("ok", host="host-s")
    case("㊴", "метка 72 ч указывает на другой каталог — не тронут",
         rc == 0 and elsewhere.exists() and not in_bin(lab, elsewhere),
         f"код {rc} · на месте: {elsewhere.exists()}")
    case("㊵", "час метки не число («вчера»), каталог 72 ч — не тронут",
         rc == 0 and bad_ts.exists() and not in_bin(lab, bad_ts),
         f"код {rc} · на месте: {bad_ts.exists()}")

    # ㊶ занятый (открыт файл) — цел целиком, назван «занятых не тронуто: 1»
    if os.name != "nt":
        unmeasured("㊶", "старый стенд с открытым файлом — цел целиком (метка и файл), назван «занятых не тронуто: 1»",
                   NOT_WINDOWS_BUSY)
    else:
        lab = Lab(root, "c41", helper)
        busy = aged(lab, PREFIX + "busy0001")
        held = open(busy / "data.txt", encoding="utf-8")
        try:
            _, out, rc = lab.run("ok", host="host-s")
        finally:
            held.close()
        case("㊶", "старый стенд с открытым файлом — цел целиком (метка и файл), назван «занятых не тронуто: 1»",
             rc == 0 and busy.exists() and (busy / MARKER).is_file() and (busy / "data.txt").is_file()
             and said(out, SAID_SWEEP_BUSY, 1) and said(out, SAID_SWEEP, 0),
             f"код {rc} · на месте: {busy.exists()} · метка: {(busy / MARKER).is_file()} · "
             f"«занятых не тронуто: 1»: {said(out, SAID_SWEEP_BUSY, 1)}")

    # ㊷ остаток прерванной уборки «<имя>.removing-<номер>»: известное начало — в Корзину отдельным
    #    числом; чужое начало — цело
    lab = Lab(root, "c42", helper)
    rest = aged(lab, PREFIX + "left0001.removing-4242", kind=None)
    rest_foreign = aged(lab, "keep-last-z-left0001.removing-4242", kind=None)
    _, out, rc = lab.run("ok", host="host-s")
    case("㊷", "остаток «.removing-<номер>» с известным началом — в Корзину, «остатков прежней уборки: 1»; "
         "с чужим — цел",
         rc == 0 and not rest.exists() and in_bin(lab, rest) and rest_foreign.exists()
         and said(out, SAID_SWEEP_REST, 1) and said(out, SAID_SWEEP, 0),
         f"код {rc} · остаток в Корзине: {in_bin(lab, rest)} · чужой на месте: {rest_foreign.exists()} · "
         f"«остатков: 1»: {said(out, SAID_SWEEP_REST, 1)}")

    # ㊸ Корзина мала: стенд больше её свободного места — не тронут и назван
    lab = Lab(root, "c43", helper)
    big = aged(lab, PREFIX + "big00001")
    (big / "big.bin").write_bytes(b"x" * 8192)
    when = time.time() - 72 * HOUR
    os.utime(big / "big.bin", (when, when))      # иначе признак «им пользуются» (карточка #844) держит стенд
    os.utime(big, (when, when))
    _, out, rc = lab.run("ok", host="host-s", env_extra={"MEZO_STAND_TEST_BIN_MB": "0.001"})
    case("㊸", "Корзина на 1 КБ, стенд 8 КБ — не тронут, назван «Корзина мала, не тронуто: 1»",
         rc == 0 and big.exists() and not in_bin(lab, big) and said(out, SAID_SWEEP_ROOM, 1),
         f"код {rc} · на месте: {big.exists()} · «Корзина мала»: {said(out, SAID_SWEEP_ROOM, 1)}")

    # ㊹ вложенный прогон (дом есть) — уборки нет и отметки нет
    lab = Lab(root, "c44", helper)
    old = aged(lab, PREFIX + "old00044")
    home = lab.base / "home"
    home.mkdir()
    _, out, rc = lab.run("ok", host="host-s", env_extra={"MEZO_STAND_HOME": str(home),
                                                         "MEZO_STAND_HOME_TEMP": str(lab.tmp)})
    case("㊹", "вложенный прогон — старый стенд цел, отметки уборки нет",
         rc == 0 and old.exists() and not (lab.tmp / SWEEP_STAMP).exists() and SAID_SWEEP_ANY not in out,
         f"код {rc} · на месте: {old.exists()} · отметка: {(lab.tmp / SWEEP_STAMP).exists()}")

    # ㊺ только верхний уровень: старый стенд с меткой ВНУТРИ молодого каталога — цел
    lab = Lab(root, "c45", helper)
    top = aged(lab, PREFIX + "youngtop", hours=1, kind=None)
    inner = aged(lab, PREFIX + "innerold", inside=top)
    os.utime(top, (time.time() - HOUR, time.time() - HOUR))
    _, out, rc = lab.run("ok", host="host-s")
    case("㊺", "старый стенд внутри молодого каталога верхнего уровня — цел (вглубь уборка не идёт)",
         rc == 0 and top.exists() and inner.exists(),
         f"код {rc} · верхний на месте: {top.exists()} · вложенный на месте: {inner.exists()}")

    # ㊻ сохранённое по MEZO_KEEP_STANDS старше срока — в Корзину (решение В1)
    lab = Lab(root, "c46", helper)
    kept = aged(lab, PREFIX + "keepenv1", kind="keep_env")
    _, out, rc = lab.run("ok", host="host-s")
    case("㊻", "сохранённое по MEZO_KEEP_STANDS, 72 ч — в Корзину (срок действует и на него)",
         rc == 0 and not kept.exists() and in_bin(lab, kept) and said(out, SAID_SWEEP, 1),
         f"код {rc} · в Корзине: {in_bin(lab, kept)}")

    # ㊼ срок из переменной: стенд 2 ч при сроке по умолчанию (48 ч) цел; при MEZO_STAND_MAX_AGE_H=1 — в Корзину
    lab = Lab(root, "c47", helper)
    two = aged(lab, PREFIX + "twohours", hours=2)
    _, out1, rc1 = lab.run("ok", host="host-s")
    kept_default = two.exists()
    set_stamp(lab, None)
    _, out2, rc2 = lab.run("ok", host="host-s", env_extra={"MEZO_STAND_MAX_AGE_H": "1"})
    case("㊼", "стенд 2 ч: при сроке по умолчанию цел, при MEZO_STAND_MAX_AGE_H=1 — в Корзину",
         rc1 == 0 and rc2 == 0 and kept_default and not two.exists() and in_bin(lab, two)
         and "стенды старше 1 ч" in out2,
         f"цел при 48 ч: {kept_default} · в Корзине при 1 ч: {in_bin(lab, two)}")

    # ㊽ не чаще раза в час: отметка 10 минут — уборки нет; отметка 2 ч — уборка
    lab = Lab(root, "c48", helper)
    old = aged(lab, PREFIX + "old00048")
    set_stamp(lab, 10 / 60)
    _, out1, _ = lab.run("ok", host="host-s")
    kept_fresh = old.exists()
    set_stamp(lab, 2)
    _, out2, _ = lab.run("ok", host="host-s")
    case("㊽", "отметка уборки 10 минут назад — старый стенд цел; 2 ч назад — в Корзину",
         kept_fresh and SAID_SWEEP_ANY not in out1 and not old.exists() and in_bin(lab, old),
         f"цел при свежей отметке: {kept_fresh} · в Корзине при старой: {in_bin(lab, old)}")

    # ㊾ срок выключен: MEZO_STAND_MAX_AGE_H=0 — уборки и отметки нет; не число — так же, и это сказано
    lab = Lab(root, "c49", helper)
    old = aged(lab, PREFIX + "old00049")
    _, out1, rc1 = lab.run("ok", host="host-s", env_extra={"MEZO_STAND_MAX_AGE_H": "0"})
    _, out2, rc2 = lab.run("ok", host="host-s", env_extra={"MEZO_STAND_MAX_AGE_H": "сорок"})
    case("㊾", "MEZO_STAND_MAX_AGE_H=0 и «сорок» — старый стенд цел, отметки нет, «не число» сказано",
         rc1 == 0 and rc2 == 0 and old.exists() and not (lab.tmp / SWEEP_STAMP).exists()
         and "не число часов" in out2 and SAID_SWEEP_ANY not in out1 + out2,
         f"на месте: {old.exists()} · отметка: {(lab.tmp / SWEEP_STAMP).exists()} · "
         f"«не число»: {'сказано' if 'не число часов' in out2 else 'НЕТ'}")


# ═══ В1–В8: прежний провал судится признаками и уходит в Корзину (часть 3 карточки 806) ═══════════════════════

SAID_NEEDED = "нужных не тронуто:"
SAID_FOREIGN = "чужого контура не тронуто:"
SAID_ROOM = "Корзина мала, не тронуто:"
SAID_NO_BIN = "Корзины нет, не тронуто:"
SAID_KEPT_PREV = "   прежний оставлен: "
SAID_TO_TEST_BIN = "(в проверочную Корзину)"
DAY = 86400


def contour(lab: Lab, name: str = "ctr", body: bytes | None = None) -> tuple[Path, Path]:
    """Контур случая <base>/<name> с маленькой базой признаков: те таблицы и колонки, что читают признаки ② и ③
    (образец — SweepLab.contour в bite-stand-cleanup.py). body — вместо базы файл с этими байтами (не база).
    → (каталог контура, путь базы)."""
    import sqlite3
    root = lab.base / name
    db = root / ".mezosync" / "mezosync.db"
    db.parent.mkdir(parents=True)
    if body is not None:
        db.write_bytes(body)
        return root, db
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, title TEXT, body_md TEXT, done_when TEXT, "
                    "blocked_reason TEXT, status TEXT)")
        con.execute("CREATE TABLE backlog_events (id INTEGER PRIMARY KEY, backlog_id INTEGER, body_md TEXT)")
        con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, writer_role TEXT, timestamp TEXT, body_md TEXT)")
        con.commit()
    finally:
        con.close()
    return root, db


def sql(db: Path, query: str, args=()) -> int:
    """Одна правка базы признаков случая; соединение закрыто сразу — подставной скрипт читает ту же базу."""
    import sqlite3
    con = sqlite3.connect(str(db))
    try:
        rowid = con.execute(query, args).lastrowid
        con.commit()
    finally:
        con.close()
    return rowid


def saved_line(out: str) -> str:
    return next((ln for ln in out.splitlines() if "СОХРАНЕНЫ" in ln), "")


def set_marker(stand: Path, **fields) -> None:
    """Переписать поля метки стенда (at_ts, pid…), остальные — как написал помощник. Час правки метки остаётся
    прежним: правка метки приёмкой — не «правка внутри после метки» (признак ①), её случаи ставят её сами."""
    m = stand / MARKER
    before = m.stat()
    lines = []
    for line in m.read_text(encoding="utf-8").splitlines():
        name, sep, _ = line.partition("=")
        lines.append(f"{name}={fields[name]}" if sep and name in fields else line)
    m.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.utime(m, (before.st_atime, before.st_mtime))


def age_all(path: Path, seconds_ago: float) -> None:
    """Час правки всего дерева — снизу вверх."""
    when = time.time() - seconds_ago
    for top, _dirs, files in os.walk(path, topdown=False):
        for name in files:
            os.utime(os.path.join(top, name), (when, when))
        os.utime(top, (when, when))


def run_prev_cases(root: Path, helper: Path) -> None:
    """В1–В8: перед уборкой прежний провал того же вызова судится признаками (② и ③ — по базе контура, ① — без
    правок самого прежнего прогона); нужный остаётся и назван, ненужный — в Корзину (каталог bin песочницы),
    Корзины нет или мала — остаётся, счёт в строке «СОХРАНЕНЫ»."""
    now = time.time()
    fut = time.strftime("%Y-%m-%d", time.gmtime(now + 2 * DAY))
    past = time.strftime("%Y-%m-%d", time.gmtime(now - 3 * DAY))

    # В1 ② назван путём в ОТКРЫТОЙ карточке → цел, «нужных не тронуто: 1» в строке «СОХРАНЕНЫ», назван строкой
    #    под ней; та же карточка закрыта → следующий провал переносит его в Корзину
    lab = Lab(root, "v1", helper)
    ctr, db = contour(lab)
    env = {"MEZO_CONTAINER": str(ctr)}
    (s1,), _, _ = lab.run("fail", env_extra=env)
    card = sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('разбор провала', ?, 'open')",
               (f"стенд провала: {s1}",))
    (s2,), out2, _ = lab.run("fail", env_extra=env)
    head2 = saved_line(out2)
    kept = s1.exists() and not in_bin(lab, s1)
    named = f"{SAID_KEPT_PREV}{s1} — назван путём: карточка #{card}" in out2
    sql(db, "UPDATE backlog SET status = 'done' WHERE id = ?", (card,))
    (s3,), out3, _ = lab.run("fail", env_extra=env)
    moved = not s1.exists() and in_bin(lab, s1)
    case("В1", "прежний провал назван путём в открытой карточке — цел и назван, счёт в строке «СОХРАНЕНЫ»; "
               "карточка закрыта — следующий провал переносит его в Корзину",
         kept and named and said(head2, SAID_NEEDED, 1) and said(head2, SAID_FAIL, 0) and moved and s3.exists(),
         f"открыта: цел {kept}, назван {named}, «нужных не тронуто: 1» в строке «СОХРАНЕНЫ» "
         f"{said(head2, SAID_NEEDED, 1)} · закрыта: в Корзине {moved}")

    # В2 ③ «держу до <будущая дата> UTC» с путём (записка 30 суток назад: ② её уже не видит) → цел;
    #    та же строка с прошедшей датой → в Корзину
    lab = Lab(root, "v2", helper)
    ctr, db = contour(lab)
    env = {"MEZO_CONTAINER": str(ctr)}
    (s1,), _, _ = lab.run("fail", env_extra=env)
    note = sql(db, "INSERT INTO messages (writer_role, timestamp, body_md) VALUES ('ACCKEEP', "
                   "datetime('now', '-30 days'), ?)", (f"держу до {fut} UTC: {s1} — разбор провала",))
    (s2,), out2, _ = lab.run("fail", env_extra=env)
    kept = s1.exists() and not in_bin(lab, s1)
    held = f"{SAID_KEPT_PREV}{s1} — срок объявлен: «держу до {fut} UTC» — записка #{note}" in out2
    sql(db, "UPDATE messages SET body_md = ? WHERE id = ?", (f"держу до {past} UTC: {s1} — разбор провала", note))
    (s3,), out3, _ = lab.run("fail", env_extra=env)
    moved = not s1.exists() and in_bin(lab, s1)
    case("В2", f"прежний провал под «держу до {fut} UTC» — цел, срок назван; срок прошёл ({past}) — в Корзину",
         kept and held and said(out2, SAID_NEEDED, 1) and moved,
         f"срок впереди: цел {kept}, назван {held} · срок прошёл: в Корзине {moved}")

    # В3 база контура не прочиталась (файл — не база) → прежний провал цел, «нужных не тронуто: 1», причина —
    #    одной строкой под списком
    lab = Lab(root, "v3", helper)
    junk, _ = contour(lab, "ctr-junk", body=b"not a database " * 200)
    env = {"MEZO_CONTAINER": str(junk)}
    (s1,), _, _ = lab.run("fail", env_extra=env)
    (s2,), out2, _ = lab.run("fail", env_extra=env)
    why = [ln for ln in out2.splitlines() if "база контура не прочиталась" in ln]
    kept = s1.exists() and not in_bin(lab, s1)
    case("В3", "база контура не прочиталась — прежний провал цел («считаю нужным»), причина одной строкой",
         kept and len(why) == 1 and said(out2, SAID_NEEDED, 1) and s2.exists(),
         f"цел: {kept} · строк причины: {len(why)} · «нужных не тронуто: 1»: {said(out2, SAID_NEEDED, 1)}")

    # В4 ① правка внутри ПОСЛЕ метки прежнего прогона (метка 10 минут назад, файл открыли сейчас) → цел и назван
    #    «им пользуются»; без правки после метки (только правки самого прогона — секунды назад) → в Корзину.
    #    Решение части 3: правки самого прежнего прогона его стенд не держат
    lab = Lab(root, "v4", helper)
    (s1,), _, _ = lab.run("fail")
    age_all(s1, 15 * 60)
    set_marker(s1, at_ts=repr(time.time() - 10 * 60))
    (s1 / "look.txt").write_text("смотрел провал", encoding="utf-8")
    (s2,), out2, _ = lab.run("fail")
    kept = s1.exists() and not in_bin(lab, s1) and f"{SAID_KEPT_PREV}{s1} — им пользуются" in out2
    lab_b = Lab(root, "v4b", helper)
    (t1,), _, _ = lab_b.run("fail")
    (t2,), out_b, _ = lab_b.run("fail")
    moved = not t1.exists() and in_bin(lab_b, t1)
    case("В4", "правка в прежнем стенде после его метки — цел, «им пользуются»; только правки самого прежнего "
               "прогона — в Корзину",
         kept and said(out2, SAID_NEEDED, 1) and moved and said(out_b, SAID_FAIL, 1),
         f"правка после метки: цел и назван {kept} · только свои правки: в Корзине {moved}")

    # В5 Корзина мала (вместимость 1 байт) → прежний провал цел, «Корзина мала, не тронуто: 1»; Корзины нет
    #    (вместимость — не число) → оба прежних провала целы, «Корзины нет, не тронуто: 2»
    lab = Lab(root, "v5", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), out2, _ = lab.run("fail", env_extra={"MEZO_STAND_TEST_BIN_MB": "0.000001"})
    small = s1.exists() and not in_bin(lab, s1) and said(out2, SAID_ROOM, 1)
    (s3,), out3, _ = lab.run("fail", env_extra={"MEZO_STAND_TEST_BIN_MB": "много"})
    none = s1.exists() and s2.exists() and not in_bin(lab, s2) and said(out3, SAID_NO_BIN, 2)
    case("В5", "Корзина мала — прежний провал цел, «Корзина мала, не тронуто: 1»; Корзины нет — оба прежних "
               "целы, «Корзины нет, не тронуто: 2»",
         small and none and s3.exists(),
         f"мала: цел и назван {small} · нет: целы и названы {none}")

    # В6 контроль: прежний провал без признаков — в Корзину, а не мимо неё; хвост строки «СОХРАНЕНЫ» говорит
    #    «в проверочную Корзину»
    lab = Lab(root, "v6", helper)
    (s1,), _, _ = lab.run("fail")
    (s2,), out2, _ = lab.run("fail")
    moved = not s1.exists() and in_bin(lab, s1)
    case("В6", "прежний провал без признаков — в Корзину (каталог bin песочницы), а не мимо неё",
         moved and s2.exists() and SAID_TO_TEST_BIN in out2 and said(out2, SAID_FAIL, 1),
         f"в Корзине: {moved} · «{SAID_TO_TEST_BIN}»: {SAID_TO_TEST_BIN in out2}")

    # В7 прежний провал из ДРУГОГО существующего контура (метка ctr-b, прогон — в ctr-a) → цел, «чужого контура не
    #    тронуто: 1»; прогон в ctr-b → тот стенд свой и без признаков — в Корзину, а стенд ctr-a там чужой — цел
    lab = Lab(root, "v7", helper)
    ctr_a, _ = contour(lab, "ctr-a")
    ctr_b, _ = contour(lab, "ctr-b")
    (s1,), _, _ = lab.run("fail", env_extra={"MEZO_CONTAINER": str(ctr_b)})
    (s2,), out2, _ = lab.run("fail", env_extra={"MEZO_CONTAINER": str(ctr_a)})
    kept = s1.exists() and not in_bin(lab, s1) and said(out2, SAID_FOREIGN, 1)
    (s3,), out3, _ = lab.run("fail", env_extra={"MEZO_CONTAINER": str(ctr_b)})
    moved = not s1.exists() and in_bin(lab, s1) and s2.exists() and said(out3, SAID_FOREIGN, 1)
    case("В7", "прежний провал другого существующего контура — цел; в своём контуре — в Корзину, а чужой — цел",
         kept and moved,
         f"из контура A: стенд B цел и назван {kept} · из контура B: стенд B в Корзине, стенд A цел {moved}")

    # В8 ① номер процесса в метке: жив и начат ДО метки (процесс самой приёмки) → «идёт прогон», цел; жив, но
    #    начат ПОСЛЕ метки (номер занят другим процессом — Windows раздаёт номера заново) → в Корзину
    lab = Lab(root, "v8", helper)
    (s1,), _, _ = lab.run("fail")
    set_marker(s1, pid=str(os.getpid()))
    (s2,), out2, _ = lab.run("fail")
    kept = s1.exists() and f"{SAID_KEPT_PREV}{s1} — идёт прогон: жив процесс {os.getpid()}" in out2
    lab_b = Lab(root, "v8b", helper)
    (t1,), _, _ = lab_b.run("fail")
    # Пауза между концом прогона из метки и началом процесса «после»: на Windows час создания процесса точен,
    # хватает 0,05 с. На Linux начало процесса = btime из /proc/stat (целые секунды) + такты от загрузки, и оно
    # выходит до секунды раньше настоящего: процесс, начатый через 0,05 с, читался бы начатым ДО конца прогона.
    # Поэтому вне Windows пауза 1,5 с — больше этой погрешности.
    time.sleep(0.05 if os.name == "nt" else 1.5)
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], env=lab_b.env())
    try:
        set_marker(t1, pid=str(sleeper.pid))
        (t2,), out_b, _ = lab_b.run("fail")
    finally:
        sleeper.kill()             # свой дочерний процесс-пустышка, номер записан при запуске
        sleeper.wait(timeout=30)
    moved = not t1.exists() and in_bin(lab_b, t1)
    case("В8", "номер процесса в метке: процесс начат до метки — «идёт прогон», цел; начат после метки (номер "
               "занят заново) — в Корзину",
         kept and moved,
         f"начат до метки: цел и назван {kept} · начат после: в Корзине {moved}")


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: стенды только последнего провала приёмки")
    ap.add_argument("--helper", default=str(HERE / "mezo_stand.py"), help="помощник под испытанием")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS), help="нарочная поломка")
    a = ap.parse_args()

    root = mezo_stand.new("bite-stand-keep-last-")
    helper = Path(a.helper).resolve()
    if a.break_name:
        helper = apply_break(helper, a.break_name, root / "broken")
        print(f"🧪 НАРОЧНАЯ ПОЛОМКА «{a.break_name}»: ждём провала РОВНО {' '.join(BREAK_FAILS[a.break_name])} "
              f"(записано в BREAK_FAILS до прогона)\n")
    print(f"помощник под испытанием: {helper}\n")
    run_cases(root, helper)
    run_sweep_cases(root, helper)
    run_prev_cases(root, helper)

    failed = [n for n, ok in RESULTS if not ok]
    passed = len(RESULTS) - len(failed)
    covered = sorted(set().union(*(set(v) for v in BREAK_FAILS.values())), key=CASE_IDS.index)
    uncovered = [n for n in CASE_IDS if n not in covered]
    print("")
    mismatch = False
    if a.break_name:
        expected = set(BREAK_FAILS[a.break_name]) - set(SKIPPED)    # не поставленный случай провалиться не может
        if expected == set(failed):
            print(f"🧪 ожидание поломки «{a.break_name}» ПОДТВЕРДИЛОСЬ: провалены ровно {' '.join(failed)}")
            mezo_stand.expected_break()
        else:
            mismatch = True
            print(f"⚠️ ожидание поломки «{a.break_name}» НЕ ПОДТВЕРДИЛОСЬ: ждали "
                  f"{' '.join(n for n in CASE_IDS if n in expected)}, провалены {' '.join(failed) or 'ничего'}")
    print(f"ИТОГ: {passed} из {len(RESULTS)} · покрыто нарочными поломками {len(covered)}: {' '.join(covered)} · "
          f"без поломки (контрольные): {' '.join(uncovered) or 'нет'}")
    if failed or mismatch:
        return 1
    if SKIPPED:
        # принята, но часть не поставлена — код 2 и строка, которую набор приёмок читает как «принята, пропущено N»
        print(f"✅ ПРИНЯТА, не проверено {len(SKIPPED)}: {' '.join(SKIPPED)} — на этой системе не поставить")
        mezo_stand.accepted_with_skips()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
