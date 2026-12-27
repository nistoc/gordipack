using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// sys.exit(код) и sys.exit(текст) у инструментов карточек: прерывает команду, не трогая уже напечатанное.
/// Бросают общие куски (CardsCommon, RefsCheck); тело ловит его в Run и возвращает <see cref="Code"/>.
/// </summary>
internal sealed class CardsExit(int code, string? check = null) : Exception
{
    public int Code { get; } = code;

    /// <summary>Имена проверок записи, которые отказали (WriteChecks); null — отказало само тело.</summary>
    public string? Check { get; } = check;
}

/// <summary>
/// Вызовы библиотеки SQLite, которых нет у слоя Sqlite.cs: признак открытой транзакции и снятие копии базы.
/// Условное имя библиотеки то же, что у SqliteNative: настоящее подбирает её разборщик, общий на всю сборку
/// (он уже зарегистрирован к первому открытию базы).
/// </summary>
internal static class CardsNative
{
    private const string Lib = "sqlite3native";

    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_get_autocommit(IntPtr db);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_backup_init(IntPtr dest, byte[] destName, IntPtr source, byte[] sourceName);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_backup_step(IntPtr backup, int pages);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_backup_finish(IntPtr backup);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_sleep(int ms);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_errmsg(IntPtr db);
}

/// <summary>
/// Соединение с базой по правилам модуля sqlite3 у Python (каким его держали backlog.py и track.py):
/// перед INSERT, UPDATE, DELETE и REPLACE вне транзакции сам открывает её («BEGIN»), commit() её закрывает,
/// закрытие без commit() откатывает несохранённое. В холостом прогоне (--dry-run) база — копия в памяти,
/// commit() ничего не делает, а закрытие откатывает и печатает строку завершения в поток ошибок.
/// </summary>
internal sealed class CardsConn : IDisposable
{
    private readonly BodyOutput? _io;
    private bool _closed;

    internal CardsConn(SqliteDb db, BodyOutput? io, bool dry)
    {
        Db = db;
        _io = io;
        Dry = dry;
    }

    /// <summary>База слоя Sqlite.cs — для запросов на чтение напрямую (Db.Query) и для общих функций.</summary>
    public SqliteDb Db { get; }

    /// <summary>Холостой прогон: работа идёт с копией в памяти, файл базы не меняется.</summary>
    public bool Dry { get; }

    // Соединение карточек годится везде, где ждут SqliteDb: CardsCommon.ActivePoolTracks(conn) и подобные
    public static implicit operator SqliteDb(CardsConn conn) => conn.Db;

    /// <summary>conn.in_transaction: открыта ли транзакция (спрашивается у самой библиотеки).</summary>
    public bool InTransaction => Db.InTransaction;

    /// <summary>conn.execute(sql, параметры): все строки ответа; перед изменяющим запросом вне транзакции — «BEGIN».</summary>
    public List<SqliteRow> Execute(string sql, params object?[] parameters)
    {
        if (IsDml(sql) && !InTransaction) Db.Exec("BEGIN ");
        return Db.Query(sql, parameters);
    }

    /// <summary>conn.execute(sql, параметры).fetchone(): первая строка ответа или null.</summary>
    public SqliteRow? One(string sql, params object?[] parameters)
    {
        var rows = Execute(sql, parameters);
        return rows.Count > 0 ? rows[0] : null;
    }

    /// <summary>conn.commit(): сохранить открытую транзакцию. В холостом прогоне — ничего (транзакция остаётся открытой).</summary>
    public void Commit()
    {
        if (Dry) return;
        if (InTransaction) Db.Exec("COMMIT");
    }

    /// <summary>conn.rollback(): откатить открытую транзакцию, если она есть.</summary>
    public void Rollback()
    {
        if (InTransaction) Db.Exec("ROLLBACK");
    }

    /// <summary>
    /// Точка возврата внутри открытой транзакции. Вне её SAVEPOINT начал бы свою транзакцию, а RELEASE сохранил бы её:
    /// часть записи пережила бы отказ от целого. Поэтому без транзакции — сбой.
    /// </summary>
    public void Savepoint(string name)
    {
        if (!InTransaction && !MemoryWriteBody.BiteBroken("write-goes-on"))
            throw new InvalidOperationException("транзакция записи оборвалась, точку возврата ставить не в чем");
        Db.Exec($"SAVEPOINT {name}");
    }

    /// <summary>Оставить сделанное после точки возврата; сохранит его фиксация всей транзакции.</summary>
    public void Release(string name) => Db.Exec($"RELEASE {name}");

