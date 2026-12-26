#!/usr/bin/env python3
"""Признак: НАПЕЧАТАННАЯ КОМАНДА ВЕДЁТ В ПУСТОТУ.

Повод — заявка CORE (карточка #161, 2026-08-10 13:06 UTC). Строка пробуждения CORE
приказывала звать гейт как `C:\\guts\\.atlas\\atlas.core\\askgate.ps1 -Full`. Файла по этому
пути нет — он живёт в `.run/`. Отказ пришёл кодом 127, то есть громко, но стоял он ровно
в разделе, который сам предупреждает про третий исход «НЕ ЗАПУСТИЛАСЬ»: роль, звавшая гейт
через конвейер (а он печатает сотни строк), увидела бы пустоту вместо красного.

🎯 ЧЕМ ЭТОТ ПРИЗНАК ОТЛИЧАЕТСЯ ОТ УЖЕ ЖИВУЩЕГО «форма вызова». Тот судит ФОРМУ —
абсолютный путь против относительного — и на этой команде молчал бы вечно: форма
безупречна, путь абсолютен, цели не существует. Форма и существование — разные свойства,
и второе до сегодня не проверял никто.

⚖️ ГРАНИЦА, НАЗЫВАЮ ВСЛУХ: признак проверяет РОВНО ОДНО — что вызываемый файл есть на диске.
«Файл есть, но делает не то», «ключ переименован», «скрипт упадёт на этих данных» он не ловит
и ловить не может. Это НЕ проверка работоспособности команды.

⚠️ ЗОНЫ РАЗНЫЕ, ПОЭТОМУ И ЦВЕТ РАЗНЫЙ:
  🔴 источники и §launcher — их пишет PROTO (реестр зон v12 от 2026-08-10): чинятся здесь же;
  🟡 прочие секции памятей — их пишет сама роль: показываем, но не красим, иначе вечно-красный
     проверка обесценится (урок ⑪ контура).
"""
import argparse
import re
import sys
from pathlib import Path

import mezo_paths
import mezo_read                    # чтение базы — через службу

# Строка не приказывает, а ПРЕДОСТЕРЕГАЕТ — судим по тому, что она делает с читателем.
# Тот же приём, что в признаке «форма вызова»: иначе роль, записавшая урок «⛔ не зови так:
# <несуществующий путь>», получала бы красное ЗА ПРАВИЛЬНО ЗАПИСАННЫЙ УРОК.
COUNTER_RE = re.compile(
    r"⛔|✗|❌|⚰️|\bНЕ\s|\bне\s+зов|нельзя|запрещ|падает|неверн|ошибочн|было:|вместо"
    r"|прежн|устарел|надгроб|помет\w+ о снятии|файла нет|не существует",
    re.IGNORECASE)

# Путь Windows с расширением исполняемого. Кавычки и завершающая пунктуация срезаются ниже.
PATH_RE = re.compile(r"""([A-Za-z]:[\\/][^\s"'`,;)\]]+\.(?:py|ps1|cmd|bat|sh))""")

# Заглушка вместо настоящего пути — не находка, а форма обучения.
# ⚡ `*` добавлена по BASELINE 2026-08-10 13:38 UTC: обе первые находки оказались МАСКОЙ
# (`vnext-tools/guard-*.py` у RCC) — то есть указанием на НАБОР файлов, а не на файл.
# Маска не может «существовать»; краснеть на ней — обвинять верную запись.
PLACEHOLDER_RE = re.compile(r"[<>{}*]|\.\.\.|ПУТЬ|ФАЙЛ|нота\.md", re.IGNORECASE)


def calls_in(text):
    """→ [(строка, путь)] по приказывающим строкам. Контекст живёт в СТРОКЕ:
    поиск по всему тексту разом теряет его и обвиняет предостережения."""
    out = []
    for line in (text or "").splitlines():
        if COUNTER_RE.search(line):
            continue
        for m in PATH_RE.finditer(line):
            target = m.group(1).rstrip(".,;:)»\"'`")
            if PLACEHOLDER_RE.search(target):
                continue
            out.append((line.strip(), target))
    return out


def scan_text(label, text, sink):
    for line, target in calls_in(text):
        if not Path(target).exists():
            sink.append((label, target, line))


