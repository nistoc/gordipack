using System.Globalization;
using System.Numerics;
using System.Text.Json;

namespace GordiWall;

/// <summary>Негодный запрос к телу: неизвестная команда, нет ключа, не тот тип. Исход — код 64.</summary>
internal sealed class BodyRequestException(string message) : Exception(message);

/// <summary>
/// Тело «owner-word»: перенос с Python (vnext/prototype/owner-word.py) команд show, list, find, add и source.
/// Вывод совпадает с прежним скриптом знак в знак: поток вывода, поток ошибок, код выхода.
/// Читающие команды — здесь, пишущие add и source — в OwnerWordWrite.cs; window (ответ владельца в окне вопроса, у скрипта
/// её не было) — в OwnerWordWindow.cs.
/// </summary>
internal static partial class OwnerWordBody
{
    // Имя функции свёртки в базе — одной строкой, чтобы запрос и регистрация не разошлись (как FOLD у скрипта)
    private const string FoldName = CaseFold.SqlName;

    // Куда попал кусок: два поля поиска и три названия находки
    private const string InText = "дословный текст", InNote = "пояснение";
    private const string InBoth = "оба: дословный текст и пояснение";

    // Граница поиска, печатаемая и в справке скрипта, и при нуле находок
    private const string FindBoundary = "регистр свёрнут средствами Python; НЕ лечится: «ё» против «е» (разные буквы) "
                                        + "и латинская буква внутри русского слова";

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var db = RequireString(request, "db");
        var cmd = RequireString(request, "cmd");

        // Разбор команды идёт ДО базы: у скрипта разбор аргументов тоже раньше подключения
        string? word = null;
        BigInteger number = 0, limit = 10;
        AddArgs? add = null;
        SourceArgs? source = null;
        WindowArgs? window = null;
        switch (cmd)
        {
            case "show": number = RequireInteger(request, "number"); break;
            case "list": limit = OptionalInteger(request, "limit", 10); break;
            case "find": word = RequireString(request, "word"); break;
            case "add": add = ParseAdd(request); break;
            case "source": source = ParseSource(request); break;
            case "window": window = ParseWindow(request); break;
            default:
                throw new BodyRequestException($"команда «{cmd}» неизвестна");
        }

        // Тексты отказов — как у sys.exit в скрипте: строка в поток ошибок, код 1
        if (!File.Exists(db))
            return Exit(io, $"⛔ базы нет: {db}");

        using var conn = SqliteDb.OpenExisting(db);
        // Во всех соединениях пишущих команд — функция, по которой позже триггеры узнают запись службы
        if (add is not null || source is not null || (window is not null && !BiteBroken("not-named-as-service"))) conn.RegisterWritesOnlyFunction();
        var tables = conn.Query("SELECT name FROM sqlite_master WHERE type='table'").Select(r => r[0] as string).ToHashSet();
        if (!tables.Contains("owner_words"))
            return Exit(io, "⛔ таблицы owner_words нет — сначала шаг схемы "
                            + "migrations/20261114-owner-words.py (карточка #554, часть ①)");

