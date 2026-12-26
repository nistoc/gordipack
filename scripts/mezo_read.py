# -*- coding: utf-8 -*-
r"""mezo_read.py — чтение базы контура ЧЕРЕЗ СЛУЖБУ: программа спрашивает строки, файл базы открывает служба.

    import mezo_read
    conn = mezo_read.connect(db, __file__)
    for role, body in conn.execute("SELECT role, body FROM phoenix WHERE role = ?", (role,)):
        ...

ЗАЧЕМ. Каждая программа пакета открывала файл базы сама (sqlite3.connect) и потому обязана была лежать рядом с ним и иметь
к нему доступ. Здесь файл открывает служба, а программа получает строки: знать, где и как лежит база, ей не нужно.

ИМЕНОВАННЫЕ ЗАПРОСЫ. conn.named("memory-section", role=role, section=section) — тот же ответ, но текст SQL лежит в службе
(vnext/service/GordiWall/ReadQueries.cs): программа знает имя запроса, его значения и столбцы, а не таблицы. Рабочей программе —
этот способ; execute с текстом SQL — проверкам и разовым запросам (db-q.py).

ЧТО ВОЗВРАЩАЕТ connect(). Объект с тем же обращением, что у sqlite3.Connection, открытого только на чтение: execute, cursor,
fetchone, fetchmany, fetchall, обход циклом, description, row_factory, in_transaction, close, «with». Строки — кортежи с теми
же видами значений; ошибки базы — те же классы sqlite3 с теми же словами. Поэтому перевод программы — замена места открытия,
а не её запросов.

ЧЕГО НЕТ, И ЭТО НАМЕРЕННО:
  · записи — служба открывает базу только на чтение: «attempt to write a readonly database», как у mode=ro. Одно исключение —
    mark(): названные служебные отметки (подсказка показана, объявление о правке взято, замер снят). Их запросы лежат в
    службе, программа передаёт только значения;
  · своих функций в запросах (create_function): запрос исполняет служба. У неё есть fold(текст) — свёртка регистра;
  · backup, iterdump и прочего, что берёт файл целиком: копию базы снимает backup-db.py. Запрос VACUUM INTO служба тоже
    отвергает — теми же словами, что запись; временных таблиц нет по той же причине.

СЛУЖБЫ НЕТ — ЭТО НЕ «СТРОК НЕТ». Служба не нашлась, не запустилась, старше этой программы или умерла посреди разговора —
исключение NoService: строка причины в поток ошибок и выход с кодом 69. Оно наследует SystemExit, а не sqlite3.Error: ветка
«except sqlite3.Error: строк нет» превратила бы отказ в пустой ответ. Программе, которая обязана молчать (напоминание), —
connect(..., quiet=True) и своя ветка except mezo_read.NoService. Проверке — connect(..., check=True): её отказ начинается
словами NOT_CHECKED, по ним и по коду 69 общий прогон отличает «не проверено» от «нашла ошибку».

ОДИН ПРОЦЕСС НА ПРОГРАММУ. Первое соединение запускает службу, следующие идут к ней же; процесс кончается вместе с
программой (закрылся ввод — служба выходит сама). Разговор описан в vnext/service/GordiWall/ReadSession.cs.
"""
from __future__ import annotations

import atexit
import base64
import json
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import mezo_wall

PROTOCOL = 1                       # версия разговора со службой: ReadSession.ProtocolVersion
NO_SERVICE_CODE = mezo_wall.NO_SERVICE_CODE
STOP_WAIT_S = 5                    # сколько ждать выхода службы после закрытия её ввода
INT64 = 1 << 63
NOT_FOUND = "служба не найдена или не запустилась: "       # начало строки отказа: те же слова, что у остальных клиентов службы
NOT_CHECKED = "не проверено: служба не ответила — "        # то же у проверки

# первичный код SQLite → класс исключения: та же раскладка, что в самом модуле sqlite3
_ERROR_CLASSES = {
    **dict.fromkeys((2, 12), sqlite3.InternalError),
    **dict.fromkeys((1, 3, 4, 5, 6, 8, 9, 10, 13, 14, 15, 16, 17), sqlite3.OperationalError),
    18: sqlite3.DataError,
    **dict.fromkeys((19, 20), sqlite3.IntegrityError),
    **dict.fromkeys((21, 25), sqlite3.InterfaceError),
}

_UNKNOWN = ("службе неизвестен", "служба не знает")   # её слова о вопросе, запросе или отметке, которых у неё нет


class NoService(SystemExit):
    """Чтение не состоялось: службы нет или она отказала. code — код выхода (69), text — причина словами."""

    def __init__(self, text: str):
        super().__init__(NO_SERVICE_CODE)
        self.text = text

    def __str__(self) -> str:
        return self.text


