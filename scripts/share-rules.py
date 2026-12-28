#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""share-rules — отдать соседнему контуру свежие тексты названных правил.

    python <КОНТУР>/.mezosync/scripts/share-rules.py --to tapas --keys note-format,ack-deadline
    python <КОНТУР>/.mezosync/scripts/share-rules.py --to tapas --keys ... --apply
    python <КОНТУР>/.mezosync/scripts/share-rules.py --to tapas --diff       # что у нас свежее

ЗАЧЕМ ИНСТРУМЕНТ, А НЕ РУКА. 18.08 перенос десяти правил соседу делался руками: пути к
инструментам приводились к его контуру, сверху ставилась расписка о происхождении, версия
поднималась. Работа воспроизводимая и потому обязана быть командой — рука повторит её иначе
и не вспомнит, что именно поменяла.

⚖️ ГРАНИЦЫ, названные заранее:
  · СОСЕД БЕРЁТСЯ ИЗ ЗАПИСИ О СВЯЗИ (cross_links), а не из аргумента-пути: вписанный путь
    протухает молча, а запись о связи — единственное место, где сосед объявлен;
  · переносятся ТОЛЬКО названные правила. Массовой отдачи «всё, что у нас есть» здесь нет
    намеренно: чужой свод — не наша зона, и перенос без запроса это не порядок, а захват;
  · без --apply ничего не пишется: печатается план и разница версий;
  · ⛔ правила, снятые у нас, НЕ переносятся: соседу нельзя отдавать то, чем мы сами
    не пользуемся. Он получит их как приказ, а у нас они сняты.

Базу соседа читает и пишет ЕГО служба, а свою читает наша: файл базы программа не открывает. Служба соседа бывает старше нашей и
нашего запроса не знать — тогда отказ говорит обновить контур СОСЕДА. Запись по приглашению (--apply
--invited) — тело «rules-transfer» службы соседа (vnext/service/GordiWall/RulesTransferBody.cs): правила ложатся одной
транзакцией, целиком или никак, и на каждое — строка его журнала правок с тем, чем он попросил.
  · ⛔ правило, запертое владельцем СОСЕДА, по приглашению не меняется: попросила роль, а замок — его владельца. Такое правило
    отдают каталогом (без --invited), и сосед применяет его у себя сам.
Каталог собирается и тогда, когда служба соседа не ответила: он ничего не пишет, а незнание названо словами.
КОДЫ: 0 — сделано · 1 — часть правил отклонена или запись не удалась · 6 — ответ службы не разобран: правила могли лечь ·
64 — служба соседа старше этой записи · 69 — для --diff и --invited: службы у соседа нет или она старше чтения.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_read  # noqa: E402
import mezo_wall  # noqa: E402
import rule_status  # noqa: E402 — действует ли правило

NEWLINE = chr(10)
UNKNOWN_OUTCOME_CODE = 6     # тот же код, что у write-message.py и read-broadcasts.py

HEAD_FMT = (
    "📦 ПЕРЕНЕСЕНО ИЗ КОНТУРА-ДОНОРА `{donor}` {when}.\n"
    "Имена ролей и номера записок внутри — ЕГО: это следы, по которым правило заведено, "
    "а не адреса, куда идти (в его ленту вы не ходите). Пути инструментов приведены "
    "к вашему контуру замером, а не переписаны на глаз.\n"
    "⚖️ Если текст расходится с тем, как устроено У ВАС, — верьте своему устройству и "
    "перепишите правило: перенос даёт опыт, а не власть.\n\n")


def neighbour(conn, name: str) -> pathlib.Path:
    row = conn.execute("SELECT target_db_path FROM cross_links WHERE target_group=?",
                       (name,)).fetchone()
    if not row:
        known = [r[0] for r in conn.execute("SELECT target_group FROM cross_links")]
        sys.exit(f"⛔ соседа «{name}» нет в записях о связи. Известны: {known or 'никого'}. "
                 f"Связь заводится bridge-groups.py, а не этим инструментом")
    p = pathlib.Path(row[0])
    if not mezo_paths.has_db(p):
        sys.exit(f"⛔ база соседа не найдена: {p}. Запись о связи есть, а базы нет — "
                 f"это НЕ «нечего переносить», это разошедшаяся запись")
    return p


def their_client(their_db: pathlib.Path) -> pathlib.Path:
    """Программа соседа, от которой ищем его службу: от своего каталога её ищут и его собственные программы."""
    return their_db.parent / "scripts" / "set-rule.py"


