using System.Runtime.InteropServices;
using System.Text;

namespace GordiWall;

/// <summary>
/// Слой вызовов библиотеки SQLite, уже лежащей в системе (внешних пакетов у службы нет намеренно).
/// Windows — winsqlite3 из состава системы; Linux и macOS — системная libsqlite3.
/// </summary>
internal static class SqliteNative
{
    /// <summary>Условное имя для DllImport; настоящее имя подбирает <see cref="Resolve"/>.</summary>
    private const string Lib = "sqlite3native";

    /// <summary>Имена библиотеки по системам — по порядку попыток. Одно место: его же называет текст отказа.</summary>
    private static string[] CandidateNames =>
        OperatingSystem.IsWindows() ? ["winsqlite3"]
        : OperatingSystem.IsMacOS() ? ["libsqlite3.dylib"]
        : ["libsqlite3.so.0", "sqlite3"];

    // Статический конструктор выполняется ровно раз: SetDllImportResolver на одну сборку повторно вызывать нельзя.
    static SqliteNative()
    {
        NativeLibrary.SetDllImportResolver(typeof(SqliteNative).Assembly, Resolve);
    }

    private static IntPtr Resolve(string name, System.Reflection.Assembly asm, DllImportSearchPath? path)
    {
        if (name != Lib) return IntPtr.Zero;
        var tried = CandidateNames;
        foreach (var candidate in tried)
            if (NativeLibrary.TryLoad(candidate, out var handle)) return handle;
        throw new DllNotFoundException("библиотека SQLite не найдена; пробовали имена: " + string.Join(", ", tried));
    }

