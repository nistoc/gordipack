using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Режим «body»: служба сама исполняет тело инструмента, написанное на C#.
/// Запрос — файл JSON; вывод тела идёт прямо в потоки процесса, код выхода процесса равен коду тела.
/// Свои коды службы для ошибок, которых у прежнего скрипта нет: 64 — неизвестное тело или негодный запрос,
/// 70 — внутренняя ошибка (исключение, неподдержанный тип поля).
/// </summary>
internal static class Bodies
{
    public const int BadRequestCode = 64, InternalErrorCode = 70;

    // Тела по именам: одно место для разбора и для отказа «такого тела нет»
    private static readonly Dictionary<string, Func<JsonElement, BodyOutput, int>> Registry = new()
    {
        ["owner-word"] = OwnerWordBody.Run,
        ["fold"] = FoldBody,
        ["sqlite-info"] = SqliteInfoBody,
    };

    public static int Run(string name, string? requestPath)
    {
        var io = new BodyOutput();
        int code;
        try
        {
            if (!Registry.TryGetValue(name, out var body))
                throw new BodyRequestException($"тела с таким именем нет; есть: {string.Join(", ", Registry.Keys.Order(StringComparer.Ordinal))}");
            if (requestPath is null) throw new BodyRequestException("не указан файл запроса: --request <файл.json>");
            JsonElement request;
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllBytes(requestPath));
                request = doc.RootElement.Clone();
            }
            catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
            {
                throw new BodyRequestException($"запрос не читается ({requestPath}): {e.Message}");
            }
            code = body(request, io);
        }
        catch (BodyRequestException e)
        {
            io.PrintErr($"тело {name}: {OneLine(e.Message)}");
            code = BadRequestCode;
        }
        catch (Exception e)
        {
            io.PrintErr($"тело {name}: {OneLine(e.Message)}");
            code = InternalErrorCode;
        }
        io.Flush();
        return code;
    }

    // Сообщение в потоке ошибок — одной строкой
    private static string OneLine(string text) => text.Replace("\r", " ").Replace("\n", " ");

    /// <summary>Тело «fold»: запрос {"in": путь, "out": путь} — прочесть UTF-8, записать свёрнутый текст.</summary>
    private static int FoldBody(JsonElement request, BodyOutput io)
    {
        var input = RequirePath(request, "in");
        var output = RequirePath(request, "out");
        // Строгое чтение: недопустимые байты — исключение, не подстановка
        var text = new UTF8Encoding(false, true).GetString(File.ReadAllBytes(input));
        File.WriteAllBytes(output, new UTF8Encoding(false).GetBytes(CaseFold.Apply(text)));
        return 0;
    }

    private static string RequirePath(JsonElement request, string key)
    {
        if (request.ValueKind != JsonValueKind.Object || !request.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (путь)");
        return v.GetString()!;
    }

    /// <summary>Тело «sqlite-info»: версия библиотеки SQLite и включён ли FTS5 — одной строкой.</summary>
    private static int SqliteInfoBody(JsonElement request, BodyOutput io)
    {
        using var db = SqliteDb.OpenMemory();
        bool fts5;
        try
        {
            db.Exec("CREATE VIRTUAL TABLE fts5_probe USING fts5(x)");
            fts5 = true;
        }
        catch (SqliteException)
        {
            fts5 = false;
        }
        io.Print($"SQLite {SqliteNative.Version()} · FTS5 {(fts5 ? "включён" : "не включён")}");
        return 0;
    }
}