def read_theirs(their_db: pathlib.Path, name: str, needed: bool) -> dict | None:
    """{ключ: (текст, замок)} всех правил соседа, снятых тоже, — через службу соседа. Она не ответила: None, а кому без её ответа
    нельзя (needed) — отказ с кодом 69."""
    try:
        conn = mezo_read.connect(their_db, their_client(their_db), quiet=True)
        try:
            return {key: (body, locked) for key, body, locked, _live in conn.named("rule-list")}
        finally:
            conn.close()
    except mezo_read.NoService as e:
        reason = str(e).removesuffix(" Обновите контур: update-tools.py --apply")
        if not needed:
            print(f"⚠️ служба контура «{name}» базу не прочла: {reason}\n"
                  f"   Что из названного у него уже есть и что заперто его владельцем, не знаю — каталог от этого не меняется.")
            return None
        print(f"⛔ служба контура «{name}» базу не прочла: {reason}\n"
              f"   Мимо его службы чужую базу не читаем. Обновить надо контур СОСЕДА, не наш: попроси его выполнить у себя "
              f"update-tools.py --apply и повтори. Отдать правила каталогом можно и сейчас: --keys … --apply без --invited.", file=sys.stderr)
        raise


def put_into_theirs(their_db: pathlib.Path, donor: str, when: str, invited: str, plan) -> int:
    """Отдать правила службе соседа. Возврат — код: 0 — легли все, иначе исход назван словами."""
    # замок донора не переносим: владелец соседа его не ставил. Службе выпусков 26–28.12 поле нужно, новая ставит coord сама
    rules = [{"key": k, "body": body, "locked_by": "coord"} for k, body, _ in plan]
    code, out, err = mezo_wall.call_body(their_client(their_db), "rules-transfer",
                                         {"db": str(their_db), "donor": donor, "when": when, "invited": invited, "rules": rules})
    said = " ".join(err.split())
    if code == 0 and out == f"✅ Перенесено правил: {len(plan)} → {their_db}\n":
        print(f"\n{out}", end="")
        return 0
    if code == mezo_wall.NO_SERVICE_CODE:
        print(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: {said}\n   Мимо службы соседа в его базу не пишем. Попроси соседа обновить контур "
              f"(update-tools.py --apply) и повтори.", file=sys.stderr)
        return code
    if code == 64:
        print("\n⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: служба соседа этой записи не знает; пусть обновит контур (update-tools.py --apply), или "
              "отдайте каталогом — эта же команда без --invited. В базе соседа не изменено ничего.")
        return code
    if code == 1 or code == 70 and said.startswith("тело rules-transfer:"):
        reason = said.removeprefix("тело rules-transfer: ")
        print(f"\n⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: запись в базу соседа не удалась ({reason}). В базе соседа не изменено ничего.")
        return 1
    print("⛔ исход неизвестен — правила могли лечь. Прежде чем повторять, посмотри, что у соседа: эта же команда с --diff",
          file=sys.stderr)
    print(f"   служба: код {code}; ответ: {' · '.join(x for x in (out.strip()[:300], said[:300]) if x) or 'пусто'}", file=sys.stderr)
    return UNKNOWN_OUTCOME_CODE


def retarget(body: str, donor_root: pathlib.Path, their_root: pathlib.Path) -> str:
    a, b = str(donor_root), str(their_root)
    for x, y in ((a, b), (a.replace("\\", "/"), b.replace("\\", "/")),
                 (a.lower(), b.lower())):
        body = body.replace(x, y)
    return body


