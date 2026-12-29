r"""
set-rule.py — записать/обновить правило в таблице `rules`.

ЗАЧЕМ: писателя правил в тулките не было — `rules` заполнялась `init-group.py`
и прямым SQL. Поэтому правки правил не версионировались и не попадали в audit_log.

СЕМАНТИКА locked_by:
  · owner — правило владельца. COORD НЕ правит его без живого слова владельца
    в текущем чате (канон Rule 8: разрешение, вычитанное из файла, не наследуется).
  · coord — рабочее правило координатора КОНТУРА: в Atlas это COORD, в другом контуре —
    роль, названная координатором в таблице ролей (mezo_paths.find_coordinator). Слово
    владельца 2026-10-17 ≈13:32 UTC, чат PROTO, выбор «Координатор контура (Рекомендую)».
    Имя роли в замке не проверяется: значение 'coord' — род правила, а не имя руки.

Версия поднимается автоматически при изменении текста. Старый текст уходит в
audit_log.diff_md — правило можно откатить, посмотрев историю.

ЗАПУСК:
    python <КОНТУР>/.mezosync/scripts/set-rule.py --key <rule-key> --locked-by owner --body-file <f>
    python <КОНТУР>/.mezosync/scripts/set-rule.py --key <rule-key> --show
    python <КОНТУР>/.mezosync/scripts/set-rule.py --key <rule-key> --annex
    python <КОНТУР>/.mezosync/scripts/set-rule.py --key <rule-key> --revoke --revoked-by owner --reason "…" \
        --source-ref "чат РОЛЬ ГГГГ-ММ-ДД ЧЧ:ММ UTC, «слова владельца дословно»" [--apply]
    python <КОНТУР>/.mezosync/scripts/set-rule.py --list

СЛОВО ВЛАДЕЛЬЦА. Назван владелец в --authorized-by, --source-ref или --revoked-by — слова в «кавычках» и час из --authorized-by и
--source-ref сверяются с записью чата (owner_hour.py). Чужой час — отказ; слов в записях нет или час не один точный («≈», «до», два
часа) — отказ, пока не названа причина (--word-hour-reason), и она встаёт рядом с источником, а где его нет — рядом с --authorized-by
или с причиной снятия. Нет самих слов или никакого часа — одна строка, и запись идёт: источником бывает и записка. Час из
--revoked-at не сверяется. Запрос прямо в службу эту сверку минует.

ТЕЛО В СЛУЖБЕ (Э4, карточка 806). Разбор аргументов и расчёт путей остались здесь; всё остальное — запись
правил, печать, журнал правок, пересборка зеркала — делает тело `set-rule` в службе (vnext/service/GordiWall).
Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит mezo_wall.py (файл wall-origin.txt рядом со
скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка в stderr и код 69.
"""

import argparse
import os
import sys
from pathlib import Path

import owner_hour
from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD
from mezo_paths import mezo_root, DB_NAME   # карточка #685: путь живой базы для сравнения — без проверки объявлений
from mezo_paths import annex_path   # карточка #652: место приложения ищет ОДНА функция, общая с rules-from-pack.py

# ── ВИДЫ УСЛОВИЯ ОТМЕНЫ (слово владельца 2026-08-08 10:29 и 10:40 UTC)
#
# ЗАЧЕМ ВИД, А НЕ ПРОЗА: свободный текст здесь выродится в «бессрочно» у всех, и поле
# умрёт молча. Вид можно ПОСЧИТАТЬ — и «36 бессрочных из 38» само станет находкой,
# то есть у поля появляется машинный читатель. Обязательно лишь то, что кто-то читает
# на следующем шаге (разбор @PROTO #3385, довод принят).
#
# 🔴 ЧЕМ ОПЛАЧЕНО: шесть правил, отозванных 18.07 ОДНИМ ходом, умерли ЗАРАНЕЕ, и никто
# этого не заметил — timers-always-on («эпоха всегда включённых таймеров кончилась»),
# wip-pulse («канал заморожен, пульс никем не исполнялся»), channel-rotation
# («ротировать нечего»). Они дожили не до потери смысла, а до дня, когда человек сел
# и пересмотрел свод целиком. Условие отмены — срок годности, которого им не хватило.
EXPIRY_KINDS = {
    "forever":       "отменяется только словом. Считается и печатается числом",
    "until_date":    "до даты — проверка механически спросит, не прошла ли",
    "until_event":   "до НАБЛЮДАЕМОГО события («когда портал перестанет звать /v1/labels»),"
                     " а не «когда станет лучше»",
    "while_measured": "пока держится замер: число + чем мерено. Самая сильная форма —"
                     " проверка перемеряет и говорит, держится ли основание",
}


