using System.Runtime.InteropServices;
using System.Text;

namespace GordiWall;

/// <summary>Вызовы библиотеки SQLite, нужные только чтению строк для программ-клиентов (режим «read»).</summary>
internal static class ReadNative
{
    private const string Lib = "sqlite3native";

    // Имя библиотеки подбирает разборщик из SqliteNative: он один на сборку и ставится до первого обращения (SqliteNative.Init)
    [DllImport(Lib, EntryPoint = "sqlite3_prepare_v2", CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_prepare_v2_tail(IntPtr db, IntPtr sql, int n, out IntPtr stmt, out IntPtr tail);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_extended_errcode(IntPtr db);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_parameter_count(IntPtr stmt);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_bind_parameter_name(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_double(IntPtr stmt, int i, double v);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_blob(IntPtr stmt, int i, byte[] v, int n, IntPtr destructor);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern int sqlite3_bind_zeroblob(IntPtr stmt, int i, int n);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern double sqlite3_column_double(IntPtr stmt, int i);
    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern IntPtr sqlite3_column_blob(IntPtr stmt, int i);
}

/// <summary>Запрос отвергнут не базой, а правилами вызова: число значений, несколько запросов в одной строке. У Python это ProgrammingError.</summary>
internal sealed class ReadUsageException(string message) : Exception(message);

/// <summary>
/// Подготовленный запрос, строки которого берут по одной. В отличие от SqliteDb.Query не собирает ответ целиком и читает
/// все виды значений: целое, дробное, текст, двоичное, NULL.
/// </summary>
internal sealed class SqliteStatement : IDisposable
{
    private const int TypeInteger = 1, TypeFloat = 2, TypeText = 3, TypeBlob = 4, TypeNull = 5;
    private const int RowReady = 100, Done = 101;

    private readonly IntPtr _db;
    private IntPtr _stmt;

    /// <summary>Имена столбцов; пусто — запрос строк не отдаёт (BEGIN, COMMIT).</summary>
    public string[] Columns { get; }

    private SqliteStatement(IntPtr db, IntPtr stmt)
    {
        _db = db;
        _stmt = stmt;
        Columns = new string[SqliteNative.sqlite3_column_count(stmt)];
        for (var i = 0; i < Columns.Length; i++)
            Columns[i] = SqliteNative.ReadZeroTerminated(SqliteNative.sqlite3_column_name(stmt, i));
    }

    /// <summary>Подготовить один запрос. Пустой текст или одно пояснение — null; после запроса есть ещё один — отказ.</summary>
    public static SqliteStatement? Prepare(SqliteDb db, string sql)
    {
        if (sql.Contains('\0')) throw new ReadUsageException("the query contains a null character");
        var text = SqliteNative.ZeroTerminated(sql);
        var pin = GCHandle.Alloc(text, GCHandleType.Pinned);
        IntPtr stmt;
        int used;
        try
        {
            var start = pin.AddrOfPinnedObject();
            var rc = ReadNative.sqlite3_prepare_v2_tail(db.Handle, start, -1, out stmt, out var tail);
            if (rc != 0) throw Failure(db.Handle);
            used = (int)(tail.ToInt64() - start.ToInt64());
        }
        finally
        {
            pin.Free();
        }
        if (stmt == IntPtr.Zero) return null;
        if (HasMoreSql(text.AsSpan(used)))
        {
            SqliteNative.sqlite3_finalize(stmt);
            throw new ReadUsageException("You can only execute one statement at a time.");
        }
        return new SqliteStatement(db.Handle, stmt);
    }

    /// <summary>Осталось ли после первого запроса что-то, кроме пробелов и пояснений; вторая «;» — уже ещё один запрос, как у Python.</summary>
    private static bool HasMoreSql(ReadOnlySpan<byte> rest)
    {
        for (var i = 0; i < rest.Length; i++)
        {
            switch (rest[i])
            {
                case (byte)' ' or (byte)'\t' or (byte)'\n' or (byte)'\r' or (byte)'\f':
                    continue;
                case (byte)'-' when i + 1 < rest.Length && rest[i + 1] == (byte)'-':
                    while (i < rest.Length && rest[i] != (byte)'\n') i++;
                    continue;
                case (byte)'/' when i + 1 < rest.Length && rest[i + 1] == (byte)'*':
                {
                    var end = rest[(i + 2)..].IndexOf("*/"u8);
                    if (end < 0) return false;
                    i += end + 3;
                    continue;
                }
                case 0:
                    return false;
                default:
                    return true;
            }
        }
        return false;
    }

    public int ParameterCount => ReadNative.sqlite3_bind_parameter_count(_stmt);

    /// <summary>Имя значения вместе со знаком («:role»); безымянное — null.</summary>
    public string? ParameterName(int number)
    {
        var p = ReadNative.sqlite3_bind_parameter_name(_stmt, number);
        return p == IntPtr.Zero ? null : SqliteNative.ReadZeroTerminated(p);
    }

    /// <summary>Привязать значение: null, long, double, string или byte[]. Счёт с единицы.</summary>
    public void Bind(int number, object? value)
    {
        int rc;
        switch (value)
        {
            case null:
                rc = SqliteNative.sqlite3_bind_null(_stmt, number);
                break;
            case long l:
                rc = SqliteNative.sqlite3_bind_int64(_stmt, number, l);
                break;
            case double d:
                rc = ReadNative.sqlite3_bind_double(_stmt, number, d);
                break;
            case string s:
            {
                var bytes = SqliteNative.StrictUtf8.GetBytes(s);
                // Нулевая длина: пустой массив мог бы уйти как нулевой указатель, а это NULL, не пустая строка
                rc = SqliteNative.sqlite3_bind_text(_stmt, number, bytes.Length == 0 ? new byte[1] : bytes, bytes.Length, SqliteNative.Transient);
                break;
            }
            case byte[] b:
                rc = b.Length == 0
                    ? ReadNative.sqlite3_bind_zeroblob(_stmt, number, 0)
                    : ReadNative.sqlite3_bind_blob(_stmt, number, b, b.Length, SqliteNative.Transient);
                break;
            default:
                throw new ReadUsageException($"Error binding parameter {number}: type '{value.GetType().Name}' is not supported");
        }
        if (rc != 0) throw Failure(_db);
    }

    /// <summary>Перейти к следующей строке; false — строки кончились.</summary>
    public bool Step()
    {
        var rc = SqliteNative.sqlite3_step(_stmt);
        if (rc == RowReady) return true;
        if (rc == Done) return false;
        throw Failure(_db);
    }

    /// <summary>Значения текущей строки: long, double, string, byte[] или null.</summary>
    public object?[] Row()
    {
        var values = new object?[Columns.Length];
        for (var c = 0; c < values.Length; c++)
            values[c] = Value(c);
        return values;
    }

    private object? Value(int column)
    {
        // Вид значения спрашивают ДО чтения: чтение как текст преобразует значение на месте
        switch (SqliteNative.sqlite3_column_type(_stmt, column))
        {
            case TypeInteger: return SqliteNative.sqlite3_column_int64(_stmt, column);
            case TypeFloat: return ReadNative.sqlite3_column_double(_stmt, column);
            case TypeNull: return null;
            case TypeBlob:
            {
                var p = ReadNative.sqlite3_column_blob(_stmt, column);
                var bytes = new byte[SqliteNative.sqlite3_column_bytes(_stmt, column)];
                if (bytes.Length > 0) Marshal.Copy(p, bytes, 0, bytes.Length);
                return bytes;
            }
            case TypeText:
            {
                var p = SqliteNative.sqlite3_column_text(_stmt, column);
                if (p == IntPtr.Zero) throw new SqliteException(7, $"поле «{Columns[column]}»: библиотека не отдала текст");
                var length = SqliteNative.sqlite3_column_bytes(_stmt, column);
                try
                {
                    return SqliteNative.ReadUtf8(p, length);
                }
                catch (DecoderFallbackException)
                {
                    // Слова те же, что у Python, вместе с его показом байтов: каждый не из ASCII — знаком замены
                    var bytes = new byte[length];
                    Marshal.Copy(p, bytes, 0, length);
                    throw new SqliteException(1, $"Could not decode to UTF-8 column '{Columns[column]}' with text '{string.Concat(bytes.Select(b => b < 128 ? (char)b : '\uFFFD'))}'");
                }
            }
            case var other: throw new SqliteException(1, $"поле «{Columns[column]}»: вид значения {other} неизвестен");
        }
    }

    // Расширенный код: его же отдаёт Python в sqlite_errorcode; вид ошибки — в младших восьми битах
    private static SqliteException Failure(IntPtr db) =>
        new(ReadNative.sqlite3_extended_errcode(db), SqliteNative.ReadZeroTerminated(SqliteNative.sqlite3_errmsg(db)));

    public void Dispose()
    {
        if (_stmt == IntPtr.Zero) return;
        SqliteNative.sqlite3_finalize(_stmt);
        _stmt = IntPtr.Zero;
    }
}