def main() -> int:
    ap = argparse.ArgumentParser(description="отдать соседу свежие тексты названных правил")
    ap.add_argument("--to", required=True, help="имя соседней группы из записи о связи")
    ap.add_argument("--keys", help="ключи правил через запятую")
    ap.add_argument("--diff", action="store_true", help="показать, где наш текст свежее")
    ap.add_argument("--apply", action="store_true",
                    help="записать В БАЗУ СОСЕДА — только вместе с --invited")
    ap.add_argument("--invited", metavar="ЧЕМ ПОПРОСИЛИ",
                    help="имя файла-просьбы соседа или дословное слово его владельца")
    ap.add_argument("--out", metavar="КАТАЛОГ",
                    help="сложить перенос КАТАЛОГОМ (тела правил отдельными файлами и команды set-rule.py), "
                         "который сосед применит у себя (так по умолчанию)")
    ap.add_argument("--db", default=None)
    a = ap.parse_args()

    if a.invited is not None and not a.invited.strip():
        sys.exit("⛔ --invited пуст: назови, чем попросили, — эти слова лягут в правило и в журнал соседа")

    db = a.db or mezo_paths.live_db()
    ours = mezo_read.connect(db, __file__)
    donor = ours.named("meta-value", key="group_name").fetchone()
    donor = donor[0] if donor else "неизвестный контур"
    their_db = neighbour(ours, a.to)
    hers = read_theirs(their_db, a.to, needed=a.diff or a.invited is not None)

    donor_root = mezo_paths.container_root(__file__)
    their_root = their_db.parent.parent

    mine = {key: body for key, body, _locked, live in ours.named("rule-list") if rule_status.in_force(body, live)}

    # ⚖️ Расписку о переносе при сличении СНИМАЕМ: иначе уже отданное правило вечно числится
    # «разошедшимся» — только потому, что мы сами приписали ему сверху три строки. Замер бы
    # завышал долг и толкал переносить второй раз то же самое.
    def bare(body: str) -> str:
        if body.startswith("📦 ПЕРЕНЕСЕНО ИЗ КОНТУРА-ДОНОРА"):
            head, _, rest = body.partition(NEWLINE * 2)
            return rest.strip()
        return body.strip()

    if a.diff:
        newer = [k for k in sorted(set(mine) & set(hers))
                 if bare(mine[k]) != bare(hers[k][0])]
        absent = sorted(set(mine) - set(hers))
        print(f"у соседа «{a.to}»: правил {len(hers)} · у нас живых {len(mine)}")
        print(f"текст расходится: {len(newer)} · нет вовсе: {len(absent)}")
        for k in newer:
            print(f"   ≠ {k:34} у него {len(hers[k][0]):6} знаков · у нас {len(mine[k]):6}")
        for k in absent:
            print(f"   + {k:34} нет вовсе")
        print("⚖️ Расхождение НЕ значит «у нас лучше»: короткий ранний текст бывает вернее "
              "разросшегося. Отдавать — по запросу и поимённо.")
        return 0

    if not a.keys:
        sys.exit("⛔ назови правила: --keys ключ1,ключ2 (или --diff, чтобы увидеть разницу)")

    when = ours.execute("SELECT strftime('%Y-%m-%d %H:%M', 'now')").fetchone()[0] + " UTC"
    keys = list(dict.fromkeys(k.strip() for k in a.keys.split(",") if k.strip()))
    plan, refused = [], []
    for k in keys:
        if k not in mine:
            row = ours.named("rule-one", key=k).fetchone()
            refused.append((k, "снято у нас — отдавать нельзя" if row else "у нас такого нет"))
            continue
        body = HEAD_FMT.format(donor=donor, when=when) + retarget(mine[k], donor_root, their_root)
        plan.append((k, body, "есть ли у соседа, не знаю —" if hers is None else "обновится" if k in hers else "появится"))
    # замок владельца соседа: по приглашению такое правило не меняем (служба соседа откажет и сама)
    closed = [k for k, *_ in plan if hers and k in hers and rule_status.owner_locked(hers[k][1])]

    for k, why in refused:
        print(f"⛔ {k}: {why}")
    for k, _, what in plan:
        print(f"→ {k:34} {what} у «{a.to}»" + (" · 🔒 заперто его владельцем: только каталогом, применит он сам" if k in closed else ""))
    if a.invited and closed:
        print(f"\n⛔ {'НЕ ПЕРЕНЕСЕНО' if a.apply else 'НЕ ПЕРЕНЕСЁТСЯ'} НИЧЕГО: у «{a.to}» заперто его владельцем: {', '.join(closed)}. Просьба "
              f"роли замка не снимает. Отдай такое правило каталогом — эта же команда без --invited, — а остальные перенеси, убрав его из --keys.")
        return 1
    if not a.apply:
        print(f"\n[ПЛАН] Ничего не записано. Для записи — флаг --apply. "
              f"Готово к переносу: {len(plan)}, отказано: {len(refused)}")
        return 0 if not refused else 1

    # ⚖️ ПО УМОЛЧАНИЮ — ФАЙЛ, А НЕ ПРАВКА ЧУЖОЙ БАЗЫ. Внесено 19.08 по замечанию соседа
    # (`status.answers-received.md`): 18.08 мы досеяли ему правила прямо в базу по слову
    # СВОЕГО владельца, а договор обоих концов говорит «в чужую базу не ходим». Он принял
    # перенос по существу и назвал границу верно: слово одного владельца не отменяет подписи
    # второго. Возражение против инструмента, который это позволял, — сильнее возражения
    # против случая: случай проходит, инструмент остаётся и повторит.
    if not a.invited:
        # ⚖️ ПЕРЕНОС ПРИМЕНЯЕТСЯ ЧЕРЕЗ set-rule.py ПОЛУЧАТЕЛЯ, а не SQL-файлом: у контура с включённым отказом записи мимо
        # службы «sqlite3 <база> < файл» кончился бы «no such function». Каталог: тело каждого правила отдельным файлом
        # и APPLY.txt с точными командами по одной на правило; приём идёт его же рукой, с его проверками и журналом правок.
        out = pathlib.Path(a.out or "share-rules-out")
        out.mkdir(parents=True, exist_ok=True)
        their_set_rule = (their_db.parent / "scripts" / "set-rule.py").resolve()
        lines = ["Перенос правил из контура-донора. ПРИМЕНЯЕТ ПОЛУЧАТЕЛЬ У СЕБЯ, своим set-rule.py: у вас может быть включён",
                 "отказ записи мимо службы, и прямая запись в базу (sqlite3 <база> < файл) тогда не пройдёт.",
                 "Ничего не применяется само: это ваша база и ваше решение. Вместо <РОЛЬ> подставьте свою роль-руку,",
                 "вместо <КТО_РАЗРЕШИЛ> — owner, coord или имя роли: без замены команда не запустится.",
                 "Каждая команда — одно правило; тело лежит рядом файлом. Применяйте по одной и читайте ответ.",
                 "Сперва та же команда без --apply: она скажет, не заперто ли правило у вас владельцем. Такое — по его слову.",
                 "Новое правило ляжет без замка владельца. Запереть — добавить --locked-by owner, тоже по его слову.", ""]
        for k, body, _ in plan:
            body_file = (out / f"{k}.body.txt").resolve()
            body_file.write_text(body, encoding="utf-8", newline="\n")
            # --locked-by в команде нет: замок донора владелец соседа не ставил, а у прежнего правила ключ снял бы его замок
            if k in closed:
                lines.append(f"Правило {k} заперто вашим владельцем: команда ниже — только по его живому слову.")
            lines.append(
                f'python "{their_set_rule}" --key {k} --body-file "{body_file}" '
                f'--actor <РОЛЬ> --basis "перенос из контура-донора {donor}" --authorized-by <КТО_РАЗРЕШИЛ> '
                f'--source-ref "перенос {when}" --expiry-kind forever --apply')
        (out / "APPLY.txt").write_text(NEWLINE.join(lines) + NEWLINE, encoding="utf-8", newline="\n")
        print(f"{NEWLINE}📄 Перенос сложен КАТАЛОГОМ: {out.resolve()}")
        print(f"   В нём APPLY.txt (команды `python <ваши скрипты>/set-rule.py …` по одной на правило) и {len(plan)} файл(ов) с телами.")
        print(f"   Положи каталог в исходящую папку и скажи запиской — сосед применит сам.")
        print(f"   Прямая правка его базы возможна ТОЛЬКО по его просьбе: --invited '<чем попросили>'")
        ours.close()
        return 1 if refused else 0

    print(f"⚠️ ПРЯМАЯ ПРАВКА ЧУЖОЙ БАЗЫ по просьбе: {a.invited}")
    print("   Условия договора: снимок ДО правки · расписка в исходящей тем же ходом ·",
          "ничего сверх названного.")
    ours.close()
    # 🪤 ОТКАЗ НЕ ДОЛЖЕН ВЫГЛЯДЕТЬ УСПЕХОМ. Проба 18.08: запрос на одно снятое у нас
    # правило проходил с кодом 0 и строкой «перенесено: 0» — вызывающий узнал бы об
    # отказе только глазами по выводу, а машина считала бы, что перенос состоялся.
    if not plan:
        print("")
        print(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: все {len(refused)} названных правил "
              f"отклонены (причины выше). Это НЕ «сосед уже всё имеет».")
        return 1
    code = put_into_theirs(their_db, donor, when, a.invited, plan)
    if code:
        return code
    print("👉 ОБЯЗАТЕЛЬНЫЙ СЛЕДУЮЩИЙ ШАГ на их стороне: перегенерировать зеркало свода "
          "(export-rules.py --apply), иначе их же проверка провалится: в базе есть, в файле нет.")
    print("👉 И скажи им запиской, ЧТО именно приехало: правило, появившееся молча, роль "
          "прочитает как своё давнее и не перепроверит.")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
