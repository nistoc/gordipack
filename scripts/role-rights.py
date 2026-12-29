#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРАВА РОЛИ: выдать · посмотреть · потратить · отозвать.

Слово владельца 2026-08-08 22:33 UTC: «Сделать права роли полями, как у правил: что разрешено,
кто разрешил, когда, разовое или стоячее».

⛔ ОТКАЗ, А НЕ ВОРЧАНИЕ. Право без «кто разрешил · когда · где сказано» не сохраняется вовсе.
Необязательное поле у нас умирало ЧЕТЫРЕ раза подряд (--task 0 из 1724 · parent_id 0 из 84 ·
«какой запиской» 0 из 9 · гашение срочности 1 из 546). Пятого захода не будет.

⚡ РАЗОВОЕ ПРАВО ТРАТИТСЯ И ЭТО ВИДНО: `spend`. Разовое разрешение без следа расхода —
это стоячее разрешение, которым пользуются, пока не постесняются.

⚡ ОШИБКА В ЗАПИСИ ЧИНИТСЯ `amend`, А НЕ «ОТОЗВАТЬ И ВЫДАТЬ ЗАНОВО» (с 2026-08-30):
правятся только поля-СВИДЕТЕЛЬСТВА (когда · где сказано · примечание), действие права
не трогается. Отзыв ради опрятности записал бы в историю прерывание, которого не было.

⚡ КООРДИНАТОР КОНТУРА — ПОМЕТКА В ТАБЛИЦЕ РОЛЕЙ (с 2026-10-05, карточка #677, этап Э3;
решение владельца В3 а′, чат COORD 2026-10-05 10:53 UTC). Кто в этом контуре координатор,
берётся ИЗ ДАННЫХ: слово «координатор» в причине живой роли (roles.lifecycle_reason), поиск —
общая функция поиска координатора. Имя роли в код не вписано: у другого контура
координатор называется иначе или не назван вовсе. Чужое право отзывает только он; пока он не
определён (никто не помечен или помечено несколько), чужое право не отзывает НИКТО.
Поставить или перенести пометку — подкоманда `coordinator` (одна команда, одна транзакция).

ТЕЛО В СЛУЖБЕ (Э4, карточка 806). Разбор аргументов, справка и путь базы по умолчанию остались здесь; всё
остальное — проверки, чтение и запись прав, поиск координатора, печать — делает тело `role-rights` в службе
(vnext/service/GordiWall/RoleRightsBody.cs). Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит
mezo_wall.py (файл wall-origin.txt рядом со скриптом · сборка в дереве пакета · каталог контура). Служба не
найдена — одна строка в stderr и код 69. Где прежний скрипт падал трассировкой Python, служба отвечает одной
строкой «тело role-rights: <причина>» и кодом 70.

⚡ СЛОВО ВЛАДЕЛЬЦА СВЕРЯЕТСЯ С ЗАПИСЬЮ ЧАТА (owner_hour.py) до записи. У grant и amend, когда разрешил владелец, это слова в
«кавычках» из --source-ref и час из --granted-at; у coordinator — слова и час из --word. Час вопроса и час, в который этих слов
не было, — отказ; слов в записях нет, слова без «кавычек» или нет точного часа — отказ, пока не названа причина
(--word-hour-reason). Причина и пометка «час с записью чата
не сверен» ложатся в примечание права или рядом со словом. Право из старой прозы (--declared-by backfill), отзыв и правка, где
ни час, ни источник не меняются, не сверяются. Запрос прямо в службу эту сверку минует: она в этой программе.

📌 Читать так:
    role-rights.py list                      всё живое, по ролям
    role-rights.py list --role PROTO         только своё
    role-rights.py list --all                вместе с потраченным и отозванным
    role-rights.py coordinator               кто сейчас помечен координатором
    role-rights.py coordinator --help        как назначить (по слову владельца)
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_hour  # noqa: E402

DEFAULT_DB = str(Path(__file__).resolve().parent.parent / "mezosync.db")
# Путь этого файла для примера в справке: ВЫВОДИТСЯ от расположения файла, не вписан в код.
SELF_PATH = Path(__file__).resolve().as_posix()

# Все аргументы всех подкоманд — ключи запроса к телу. Чего у подкоманды нет, уходит как null.
REQUEST_KEYS = ("role", "right", "scope", "kind", "authorized_by", "granted_at", "source_ref", "declared_by",
                "note", "force", "id", "on", "by", "why", "foreign", "revoked_why", "note_append", "all",
                "set_role", "actor", "word", "apply")