    /// <summary>Отменить сделанное после точки возврата. Транзакции уже нет — отменять нечего: её откатила сама SQLite.</summary>
    public void RollbackTo(string name)
    {
        if (!InTransaction) return;
        Db.Exec($"ROLLBACK TO {name}");
        Db.Exec($"RELEASE {name}");
    }

    /// <summary>cursor.lastrowid: номер строки последнего INSERT этого соединения.</summary>
    public long LastRowId => Db.LastInsertRowId();

    /// <summary>cursor.rowcount: сколько строк изменил последний INSERT, UPDATE или DELETE.</summary>
    public long RowCount => Db.Changes();

    /// <summary>
    /// Закрыть соединение (conn.close() и выход процесса у скрипта): несохранённое откатывается.
    /// В холостом прогоне сначала откат и строка завершения в поток ошибок — её у скрипта печатал обработчик выхода,
    /// то есть после всего остального, включая текст отказа sys.exit.
    /// </summary>
    public void Dispose()
    {
        if (_closed) return;
        _closed = true;
        if (Dry)
        {
            try { Rollback(); } catch (SqliteException) { }
            _io?.PrintErr(CardsCommon.DryFinish);
        }
        Db.Dispose();
    }

    /// <summary>
    /// Изменяющий ли запрос — как это решает модуль sqlite3 у Python: пропускает пробелы и комментарии в начале
    /// и сравнивает первое слово с insert, update, delete, replace без учёта регистра.
    /// </summary>
    internal static bool IsDml(string sql)
    {
        var pos = 0;
        while (pos < sql.Length)
        {
            var c = sql[pos];
            if (c is ' ' or '\t' or '\f' or '\n' or '\r') { pos++; continue; }
            if (c == '-' && pos + 1 < sql.Length && sql[pos + 1] == '-')
            {
                pos += 2;
                while (pos < sql.Length && sql[pos] != '\n') pos++;
                if (pos >= sql.Length) return false;
                continue;
            }
            if (c == '/' && pos + 1 < sql.Length && sql[pos + 1] == '*')
            {
                pos += 2;
                while (pos < sql.Length && !(sql[pos] == '*' && pos + 1 < sql.Length && sql[pos + 1] == '/')) pos++;
                if (pos >= sql.Length) return false;
                pos += 2;
                continue;
            }
            break;
        }
        if (pos >= sql.Length) return false;
        return StartsWithWord(sql, pos, "insert") || StartsWithWord(sql, pos, "update")
            || StartsWithWord(sql, pos, "delete") || StartsWithWord(sql, pos, "replace");
    }

    private static bool StartsWithWord(string sql, int pos, string word) =>
        string.Compare(sql, pos, word, 0, word.Length, StringComparison.OrdinalIgnoreCase) == 0;
}

/// <summary>
/// Общие куски инструментов карточек — перенос с Python (scripts/backlog.py и scripts/dryrun.py): перечни состояний,
/// порядок «карточки набора первыми», живые и просроченные объявления о работе, запись события карточки,
/// чтение текста из аргумента или файла, открытие базы вместе с холостым прогоном. Тексты — дословно прежние.
/// </summary>
internal static class CardsCommon
{
    /// <summary>STATUSES: все состояния карточки, в порядке скрипта.</summary>
    public static readonly string[] Statuses =
        ["open", "in_progress", "blocked", "awaiting_word", "in_review", "done", "failed", "dropped", "frozen"];

    /// <summary>OPEN_STATUSES: состояния, в которых карточка считается открытой.</summary>
    public static readonly string[] OpenStatuses = ["open", "in_progress", "blocked", "awaiting_word", "in_review"];

    /// <summary>PRIORITY_ORDER: срочность → место в порядке; ключи в порядке словаря скрипта.</summary>
    public static readonly IReadOnlyDictionary<string, int> PriorityOrder = new Dictionary<string, int>
    {
        ["critical"] = 0, ["high"] = 1, ["normal"] = 2, ["low"] = 3,
    };

    /// <summary>PRIORITY_ORDER.get(срочность, 9): место срочности в порядке; неизвестная и пустая — 9.</summary>
    public static int PriorityRank(object? priority) =>
        priority is string name && PriorityOrder.TryGetValue(name, out var rank) ? rank : 9;

    /// <summary>dryrun.BANNER: первая строка холостого прогона (в поток ошибок).</summary>
    public const string DryBanner = "⟨ХОЛОСТОЙ ПРОГОН⟩ база НЕ изменится: инструмент работает с копией в памяти, "
                                    + "живой файл открыт только на чтение.";

