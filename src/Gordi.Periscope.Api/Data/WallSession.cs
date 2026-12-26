using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace Gordi.Periscope.Api.Data;

/// <summary>
/// Чтение не состоялось. Code — первичный код SQLite, если отказала база; null — отказала сама служба или её нет.
/// Отказ службы не вправе выглядеть как «строк нет»: для просмотрщика это была бы ложь о содержимом базы.
/// </summary>
public sealed class WallException(string message, int? code = null) : Exception(message)
{
    public int? Code { get; } = code & 0xFF;
}

/// <summary>
/// Соединение с базой ЧЕРЕЗ СЛУЖБУ контура: процесс «gordi-wall read», которому задают вопросы. Файл базы открывает
/// служба, только на чтение; Перископ знает путь, но открыть файл ему нечем. Разговор — по строке JSON на вопрос и на
/// ответ — описан в шапке vnext/service/GordiWall/ReadSession.cs; клиент для программ на Python — scripts/mezo_read.py.
///
/// Один процесс на одно соединение и только до Dispose: живое читающее соединение мешает пишущим усекать журнал WAL.
/// Процесс кончается при любом исходе: Dispose закрывает его ввод, отмена запроса останавливает его сразу, а если упал
/// сам Перископ, ввод закроет система.
///
/// Имена методов здесь и ниже — как у обычных классов чтения .NET, и только те, которыми пользуются запросы.
/// </summary>
public sealed class WallConnection : IDisposable
{
    private const int ProtocolVersion = 1;       // версия разговора: ReadSession.ProtocolVersion
    private const int BusyMs = 3000;             // сколько служба ждёт базу, занятую пишущим
    private static readonly TimeSpan StopWait = TimeSpan.FromSeconds(5);
    private static readonly UTF8Encoding Utf8 = new(encoderShouldEmitUTF8Identifier: false);
    private static readonly JsonSerializerOptions Json = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    private readonly Process _process;
    private readonly Task<string> _errors;       // читается с самого начала: полный поток ошибок остановил бы службу
    private readonly CancellationToken _cancel;
    private readonly CancellationTokenRegistration _stopOnCancel;
    private readonly List<long> _dropped = [];   // недочитанные ответы: номера уходят службе со следующим вопросом
    private long _number;

    private WallConnection(string exe, CancellationToken cancel)
    {
        try
        {
            _process = Process.Start(new ProcessStartInfo(exe, ["read"])
            {
                RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
                StandardInputEncoding = Utf8, StandardOutputEncoding = Utf8, StandardErrorEncoding = Utf8,
                CreateNoWindow = true
            })!;
        }
        catch (Win32Exception e)
        {
            throw new WallException($"служба чтения {exe} не запустилась: {e.Message}");
        }
        _errors = _process.StandardError.ReadToEndAsync(CancellationToken.None);
        _cancel = cancel;
        _stopOnCancel = cancel.Register(_process.Kill);
    }

    public static WallConnection Open(string exe, string dbPath, CancellationToken cancel = default)
    {
        var connection = new WallConnection(exe, cancel);
        try
        {
            connection.Ask(new() { ["protocol"] = ProtocolVersion, ["program"] = "gordi-periscope", ["role"] = "" },
                $"служба {exe} не умеет читать базу для Перископа: она старше его. Обнови контур: update-tools.py --apply").Dispose();
            using var opened = connection.Ask(new() { ["op"] = "open", ["db"] = dbPath, ["busy_ms"] = BusyMs });
            connection._number = opened.RootElement.GetProperty("conn").GetInt64();
            return connection;
        }
        catch
        {
            connection.Dispose();
            throw;
        }
    }

    public WallCommand CreateCommand() => new(this);

    internal JsonDocument Query(string sql, Dictionary<string, object?> values) =>
        Ask(new() { ["op"] = "query", ["conn"] = _number, ["sql"] = sql, ["params"] = values });

    internal JsonDocument More(long cursor) => Ask(new() { ["op"] = "more", ["cursor"] = cursor });

    internal void Drop(long cursor) => _dropped.Add(cursor);

    /// <summary>Задать вопрос и дождаться ответа; silence — что сказать, если ответа нет.</summary>
    private JsonDocument Ask(Dictionary<string, object?> question, string silence = "служба чтения замолчала посреди ответа")
    {
        if (_dropped.Count > 0)
        {
            question["free"] = _dropped.ToArray();
            _dropped.Clear();
        }
        JsonDocument? answer = null;
        try
        {
            _process.StandardInput.Write(JsonSerializer.Serialize(question, Json) + "\n");
            _process.StandardInput.Flush();
            if (_process.StandardOutput.ReadLine() is { } line) answer = JsonDocument.Parse(line);
        }
        catch (Exception e) when (e is IOException or JsonException)
        {
            // служба закрыла ввод или ответила не по договору: ответа нет, причина — ниже
        }
        if (answer is null)
        {
            _cancel.ThrowIfCancellationRequested();
            var said = Stop();
            throw new WallException(said.Length == 0 ? silence : $"{silence} (служба: {said})");
        }
        // отказ после части строк отдаёт читатель, когда строки кончатся
        if (answer.RootElement.TryGetProperty("error", out var error) && !answer.RootElement.TryGetProperty("rows", out _))
            throw Refusal(error);
        return answer;
    }

