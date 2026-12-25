using System.Buffers;
using System.Globalization;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Режим «read»: программа-клиент (scripts/mezo_read.py) держит службу запущенной и спрашивает у неё строки базы.
/// Файл базы открывает служба, только на чтение; программа знает путь, но сама его не открывает.
///
/// РАЗГОВОР. По одному документу JSON в строке: строка вопроса на стандартный ввод — строка ответа на стандартный вывод,
/// строго по очереди. Ввод закрыт — служба выходит с кодом 0: программа кончилась или упала, процесс за ней не остаётся.
///   первая строка: {"protocol": 1, "program": "имя", "role": "РОЛЬ"} → {"protocol": 1, "sqlite": "версия"}; служба понимает
///   и прежние версии разговора: при обновлении она меняется первой, а программы — следом
///   {"op": "open", "db": "полный путь", "busy_ms": 5000}             → {"conn": 1}
///   {"op": "query", "conn": 1, "sql": "…", "params": […] или {…}}     → {"cols": [имена] или null, "rows": [[…]], "cursor": 7 или null, "tx": false}
///   {"op": "more", "cursor": 7}                                       → {"rows": [[…]], "cursor": 7 или null, "tx": false}
///   {"op": "close", "conn": 1}                                        → {"closed": 1}
/// В любом вопросе могут стоять "free": [номера] — недочитанные ответы и "leave": [номера] — соединения, которые программе
/// больше не нужны.
/// Ответ отдаётся порциями: «cursor» с номером значит, что строки есть ещё; null — ответ отдан весь.
/// Ошибка — поле "error" (вместе со строками, успевшими прийти до неё): {"code": код SQLite, "text": её слова} ·
/// {"usage": слова} — вызов составлен неверно · {"internal": слова} — отказала сама служба.
///
/// ЗНАЧЕНИЯ. Целое — число, текст — строка, NULL — null, дробное — {"r": "0.1"}, двоичное — {"b": "base64"}. Дробное идёт
/// строкой намеренно: «1.0» числом JSON неотличимо от целого 1, а программы на Python их различают.
/// </summary>
internal static class ReadSession
{
    public const int ProtocolVersion = 1;

    /// <summary>Порция ответа: не больше стольких строк и стольких знаков (одна строка длиннее предела идёт порцией сама по себе).</summary>
    private const int BatchRows = 500, BatchChars = 1_000_000;