    /// <summary>Строка завершения холостого прогона (в поток ошибок, последней).</summary>
    public const string DryFinish = "⟨ХОЛОСТОЙ ПРОГОН ЗАВЕРШЁН⟩ НИЧЕГО НЕ ЗАПИСАНО. Номера и метки выше — то, что "
                                    + "получилось бы; ссылаться на них нельзя.";

    /// <summary>dryrun.BUSY_SECONDS: сколько секунд холостой прогон ждёт занятую базу при снятии копии.</summary>
    public const int DryBusySeconds = 10;

    // Коды ответа библиотеки при снятии копии
    private const int SqliteOk = 0, SqliteBusy = 5, SqliteLocked = 6, SqliteDone = 101;

    // ───────────── выход и ошибки базы ─────────────

    /// <summary>sys.exit(текст): текст в поток ошибок, код 1. Зовётся как «throw CardsCommon.Die(io, текст)».</summary>
    public static CardsExit Die(BodyOutput io, string text)
    {
        io.PrintErr(text);
        return new CardsExit(1);
    }

    /// <summary>
    /// Попадает ли отказ библиотеки под «except sqlite3.OperationalError» у Python: коды ERROR, PERM, ABORT, BUSY, LOCKED,
    /// READONLY, INTERRUPT, IOERR, FULL, CANTOPEN, PROTOCOL, EMPTY, SCHEMA (нет таблицы, база занята, только чтение и т.п.).
    /// Отказ, унёсший открытую транзакцию, сюда не входит: по этому признаку отказ глушат и пишут дальше.
    /// </summary>
    public static bool IsOperationalError(SqliteException e) =>
        (MemoryWriteBody.BiteBroken("disk-failure-swallowed") || MemoryWriteBody.BiteBroken("write-goes-on")
         || !e.TransactionLost) && (e.Code & 0xff) is 1 or 3 or 4 or 5 or 6 or 8 or 9 or 10 or 13 or 14 or 15 or 16 or 17;

    // ───────────── набор задач (пул) и направление ─────────────

    /// <summary>
    /// active_pool_tracks: имена наборов задач со status='active'. Таблицы tracks нет (или иной отказ вида
    /// OperationalError) — пустое множество, не падение.
    /// </summary>
    public static HashSet<string> ActivePoolTracks(SqliteDb conn)
    {
        var pools = new HashSet<string>(StringComparer.Ordinal);
        List<SqliteRow> rows;
        try
        {
            rows = conn.Query("SELECT track_id FROM tracks WHERE status='active'");
        }
        catch (SqliteException e) when (IsOperationalError(e))
        {
            return pools;
        }
        foreach (var row in rows)
            pools.Add(row[0] as string ?? throw new InvalidOperationException("в tracks.track_id лежит не текст: множество имён наборов не собрать"));
        return pools;
    }

    /// <summary>direction_focus: имя ЕДИНСТВЕННОГО активного набора задач; при нуле или нескольких — null.</summary>
    public static string? DirectionFocus(SqliteDb conn)
    {
        var pools = ActivePoolTracks(conn);
        return pools.Count == 1 ? pools.First() : null;
    }

    /// <summary>offpool_share: взятия карточек за 3 суток → (вне направления, всего). Считается при каждом вызове.</summary>
    public static (long Outside, long Total) OffpoolShare(SqliteDb conn, string direction)
    {
        var row = conn.Query(
            "SELECT COUNT(*), SUM(CASE WHEN COALESCE(b.parent_track,'') <> ? THEN 1 ELSE 0 END) "
            + "FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id "
            + "WHERE e.event_type='claim' AND e.at > datetime('now','-3 day')",
            direction)[0];
        return (row[1] as long? ?? 0, row[0] as long? ?? 0);
    }

    /// <summary>
    /// pool_sort_key: ключ порядка «карточки набора первыми, внутри — срочность, затем номер» для одной карточки.
    /// У скрипта ключ брал из кортежа поля [-1] (parent_track), [4] (priority) и [0] (id); здесь они названы явно.
    /// Сортировать устойчиво, как list.sort у Python: rows.OrderBy(r => CardsCommon.PoolSortKey(pools, …)).ToList().
    /// </summary>
    public static (int OutOfPool, int Priority, long Id) PoolSortKey(HashSet<string> pools, object? parentTrack, object? priority, long id) =>
        (pools.Count > 0 && parentTrack is string track && pools.Contains(track) ? 0 : 1, PriorityRank(priority), id);