def run(db_path, prompts_dir, verbose=False, only_role=None):
    """only_role — спросить проверку ПРО СЕБЯ (заявка @TAXO, записка #3516: способа не было).

    ⚖️ Сужение отбора обязано называть свою цену: ниже печатается, что именно НЕ смотрели.
       Иначе «✅ 🔴 0» по одной роли читается как «в контуре чисто» — класс, за который
       контур платил на витринах ленты (карточка #171).
    """
    scripts = mezo_paths.mezo_root(__file__) / "scripts"
    red, yellow = [], []
    conn = mezo_read.connect(db_path, __file__, check=True)

    # ⛔ ОПЕЧАТКА В ИМЕНИ РОЛИ НЕ ИМЕЕТ ПРАВА ПЕЧАТАТЬ ЗЕЛЁНОЕ. Без этой проверки
    # `--role CHROM` отобрал бы НОЛЬ строк и честно доложил «целей нет» — то есть выдал
    # правдоподобный ноль вместо отказа. Ровно карточка #191, заведённая в тот же день
    # по находке @CHROME: неверное имя поля давало не ошибку, а пустой ответ.
    if only_role:
        only_role = only_role.upper()
        known = {r[0] for r in conn.execute("SELECT DISTINCT role FROM phoenix")}
        if only_role not in known:
            conn.close()
            print(f"⛔ НЕ ЗАПУСТИЛСЯ: роли «{only_role}» нет среди сохранённых памятей.")
            print(f"   есть: {' · '.join(sorted(known))}")
            print("   Это НЕ «чисто» и НЕ «сломано» — проверять было нечего.")
            return 2

    # ① ИСТОЧНИКИ — то, что роль читает первым и копирует себе.
    # При запросе про одну роль они НЕ смотрятся: это общее хозяйство, а не её память.
    skipped = []
    if only_role:
        skipped.append("общие источники (CLAUDE.md · read-phoenix.py · каталог промптов)")
        skipped.append("сохранённая память остальных ролей")
    else:
        sources = [
            ("CLAUDE.md", mezo_paths.container_root(__file__) / "CLAUDE.md"),
            ("read-phoenix.py", scripts / "read-phoenix.py"),
        ]
        if prompts_dir and Path(prompts_dir).is_dir():
            for p in sorted(Path(prompts_dir).glob("*.md")):
                sources.append((f"prompts/{p.name}", p))
        for label, path in sources:
            if path.exists():
                scan_text(label, path.read_text(encoding="utf-8"), red)

    # ② ПАМЯТИ. §launcher — зона PROTO (строка пробуждения), остальное — зона роли.
    if only_role:
        rows = conn.execute("SELECT role, section, body FROM phoenix WHERE role=?", (only_role,))
    else:
        rows = conn.execute("SELECT role, section, body FROM phoenix")
    scanned = 0
    for role, section, body in rows:
        sink = red if section.lower() == "launcher" else yellow
        scan_text(f"{role}/{section}", body, sink)
        scanned += 1
    conn.close()

    for label, target, line in red:
        print(f"   🔴 ЦЕЛИ НЕТ [{label}] {target}")
        if verbose:
            print(f"        строка: {line[:120]}")
    for label, target, line in yellow:
        print(f"   🟡 цели нет [{label}] {target} — правит роль-владелец памяти")
        if verbose:
            print(f"        строка: {line[:120]}")

    ok = not red
    scope = f" [только {only_role}, секций {scanned}]" if only_role else ""
    print(("✅" if ok else "🔴") + f" цели команд{scope}: 🔴 {len(red)} · 🟡 {len(yellow)}"
          + ("" if ok else " — напечатанная команда ведёт в пустоту"))
    print("   ⚖️ проверено РОВНО одно: файл есть на диске. «Есть, но делает не то» — не ловится")
    for s in skipped:
        print(f"   ⚠️ НЕ СМОТРЕЛИ: {s} — успех выше про них НЕ говорит ничего")
    return 0 if ok else 1


def default_prompts(db_path):
    """Каталог промптов пересоздания → (путь или None, строка для печати или None, отказ).

    Карточка #677, Э3-Р4: прежде здесь стоял каталог раскладки автора (имя чужого репозитория
    внутри пакета). Теперь: ключ `prompts_dir` файла путей ЭТОЙ базы (читает его
    mezo_paths.local_path); ключа нет — стандартная раскладка пакета: <каталог базы>/templates
    (заготовки запуска, их кладёт сборка нового контура). Четыре исхода — четыре разных слова:
    объявлено · объявлено, а на диске нет · не объявлено (и стандартного каталога тоже нет — это
    свойство контура, не долг) · файл путей не читается (отказ)."""
    mezo = Path(db_path).resolve().parent
    res = mezo_paths.local_path("prompts_dir", mezo_dir=mezo)
    if res.outcome == mezo_paths.LOCAL_UNREADABLE:
        return None, res.words, True
    if res.outcome == mezo_paths.LOCAL_DECLARED:
        if res.exists:
            return res.path, None, False
        return None, f"⚠️ каталог промптов: {res.words} — промпты не сверялись", False
    standard = mezo / "templates"
    if standard.is_dir():
        return standard, None, False
    return None, (f"ℹ️ каталог промптов: {res.words}; стандартного каталога "
                  f"{standard.as_posix()} на диске нет — промпты не сверялись "
                  f"(свойство контура, не долг)"), False


def main():
    ap = argparse.ArgumentParser(description="Проверить, что напечатанные команды ведут к существующим файлам")
    ap.add_argument("--db", default=None)
    ap.add_argument("--prompts", default=None,
                    help="каталог с промптами пересоздания (по умолчанию — штатный)")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--role", default=None,
                    help="спросить проверку ПРО СЕБЯ: только память этой роли. "
                         "Пропущенное при этом называется в выводе")
    a = ap.parse_args()
    db = str(mezo_paths.resolve_db(a.db, __file__))
    prompts = a.prompts
    if prompts is None:
        found, note, refused = default_prompts(db)
        if refused:
            print(f"⛔ НЕ ЗАПУСТИЛСЯ: каталог промптов не определён — {note}")
            return 2
        if note:
            print(note)
        prompts = str(found) if found is not None else None
    return run(db, prompts, a.verbose, a.role)


if __name__ == "__main__":
    sys.exit(main())