def _refuse(text: str, lead: str) -> NoService:
    """Собрать отказ; lead — начало строки, с которым причина сразу уходит в поток ошибок; пустое — не печатать."""
    if lead:
        sys.stderr.write(f"{lead}{text}\n")
        sys.stderr.flush()
    return NoService(text)


# ───────────────────────────── процесс службы ─────────────────────────────

class _Service:
    """Запущенная служба в режиме «read»: вопрос строкой — ответ строкой."""

    def __init__(self, exe: Path, lead: str):
        self.lead = lead
        self.owner = os.getpid()
        self.lock = threading.Lock()
        self.dropped: list[int] = []        # недочитанные ответы и незакрытые соединения, которые программе больше не
        self.left: list[int] = []           # нужны: номера уходят службе со следующим вопросом
        try:
            self.process = subprocess.Popen([str(exe), "read"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE)
        except OSError as e:
            raise _refuse(f"{exe.as_posix()} не запустился: {e}", lead) from e
        hello = self.ask({"protocol": PROTOCOL, "program": Path(sys.argv[0]).name, "role": os.environ.get("MEZO_ROLE", "")},
                         silence="служба не знает режима чтения: она старше этой программы. Обновите контур: update-tools.py --apply")
        if "error" in hello or not hello.get("protocol", 0) >= PROTOCOL:   # служба новее программы её понимает
            self.stop()
            reason = hello.get("error", {}).get("internal") or f"служба назвала версию разговора {hello.get('protocol')}"
            raise _refuse(f"{reason}. Обновите контур: update-tools.py --apply", lead)

    def alive(self) -> bool:
        return self.owner == os.getpid() and self.process.poll() is None

    def ask(self, question: dict, silence: str = "служба замолчала посреди чтения") -> dict:
        """Задать вопрос и дождаться ответа. silence — что сказать, если ответа нет."""
        with self.lock:
            if self.dropped:
                question["free"], self.dropped = self.dropped, []
            if self.left:
                question["leave"], self.left = self.left, []
            data = json.dumps(question, ensure_ascii=False).encode("utf-8") + b"\n"
            try:
                self.process.stdin.write(data)
                self.process.stdin.flush()
                line = self.process.stdout.readline()
            except (OSError, ValueError):    # ValueError — поток уже закрыт: службу остановили раньше
                line = b""
            except BaseException:            # прервали посреди разговора: следующий ответ был бы ответом на чужой вопрос
                self.stop()
                raise
        try:
            if line.endswith(b"\n"):
                return json.loads(line)
        except ValueError:
            pass
        said = self.stop()
        raise _refuse(silence + (f" (служба: {said})" if said else ""), self.lead)

    def stop(self) -> str:
        """Закрыть ввод и дождаться выхода; не вышла в срок — остановить. Возврат — первая строка её потока ошибок."""
        process = self.process
        try:
            process.stdin.close()
        except OSError:
            pass
        try:
            process.wait(STOP_WAIT_S)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        said = ""
        if not process.stderr.closed:
            lines = process.stderr.read().decode("utf-8", errors="replace").splitlines()
            said = next((x.strip() for x in lines if x.strip()), "")
        process.stdout.close()
        process.stderr.close()
        return said


_services: dict[str, _Service] = {}


def _service_for(script_file, lead: str) -> _Service:
    try:
        exe = mezo_wall.locate(script_file)
    except (mezo_wall.WallError, OSError) as e:
        raise _refuse(str(e), lead) from e
    known = _services.get(str(exe))
    if known is None or not known.alive():
        known = _services[str(exe)] = _Service(exe, lead)
    known.lead = lead
    return known


def shutdown() -> None:
    """Остановить запущенные службы. Зовётся сама при выходе программы; явно — тому, кто сейчас уберёт каталог службы."""
    for service in list(_services.values()):
        if service.alive():
            service.stop()
    _services.clear()


atexit.register(shutdown)


# ───────────────────────────── значения и ошибки ─────────────────────────────

def _outgoing(value, place):
    """Значение для запроса → то, что понимает служба. place — номер или имя, для слов отказа."""
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        if not -INT64 <= value < INT64:
            raise OverflowError("Python int too large to convert to SQLite INTEGER")
        return int(value)
    if isinstance(value, float):
        if value != value:                  # NaN в SQLite хранится как NULL
            return None
        return {"r": repr(float(value)) if value not in (float("inf"), float("-inf")) else ("Infinity" if value > 0 else "-Infinity")}
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"b": base64.b64encode(bytes(value)).decode("ascii")}
    raise sqlite3.ProgrammingError(f"Error binding parameter {place}: type '{type(value).__name__}' is not supported")