    // Тело объявления о работе: «до ГГГГ-ММ-ДД ЧЧ:ММ:СС UTC · что делаю» (re.match — только с начала, точка не берёт «\n»)
    private static readonly Regex ClaimBody = new(@"\Aдо (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC · (.*)", RegexOptions.CultureInvariant);

    /// <summary>
    /// live_and_overdue: живые и ПРОСРОЧЕННЫЕ объявления о работе по карточкам (в порядке card_ids).
    /// Живое — срок ещё не вышел; просроченное — срок вышел, карточка не закрыта, объявление не снято и после срока
    /// от роли на карточке ни одного события. Возвращает (живые[(номер, роль, до, что)], просроченные[(…, часов)]).
    /// Роль — значение поля actor_role как есть (текст; печатать через PyText.Show). Часов — null, если срок не дата.
    /// </summary>
    public static (List<(long Id, object? Actor, string Until, string Note)> Alive,
        List<(long Id, object? Actor, string Until, string Note, long? Hours)> Overdue) LiveAndOverdue(SqliteDb conn, IEnumerable<long> cardIds)
    {
        var alive = new List<(long, object?, string, string)>();
        var overdue = new List<(long, object?, string, string, long?)>();
        var now = conn.Query("SELECT datetime('now')")[0][0] as string ?? throw new InvalidOperationException("datetime('now') не вернула текст");
        foreach (var bid in cardIds)
        {
            var events = conn.Query(
                "SELECT actor_role, event_type, body_md FROM backlog_events "
                + "WHERE backlog_id=? AND event_type IN ('claim','claim_release') "
                + "ORDER BY id DESC LIMIT 1", bid);
            if (events.Count == 0 || events[0][1] as string == "claim_release") continue;
            var actor = events[0][0];
            var body = events[0][2];
            // body or "": пустое и NULL — пустая строка; непустое не-текст у скрипта — TypeError
            var bodyText = !PyText.Truthy(body) ? "" : body as string ?? throw new InvalidOperationException("тело события карточки — не текст: у скрипта здесь TypeError");
            var m = ClaimBody.Match(bodyText);
            if (!m.Success) continue;
            var until = m.Groups[1].Value;
            var note = m.Groups[2].Value;
            var statusRows = conn.Query("SELECT status FROM backlog WHERE id=?", bid);
            if (statusRows.Count == 0) throw new InvalidOperationException($"карточки #{bid} нет, а объявление о работе по ней есть: у скрипта здесь TypeError");
            if (statusRows[0][0] is "done" or "failed" or "dropped") continue;
            if (PyText.CompareCodePoints(until, now) >= 0)
            {
                alive.Add((bid, actor, until, note));
            }
            else
            {
                var later = conn.Query("SELECT 1 FROM backlog_events WHERE backlog_id=? AND actor_role=? AND at>?", bid, actor, until);
                if (later.Count == 0)
                {
                    var hours = conn.Query("SELECT CAST((julianday('now')-julianday(?))*24 AS INTEGER)", until)[0][0] as long?;
                    overdue.Add((bid, actor, until, note, hours));
                }
            }
        }
        return (alive, overdue);
    }

    /// <summary>pool_open_ids: номера открытых карточек названных наборов задач — всех ролей. Пустое множество — пустой список.</summary>
    public static List<long> PoolOpenIds(SqliteDb conn, IReadOnlyCollection<string> pools)
    {
        if (pools.Count == 0) return [];
        var ph = string.Join(",", Enumerable.Repeat("?", pools.Count));
        var st = string.Join(",", Enumerable.Repeat("?", OpenStatuses.Length));
        var parameters = pools.Cast<object?>().Concat(OpenStatuses).ToArray();
        return conn.Query($"SELECT id FROM backlog WHERE parent_track IN ({ph}) AND status IN ({st})", parameters)
            .Select(r => (long)r[0]!).ToList();
    }

    // ───────────── текст и событие ─────────────

    /// <summary>
    /// Path(путь).read_text(encoding="utf-8"): строгий UTF-8, метка порядка байтов остаётся знаком, «\r\n» и «\r» → «\n».
    /// Нет файла или он не читается — исключение (у скрипта трассировка), тело отвечает кодом 70.
    /// </summary>
    public static string ReadText(string path)
    {
        var text = SqliteNative.StrictUtf8.GetString(File.ReadAllBytes(path));
        return text.Replace("\r\n", "\n").Replace('\r', '\n');
    }

    /// <summary>_text(строка, файл): назван файл (непустой путь) — его текст, иначе строка, а без неё — пустая строка.</summary>
    public static string Text(string? inline, string? fileArg) =>
        !string.IsNullOrEmpty(fileArg) ? ReadText(fileArg) : inline ?? "";

