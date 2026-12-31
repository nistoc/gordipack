# -*- coding: utf-8 -*-
"""Одна строка о состоянии общего журнала записей: сколько не прочитано и давно ли.

Зачем: правило «регулярно сверяйся с журналом» роль забывает, потому что вспоминать
о нём нужно ровно тогда, когда занят другим. Число, приходящее в каждый ход само,
заменяет правило, которое надо помнить.

Запуск (обычно его делает не человек, а расширение turn-status перед ходом):
  python tools/unread-notes.py --session-id local_<идентификатор чата>
  python tools/unread-notes.py --role COORD --explain

Где журнал: первый .mezosync/mezosync.db выше этого файла, а если там нет — выше рабочего
каталога (расширение запускает команду из корня проекта). Другой — ключом --db. Команды
в подсказках строятся от найденной базы, а не вписаны сюда.

Что печатает: ровно одну строку или ничего. Молчит, когда сказать нечего:
непрочитанных нет, базы нет, база занята писателем, служба контура не ответила.
Ничего не пишет.

Кто читает базу: служба контура через клиент <контур>/.mezosync/scripts/mezo_read.py —
он лежит рядом с найденной базой. Клиента нет (контур давно не обновляли) — тоже молчание,
а причину говорит --explain.

Коды возврата:
  0 — напечатана строка ИЛИ сказать нечего (обычная работа);
  3 — база есть, но устроена не так, как ожидалось (нет таблицы или колонки).
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = os.path.join('.mezosync', 'mezosync.db')


def find_db():
    """Ближайшая база контура: сперва выше этого файла, потом выше рабочего каталога."""
    for start in (Path(__file__).resolve().parent, Path.cwd()):
        for folder in (start, *start.parents):
            if (folder / BASE).is_file():
                return str(folder / BASE)
    return None


def command(tool):
    """Начало команды, путь — полный: рабочий каталог читающего может быть любым."""
    path = tool.as_posix()
    return 'python "%s"' % path if ' ' in path else 'python %s' % path


def reader_hint(db, role):
    return '%s --role %s' % (command(Path(db).resolve().parent / 'scripts' / 'read-messages.py'), role)


def register_hint(db, session_id):
    """Команда записи в реестр. Инструмент лежит рядом с базой либо в vnext-tools контура."""
    base = Path(db).resolve().parent
    for tool in (base / 'scripts' / 'signal-templates.py',
                 base.parent / 'vnext-tools' / 'signal-templates.py'):
        if tool.is_file():
            return ('%s --role <ТВОЯ РОЛЬ> --set-address "<твой адрес>" --session-id %s'
                    ' --owner-word "«слова владельца дословно» ГГГГ-ММ-ДД ЧЧ:ММ UTC"'
                    % (command(tool), session_id))
    return ('инструментом signal-templates.py из пакета (каталог vnext/prototype) — '
            'в этом контуре он не установлен')


def notes_word(n):
    """Склонение: 1 непрочитанная записка, 2 непрочитанные записки, 5 непрочитанных записок."""
    if 11 <= (n % 100) <= 14:
        return 'непрочитанных записок'
    tail = n % 10
    if tail == 1:
        return 'непрочитанная записка'
    if tail in (2, 3, 4):
        return 'непрочитанные записки'
    return 'непрочитанных записок'


def age(minutes):
    """Возраст отметки словами, без склоняемых сокращений."""
    if minutes < 1:
        return 'меньше минуты'
    if minutes < 60:
        return '%d мин' % minutes
    hours, rest = divmod(minutes, 60)
    if hours < 24:
        return '%d ч' % hours if rest == 0 else '%d ч %02d мин' % (hours, rest)
    days, rest_h = divmod(hours, 24)
    return '%d сут' % days if rest_h == 0 else '%d сут %d ч' % (days, rest_h)


def normalize(value):
    value = (value or '').strip().lower()
    if value.startswith('local_'):
        value = value[len('local_'):]
    return value


def reading_client(db):
    """Модуль чтения через службу: лежит среди скриптов того контура, чья это база."""
    sys.path.insert(0, str(Path(db).resolve().parent / 'scripts'))
    import mezo_read
    return mezo_read


def role_by_session(con, session_id):
    """Роль чата. От hook приходит имя записи разговора — в реестре это transcript_id; в session_id там лежит адрес для
    сообщений, и у настольного приложения это другой номер. Столбец transcript_id завёл шаг схемы 20260924."""
    want = normalize(session_id)
    if not want:
        return None
    try:
        rows = con.execute('SELECT role, session_id, transcript_id FROM role_sessions').fetchall()
    except sqlite3.OperationalError as err:
        if 'no such column' not in str(err):
            raise
        rows = con.execute('SELECT role, session_id, NULL FROM role_sessions').fetchall()
    found = {r[0] for r in rows if want in (normalize(r[1]), normalize(r[2]))}
    return found.pop() if len(found) == 1 else None


def measure(con, role):
    # Запросы хранит служба, здесь — их имена; роль '' означает «записки всех, и свои»
    _role, last_read, marked_at = con.named('feed-marks', role=role).fetchone() or (role, 0, None)
    unread, others = (con.named('feed-unread', role=who, after=last_read).fetchone()[0]
                      for who in ('', role))
    return unread, others, marked_at


def minutes_since(marked_at):
    if not marked_at:
        return None
    try:
        then = datetime.strptime(marked_at, '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return max(0, int((datetime.now(timezone.utc) - then).total_seconds() // 60))


def main():
    ap = argparse.ArgumentParser(
        description='Строка о непрочитанных записках общего журнала для роли этого чата')
    ap.add_argument('--session-id', help='идентификатор чата; принимает и local_<uuid>, и голый uuid')
    ap.add_argument('--role', help='назвать роль прямо, минуя опознание по чату')
    ap.add_argument('--db', help='файл базы контура; без ключа — ближайшая выше этого файла '
                                 'или выше рабочего каталога')
    ap.add_argument('--min', type=int, default=1, dest='minimum',
                    help='молчать, пока непрочитанных меньше этого числа')
    ap.add_argument('--explain', action='store_true',
                    help='сказать вслух, почему вышло молчание')
    args = ap.parse_args()

    def explain(why):
        if args.explain:
            sys.stderr.write(why + '\n')
        return 0

    if args.db is None:
        args.db = find_db()
        if args.db is None:
            return explain('базы контура (%s) нет ни выше этого файла, ни выше рабочего каталога — '
                           'это дерево не контурное' % Path(BASE).as_posix())
    if not os.path.exists(args.db):
        return explain('базы контура нет по пути %s — это дерево не контурное' % args.db)

    try:
        mezo_read = reading_client(args.db)
    except ImportError as err:
        return explain('читать базу нечем: %s. Обновите контур: update-tools.py --apply' % err)
    try:
        try:
            # quiet — причину отказа говорит --explain, а не сам клиент
            con = mezo_read.connect(args.db, mezo_read.__file__, timeout=0.5, quiet=True)
        except sqlite3.Error as err:
            return explain('база не открылась на чтение: %s' % err)
        return tell(con, args, explain)
    except mezo_read.NoService as err:
        return explain('служба контура не ответила: %s' % err)


def tell(con, args, explain):
    """Строка о непрочитанном по открытому соединению; возврат — код выхода."""
    try:
        role = (args.role or '').upper() or role_by_session(con, args.session_id)
    except sqlite3.OperationalError as err:
        sys.stderr.write('реестр ролей читается не так, как ожидалось: %s\n' % err)
        return 3

    if not role:
        # Молчание тут неотличимо от «всё прочитано», поэтому чат говорит о себе сам.
        print('Этот чат не записан в реестр ролей, поэтому счёт непрочитанных записок '
              'для него не ведётся. Если это чат роли — запиши себя: %s'
              % register_hint(args.db, args.session_id or '<local_идентификатор этого чата>'))
        return 0

    try:
        unread, others, marked_at = measure(con, role)
    except sqlite3.OperationalError as err:
        if 'locked' in str(err) or 'busy' in str(err):
            return explain('база занята писателем, пропускаем один ход')
        sys.stderr.write('база устроена не так, как ожидалось: %s\n' % err)
        return 3

    if unread < args.minimum:
        return explain('непрочитанных %d при пороге %d — говорить не о чем' % (unread, args.minimum))

    mark = minutes_since(marked_at)
    parts = ['Общий журнал записей: %d %s' % (unread, notes_word(unread)),
             ' (из них чужих %d)' % others]
    if mark is None:
        parts.append(', отметки прочитанного ещё нет')
    else:
        parts.append(', отметка прочитанного не двигалась %s' % age(mark))
    parts.append(' — прочитать: %s' % reader_hint(args.db, role))
    print(''.join(parts))
    return 0


if __name__ == '__main__':
    sys.exit(main())