    /// <summary>Вызывается до первого обращения к базе: заставляет сработать статический конструктор и проверяет, что библиотека грузится.</summary>
    public static void Init() => _ = Version();

    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_open_v2(byte[] file, out IntPtr db, int flags, IntPtr vfs);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_close_v2(IntPtr db);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_prepare_v2(IntPtr db, byte[] sql, int n, out IntPtr stmt, IntPtr tail);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_step(IntPtr stmt);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_finalize(IntPtr stmt);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_text(IntPtr stmt, int i, byte[] s, int n, IntPtr destructor);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_int64(IntPtr stmt, int i, long v);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_null(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_column_text(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_column_bytes(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern long sqlite3_column_int64(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_column_type(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_column_count(IntPtr stmt);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_column_name(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_errmsg(IntPtr db);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_create_function_v2(IntPtr db, byte[] name, int nArg, int flags, IntPtr app, SqliteFunc? f, IntPtr s, IntPtr fin, IntPtr destroy);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_value_type(IntPtr val);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern long sqlite3_value_int64(IntPtr val);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_value_text(IntPtr val);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_value_bytes(IntPtr val);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern void sqlite3_result_text(IntPtr ctx, byte[] s, int n, IntPtr destructor);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern void sqlite3_result_int64(IntPtr ctx, long v);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern void sqlite3_result_error(IntPtr ctx, byte[] msg, int n);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_busy_timeout(IntPtr db, int ms);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_exec(IntPtr db, byte[] sql, IntPtr cb, IntPtr arg, out IntPtr err);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_libversion();
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_changes(IntPtr db);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern long sqlite3_last_insert_rowid(IntPtr db);

    /// <summary>Значение SQLITE_TRANSIENT: библиотека сама копирует переданные байты, не полагаясь на то, что они доживут.</summary>
    public static readonly IntPtr Transient = new(-1);

    // Строгий разбор UTF-8: недопустимые байты — исключение, а не молчаливая подстановка U+FFFD.
    // Подстановка сделала бы разный вывод у прежнего скрипта (он падает) и у службы (печатала бы мусор).
    public static readonly UTF8Encoding StrictUtf8 = new(false, true);

    /// <summary>Строка в байты UTF-8 с завершающим нулём (для путей и текста SQL). Непарная суррогатная половина — исключение.</summary>
    public static byte[] ZeroTerminated(string s)
    {
        var raw = StrictUtf8.GetBytes(s);
        var withZero = new byte[raw.Length + 1];
        raw.CopyTo(withZero, 0);
        return withZero;
    }

    /// <summary>Читает строгий UTF-8 из памяти библиотеки; длина берётся от неё же (в тексте могут быть нулевые байты).</summary>
    public static string ReadUtf8(IntPtr p, int len)
    {
        if (len == 0) return "";
        var buf = new byte[len];
        Marshal.Copy(p, buf, 0, len);
        return StrictUtf8.GetString(buf);
    }

    /// <summary>Строка с нулевым концом — для имён и сообщений об ошибке.</summary>
    public static string ReadZeroTerminated(IntPtr p) => p == IntPtr.Zero ? "" : Marshal.PtrToStringUTF8(p) ?? "";

    public static string Version() => ReadZeroTerminated(sqlite3_libversion());
}

/// <summary>Обратный вызов пользовательской функции SQL: (контекст, число аргументов, массив значений).</summary>
[UnmanagedFunctionPointer(CallingConvention.Cdecl)]
public delegate void SqliteFunc(IntPtr ctx, int argc, IntPtr argv);

/// <summary>Отказ библиотеки SQLite: код и её собственное сообщение.</summary>
public sealed class SqliteException : Exception
{
    public int Code { get; }

    /// <summary>
    /// Вместе с запросом пропала вся открытая транзакция: после тяжёлого сбоя (диск, память, место на диске) SQLite
    /// откатывает её сама. Такой отказ не глушат: следующая запись началась бы заново и сохранилась бы без прежней.
    /// </summary>
    public bool TransactionLost { get; }

    public SqliteException(int code, string message, bool transactionLost = false) : base(message)
    {
        Code = code;
        TransactionLost = transactionLost;
    }

    /// <summary>Причина в скобках — если она говорит больше, чем «файл не открылся»: база не на своём месте (SqliteDb.Open).</summary>
    public string InBrackets => Message == "unable to open database file" ? "" : $" ({Message})";
}

/// <summary>В поле лежит значение типа, который эта служба не читает (REAL или BLOB). Молча превращать в текст нельзя.</summary>
public sealed class SqliteUnsupportedTypeException : Exception
{
    public SqliteUnsupportedTypeException(string field, string typeName)
        : base($"тип не поддержан: поле «{field}» хранит {typeName}") { }
}

/// <summary>Строка результата: значения по порядку столбцов и доступ по имени. Значение — long, string или null.</summary>
internal sealed class SqliteRow
{
    private readonly string[] _names;
    private readonly object?[] _values;

    public SqliteRow(string[] names, object?[] values)
    {
        _names = names;
        _values = values;
    }

    public object? this[int index] => _values[index];

    public object? this[string name]
    {
        get
        {
            var i = Array.IndexOf(_names, name);
            if (i < 0) throw new KeyNotFoundException($"в строке нет поля «{name}»");
            return _values[i];
        }
    }
}

/// <summary>Открытая база. Делегаты функций хранятся здесь же: пока база жива, сборщик мусора их не заберёт,
/// а нативный код держит на них указатели.</summary>
internal sealed class SqliteDb : IDisposable
{
    private const int OpenReadOnlyFlag = 0x1, OpenReadWrite = 0x2, OpenCreate = 0x4;
    private const int FlagUtf8 = 0x1, FlagDeterministic = 0x800;
    /// <summary>SQLITE_INNOCUOUS (SQLite с 3.31): функция без побочных действий; без флага триггер, зовущий её, при
    /// trusted_schema=OFF получает отказ «unsafe use of …».</summary>
    private const int FlagInnocuous = 0x200000;
    private const int TypeInteger = 1, TypeFloat = 2, TypeText = 3, TypeBlob = 4, TypeNull = 5;
    private const int RowReady = 100, Done = 101;

    /// <summary>Срок ожидания занятой базы — 5000 мс, как у Python по умолчанию (timeout=5.0).</summary>
    public const int BusyTimeoutMs = 5000;

    private IntPtr _handle;
    private readonly List<SqliteFunc> _keepAlive = [];

    private SqliteDb(IntPtr handle) => _handle = handle;

    /// <summary>Указатель соединения библиотеки — для вызовов, которых у этого слоя нет (снятие копии базы в память,
    /// признак открытой транзакции: см. CardsCommon.cs). После Dispose равен нулю.</summary>
    internal IntPtr Handle => _handle;

    /// <summary>
    /// Имя функции, возвращающей 1. Её регистрируют все соединения пишущих команд службы; по ней триггеры таблиц под отказом
    /// узнают запись службы (тело триггера зовёт её с именем своей таблицы и отказывает, если ответ не 1).
    /// Соединение без функции получает «no such function». Это защита от СЛУЧАЙНОЙ записи, не от умысла. Имя — одной константой.
    /// </summary>
    public const string WritesOnlyFunctionName = "gordi_wall_writes_only";

    /// <summary>Открыть СУЩЕСТВУЮЩИЙ файл на чтение и запись. Создания нет: нет файла — отказ, а не пустая база.</summary>
    public static SqliteDb OpenExisting(string path) => Open(path, OpenReadWrite);

    /// <summary>Открыть СУЩЕСТВУЮЩИЙ файл только на чтение, со своим сроком ожидания занятой базы: чтение для программ (ReadSession).</summary>
    public static SqliteDb OpenReadOnly(string path, int busyMs) => Open(path, OpenReadOnlyFlag, busyMs);

    /// <summary>Открыть базу, а нет её — создать новый файл: sqlite3.connect(путь) у прежних скриптов.</summary>
    public static SqliteDb CreateNew(string path) => Open(path, OpenReadWrite | OpenCreate);

    /// <summary>Зарегистрировать <see cref="WritesOnlyFunctionName"/>: всегда 1, для любой таблицы. Два вида вызова: с именем
    /// таблицы — нынешние триггеры, без аргумента — триггеры прежнего набора (rules и owner_words). Помечена SQLITE_INNOCUOUS —
    /// флаг правдив, побочных действий у функции нет; только у неё одной.</summary>
    public void RegisterWritesOnlyFunction()
    {
        foreach (var argCount in new[] { 0, 1 })
            RegisterIntFunction(WritesOnlyFunctionName, () => 1, FlagUtf8 | FlagInnocuous, argCount);
    }

    /// <summary>Сколько строк изменил последний завершённый INSERT, UPDATE или DELETE (как cursor.rowcount у Python).</summary>
    public long Changes() => SqliteNative.sqlite3_changes(_handle);

    /// <summary>Номер строки последнего INSERT (как cursor.lastrowid у Python).</summary>
    public long LastInsertRowId() => SqliteNative.sqlite3_last_insert_rowid(_handle);

    /// <summary>База в памяти — для проверок самой библиотеки (версия, FTS5).</summary>
    public static SqliteDb OpenMemory() => OpenFile(":memory:", OpenReadWrite | OpenCreate, BusyTimeoutMs);

    // ОТКАЗ ЧТЕНИЯ МИМО СЛУЖБЫ (scripts/read-guard.py, по умолчанию выключен). Когда он включён, база лежит в wall/base/, а на её прежнем
    // месте — указатель: файл с этим числом в заголовке (application_id). То же число — в scripts/mezo_paths.py (READ_GUARD_ID).
    internal const long PointerId = 0x4D5A5244;
    internal const string MovedFolder = "wall/base/";
    private const int CannotOpen = 14;

    /// <summary>
    /// Открыть базу, где бы она ни лежала: программы и роли называют прежний путь, а куда она переехала, знает только этот метод.
    /// Указатель ли на прежнем месте, спрашивается у открытого соединения и каждый раз: отказ чтения включают и снимают при работающей
    /// службе, а прочитать файл отдельно нельзя — на Linux его закрытие сняло бы все замки процесса на нём.
    /// </summary>
    private static SqliteDb Open(string path, int flags, int busyMs = BusyTimeoutMs)
    {
        var moved = Moved(path);
        for (var last = false; ; last = true)
        {
            SqliteDb? here = null, there = null, chosen = null;
            var pointer = false;
            try
            {
                here = HasBytes(path) ? OpenFile(path, flags & ~OpenCreate, 0) : null;
                pointer = here?.IsPointer() == true;
                there = HasBytes(moved) ? OpenFile(moved, flags & ~OpenCreate, 0) : null;
                var nothing = there?.IsPointer() != false;   // на новом месте базы нет: ничего или ещё один указатель
                if (pointer != nothing)
                {
                    chosen = (pointer ? there : here) ?? OpenFile(path, flags, 0);   // нет никакого файла — причину назовёт сама SQLite
                    SqliteNative.sqlite3_busy_timeout(chosen._handle, busyMs);
                    return chosen;
                }
            }
            catch (SqliteException e) when (!last && e.Code == CannotOpen)
            {
                // файл был, а к открытию его уже перенесли: спросить ещё раз
            }
            finally
            {
                if (here != chosen) here?.Dispose();
                if (there != chosen) there?.Dispose();
            }
            if (last) throw new SqliteException(CannotOpen, Astray(path, moved, pointer, here is not null));
            Thread.Sleep(200);                           // между двумя переносами включения проходят миллисекунды
        }
    }

    /// <summary>Почему базу по этому адресу брать нельзя — те же слова, что у mezo_paths.astray: сличает их приёмка bite-read-guard.py.</summary>
    private static string Astray(string path, string moved, bool pointer, bool here)
    {
        string old = Path.GetFullPath(path).Replace('\\', '/'), now = Path.GetFullPath(moved).Replace('\\', '/');
        if (pointer) return $"в {old} только указатель, а самой базы {now} нет. Вернуть её из копии: положить копию в {now}";
        if (here)
            return $"баз две: на прежнем месте {old} и в {now}. Какая из них нужна, решает человек — другую убрать самому; " +
                "до этого ни одна не открывается";
        return $"база цела и лежит в {now}, а на прежнем месте её нет: включение отказа чтения ещё идёт или оборвалось. " +
            $"Довести до конца: python \"{old[..old.LastIndexOf('/')]}/scripts/read-guard.py\" --db \"{old}\"";
    }

    /// <summary>
    /// База лежит только на новом месте или её переносят прямо сейчас. Тело, которое само отвечает «базы нет», спрашивает и об этом:
    /// настоящую причину назовёт открытие.
    /// </summary>
    public static bool MovedAway(string path) => HasBytes(Moved(path));

    private static string Moved(string path) => path.Insert(path.LastIndexOfAny(['/', '\\']) + 1, MovedFolder);

    private static bool HasBytes(string path) => File.Exists(path) && new FileInfo(path) is { Exists: true, Length: > 0 };

    /// <summary>Не ответила (занята, испорчена) — не указатель: причину назовёт запрос самой команды.</summary>
    private bool IsPointer()
    {
        try
        {
            return Query("PRAGMA application_id")[0][0] is PointerId;
        }
        catch (SqliteException)
        {
            return false;
        }
    }

    private static SqliteDb OpenFile(string path, int flags, int busyMs)
    {
        SqliteNative.Init();
        var rc = SqliteNative.sqlite3_open_v2(SqliteNative.ZeroTerminated(path), out var handle, flags, IntPtr.Zero);
        if (rc != 0)
        {
            // Даже при отказе библиотека отдаёт дескриптор: сообщение берём из него и закрываем
            var message = handle == IntPtr.Zero ? "не хватило памяти" : SqliteNative.ReadZeroTerminated(SqliteNative.sqlite3_errmsg(handle));
            if (handle != IntPtr.Zero) SqliteNative.sqlite3_close_v2(handle);
            throw new SqliteException(rc, message);
        }
        var db = new SqliteDb(handle);
        var rcBusy = SqliteNative.sqlite3_busy_timeout(handle, busyMs);
        if (rcBusy != 0)
        {
            var error = db.Error(rcBusy);
            db.Dispose();
            throw error;
        }
        return db;
    }

    /// <summary>Открыта ли транзакция (спрашивается у самой библиотеки).</summary>
    internal bool InTransaction => CardsNative.sqlite3_get_autocommit(_handle) == 0;

    /// <summary>wasInside — была ли транзакция открыта до отказавшего запроса.</summary>
    private SqliteException Error(int rc, bool wasInside = false) =>
        new(rc, SqliteNative.ReadZeroTerminated(SqliteNative.sqlite3_errmsg(_handle)), wasInside && !InTransaction);

    public void Exec(string sql)
    {
        var inside = InTransaction;
        var rc = SqliteNative.sqlite3_exec(_handle, SqliteNative.ZeroTerminated(sql), IntPtr.Zero, IntPtr.Zero, out _);
        if (rc != 0) throw Error(rc, inside);
    }

    /// <summary>
    /// Функция <c>name(x)</c> с одним аргументом: текст → текст, детерминированная.
    /// NULL на входе даёт пустую строку (как <c>(text or "")</c> у прежней функции).
    /// Исключение внутри не уходит в нативный код — оно становится ошибкой запроса.
    /// </summary>
    public void RegisterTextFunction(string name, Func<string, string> body)
    {
        SqliteFunc callback = (ctx, argc, argv) =>
        {
            try
            {
                var value = Marshal.ReadIntPtr(argv);
                var type = SqliteNative.sqlite3_value_type(value);
                string input;
                switch (type)
                {
                    case TypeNull:
                        input = "";
                        break;
                    case TypeText:
                    {
                        // сначала text, потом bytes: так велит документация библиотеки
                        var p = SqliteNative.sqlite3_value_text(value);
                        input = SqliteNative.ReadUtf8(p, SqliteNative.sqlite3_value_bytes(value));
                        break;
                    }
                    // Целое 0 у Python — ложь, и «(0 or "")» даёт пустую строку; остальные числа у него падают
                    case TypeInteger when SqliteNative.sqlite3_value_int64(value) == 0:
                        input = "";
                        break;
                    default:
                        throw new InvalidOperationException($"функция {name}: на вход ждут текст, пришёл тип {type}");
                }
                var output = SqliteNative.ZeroTerminated(body(input));
                SqliteNative.sqlite3_result_text(ctx, output, output.Length - 1, SqliteNative.Transient);
            }
            catch (Exception e)
            {
                ReportError(ctx, e);
            }
        };
        Register(name, 1, FlagUtf8 | FlagDeterministic, callback);
    }

    /// <summary>Функция, возвращающая целое (результат берётся при каждом вызове); аргументов тело не видит.</summary>
    public void RegisterIntFunction(string name, Func<long> body, int flags = FlagUtf8, int argCount = 0)
    {
        SqliteFunc callback = (ctx, argc, argv) =>
        {
            try
            {
                SqliteNative.sqlite3_result_int64(ctx, body());
            }
            catch (Exception e)
            {
                ReportError(ctx, e);
            }
        };
        Register(name, argCount, flags, callback);
    }

    private void Register(string name, int argCount, int flags, SqliteFunc callback)
    {
        _keepAlive.Add(callback);
        var rc = SqliteNative.sqlite3_create_function_v2(_handle, SqliteNative.ZeroTerminated(name), argCount, flags,
            IntPtr.Zero, callback, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero);
        if (rc != 0) throw Error(rc);
    }

    private static void ReportError(IntPtr ctx, Exception e)
    {
        // Сообщение в ошибку запроса; сама ошибка не должна падать повторно — поэтому без строгой кодировки
        var message = Encoding.UTF8.GetBytes(e.Message);
        SqliteNative.sqlite3_result_error(ctx, message, message.Length);
    }

    /// <summary>Выполнить запрос и вернуть все строки. Параметры: null, string, int, long — привязываются по порядку.</summary>
    public List<SqliteRow> Query(string sql, params object?[] parameters)
    {
        var rc = SqliteNative.sqlite3_prepare_v2(_handle, SqliteNative.ZeroTerminated(sql), -1, out var stmt, IntPtr.Zero);
        if (rc != 0) throw Error(rc);
        try
        {
            for (var i = 0; i < parameters.Length; i++)
            {
                rc = parameters[i] switch
                {
                    null => SqliteNative.sqlite3_bind_null(stmt, i + 1),
                    string s => BindText(stmt, i + 1, s),
                    int n => SqliteNative.sqlite3_bind_int64(stmt, i + 1, n),
                    long l => SqliteNative.sqlite3_bind_int64(stmt, i + 1, l),
                    _ => throw new ArgumentException($"параметр {i + 1}: тип {parameters[i]!.GetType().Name} не привязывается"),
                };
                if (rc != 0) throw Error(rc);
            }

            var inside = InTransaction;
            var rows = new List<SqliteRow>();
            string[]? names = null;
            while (true)
            {
                rc = SqliteNative.sqlite3_step(stmt);
                if (rc == Done) break;
                if (rc != RowReady) throw Error(rc, inside);
                var count = SqliteNative.sqlite3_column_count(stmt);
                names ??= Enumerable.Range(0, count)
                    .Select(c => SqliteNative.ReadZeroTerminated(SqliteNative.sqlite3_column_name(stmt, c))).ToArray();
                var values = new object?[count];
                for (var c = 0; c < count; c++)
                    values[c] = ReadColumn(stmt, c, names[c]);
                rows.Add(new SqliteRow(names, values));
            }
            return rows;
        }
        finally
        {
            SqliteNative.sqlite3_finalize(stmt);
        }
    }

    private static int BindText(IntPtr stmt, int index, string s)
    {
        var bytes = SqliteNative.StrictUtf8.GetBytes(s);
        // Нулевая длина: пустой массив мог бы уйти как нулевой указатель, а это NULL, не пустая строка
        if (bytes.Length == 0) bytes = new byte[1];
        return SqliteNative.sqlite3_bind_text(stmt, index, bytes, s.Length == 0 ? 0 : bytes.Length, SqliteNative.Transient);
    }

    private static object? ReadColumn(IntPtr stmt, int column, string name)
    {
        // Тип определяется ДО любого чтения значения: чтение как текст преобразует тип на месте
        var type = SqliteNative.sqlite3_column_type(stmt, column);
        switch (type)
        {
            case TypeInteger: return SqliteNative.sqlite3_column_int64(stmt, column);
            case TypeNull: return null;
            case TypeText:
            {
                var p = SqliteNative.sqlite3_column_text(stmt, column);
                if (p == IntPtr.Zero) throw new SqliteException(7, $"поле «{name}»: библиотека не отдала текст");
                return SqliteNative.ReadUtf8(p, SqliteNative.sqlite3_column_bytes(stmt, column));
            }
            case TypeFloat: throw new SqliteUnsupportedTypeException(name, "REAL");
            case TypeBlob: throw new SqliteUnsupportedTypeException(name, "BLOB");
            default: throw new SqliteUnsupportedTypeException(name, $"значение неизвестного типа {type}");
        }
    }

    public void Dispose()
    {
        if (_handle == IntPtr.Zero) return;
        SqliteNative.sqlite3_close_v2(_handle);
        _handle = IntPtr.Zero;
    }
}