    /// <summary>
    /// _event: дописать событие карточки (роль — в верхнем регистре). Транзакцию открывает сам запрос, сохраняет — conn.Commit()
    /// вызывающего, как у скрипта.
    /// </summary>
    public static void Event(CardsConn conn, long bid, string actor, string etype, string? body = "", string? frm = null, string? to = null)
    {
        conn.Execute(
            "INSERT INTO backlog_events (backlog_id, actor_role, event_type, from_status, to_status, body_md) "
            + "VALUES (?,?,?,?,?,?)", bid, PyText.Upper(actor), etype, frm, to, body);
    }

    // ───────────── открытие базы и холостой прогон ─────────────

    /// <summary>
    /// _conn(db, dry) вместе с dryrun.connect: нет файла — «ERR: БД не найдена: …» в поток ошибок и выход с кодом 1.
    /// Обычный вызов открывает файл на чтение и запись; холостой (dry) печатает первую строку холостого прогона,
    /// снимает копию базы в память и работает с ней. writes=true регистрирует функцию, по которой триггеры отказа
    /// узнают запись службы (пишущие команды). Путь db — как его печатал скрипт: str(Path) от resolve_db.
    /// Закрывать через using: в холостом прогоне закрытие печатает строку завершения.
    /// </summary>
    public static CardsConn Conn(BodyOutput io, string db, bool dry, bool writes)
    {
        if (!File.Exists(db) && !Directory.Exists(db))
        {
            io.PrintErr($"ERR: БД не найдена: {db}");
            throw new CardsExit(1);
        }
        if (dry) io.PrintErr(DryBanner);
        var opened = dry ? ConnectDry(io, db) : SqliteDb.OpenExisting(db);
        try
        {
            if (writes) opened.RegisterWritesOnlyFunction();
            opened.Exec("PRAGMA busy_timeout=5000");
        }
        catch
        {
            opened.Dispose();
            throw;
        }
        return new CardsConn(opened, io, dry);
    }

    /// <summary>
    /// dryrun._connect_dry: файл открывается только на чтение и копируется целиком в базу в памяти средством самой
    /// библиотеки. Занятая база дольше <see cref="DryBusySeconds"/> секунд — отказ словами и код 1 (строки завершения нет).
    /// </summary>
    private static SqliteDb ConnectDry(BodyOutput io, string db)
    {
        var copy = SqliteDb.OpenMemory();
        try
        {
            if (!File.Exists(db) && !Directory.Exists(db))
            {
                io.PrintErr($"⟨ХОЛОСТОЙ ПРОГОН⟩ файла базы нет ({db}) — работаю на ПУСТОЙ копии " + "в памяти, живой файл НЕ создаю.");
                return copy;
            }
            // path.as_posix(): на Windows обратные косые становятся прямыми
            var posix = OperatingSystem.IsWindows() ? db.Replace('\\', '/') : db;
            using var source = SqliteDb.OpenUri($"file:{posix}?mode=ro");
            var main = SqliteNative.ZeroTerminated("main");
            var backup = CardsNative.sqlite3_backup_init(copy.Handle, main, source.Handle, main);
            if (backup == IntPtr.Zero)
                throw new SqliteException(1, SqliteNative.ReadZeroTerminated(CardsNative.sqlite3_errmsg(copy.Handle)));
            var started = Stopwatch.StartNew();
            int rc;
            do
            {
                rc = CardsNative.sqlite3_backup_step(backup, -1);
                // у скрипта этот предел считал обратный вызов после каждого шага копирования
                if (started.Elapsed.TotalSeconds > DryBusySeconds)
                {
                    CardsNative.sqlite3_backup_finish(backup);
                    throw Die(io, $"⟨ХОЛОСТОЙ ПРОГОН⟩ база занята другим пишущим дольше {DryBusySeconds} с — "
                                  + "копию снять не удалось; живая база не тронута.");
                }
                if (rc is SqliteBusy or SqliteLocked) CardsNative.sqlite3_sleep(250);
            } while (rc is SqliteOk or SqliteBusy or SqliteLocked);
            var finished = CardsNative.sqlite3_backup_finish(backup);
            if (rc != SqliteDone)
                throw new SqliteException(finished != 0 ? finished : rc, SqliteNative.ReadZeroTerminated(CardsNative.sqlite3_errmsg(copy.Handle)));
            return copy;
        }
        catch
        {
            copy.Dispose();
            throw;
        }
    }
}