def _incoming(value):
    """{"r": …} → float, {"b": …} → bytes; остальное пришло как есть."""
    if value.__class__ is not dict:
        return value
    return float(value["r"]) if "r" in value else base64.b64decode(value["b"])


def _database_error(error: dict) -> Exception:
    if "usage" in error:
        return sqlite3.ProgrammingError(error["usage"])
    code = error["code"]
    if code & 0xFF == 7:
        return MemoryError()
    exc = _ERROR_CLASSES.get(code & 0xFF, sqlite3.DatabaseError)(error["text"])
    exc.sqlite_errorcode = code
    return exc


class Row:
    """Строка с доступом по номеру и по имени столбца — замена sqlite3.Row (тот строится только из курсора самого sqlite3)."""

    __slots__ = ("_names", "_values")

    def __init__(self, cursor, values):
        self._names = tuple(d[0] for d in cursor.description)
        self._values = tuple(values)

    def keys(self) -> list[str]:
        return list(self._names)

    def __getitem__(self, key):
        if isinstance(key, str):
            for name, value in zip(self._names, self._values):
                if name.lower() == key.lower():
                    return value
            raise IndexError("No item with that key")
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __eq__(self, other):
        return (self._names, self._values) == (other._names, other._values) if isinstance(other, Row) else NotImplemented

    def __hash__(self) -> int:
        return hash((self._names, self._values))

    def __repr__(self) -> str:
        return f"<mezo_read.Row {dict(zip(self._names, self._values))!r}>"


# ───────────────────────────── соединение и ответ ─────────────────────────────

class Cursor:
    """Ответ на запрос: строки приходят порциями, следующую порцию просит обход."""

    arraysize = 1
    rowcount = -1
    lastrowid = None

    def __init__(self, connection: Connection):
        self.connection = connection
        self.description = None
        self._closed = False
        self._forget()

    def _forget(self) -> None:
        self._rows: list = []
        self._at = 0
        self._more = None                    # номер недочитанного ответа у службы
        self._failure = None                 # отказ, пришедший после последней строки порции

    def _drop(self) -> None:
        if self._more is not None:
            self.connection._service.dropped.append(self._more)
        self._forget()

    def execute(self, sql: str, parameters=(), /) -> Cursor:
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed cursor.")
        if not isinstance(sql, str):
            raise TypeError(f"execute() argument 1 must be str, not {type(sql).__name__}")
        if hasattr(parameters, "keys"):
            values = {name: _outgoing(parameters[name], f":{name}") for name in parameters.keys()}
        else:
            values = [_outgoing(v, n) for n, v in enumerate(parameters, 1)]
        return self._run({"op": "query", "sql": sql, "params": values})

    def _run(self, question: dict) -> Cursor:
        self._drop()
        self.description = None
        answer = self.connection._ask(question)
        if answer.get("cols") is not None:
            self.description = tuple((name, None, None, None, None, None, None) for name in answer["cols"])
        self._take(answer)
        if self._failure is not None and not self._rows:
            failure, self._failure = self._failure, None
            raise failure
        return self

    def executemany(self, sql: str, many, /) -> Cursor:
        for parameters in many:
            self.execute(sql, parameters)
        return self

    def _take(self, answer: dict) -> None:
        self._rows = answer.get("rows", [])
        self._at = 0
        self._more = answer.get("cursor")
        self._failure = _database_error(answer["error"]) if "error" in answer else None

    def __iter__(self) -> Cursor:
        return self

    def __next__(self):
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed cursor.")
        self.connection._check()
        while self._at >= len(self._rows):
            if self._failure is not None:
                failure = self._failure
                self._forget()
                raise failure
            if self._more is None:
                raise StopIteration
            self._take(self.connection._ask({"op": "more", "cursor": self._more}))
        row = tuple(map(_incoming, self._rows[self._at]))
        self._at += 1
        factory = self.connection.row_factory
        if factory is None:
            return row
        return Row(self, row) if factory is sqlite3.Row else factory(self, row)

    def fetchone(self):
        return next(self, None)

    def fetchmany(self, size: int | None = None) -> list:
        wanted = self.arraysize if size is None else size
        rows = []
        while len(rows) < wanted and (row := next(self, self)) is not self:
            rows.append(row)
        return rows

    def fetchall(self) -> list:
        return list(self)

    def close(self) -> None:
        self._drop()
        self._closed = True

    def __del__(self):
        try:
            self._drop()
        except Exception:                    # noqa: BLE001 — уборка при выходе программы ронять её не вправе
            pass