        try
        {
            return cmd switch
            {
                "show" => Show(conn, io, number),
                "list" => List(conn, io, limit),
                "add" => Add(conn, io, add!),
                "source" => Source(conn, io, source!),
                "window" => Window(conn, io, window!),
                _ => Find(conn, io, word!),
            };
        }
        catch (ScriptExit e)
        {
            // sys.exit(код) после печати: вывод уже ушёл, остаётся вернуть код
            return e.Code;
        }
    }

    // sys.exit('текст') у Python: текст и перевод строки в поток ошибок, код 1
    private static int Exit(BodyOutput io, string text)
    {
        io.PrintErr(text);
        return 1;
    }

    private static string RequireString(JsonElement request, string key)
    {
        if (!request.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка)");
        return v.GetString()!;
    }

    private static BigInteger RequireInteger(JsonElement request, string key)
    {
        if (!request.TryGetProperty(key, out var v) || !TryJsonInteger(v, out var n))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число)");
        return n;
    }

    /// <summary>Целое JSON любого размера и знака (у скрипта целые аргументы — int Python без предела). Дробь, строка, булево — нет.</summary>
    private static bool TryJsonInteger(JsonElement v, out BigInteger n)
    {
        n = default;
        return v.ValueKind == JsonValueKind.Number
               && BigInteger.TryParse(v.GetRawText(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out n);
    }

    /// <summary>Целое — базе: у Python шире 64 бит это OverflowError при передаче параметра, у тела — отказ кодом 70.</summary>
    private static long ToDbInt(BigInteger n) =>
        n >= long.MinValue && n <= long.MaxValue
            ? (long)n
            : throw new InvalidOperationException("целое не помещается в 64 бита: у скрипта здесь OverflowError при передаче базе");

    // Предел у скрипта по умолчанию 10; ключ есть, но не целое — отказ, молча подменять нельзя
    private static BigInteger OptionalInteger(JsonElement request, string key, BigInteger fallback) =>
        request.TryGetProperty(key, out _) ? RequireInteger(request, key) : fallback;

    private static string TextOf(SqliteRow row) =>
        row["text_verbatim"] as string ?? throw new InvalidOperationException("поле text_verbatim не текст");

    private static void ShowRow(BodyOutput io, SqliteRow row, bool full = true, string? matched = null)
    {
        io.Print($"слово #{PyText.Show(row["id"])}");
        if (matched is not null) io.Print($"  совпало в ..... {matched}");
        io.Print($"  сказано ....... {PyText.Show(row["said_at"])} · чат {PyText.Show(row["chat"])}");
        io.Print($"  услышала ...... {PyText.Show(row["heard_by"])} · записано {PyText.Show(row["noted_at"])}");
        var src = PyText.Truthy(row["source_file"]) ? PyText.Show(row["source_file"]) : "—";
        if (PyText.Truthy(row["source_line"])) src = $"{src}:{PyText.Show(row["source_line"])}";
        io.Print($"  источник ...... {src}");
        io.Print($"  чем сверено ... {PyText.Show(row["verified_by"])}");
        if (PyText.Truthy(row["note"]))
        {
            io.Print($"  пояснение ..... {PyText.Show(row["note"])}");
            io.Print("                  ⚖️ это ПОЯСНЕНИЕ роли, НЕ речь владельца");
        }
        io.Print("  ДОСЛОВНО:");
        var text = TextOf(row);
        var body = full ? text : PyText.Head(text, 200);
        var lines = PyText.SplitLines(body);
        if (lines.Count == 0) lines.Add("");
        foreach (var line in lines) io.Print($"    {line}");
        if (!full && PyText.Length(text) > 200) io.Print("    …(полностью — show по номеру)");
    }

    private static long Count(SqliteDb conn) =>
        (long)conn.Query("SELECT COUNT(*) FROM owner_words")[0][0]!;

    private static int Show(SqliteDb conn, BodyOutput io, BigInteger number)
    {
        var rows = conn.Query("SELECT * FROM owner_words WHERE id=?", ToDbInt(number));
        if (rows.Count == 0)
        {
            io.Print($"🔴 слова #{number.ToString(CultureInfo.InvariantCulture)} нет. Слов в хранилище: {Count(conn)}");
            return 1;
        }
        ShowRow(io, rows[0]);
        return 0;
    }

    private static int Find(SqliteDb conn, BodyOutput io, string word)
    {
        conn.RegisterTextFunction(FoldName, CaseFold.Apply);
        var total = Count(conn);
        var pattern = $"%{word}%";
        var rows = conn.Query(
            $"SELECT *, ({FoldName}(text_verbatim) LIKE {FoldName}(?)) AS in_text,"
            + $" ({FoldName}(note) LIKE {FoldName}(?)) AS in_note FROM owner_words"
            + " WHERE in_text OR in_note ORDER BY said_at DESC, id DESC",
            pattern, pattern);
        if (rows.Count == 0)
        {
            if (total == 0)
            {
                io.Print($"🔴 хранилище пусто: слов 0 — искать негде (по куску «{word}»).");
                return 4;
            }
            // Причина нуля не выдумывается: тело не знает, нет слова или не сошлась буква
            io.Print($"🔴 по куску «{word}» совпадений нет. Слов в хранилище: {total}");
            io.Print($"⚠️ граница поиска: {FindBoundary}.");
            io.Print("   Пустой ответ не отвечает, было ли слово: проверь написание куска или ищи по");
            io.Print("   самим записям разговоров — find-owner-word.py");
            return 1;
        }
        io.Print($"найдено слов: {rows.Count}");
        foreach (var row in rows)
        {
            var inText = PyText.Truthy(row["in_text"]);
            var inNote = PyText.Truthy(row["in_note"]);
            var where = inText && inNote ? InBoth : inText ? InText : InNote;
            io.Print(Separator);
            ShowRow(io, row, full: false, matched: where);
        }
        return 0;
    }

    private static int List(SqliteDb conn, BodyOutput io, BigInteger limit)
    {
        var rows = conn.Query("SELECT * FROM owner_words ORDER BY said_at DESC, id DESC LIMIT ?", ToDbInt(limit));
        var total = Count(conn);
        io.Print($"слов владельца в хранилище: {total}"
                 + (total > rows.Count ? $" · показаны последние {rows.Count}" : ""));
        foreach (var row in rows)
        {
            io.Print(Separator);
            ShowRow(io, row, full: false);
        }
        if (total > rows.Count)
        {
            io.Print(Separator);
            io.Print($"⚠️ УПЁРЛОСЬ В ПРЕДЕЛ --limit {limit.ToString(CultureInfo.InvariantCulture)}: за показанными ещё "
                     + $"{total - rows.Count}. Это НЕ «всё» — это «упёрлось»");
        }
        return 0;
    }

    // Разделитель между словами — семьдесят чёрточек
    private static readonly string Separator = new('-', 70);
}