    private static readonly JsonWriterOptions JsonOut = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping, SkipValidation = true };

    public static int Run(Stream stdin, Stream stdout)
    {
        using var input = new StreamReader(stdin, SqliteNative.StrictUtf8, detectEncodingFromByteOrderMarks: false, 1 << 16);
        using var session = new Session(stdout);
        if (input.ReadLine() is not { } hello) return 0;
        if (!session.Greet(hello)) return Bodies.BadRequestCode;
        while (input.ReadLine() is { } line)
            session.Answer(line);
        return 0;
    }

    private sealed class Session(Stream stdout) : IDisposable
    {
        private readonly ArrayBufferWriter<byte> _buffer = new(1 << 16);
        private readonly Dictionary<long, SqliteDb> _connections = [];
        private readonly Dictionary<long, (long Conn, SqliteStatement Statement)> _cursors = [];
        private long _lastNumber;

        /// <summary>Первая строка: программа не новее службы — true. Иначе она спросит то, чего служба не знает: дальше говорить не о чем.</summary>
        public bool Greet(string line)
        {
            var ok = false;
            Reply(w =>
            {
                using var doc = JsonDocument.Parse(line);
                var asked = doc.RootElement.GetProperty("protocol").GetInt32();
                ok = asked <= ProtocolVersion;
                w.WriteNumber("protocol", ProtocolVersion);
                if (ok) w.WriteString("sqlite", SqliteNative.Version());
                else WriteError(w, "internal", $"программа говорит по версии {asked}, служба — по версии {ProtocolVersion}: служба старше этой программы");
            });
            return ok;
        }

        public void Answer(string line) => Reply(w =>
        {
            using var doc = JsonDocument.Parse(line);
            var q = doc.RootElement;
            if (q.TryGetProperty("free", out var free))
                foreach (var number in free.EnumerateArray())
                    Free(number.GetInt64());
            if (q.TryGetProperty("leave", out var leave))
                foreach (var number in leave.EnumerateArray())
                    Close(number.GetInt64());
            switch (q.GetProperty("op").GetString())
            {
                case "open":
                    Open(w, q);
                    break;
                case "query":
                    Query(w, q);
                    break;
                case "more":
                {
                    var cursor = q.GetProperty("cursor").GetInt64();
                    if (!_cursors.TryGetValue(cursor, out var held)) throw new InvalidOperationException($"ответа с номером {cursor} служба не держит");
                    Batch(w, held.Conn, held.Statement, cursor);
                    break;
                }
                case "close":
                {
                    var conn = q.GetProperty("conn").GetInt64();
                    Close(conn);
                    w.WriteNumber("closed", conn);
                    break;
                }
                case var other:
                    throw new InvalidOperationException($"вопрос «{other}» службе неизвестен");
            }
        });

        /// <summary>Собрать один документ ответа и отдать его строкой. Исключение внутри становится полем «error» того же документа.</summary>
        private void Reply(Action<Utf8JsonWriter> body)
        {
            _buffer.Clear();
            using (var w = new Utf8JsonWriter(_buffer, JsonOut))
            {
                w.WriteStartObject();
                try
                {
                    body(w);
                }
                catch (SqliteException e)
                {
                    WriteError(w, e);
                }
                catch (ReadUsageException e)
                {
                    WriteError(w, "usage", e.Message);
                }
                catch (Exception e)
                {
                    WriteError(w, "internal", $"{e.GetType().Name}: {e.Message}");
                }
                w.WriteEndObject();
            }
            stdout.Write(_buffer.WrittenSpan);
            stdout.WriteByte((byte)'\n');
            stdout.Flush();
        }

        private static void WriteError(Utf8JsonWriter w, SqliteException e)
        {
            w.WriteStartObject("error");
            w.WriteNumber("code", e.Code);
            w.WriteString("text", e.Message);
            w.WriteEndObject();
        }

        private static void WriteError(Utf8JsonWriter w, string kind, string text)
        {
            w.WriteStartObject("error");
            w.WriteString(kind, text);
            w.WriteEndObject();
        }

        private void Open(Utf8JsonWriter w, JsonElement q)
        {
            var db = SqliteDb.OpenReadOnly(q.GetProperty("db").GetString()!, q.GetProperty("busy_ms").GetInt32());
            db.RegisterTextFunction(CaseFold.SqlName, CaseFold.Apply);
            _connections[++_lastNumber] = db;
            w.WriteNumber("conn", _lastNumber);
        }

        private void Query(Utf8JsonWriter w, JsonElement q)
        {
            var conn = q.GetProperty("conn").GetInt64();
            if (!_connections.TryGetValue(conn, out var db)) throw new InvalidOperationException($"соединения с номером {conn} служба не держит");
            var statement = SqliteStatement.Prepare(db, q.GetProperty("sql").GetString()!);
            if (statement is null)
            {
                w.WriteNull("cols");
                WriteNoRows(w, db);
                return;
            }
            var held = false;
            try
            {
                Bind(statement, q.GetProperty("params"));
                if (statement.Columns.Length == 0)
                {
                    while (statement.Step()) { }
                    w.WriteNull("cols");
                    WriteNoRows(w, db);
                    return;
                }
                w.WriteStartArray("cols");
                foreach (var name in statement.Columns) w.WriteStringValue(name);
                w.WriteEndArray();
                var cursor = ++_lastNumber;
                _cursors[cursor] = (conn, statement);
                held = true;
                Batch(w, conn, statement, cursor);
            }
            finally
            {
                if (!held) statement.Dispose();
            }
        }

        private static void WriteNoRows(Utf8JsonWriter w, SqliteDb db)
        {
            w.WriteStartArray("rows");
            w.WriteEndArray();
            w.WriteNull("cursor");
            w.WriteBoolean("tx", db.InTransaction);
        }

        /// <summary>Порция строк. Ответ кончился или отказал — запрос освобождается сразу: недочитанный держит снимок базы.</summary>
        private void Batch(Utf8JsonWriter w, long conn, SqliteStatement statement, long cursor)
        {
            var more = false;
            SqliteException? failure = null;
            w.WriteStartArray("rows");
            try
            {
                long rows = 0, chars = 0;
                while (statement.Step())
                {
                    var row = statement.Row();
                    w.WriteStartArray();
                    foreach (var value in row) chars += WriteValue(w, value);
                    w.WriteEndArray();
                    if (++rows < BatchRows && chars < BatchChars) continue;
                    more = true;
                    break;
                }
            }
            catch (SqliteException e)
            {
                failure = e;       // строки до отказа уже в ответе: программа получит их, а потом отказ
            }
            w.WriteEndArray();
            if (!more) Free(cursor);
            if (more) w.WriteNumber("cursor", cursor);
            else w.WriteNull("cursor");
            w.WriteBoolean("tx", _connections[conn].InTransaction);
            if (failure is not null) WriteError(w, failure);
        }

        /// <summary>Записать значение; возврат — сколько знаков оно занимает (для предела порции).</summary>
        private static long WriteValue(Utf8JsonWriter w, object? value)
        {
            switch (value)
            {
                case null:
                    w.WriteNullValue();
                    return 4;
                case long l:
                    w.WriteNumberValue(l);
                    return 8;
                case string s:
                    w.WriteStringValue(s);
                    return s.Length;
                case double d:
                    w.WriteStartObject();
                    w.WriteString("r", d.ToString("R", CultureInfo.InvariantCulture));
                    w.WriteEndObject();
                    return 24;
                case byte[] b:
                    w.WriteStartObject();
                    w.WriteBase64String("b", b);
                    w.WriteEndObject();
                    return b.Length * 4L / 3;
                default:
                    throw new InvalidOperationException($"значение вида {value.GetType().Name} в ответ не пишется");
            }
        }

        /// <summary>Привязать значения: список — по порядку, словарь — по именам. Слова отказов — те же, что у Python.</summary>
        private static void Bind(SqliteStatement statement, JsonElement given)
        {
            var need = statement.ParameterCount;
            if (given.ValueKind == JsonValueKind.Array)
            {
                var count = given.GetArrayLength();
                if (count != need)
                    throw new ReadUsageException($"Incorrect number of bindings supplied. The current statement uses {need}, and there are {count} supplied.");
                var i = 0;
                foreach (var v in given.EnumerateArray()) statement.Bind(++i, Value(v));
                return;
            }
            for (var i = 1; i <= need; i++)
            {
                var name = statement.ParameterName(i)
                           ?? throw new ReadUsageException($"Binding {i} has no name, but you supplied a dictionary (which has only names).");
                if (!given.TryGetProperty(name[1..], out var v))
                    throw new ReadUsageException($"You did not supply a value for binding parameter {name}.");
                statement.Bind(i, Value(v));
            }
        }

        private static object? Value(JsonElement v) => v.ValueKind switch
        {
            JsonValueKind.Null => null,
            JsonValueKind.String => v.GetString(),
            JsonValueKind.Number => v.GetInt64(),
            JsonValueKind.Object when v.TryGetProperty("r", out var r) => double.Parse(r.GetString()!, NumberStyles.Float, CultureInfo.InvariantCulture),
            JsonValueKind.Object when v.TryGetProperty("b", out var b) => b.GetBytesFromBase64(),
            _ => throw new InvalidOperationException($"значение вида {v.ValueKind} служба не понимает"),
        };

        private void Free(long cursor)
        {
            if (_cursors.Remove(cursor, out var held)) held.Statement.Dispose();
        }

        private void Close(long conn)
        {
            foreach (var cursor in _cursors.Where(c => c.Value.Conn == conn).Select(c => c.Key).ToList()) Free(cursor);
            if (_connections.Remove(conn, out var db)) db.Dispose();
        }

        public void Dispose()
        {
            foreach (var conn in _connections.Keys.ToList()) Close(conn);
        }
    }
}