class Connection:
    """Соединение чтения: те же вызовы, что у sqlite3.Connection, открытого только на чтение."""

    total_changes = 0

    def __init__(self, service: _Service, number: int, path: str, lead: str):
        self._service = service
        self._number = number
        self._lead = lead                    # своё у каждого соединения: тихое чтение помощника не глушит отказ программы
        self._closed = False
        self.path = path
        self.row_factory = None
        self.in_transaction = False

    @property
    def service_pid(self) -> int:
        """Номер процесса службы. Долгой программе: сменился — прежняя служба умерла, и заведена новая."""
        return self._service.process.pid

    def _check(self) -> None:
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed database.")

    def _ask(self, question: dict) -> dict:
        self._check()
        if question["op"] in ("query", "named", "mark"):
            question["conn"] = self._number
        self._service.lead = self._lead
        answer = self._service.ask(question)
        self.in_transaction = answer.get("tx", self.in_transaction)
        error = answer.get("error")
        if error is not None:
            if "internal" in error:
                reason = f"служба не ответила на запрос: {error['internal']}"
                if any(words in error["internal"] for words in _UNKNOWN):
                    reason += ". Либо в имени опечатка, либо служба старше этой программы. Обновите контур: update-tools.py --apply"
                raise _refuse(reason, self._service.lead)
            if "rows" not in answer:         # отказ до первой строки
                raise _database_error(error)
        return answer

    def cursor(self) -> Cursor:
        self._check()
        return Cursor(self)

    def execute(self, sql: str, parameters=(), /) -> Cursor:
        return self.cursor().execute(sql, parameters)

    def executemany(self, sql: str, many, /) -> Cursor:
        return self.cursor().executemany(sql, many)

    def named(self, name: str, /, **values) -> Cursor:
        """Задать именованный запрос службы: назвать надо все его значения, необязательное — None. Имени служба не знает —
        NoService; значения не хватает или оно лишнее — sqlite3.ProgrammingError."""
        return self.cursor()._run({"op": "named", "name": name,
                                   "values": {k: _outgoing(v, f":{k}") for k, v in values.items()}})

    def mark(self, name: str, **values) -> dict:
        """Оставить служебную отметку: имя и значения — из перечня ReadSession.Marks службы, час ставит она же. Отметка пишется
        целиком или никак. Возврат: changed — сколько строк она изменила (0 — записывать было нечего или нельзя), results —
        ответы запросов SELECT внутри отметки. Базу держит другой писатель — sqlite3.OperationalError «database is locked»."""
        return self._ask({"op": "mark", "mark": name, "values": {k: _outgoing(v, f":{k}") for k, v in values.items()}})

    def commit(self) -> None:
        self._check()
        if self.in_transaction:
            self.execute("COMMIT")

    def rollback(self) -> None:
        self._check()
        if self.in_transaction:
            self.execute("ROLLBACK")

    def create_function(self, name, *_args, **_kwargs):
        raise sqlite3.NotSupportedError(f"функцию «{name}» завести нельзя: запрос исполняет служба. Готовая у неё — fold(текст)")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._service.alive():
            self._service.lead = self._lead
            self._service.ask({"op": "close", "conn": self._number})

    def __del__(self):
        if not getattr(self, "_closed", True):   # спрашивать службу из уборки нельзя: она может идти внутри другого вопроса
            self._service.left.append(self._number)

    def __enter__(self) -> Connection:
        return self

    def __exit__(self, kind, _value, _trace) -> bool:
        if kind is None:
            self.commit()
        else:
            self.rollback()
        return False


def connect(db, script_file, *, timeout: float = 5.0, quiet: bool = False, check: bool = False) -> Connection:
    """Открыть базу на чтение через службу.

    db          — путь к файлу базы (не «file:…»: только чтение здесь всегда);
    script_file — __file__ программы: от её места ищется служба, как у остальных клиентов;
    timeout     — сколько секунд ждать занятую базу, как у sqlite3.connect;
    quiet       — причину отказа не печатать: программа разбирает NoService сама;
    check       — программа — проверка: отказ начинается словами NOT_CHECKED.
    Базы нет — sqlite3.OperationalError «unable to open database file»; службы нет — NoService."""
    if str(db).startswith("file:"):
        raise ValueError(f"нужен путь к файлу базы, а не адрес «{db}»: соединение и так только на чтение")
    path = os.path.abspath(db)
    lead = "" if quiet else NOT_CHECKED if check else NOT_FOUND
    service = _service_for(script_file, lead)
    answer = service.ask({"op": "open", "db": path, "busy_ms": int(timeout * 1000)})
    if "error" in answer:
        if "internal" in answer["error"]:
            raise _refuse(f"служба не открыла базу {path}: {answer['error']['internal']}", lead)
        raise _database_error(answer["error"])
    return Connection(service, answer["conn"], path, lead)