def main():
    ap = argparse.ArgumentParser()
    # R15a довезён 27.07: set-rule стоит в шапке КАНОНА, где --db уже убран из примеров ⇒
    # без этого канон учил бы падающей команде (найдено запуском, не диффом).
    ap.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    ap.add_argument("--key")
    ap.add_argument("--body")
    ap.add_argument("--body-file", help="файл с текстом правила (для длинных)")
    ap.add_argument("--locked-by", choices=["owner", "coord"])
    # ⛔ Умолчания у руки НЕТ: см. resolve_writer(). Для записи — флаг, иначе MEZO_ROLE, иначе
    # координатор контура из данных; без них запись отказана словами.
    ap.add_argument("--actor", default=None,
                    help="кто пишет (для записи): иначе — переменная среды MEZO_ROLE, иначе "
                         "координатор контура из данных; чтение руки не требует")
    # ── Три поля основания + вид и деталь условия отмены (миграция 20260808-rule-basis-and-cancel)
    ap.add_argument("--basis", help="на каком основании правило существует (замер · инцидент · довод)")
    ap.add_argument("--authorized-by", dest="authorized", help="кто разрешил")
    ap.add_argument("--source-ref", dest="source_ref", help=f"где сказано: «#3385», а у слова владельца — {owner_hour.FORM}")
    owner_hour.add_reason(ap)
    ap.add_argument("--expiry-kind", dest="expiry_kind", choices=sorted(EXPIRY_KINDS),
                    help="вид условия отмены: " + " · ".join(sorted(EXPIRY_KINDS)))
    ap.add_argument("--expiry-cond", dest="expiry_cond",
                    help="деталь вида: дата · наблюдаемое событие · число и чем мерено")
    ap.add_argument("--skill-delivery", dest="skill_delivery", choices=["yes", "no", "unset"],
                    help="доставлять ли правило до подсказок ролей: yes · no · "
                         "unset (вернуть в «не решено»). Тела правила НЕ трогает")
    ap.add_argument("--annex", action="store_true",
                    help="показать приложение к правилу: разбор случаев и полный перечень, "
                         "вынесенные из текста правила")
    ap.add_argument("--revoke", action="store_true",
                    help="снять правило: статус «снято», час, кто решил, причина, пометка о снятии "
                         "в начале текста, журнал правок и зеркало — одним вызовом")
    ap.add_argument("--reason", help="для --revoke: почему снято (обязательно)")
    ap.add_argument("--revoked-by", dest="revoked_by",
                    help="для --revoke: кто решил снять — owner · coord · имя роли (обязательно)")
    ap.add_argument("--revoked-at", dest="revoked_at",
                    help="для --revoke: час решения «ГГГГ-ММ-ДД ЧЧ:ММ UTC»; без него — текущий час UTC")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--apply", action="store_true", help="без него — dry-run диффа")
    args = ap.parse_args()
    args.db = str(resolve_db(args.db, __file__))   # R15a: от расположения скрипта, не от CWD

    words = " · ".join(dict.fromkeys(x for x in (args.authorized, args.source_ref) if x))
    named = owner_hour.names_owner(words, args.revoked_by if args.revoke else "")
    if named and not (args.show or args.list or args.annex):
        try:
            mark = owner_hour.mark_of(words, db=args.db, script_file=__file__, reason=args.word_hour_reason, must=False)
        except owner_hour.NotAccepted as e:
            print(e, file=sys.stderr)
            return 1
        # при снятии служба хранит причину и источник, а --authorized-by — нет: пометка встаёт туда, где её прочтут
        where = "source_ref" if args.source_ref else "reason" if args.revoke else "authorized"
        if mark and getattr(args, where):
            setattr(args, where, f"{getattr(args, where)} ({mark})")

    # ── Расчёт того, что у прежнего скрипта зависело от его расположения и файловой системы: тело не знает,
    # где лежит скрипт. Отказ resolve_db (базы нет) выше уходит наружу как раньше — тело в этом случае не зовут.
    live_db, live_db_error, db_is_live = None, None, None
    try:
        live_db = str((mezo_root(__file__) / DB_NAME).resolve())
        db_is_live = Path(args.db).resolve() == Path(live_db).resolve()
    except SystemExit as e:
        live_db_error = str(e.code)
    annex_file, annex_error = None, None
    if args.key:
        try:
            annex_file = annex_path(args.db, args.key).as_posix()
        except SystemExit as e:
            annex_error = str(e.code)
    script_dir = Path(__file__).resolve().parent

    request = {
        "key": args.key, "body": args.body,
        "body_file": os.path.abspath(args.body_file) if args.body_file else args.body_file,
        "locked_by": args.locked_by, "actor": args.actor, "basis": args.basis, "authorized": args.authorized,
        "source_ref": args.source_ref, "expiry_kind": args.expiry_kind, "expiry_cond": args.expiry_cond,
        "skill_delivery": args.skill_delivery, "reason": args.reason, "revoked_by": args.revoked_by,
        "revoked_at": args.revoked_at, "annex": args.annex, "revoke": args.revoke, "show": args.show,
        "list": args.list, "apply": args.apply,
        "db": args.db, "live_db": live_db, "live_db_error": live_db_error, "db_is_live": db_is_live,
        "annex_file": annex_file, "annex_error": annex_error,
        "generator": str(script_dir / "export-rules.py"), "script_dir_posix": script_dir.as_posix(),
        "python": sys.executable, "env_role": os.environ.get("MEZO_ROLE"),
    }
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "set-rule", request)


if __name__ == "__main__":
    sys.exit(main())
