# -*- coding: utf-8 -*-
"""Приёмка карточки #384: показ «<час> UTC (<час> местное)» модулем local_time.py.

Судит МОДУЛЬ (единственное место конвертации) различающими и встречными случаями;
живой показ пятью инструментами проверяется отдельным живым вызовом (см. тело карточки).
Э4: инструмент из пяти, ставший тонким клиентом, сам ничего не печатает — его час переводит тело
службы (LocalTime.cs, перенос local_time.py на C#). Случай ⑧ судит такой инструмент по телу.
Зона в опытах ①–④ подставляется ПАРАМЕТРОМ — это и есть обратный ход «подменённая зона
меняет скобки»; зона host OS судится случаем ⑤ без подмены.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_target  # noqa: E402 — какую копию испытываем (карточка #148)

print(f"⚖️ испытуется: {mezo_target.label()}")
SCRIPTS = mezo_target.scripts_root()
sys.path.insert(0, str(SCRIPTS))
from local_time import utc_to_local  # noqa: E402

try:
    from zoneinfo import ZoneInfo
    MADRID = ZoneInfo("Europe/Madrid")
    TOKYO = ZoneInfo("Asia/Tokyo")
except Exception:  # noqa: BLE001
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: нет базы часовых зон (zoneinfo/tzdata) — "
          "случаи лето/зима и подмены зоны судить нечем")
    sys.exit(1)

ok = red = 0


def case(name, got, want, why):
    global ok, red
    if got == want:
        ok += 1
        print(f"✅ {name}")
        print(f"   {why}")
    else:
        red += 1
        print(f"🔴 {name}")
        print(f"   ждал: {want!r}")
        print(f"   получил: {got!r}")
        print(f"   {why}")


# ① лето/зима ОДНОЙ зоны: смещение обязано считаться на ДАТУ ЗАПИСИ, не хардкодом
case("① летняя дата, зона Мадрид → +2",
     utc_to_local("2026-08-15 12:00:00", tz=MADRID),
     "2026-08-15 12:00:00 UTC (14:00 местное)",
     "хардкод +02:00 прошёл бы этот случай — его валит ②")
case("② зимняя дата, ТА ЖЕ зона → +1",
     utc_to_local("2026-01-15 12:00:00", tz=MADRID),
     "2026-01-15 12:00:00 UTC (13:00 местное)",
     "смещение взято на дату записи: зимой час другой — хардкод соврал бы молча")

# ③ обратный ход: подменённая зона МЕНЯЕТ скобки
case("③ та же метка, зона Токио → скобки другие",
     utc_to_local("2026-08-15 12:00:00", tz=TOKYO),
     "2026-08-15 12:00:00 UTC (21:00 местное)",
     "скобки зависят от зоны ⇒ правка действительно считает, а не приписывает строку")

# ④ перенос суток: местный час без даты соврал бы «раньше полуночи»
case("④ 23:30 UTC, Мадрид летом → следующие сутки названы датой",
     utc_to_local("2026-08-15 23:30:00", tz=MADRID),
     "2026-08-15 23:30:00 UTC (16.08 01:30 местное)",
     "01:30 без даты читалось бы как час ТОЙ ЖЕ ночи до записи")

# ⑤ зона host OS (боевой путь, tz не подставлен): формат цел, скобки есть
got5 = utc_to_local("2026-08-15 12:00:00")
if got5.startswith("2026-08-15 12:00:00 UTC (") and got5.endswith(" местное)"):
    ok += 1
    print("✅ ⑤ зона host OS: «<как было> UTC (<час> местное)» — формат цел")
    print(f"   на этой машине: {got5!r} — час в скобках дал host OS, не хардкод")
else:
    red += 1
    print(f"🔴 ⑤ зона host OS: формат сломан — получил {got5!r}")

# ⑥ встречные на честность краёв: пусто и мусор скобками НЕ обрастают
case("⑥ пустая метка → «—»", utc_to_local(""), "—",
     "пустоту не превращаем в час")
case("⑥-бис мусор → «<как было> UTC» БЕЗ скобок", utc_to_local("вчера"), "вчера UTC",
     "лгать скобками хуже, чем не показать местное")

# ⑦ конвертация не расползлась: astimezone в коде инструментов — ТОЛЬКО в local_time.py
r = subprocess.run([sys.executable, str(SCRIPTS / "guard-utc.py")],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
if r.returncode == 0 and "Разрешено поимённо (local_time.py" in r.stdout:
    ok += 1
    print("✅ ⑦ guard-utc: чисто, разрешение НАЗВАНО вслух (не молчаливый пропуск)")
elif r.returncode == 0:
    red += 1
    print("🔴 ⑦ guard-utc прошёл, но строки «Разрешено поимённо» НЕТ — "
          "разрешение стало молчаливым, это класс «исключающий фильтр опаснее отсутствия»")
else:
    red += 1
    print("🔴 ⑦ guard-utc провалился — конвертация есть где-то КРОМЕ local_time.py:")
    print("   " + (r.stdout or r.stderr).strip()[-400:])

# ⑧ пять инструментов зовут ОБЩИЙ модуль, своих конвертаций не держат.
# Э4 (карточка 806): инструмент, ставший тонким клиентом (зовёт службу через run_body или call_body), сам ничего не
# печатает, и импорт local_time ему не нужен: час переводит тело службы. Требовать от него импорт значило бы
# держать в клиенте неисполняемый код ради приёмки — так она и сломалась, когда из backlog.py убрали прежний
# Python. Тонкий клиент судится по телу: хотя бы одно тело, которое он зовёт, обязано звать
# LocalTime.UtcToLocal, а взять местный час в исходниках службы можно только в LocalTime.cs.
# «Взять местный час» здесь — конечный перечень записей (STRAY_ZONE): TimeZoneInfo · TimeZone.CurrentTimeZone ·
# ToLocalTime( · DateTime.Now · DateTimeOffset.Now · DateTime.Today · .LocalDateTime. Он шире одного слова,
# которым случай ⑦ судит Python (astimezone), и всё равно конечен: запись вне перечня пройдёт — это граница
# случая, а не обещание.
# 🩸 05.12.2026, находки приёмщика правки приёмки: DateTime.Today (местная дата) и TimeZone.CurrentTimeZone
# в перечень не входили; а освобождён был любой файл с ИМЕНЕМ LocalTime.cs — второй такой файл во вложенном
# каталоге не судился вовсе. Освобождён один файл — LocalTime.cs в корне исходников службы, по пути.
# 🩸 05.12.2026, замечание приёмщика уборки: по одному слову TimeZoneInfo случай пропускал
# DateTime.UtcNow.ToLocalTime() и DateTime.Now в соседнем файле тела. Суд идёт по ТЕКСТУ файла: запись
# в комментарии тоже находка — так же судит и случай ⑦.
# Исходников службы рядом нет (приёмка стоит в контуре, а не в дереве пакета) — тело не судится, и это
# названо вслух.
FIVE = ["read-messages.py", "backlog.py", "read-broadcasts.py", "stats.py", "check-errors.py"]
SERVICE_SRC = Path(__file__).resolve().parent.parent / "service" / "GordiWall"
BODY_CALL = re.compile(r'(?:run|call)_body\(\s*__file__\s*,\s*"([\w-]+)"')
BODY_CLASS = re.compile(r'\["([\w-]+)"\]\s*=\s*(\w+)\.Run')
STRAY_ZONE = re.compile(r"TimeZoneInfo|TimeZone\.CurrentTimeZone\b|ToLocalTime\s*\(|DateTime(?:Offset)?\.Now\b"
                        r"|DateTime\.Today\b|\.LocalDateTime\b")
bad, thin, unjudged = [], [], []
for name in FIVE:
    body = (SCRIPTS / name).read_text(encoding="utf-8", errors="replace")
    if "astimezone" in body:
        bad.append(f"{name}: своя конвертация — расползание")
    if "from local_time import" in body:       # час печатает сам, хотя бы запись и шла через службу (check-errors.py)
        continue
    called = sorted(set(BODY_CALL.findall(body)))
    if not called:
        bad.append(f"{name}: не зовёт local_time")
        continue
    thin.append(name)
    if not (SERVICE_SRC / "Bodies.cs").is_file():
        unjudged.append(name)
        continue
    classes = dict(BODY_CLASS.findall((SERVICE_SRC / "Bodies.cs").read_text(encoding="utf-8", errors="replace")))
    unknown = [b for b in called if b not in classes]
    if unknown:
        bad.append(f"{name}: тела {', '.join(unknown)} нет в перечне тел службы")
        continue
    sources = [p for b in called for p in sorted(SERVICE_SRC.glob(classes[b] + "*.cs"))]
    if not any("LocalTime.UtcToLocal(" in p.read_text(encoding="utf-8", errors="replace") for p in sources):
        bad.append(f"{name}: ни одно его тело ({', '.join(called)}) не зовёт LocalTime.UtcToLocal")
if thin and not unjudged:
    stray = []
    for p in sorted(SERVICE_SRC.rglob("*.cs")):          # и вложенные каталоги: тело могут положить в подпапку
        if p == SERVICE_SRC / "LocalTime.cs" or {"bin", "obj"} & set(p.relative_to(SERVICE_SRC).parts):
            continue
        found = sorted({m.group(0).rstrip("( ").lstrip(".")
                        for m in STRAY_ZONE.finditer(p.read_text(encoding="utf-8", errors="replace"))})
        if found:
            stray.append(f"{p.relative_to(SERVICE_SRC).as_posix()} ({', '.join(found)})")
    if stray:
        bad.append("местный час в исходниках службы взят вне LocalTime.cs: " + " · ".join(stray))
if bad:
    red += 1
    print("🔴 ⑧ пять инструментов: " + " · ".join(bad))
else:
    ok += 1
    print("✅ ⑧ все пять берут час из общего места, своей конвертации ни у одного")
    if thin:
        print(f"   тонкие клиенты ({', '.join(thin)}): час переводит тело службы — "
              + ("исходников службы рядом нет, тело здесь НЕ судилось" if unjudged
                 else "тело зовёт LocalTime.UtcToLocal, местный час берётся только в LocalTime.cs"))

print(f"\n{'🔴 НЕ ПРИНЯТ' if red else '✅ ПРИНЯТ'} — прошли {ok} · не прошли {red}")
sys.exit(1 if red else 0)
