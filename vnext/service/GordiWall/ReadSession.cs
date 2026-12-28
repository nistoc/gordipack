using System.Buffers;
using System.Globalization;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Режим «read»: программа-клиент (scripts/mezo_read.py) держит службу запущенной и спрашивает у неё строки базы.
/// Файл базы открывает служба, только на чтение; программа знает путь, но сама его не открывает. Пишет режим одно — отметки
/// из перечня Marks: служебные строки программ (подсказка показана, объявление о правке взято, замер снят). Текст запросов
/// лежит здесь, программа передаёт только значения. Память, ленту, правила, карточки, права и слова владельца отметки не
/// пишут: у них свои тела службы. Снять запросом копию базы (VACUUM INTO) или завести временную таблицу тоже нельзя: см. NoWrites.
///
/// РАЗГОВОР. По одному документу JSON в строке: строка вопроса на стандартный ввод — строка ответа на стандартный вывод,
/// строго по очереди. Ввод закрыт — служба выходит с кодом 0: программа кончилась или упала, процесс за ней не остаётся.
///   первая строка: {"protocol": 1, "program": "имя", "role": "РОЛЬ"} → {"protocol": 1, "sqlite": "версия"}; служба понимает
///   и прежние версии разговора: при обновлении она меняется первой, а программы — следом
///   {"op": "open", "db": "полный путь", "busy_ms": 5000}             → {"conn": 1}
///   {"op": "query", "conn": 1, "sql": "…", "params": […] или {…}}     → {"cols": [имена] или null, "rows": [[…]], "cursor": 7 или null, "tx": false}
///   {"op": "named", "conn": 1, "name": "memory-section", "values": {…}} → то же, что у query; тексты запросов — ReadQueries.cs
///   {"op": "more", "cursor": 7}                                       → {"rows": [[…]], "cursor": 7 или null, "tx": false}
///   {"op": "mark", "conn": 1, "mark": "hint", "values": {…}}         → {"marked": "hint", "changed": 1, "results": []}
///   {"op": "close", "conn": 1}                                        → {"closed": 1}
/// В любом вопросе могут стоять "free": [номера] — недочитанные ответы и "leave": [номера] — соединения, которые программе
/// больше не нужны.
/// Ответ отдаётся порциями: «cursor» с номером значит, что строки есть ещё; null — ответ отдан весь.
/// Отметка пишется целиком или никак. «changed» — сколько строк она изменила: 0 — записывать было нечего или нельзя (инструмент
/// занят, отметка уже стоит). «results» — ответы запросов SELECT внутри отметки, по списку строк на запрос.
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

    /// <summary>Запрос отметки. When — вопрос перед ним: ответ без строк — запрос пропускается.</summary>
    private sealed record Step(string Sql, string? When = null);

    /// <summary>Чужие живые объявления о правке, в которых названо хоть одно из имён :names (список JSON). Имена в объявлении
    /// разделены пробелами и запятыми — так же их режет lease.py.</summary>
    private const string BusyTools = """
        SELECT * FROM (
            SELECT id, role, tools, reason, taken_at, until_utc,
                   (SELECT group_concat(n.value, ', ') FROM json_each(:names) n
                    WHERE instr(' ' || replace(replace(replace(replace(tools, ',', ' '), char(9), ' '), char(10), ' '), char(13), ' ') || ' ',
                                ' ' || n.value || ' ') > 0) AS shared
            FROM tool_leases
            WHERE released_at IS NULL
              AND until_utc > datetime('now')
              AND upper(trim(role)) <> :role
            ORDER BY id)
        WHERE shared IS NOT NULL
        """;

    /// <summary>Таблицы счёта нового может ещё не быть, а у старой — столбца отметки моста. Столбец заводится на ходу только
    /// там, где журнала схемы нет: в контуре его добавляет шаг 20260822-sync-backoff-bridge-mtime.py и сам себя записывает.</summary>
    private static readonly Step[] BackoffTable =
    [
        new("""
            CREATE TABLE IF NOT EXISTS sync_backoff (role TEXT PRIMARY KEY, sleep_sec INTEGER NOT NULL,
                quiet_streak INTEGER NOT NULL DEFAULT 0, last_seen_id INTEGER NOT NULL DEFAULT 0, updated_at TEXT, last_bridge_mtime REAL)
            """),
        new("ALTER TABLE sync_backoff ADD COLUMN last_bridge_mtime REAL",
            When: "SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM pragma_table_info('sync_backoff') WHERE name = 'last_bridge_mtime') "
                + "AND NOT EXISTS (SELECT 1 FROM sqlite_master WHERE name = 'schema_migrations')"),
    ];

    /// <summary>Номер записи разговора в адресах ролей добавлен позже самих адресов: старая база работает без него.</summary>
    private const string HasTranscript = "SELECT 1 FROM pragma_table_info('role_sessions') WHERE name = 'transcript_id'",
                         NoTranscript = $"SELECT 1 WHERE NOT EXISTS ({HasTranscript})";

    /// <summary>Служебные отметки: имя → запросы, они идут одной транзакцией. Другой записи у режима нет.</summary>
    private static readonly Dictionary<string, Step[]> Marks = new()
    {
        // общая подсказка показана роли целиком (mezo_hints.py)
        ["hint"] = [new("INSERT OR REPLACE INTO hint_seen (role, hint_key, content_hash, shown_at) "
                      + "VALUES (:role, :key, :hash, strftime('%Y-%m-%dT%H:%M:%S', 'now'))")],
        // роли отказано чужим объявлением о правке, она ждёт инструмент (lease.py); первый отказ ценнее следующих: он несёт час
        ["lease-wait"] = [new("INSERT INTO tool_lease_waits (lease_id, role, tool) SELECT :lease, :role, :tool WHERE NOT EXISTS "
                            + "(SELECT 1 FROM tool_lease_waits WHERE lease_id = :lease AND tool = :tool AND role IS :role)")],
        // объявление о правке взято (lease.py): занятость судится в той же транзакции, что и запись. Ответы — своя строка и чужие
        // объявления на те же имена; своей строки нет — отказано
        ["lease-take"] =
        [
            new($"INSERT INTO tool_leases (role, tools, reason, until_utc) SELECT :role, :tools, :reason, datetime('now', :term) "
              + $"WHERE :alongside IS NOT NULL OR NOT EXISTS ({BusyTools})"),
            new("SELECT id, until_utc FROM tool_leases WHERE id = last_insert_rowid()"),
            new(BusyTools),
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT :role, 'lease_take', :tools, :note WHERE changes() > 0"),
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT :role, 'lease_take_alongside', "
              + "(SELECT max(id) FROM tool_leases), 'рядом с чужими: ' || who || ' · причина: ' || :alongside FROM (SELECT "
              + $"group_concat('#' || id || ' ' || role || ' (общее: ' || shared || ')', '; ') AS who FROM ({BusyTools})) "
              + "WHERE who IS NOT NULL AND :alongside IS NOT NULL"),
        ],
        // объявление снято своей ролью (lease.py)
        ["lease-release"] =
        [
            new("UPDATE tool_leases SET released_at = datetime('now'), note = :note "
              + "WHERE id = :lease AND released_at IS NULL AND upper(role) = :role"),
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT :role, 'lease_release', :lease, "
              + "coalesce(nullif(:note, ''), 'без пометки') WHERE changes() > 0"),
        ],
        // счёт нового и сон до следующей сверки (sync_backoff.py). Отметка моста пуста — мост не прочитан, прежняя остаётся
        ["backoff"] =
        [
            .. BackoffTable,
            new("INSERT INTO sync_backoff (role, sleep_sec, quiet_streak, last_seen_id, last_bridge_mtime, updated_at) "
              + "VALUES (:role, :sleep, :streak, :seen, :bridge, datetime('now')) ON CONFLICT(role) DO UPDATE SET "
              + "sleep_sec = excluded.sleep_sec, quiet_streak = excluded.quiet_streak, last_seen_id = excluded.last_seen_id, "
              + "last_bridge_mtime = coalesce(excluded.last_bridge_mtime, last_bridge_mtime), updated_at = excluded.updated_at"),
        ],
        // то же без сна: лента прочитана, записанный сон не меняется
        ["backoff-news"] =
        [
            .. BackoffTable,
            new("INSERT INTO sync_backoff (role, sleep_sec, quiet_streak, last_seen_id, last_bridge_mtime, updated_at) "
              + "VALUES (:role, :sleep, 0, :seen, :bridge, datetime('now')) ON CONFLICT(role) DO UPDATE SET "
              + "last_seen_id = excluded.last_seen_id, "
              + "last_bridge_mtime = coalesce(excluded.last_bridge_mtime, last_bridge_mtime), updated_at = excluded.updated_at"),
        ],
        ["backoff-reset"] =
        [
            .. BackoffTable,
            new("UPDATE sync_backoff SET sleep_sec = :sleep, quiet_streak = 0, updated_at = datetime('now') WHERE role = :role"),
        ],
        // роль пересоздана (rebirth-mark.py); вторая отметка за час не ставится. Ответ — час отметки
        ["rebirth"] =
        [
            new("INSERT INTO role_rebirths (role, at, source, noted_by) SELECT :role, datetime('now'), 'rebirth-mark', :role WHERE NOT EXISTS "
              + "(SELECT 1 FROM role_rebirths WHERE role = :role AND at >= datetime('now', '-1 hour'))"),
            new("SELECT at FROM role_rebirths WHERE id = last_insert_rowid()"),
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT role, 'rebirth', 'role_rebirths.' || role, "
              + "'пересоздание отмечено ' || at || ' UTC самой ролью' FROM role_rebirths WHERE id = last_insert_rowid()"),
        ],
        // фаза перехода md → база (md-phase.py). Ответ — номер строки журнала правок
        ["md-phase"] =
        [
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (:actor, 'md_phase_set', 'meta.md_phase', "
              + "coalesce((SELECT value FROM meta WHERE key = 'md_phase'), '—') || ' → ' || :value)"),
            new("SELECT last_insert_rowid()"),
            new("INSERT INTO meta (key, value) VALUES ('md_phase', :value) ON CONFLICT(key) DO UPDATE SET value = excluded.value"),
        ],
        ["md-phase-clear"] =
        [
            new("INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT :actor, 'md_phase_clear', 'meta.md_phase', "
              + "value || ' → —' FROM meta WHERE key = 'md_phase'"),
            new("SELECT last_insert_rowid()"),
            new("DELETE FROM meta WHERE key = 'md_phase'"),
        ],
        // адрес чата роли (signal-templates.py): прежняя строка уходит в историю той же транзакцией
        ["session-address"] =
        [
            new("INSERT INTO role_sessions_history (role, address, session_id, noted_at, noted_by, source, note, transcript_id, superseded_by) "
              + "SELECT role, address, session_id, noted_at, noted_by, source, note, transcript_id, :actor FROM role_sessions WHERE role = :role",
                When: HasTranscript),
            new("INSERT INTO role_sessions_history (role, address, session_id, noted_at, noted_by, source, note, superseded_by) "
              + "SELECT role, address, session_id, noted_at, noted_by, source, note, :actor FROM role_sessions WHERE role = :role",
                When: NoTranscript),
            new("INSERT INTO role_sessions (role, address, session_id, noted_at, noted_by, source) "
              + "VALUES (:role, :address, :session, datetime('now'), :actor, :source) ON CONFLICT(role) DO UPDATE SET address = excluded.address, "
              + "session_id = excluded.session_id, noted_at = excluded.noted_at, noted_by = excluded.noted_by, source = excluded.source"),
            new("UPDATE role_sessions SET transcript_id = :transcript WHERE role = :role", When: HasTranscript),
        ],
        // снимок счётчиков (stats.py)
        ["stats"] =
        [
            new("CREATE TABLE IF NOT EXISTS stats_log (id INTEGER PRIMARY KEY AUTOINCREMENT, "
              + "captured_at TEXT NOT NULL DEFAULT (datetime('now')), snapshot_json TEXT NOT NULL)"),
            new("INSERT INTO stats_log (snapshot_json) VALUES (:snapshot)"),
        ],
        // память роли проверена экзаменом (memory-exam.py): итог — документом JSON, его читает запрос memory-exam
        ["memory-exam"] = [new("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                             + "VALUES (:role, 'memory_exam', 'phoenix.' || :role, :result)")],
        // с каким текстом пакета правила сверены и от каких контур отказался (rules-from-pack.py): каждой — свой ключ meta
        ["pack-base"] = [new("INSERT INTO meta (key, value) VALUES ('pack_rules_base', :value) ON CONFLICT(key) DO UPDATE SET value = excluded.value")],
        ["pack-skip"] = [new("INSERT INTO meta (key, value) VALUES ('pack_rules_skipped', :value) ON CONFLICT(key) DO UPDATE SET value = excluded.value")],
    };

    /// <summary>
    /// Открытия «только на чтение» мало: оно запрещает менять саму базу, а «VACUUM INTO 'файл'» пишет её целиком рядом.
    /// query_only отвечает на это тем же отказом, что и на запись. Ставится перед каждым вопросом, а не один раз при
    /// открытии: иначе его снимал бы вопрос «PRAGMA query_only=OFF».
    /// </summary>
    private const string NoWrites = "PRAGMA query_only=ON";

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
        private readonly Dictionary<long, string> _paths = [];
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
                    Query(w, q, q.GetProperty("sql").GetString()!, q.GetProperty("params"));
                    break;
                case "named":
                {
                    var name = q.GetProperty("name").GetString()!;
                    if (!ReadQueries.Texts.TryGetValue(name, out var sql)) throw new InvalidOperationException($"запроса «{name}» служба не знает");
                    Query(w, q, sql, q.GetProperty("values"), name);
                    break;
                }
                case "more":
                {
                    var cursor = q.GetProperty("cursor").GetInt64();
                    if (!_cursors.TryGetValue(cursor, out var held)) throw new InvalidOperationException($"ответа с номером {cursor} служба не держит");
                    Batch(w, held.Conn, held.Statement, cursor);
                    break;
                }
                case "mark":
                    Mark(w, q);
                    break;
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
            _paths[_lastNumber] = q.GetProperty("db").GetString()!;
            w.WriteNumber("conn", _lastNumber);
        }

        /// <summary>Записать отметку отдельным коротким соединением: соединение чтения писать не может и не должно. Отказал один
        /// запрос — соединение закрывается с открытой транзакцией, и SQLite откатывает всю отметку.</summary>
        private void Mark(Utf8JsonWriter w, JsonElement q)
        {
            var name = q.GetProperty("mark").GetString()!;
            if (!Marks.TryGetValue(name, out var steps)) throw new InvalidOperationException($"отметки «{name}» служба не знает");
            if (!_paths.TryGetValue(q.GetProperty("conn").GetInt64(), out var path)) throw new InvalidOperationException("соединения с таким номером служба не держит");
            var results = new List<List<object?[]>>();
            using var db = SqliteDb.OpenExisting(path);
            db.Exec("BEGIN IMMEDIATE");
            foreach (var step in steps)
            {
                if (step.When is not null && db.Query(step.When).Count == 0) continue;
                using var statement = SqliteStatement.Prepare(db, step.Sql)!;
                Bind(statement, q.GetProperty("values"));
                var rows = new List<object?[]>();
                while (statement.Step()) rows.Add(statement.Row());
                if (statement.Columns.Length > 0) results.Add(rows);
            }
            var changed = (long)db.Query("SELECT total_changes()")[0][0]!;
            db.Exec("COMMIT");
            w.WriteString("marked", name);
            w.WriteNumber("changed", changed);
            w.WriteStartArray("results");
            foreach (var rows in results)
            {
                w.WriteStartArray();
                foreach (var row in rows) WriteRow(w, row);
                w.WriteEndArray();
            }
            w.WriteEndArray();
        }

        /// <summary>Исполнить запрос; named — имя, если запрос именованный: у него и лишнее значение — отказ.</summary>
        private void Query(Utf8JsonWriter w, JsonElement q, string sql, JsonElement given, string? named = null)
        {
            var conn = q.GetProperty("conn").GetInt64();
            if (!_connections.TryGetValue(conn, out var db)) throw new InvalidOperationException($"соединения с номером {conn} служба не держит");
            db.Exec(NoWrites);
            var statement = SqliteStatement.Prepare(db, sql);
            if (statement is null)
            {
                w.WriteNull("cols");
                WriteNoRows(w, db);
                return;
            }
            var held = false;
            try
            {
                Bind(statement, given);
                if (named is not null) RefuseExtra(statement, given, named);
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
                    chars += WriteRow(w, statement.Row());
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

        /// <summary>Записать строку ответа; возврат — сколько знаков она занимает (для предела порции).</summary>
        private static long WriteRow(Utf8JsonWriter w, object?[] row)
        {
            long chars = 0;
            w.WriteStartArray();
            foreach (var value in row) chars += WriteValue(w, value);
            w.WriteEndArray();
            return chars;
        }

        /// <summary>Записать значение; возврат — сколько знаков оно занимает.</summary>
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

        /// <summary>Значение, которого в именованном запросе нет, — ошибка программы: молча пропустить его значило бы отдать ответ без отбора.</summary>
        private static void RefuseExtra(SqliteStatement statement, JsonElement given, string query)
        {
            var known = Enumerable.Range(1, statement.ParameterCount).Select(i => statement.ParameterName(i)![1..]).ToHashSet();
            foreach (var value in given.EnumerateObject())
                if (!known.Contains(value.Name))
                    throw new ReadUsageException($"запрос «{query}» не принимает значения «{value.Name}»");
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
            _paths.Remove(conn);
            if (_connections.Remove(conn, out var db)) db.Dispose();
        }

        public void Dispose()
        {
            foreach (var conn in _connections.Keys.ToList()) Close(conn);
        }
    }
}