COORDINATOR_HELP_EPILOG = f"""\
Как это работает:
  без флагов     показать, кто сейчас помечен координатором: слово «координатор» в причине
                 живой роли в таблице ролей (один · никто · несколько — три разных ответа)
  --set РОЛЬ     показать, что изменится. Ничего не пишет, пока нет --apply
  --apply        записать: РОЛЬ получает пометку (прежний текст причины остаётся после неё),
                 у всех прочих помеченных ролей пометка снимается — одной транзакцией;
                 след уходит в журнал изменений; после записи поиск координатора обязан
                 вернуть именно РОЛЬ, иначе всё откатывается

⚠️ Слова в «кавычках» и их час сверяются с записью чата. Про назначение ли они, инструмент
   не судит. Назначать — только по живому слову владельца, назвав его дословно.

Пример вызова:
  python {SELF_PATH} coordinator
  python {SELF_PATH} coordinator --set ИМЯ_РОЛИ --actor ИМЯ_РУКИ --word "{owner_hour.FORM}"
  то же с --apply — запись
"""


OWNER_SOURCE = "чат РОЛЬ, «слова владельца дословно»"


def checked(a, words, at="") -> str:
    """Пометка о слове владельца для записи; пусто — сошлось. Не принято — owner_hour.NotAccepted."""
    return owner_hour.mark_of(words or "", at or "", db=a.db, script_file=__file__, reason=a.word_hour_reason,
                              sample=f'--source-ref "{OWNER_SOURCE}" --granted-at "ГГГГ-ММ-ДД ЧЧ:ММ UTC"'
                              if a.cmd != "coordinator" else f'--word "{owner_hour.FORM}"')


def amend_mark(a) -> str:
    """То же у правки: судится то, что станет в записи, — новое значение или прежнее. Право не прочитано — правки нет:
    службы нет или она старше этой программы — код 69 и причина от mezo_read, прочее — отказ здесь."""
    import mezo_read
    try:
        rows = mezo_read.connect(a.db, __file__).named("right-by-id", id=a.id).fetchall()
    except (sqlite3.Error, OverflowError) as e:
        raise owner_hour.NotAccepted(f"⛔ НИЧЕГО НЕ ИЗМЕНЕНО: запись права #{a.id} не прочитана — {e}") from None
    for _role, _key, by, at, source, declared in rows:
        new_at, new_source = at if a.granted_at is None else a.granted_at, source if a.source_ref is None else a.source_ref
        if (new_at, new_source) != (at, source) and owner_hour.names_owner(by) and declared != "backfill":
            return checked(a, new_source, new_at)
    return ""       # те же значения — не правка: об этом скажет тело, и пометке взяться неоткуда


def joined(*parts) -> str | None:
    return " · ".join(p for p in parts if p) or None