    internal static WallException Refusal(JsonElement error) =>
        error.TryGetProperty("code", out var code)
            ? new WallException($"база не прочиталась: {error.GetProperty("text").GetString()} (код SQLite {code.GetInt32()})", code.GetInt32())
            : new WallException($"служба чтения отказала: {error.EnumerateObject().First().Value.GetString()}");

    /// <summary>Закрыть ввод и дождаться выхода; не вышла в срок — остановить. Возврат — первая строка её потока ошибок.</summary>
    private string Stop()
    {
        try
        {
            _process.StandardInput.Close();
        }
        catch (IOException)
        {
            // службы уже нет: недописанный вопрос отдать некому
        }
        if (!_process.WaitForExit(StopWait))
        {
            _process.Kill();
            _process.WaitForExit();
        }
        return _errors.GetAwaiter().GetResult().Split('\n').Select(line => line.Trim()).FirstOrDefault(line => line.Length > 0) ?? "";
    }

    public void Dispose()
    {
        _stopOnCancel.Dispose();
        Stop();
        _process.Dispose();
    }
}

/// <summary>Один запрос со значениями.</summary>
public sealed class WallCommand(WallConnection connection) : IDisposable
{
    public string CommandText { get; set; } = "";

    public WallParameters Parameters { get; } = new();

    public WallReader ExecuteReader() => new(connection, connection.Query(CommandText, Parameters.Values));

    /// <summary>Первое значение первой строки; строк нет — null, значение NULL — DBNull.</summary>
    public object? ExecuteScalar()
    {
        using var reader = ExecuteReader();
        return reader.Read() ? reader.GetValue(0) : null;
    }

    /// <summary>Держать запросу нечего: недочитанный ответ отпускает читатель. Метод — ради «using» у запросов.</summary>
    public void Dispose()
    {
    }
}

/// <summary>Значения запроса по именам. Служба ждёт имя без знака: у «@id» и «$id» это «id».</summary>
public sealed class WallParameters
{
    internal Dictionary<string, object?> Values { get; } = [];

    public void AddWithValue(string name, object? value) => Values[name[1..]] = value;
}

/// <summary>Строки ответа по одной. Служба отдаёт их порциями; следующую порцию просит Read.</summary>
public sealed class WallReader : IDisposable
{
    private readonly WallConnection _connection;
    private readonly string[] _names;
    private JsonDocument _batch;
    private JsonElement.ArrayEnumerator _rows;
    private long? _more;                         // номер недочитанного ответа у службы
    private object?[] _row = [];

    internal WallReader(WallConnection connection, JsonDocument answer)
    {
        _connection = connection;
        var names = answer.RootElement.GetProperty("cols");
        _names = names.ValueKind == JsonValueKind.Null ? [] : names.EnumerateArray().Select(name => name.GetString()!).ToArray();
        _batch = answer;
        Take();
    }

    private void Take()
    {
        _rows = _batch.RootElement.GetProperty("rows").EnumerateArray();
        var cursor = _batch.RootElement.GetProperty("cursor");
        _more = cursor.ValueKind == JsonValueKind.Null ? null : cursor.GetInt64();
    }

    public int FieldCount => _names.Length;

    public string GetName(int i) => _names[i];

    public bool Read()
    {
        while (!_rows.MoveNext())
        {
            if (_batch.RootElement.TryGetProperty("error", out var error)) throw WallConnection.Refusal(error);
            if (_more is not { } cursor) return false;
            var next = _connection.More(cursor);
            _batch.Dispose();
            _batch = next;
            Take();
        }
        _row = _rows.Current.EnumerateArray().Select(Value).ToArray();
        return true;
    }

    public bool IsDBNull(int i) => _row[i] is null;

    public object GetValue(int i) => _row[i] ?? DBNull.Value;

    public string GetString(int i) => Convert.ToString(Present(i), CultureInfo.InvariantCulture)!;

    public long GetInt64(int i) => Convert.ToInt64(Present(i), CultureInfo.InvariantCulture);

    private object Present(int i) => _row[i] ?? throw new InvalidOperationException($"в столбце «{_names[i]}» пусто (NULL)");

    /// <summary>Дробное и двоичное служба присылает документами {"r": "0.1"} и {"b": "base64"}, остальное — как есть.</summary>
    private static object? Value(JsonElement value) => value.ValueKind switch
    {
        JsonValueKind.Null => null,
        JsonValueKind.Number => value.GetInt64(),
        JsonValueKind.Object when value.TryGetProperty("r", out var real) => double.Parse(real.GetString()!, CultureInfo.InvariantCulture),
        JsonValueKind.Object => value.GetProperty("b").GetBytesFromBase64(),
        _ => value.GetString()
    };

    public void Dispose()
    {
        if (_more is { } cursor) _connection.Drop(cursor);
        _more = null;
        _batch.Dispose();
    }
}