def main() -> int:
    ap = argparse.ArgumentParser(description="права роли полями: что · кто · когда · разовое/стоячее")
    ap.add_argument("--db", default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("grant", help="выдать право")
    g.add_argument("--role", required=True)
    g.add_argument("--right", required=True, help="короткий ключ: push · service-start · migrate")
    g.add_argument("--scope", help="ОБЛАСТЬ: репозиторий, база, зона. Без неё право расползается")
    g.add_argument("--kind", choices=["standing", "once"], required=True)
    g.add_argument("--authorized-by", dest="authorized_by", help="кто дал право: владелец или имя роли")
    g.add_argument("--granted-at", dest="granted_at", help="когда дано; у слова владельца — час ответа, ГГГГ-ММ-ДД ЧЧ:ММ UTC")
    g.add_argument("--source-ref", dest="source_ref", help="где сказано: записка #7, а у слова владельца — " + OWNER_SOURCE)
    g.add_argument("--declared-by", dest="declared_by", default="field",
                   choices=["field", "backfill"],
                   help="'backfill' — разобрано из прозы, а не сказано человеком. Смешивать нельзя")
    g.add_argument("--note")
    owner_hour.add_reason(g)
    g.add_argument("--force", action="store_true")

    s = sub.add_parser("spend", help="потратить РАЗОВОЕ право")
    s.add_argument("--id", type=int, required=True)
    s.add_argument("--on", help="на что именно потрачено")

    r = sub.add_parser("revoke", help="отозвать право (не удалить)")
    r.add_argument("--id", type=int, required=True)
    r.add_argument("--by", help="КТО отзывает: роль-владелец записи либо координатор контура")
    r.add_argument("--why")
    r.add_argument("--foreign", action="store_true",
                   help="координатор отзывает ЧУЖОЕ право — явно, не молча по факту роли")

    am = sub.add_parser("amend", help="исправить ФАКТИЧЕСКУЮ ошибку в записи "
                                      "(час · источник · примечание) — не трогая действие права")
    am.add_argument("--id", type=int, required=True)
    am.add_argument("--by", help="КТО правит: роль. Правка без руки неотличима от «так и было»")
    am.add_argument("--why", help="ЧЕМ старое значение опровергнуто (замер, запись разговора)")
    am.add_argument("--granted-at", dest="granted_at", help="верный час — из записи разговора")
    am.add_argument("--source-ref", dest="source_ref", help="верный источник; у слова владельца — " + OWNER_SOURCE)
    am.add_argument("--revoked-why", dest="revoked_why",
                    help="верная причина отзыва — ТОЛЬКО у отозванной записи")
    am.add_argument("--note-append", dest="note_append", help="дописать в примечание")
    owner_hour.add_reason(am)

    l = sub.add_parser("list", help="показать права")
    l.add_argument("--role")
    l.add_argument("--all", action="store_true", help="вместе с потраченным и отозванным")

    c = sub.add_parser(
        "coordinator", add_help=False, usage=argparse.SUPPRESS,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="показать пометку «координатор» или поставить её роли (по слову владельца)",
        description="КООРДИНАТОР КОНТУРА — пометка в таблице ролей: показать или назначить.",
        epilog=COORDINATOR_HELP_EPILOG)
    c.add_argument("-h", "--help", action="help", help="показать эту справку и выйти")
    c.add_argument("--set", dest="set_role", metavar="РОЛЬ",
                   help="кого назначить координатором (без --apply — только показать, что изменится)")
    c.add_argument("--actor", metavar="КТО",
                   help="чья рука назначает: имя роли (или owner). Обязателен вместе с --set")
    c.add_argument("--word", metavar="СЛОВО",
                   help=f"слово владельца дословно в «кавычках», час UTC и чат: {owner_hour.FORM}. Обязателен вместе с --set")
    owner_hour.add_reason(c)
    c.add_argument("--apply", action="store_true",
                   help="записать (без него ничего не пишется)")
    # заголовок группы флагов по-русски: по умолчанию библиотека печатает английское слово
    optionals = getattr(c, "_optionals", None)
    if optionals is not None:
        optionals.title = "флаги"

    a = ap.parse_args()

    # Запрос — по подкоманде, ПРЯМЫМ обращением к её аргументам: флаг, переименованный в разборщике, роняет
    # скрипт здесь же, а не уходит в тело молчаливым null (на этом стоит проверка форм вызова из промптов запуска).
    # Сверка — только у полной команды: чего не хватает, скажет тело.
    try:
        if a.cmd == "grant":
            if (a.declared_by == "field" and owner_hour.names_owner(a.authorized_by)
                    and all((x or "").strip() for x in (a.granted_at, a.source_ref))):
                a.note = joined(a.note, checked(a, a.source_ref, a.granted_at))
        elif a.cmd == "amend" and (a.granted_at is not None or a.source_ref is not None):
            if all((x or "").strip() for x in (a.by, a.why)):
                a.note_append = joined(a.note_append, amend_mark(a))
        elif a.cmd in ("amend", "revoke"):
            print("ℹ️ слово, по которому право дано, с записью чата не сверялось: ни час, ни источник не меняются")
        elif a.cmd == "coordinator" and all((x or "").strip() for x in (a.set_role, a.actor, a.word)):
            mark = checked(a, a.word)
            a.word += f" ({mark})" if mark else ""
    except owner_hour.NotAccepted as e:
        print(e, file=sys.stderr)
        return 1
    request = dict.fromkeys(REQUEST_KEYS)
    request.update(cmd=a.cmd, db=a.db)
    if a.cmd == "grant":
        request.update(role=a.role, right=a.right, scope=a.scope, kind=a.kind, authorized_by=a.authorized_by,
                       granted_at=a.granted_at, source_ref=a.source_ref, declared_by=a.declared_by,
                       note=a.note, force=a.force)
    elif a.cmd == "spend":
        request.update(id=a.id, on=a.on)
    elif a.cmd == "revoke":
        request.update(id=a.id, by=a.by, why=a.why, foreign=a.foreign)
    elif a.cmd == "amend":
        request.update(id=a.id, by=a.by, why=a.why, granted_at=a.granted_at, source_ref=a.source_ref,
                       revoked_why=a.revoked_why, note_append=a.note_append)
    elif a.cmd == "list":
        request.update(role=a.role, all=a.all)
    else:
        request.update(set_role=a.set_role, actor=a.actor, word=a.word, apply=a.apply)
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "role-rights", request)


if __name__ == "__main__":
    sys.exit(main())
