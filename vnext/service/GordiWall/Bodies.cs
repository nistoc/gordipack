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
        ["set-rule"] = SetRuleBody.Run,
        ["backlog-read"] = BacklogReadBody.Run,
        ["backlog-write"] = BacklogWriteBody.Run,
        ["track"] = TrackBody.Run,
        ["set-registry"] = SetRegistryBody.Run,
        ["role-rights"] = RoleRightsBody.Run,
        ["improve"] = ImproveBody.Run,
        ["feed-write"] = FeedWriteBody.Run,
        ["feed-read"] = FeedReadBody.Run,
        ["memory-write"] = MemoryWriteBody.Run,
        ["bridge-groups"] = BridgeGroupsBody.Run,
        ["rules-transfer"] = RulesTransferBody.Run,
        ["rule-status-probe"] = RuleStatus.ProbeBody,
        ["fold"] = FoldBody,
        ["text-op"] = TextOpBody,
        ["self-check"] = SelfCheckBody,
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

    /// <summary>
    /// Тело «text-op»: запрос {"op": "casefold"|"lower"|"upper"|"strip-spaces"|"word-chars", "in": путь, "out": путь} — прочесть
    /// строгий UTF-8, применить операцию ко всему тексту, записать результат. Служит сверке таблиц с Python по всем знакам.
    /// «lower» считает конечную сигму по правилу Python (Σ → «ς» или «σ» по соседним знакам).
    /// «strip-spaces» убирает из текста все знаки, для которых PyText.IsSpace истинно.
    /// «word-chars» убирает все знаки, НЕ входящие в \w Python (таблица RuleStatus.IsWordChar): по ней сверяется сама таблица.
    /// </summary>
    private static int TextOpBody(JsonElement request, BodyOutput io)
    {
        var op = RequirePath(request, "op");
        if (op is not ("casefold" or "lower" or "upper" or "strip-spaces" or "word-chars"))
            throw new BodyRequestException($"операция «{op}» неизвестна; есть: casefold, lower, strip-spaces, upper, word-chars");
        var input = RequirePath(request, "in");
        var output = RequirePath(request, "out");
        var text = SqliteNative.StrictUtf8.GetString(File.ReadAllBytes(input));
        var result = op switch
        {
            "casefold" => CaseFold.Apply(text),
            "lower" => PyText.Lower(text),
            "upper" => PyText.Upper(text),
            "word-chars" => KeepWordChars(text),
            _ => StripSpaces(text),
        };
        File.WriteAllBytes(output, new UTF8Encoding(false).GetBytes(result));
        return 0;
    }

    private static string KeepWordChars(string text)
    {
        var sb = new StringBuilder(text.Length);
        for (var i = 0; i < text.Length;)
        {
            var cp = PyText.CodePointAt(text, i, out var width);
            if (RuleStatus.IsWordChar(cp)) sb.Append(text, i, width);
            i += width;
        }
        return sb.ToString();
    }

    private static string StripSpaces(string text)
    {
        var sb = new StringBuilder(text.Length);
        for (var i = 0; i < text.Length;)
        {
            var cp = PyText.CodePointAt(text, i, out var width);
            if (!PyText.IsSpace(cp)) sb.Append(text, i, width);
            i += width;
        }
        return sb.ToString();
    }

    /// <summary>
    /// Тело «self-check»: запрос {"dir": существующий каталог}. Шаг 1 — функции в базе в памяти переживают сборку мусора.
    /// Шаг 2 — база в подкаталоге с кириллицей и пробелом, строка с кириллицей и знаком вне основной плоскости.
    /// Шаг 3 — триггеры отказа записи мимо службы при trusted_schema=OFF: запись с функцией проходит, без неё отказывает.
    /// По строке на шаг и версия SQLite; код 0 — всё сошлось, 1 — нет.
    /// </summary>
    private static int SelfCheckBody(JsonElement request, BodyOutput io)
    {
        var dir = RequirePath(request, "dir");
        if (!Directory.Exists(dir)) throw new BodyRequestException($"каталога нет: {dir}");
        var allOk = true;

        allOk &= RunStep(io, 1, "функции fold и gordi_wall_writes_only после сборки мусора, 1000 запросов", () =>
        {
            using var db = SqliteDb.OpenMemory();
            db.RegisterTextFunction(CaseFold.SqlName, CaseFold.Apply);
            db.RegisterWritesOnlyFunction();
            // Делегаты функций держит сама база: после сборки мусора обратный вызов обязан остаться живым
            GC.Collect();
            GC.WaitForPendingFinalizers();
            GC.Collect();
            for (var i = 0; i < 1000; i++)
            {
                var input = $"Слово {i} ПРИВЕТ ẞ ǅ";
                var rows = db.Query($"SELECT {CaseFold.SqlName}(?), {SqliteDb.WritesOnlyFunctionName}(), {SqliteDb.WritesOnlyFunctionName}('t')", input);
                var expected = $"слово {i} привет ss ǆ";
                if (rows.Count != 1 || rows[0][0] as string != expected)
                    return $"запрос {i}: fold дала {rows[0][0]}, ждали {expected}";
                if (rows[0][1] is not 1L || rows[0][2] is not 1L)
                    return $"запрос {i}: {SqliteDb.WritesOnlyFunctionName} дала {rows[0][1]} и {rows[0][2]}, ждали 1 и 1";
            }
            return null;
        });

        allOk &= RunStep(io, 2, "база в подкаталоге с кириллицей и пробелом, строка с кириллицей и знаком вне основной плоскости", () =>
        {
            var sub = Path.Combine(dir, "папка проверки службы " + Guid.NewGuid().ToString("N")[..8]);
            Directory.CreateDirectory(sub);
            try
            {
                var file = Path.Combine(sub, "база слов.db");
                const string value = "Привет, мир 😀 𝒜 конец";
                using (var created = SqliteDb.CreateNew(file))
                {
                    created.Exec("CREATE TABLE t (id INTEGER PRIMARY KEY, text TEXT)");
                    created.Query("INSERT INTO t (text) VALUES (?)", value);
                }
                using (var opened = SqliteDb.OpenExisting(file))
                {
                    var rows = opened.Query("SELECT text FROM t");
                    if (rows.Count != 1 || !string.Equals(rows[0][0] as string, value, StringComparison.Ordinal))
                        return $"прочитано «{(rows.Count > 0 ? rows[0][0] : "ничего")}», записано «{value}»";
                }
                // обычное открытие не создаёт файл
                var missing = Path.Combine(sub, "нет такой базы.db");
                try
                {
                    using var _ = SqliteDb.OpenExisting(missing);
                    return "открытие несуществующей базы не отказало";
                }
                catch (SqliteException)
                {
                    if (File.Exists(missing)) return "открытие несуществующей базы создало файл";
                }
                return null;
            }
            finally
            {
                // подкаталог заведён этим шагом — им же и убирается
                try { Directory.Delete(sub, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            }
        });

        allOk &= RunStep(io, 3, "триггер с функцией отказа при trusted_schema=OFF: запись службы проходит, запись без функции отказывает", () =>
        {
            var sub = Path.Combine(dir, "папка проверки отказа " + Guid.NewGuid().ToString("N")[..8]);
            Directory.CreateDirectory(sub);
            try
            {
                var file = Path.Combine(sub, "база отказа.db");
                var fn = SqliteDb.WritesOnlyFunctionName;
                // Тело того же вида, что у триггеров контура; события все три, чтобы флаг проверился на каждом
                var guard = $"SELECT RAISE(ABORT, 'запись мимо службы') WHERE {fn}('t') IS NOT 1;";
                using (var writer = SqliteDb.CreateNew(file))
                {
                    writer.Exec("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)");
                    foreach (var ev in new[] { "INSERT", "UPDATE", "DELETE" })
                        writer.Exec($"CREATE TRIGGER t_guard_{ev.ToLowerInvariant()} BEFORE {ev} ON t BEGIN {guard} END");
                    writer.RegisterWritesOnlyFunction();
                    writer.Exec("PRAGMA trusted_schema=OFF");
                    writer.Query("INSERT INTO t (v) VALUES (?)", "один");
                    if (writer.Changes() != 1) return $"INSERT при trusted_schema=OFF изменил {writer.Changes()} строк, ждали 1";
                    writer.Query("UPDATE t SET v = ?", "два");
                    if (writer.Changes() != 1) return $"UPDATE при trusted_schema=OFF изменил {writer.Changes()} строк, ждали 1";
                    var seen = writer.Query("SELECT v FROM t");
                    if (seen.Count != 1 || seen[0][0] as string != "два") return "после UPDATE в таблице не то значение";
                    writer.Query("DELETE FROM t");
                    if (writer.Changes() != 1) return $"DELETE при trusted_schema=OFF изменил {writer.Changes()} строк, ждали 1";
                    writer.Query("INSERT INTO t (v) VALUES (?)", "остаётся");
                }
                // Соединение без функции: тот же INSERT обязан отказать, строки не меняются
                using (var plain = SqliteDb.OpenExisting(file))
                {
                    try
                    {
                        plain.Query("INSERT INTO t (v) VALUES (?)", "мимо");
                        return "запись без функции отказа прошла";
                    }
                    catch (SqliteException e) when (e.Message.Contains("no such function", StringComparison.Ordinal))
                    {
                    }
                    var left = plain.Query("SELECT count(*) FROM t");
                    if (left.Count != 1 || left[0][0] is not long n || n != 1)
                        return $"после отказа в таблице строк {(left.Count > 0 ? left[0][0] : "?")}, ждали 1";
                }
                return null;
            }
            finally
            {
                try { Directory.Delete(sub, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            }
        });

        allOk &= RunStep(io, 4, "отказ чтения мимо службы: прежним путём открывается база, лежащая за указателем", () =>
        {
            var sub = Path.Combine(dir, "папка проверки указателя " + Guid.NewGuid().ToString("N")[..8]);
            var file = Path.Combine(sub, "база.db");
            var moved = Path.Combine(sub, SqliteDb.MovedFolder, "база.db");
            Directory.CreateDirectory(Path.GetDirectoryName(moved)!);
            try
            {
                using (var real = SqliteDb.CreateNew(moved)) real.Exec("CREATE TABLE t (v TEXT); INSERT INTO t VALUES ('из базы')");
                using (var pointer = SqliteDb.CreateNew(file + ".new"))
                    pointer.Exec($"PRAGMA application_id = {SqliteDb.PointerId}; CREATE VIEW t AS SELECT 'из указателя' AS v");
                string? early = null;
                try { using var _ = SqliteDb.OpenExisting(file); } catch (SqliteException e) { early = e.Message; }
                if (early?.Contains("read-guard.py", StringComparison.Ordinal) != true) return $"база только на новом месте, а отказ не назвал команду: {early}";
                File.Move(file + ".new", file);
                string? Read(Func<SqliteDb> open)
                {
                    using var db = open();
                    return db.Query("SELECT v FROM t")[0][0] as string;
                }
                if (Read(() => SqliteDb.OpenExisting(file)) is var got && got != "из базы") return $"открыто на запись: прочитано «{got}»";
                if (Read(() => SqliteDb.CreateNew(file)) is var made && made != "из базы") return $"открыто с созданием: прочитано «{made}»";
                if (Read(() => SqliteDb.OpenReadOnly(file, 1000)) is var seen && seen != "из базы") return $"открыто на чтение: прочитано «{seen}»";
                // отказ сняли, а процесс тот же: на прежнем месте снова база, и помнить об указателе нельзя
                File.Move(moved, file, overwrite: true);
                if (Read(() => SqliteDb.OpenExisting(file)) is var back && back != "из базы") return $"после снятия прочитано «{back}»";
                File.Copy(file, moved);
                string? two = null;
                try { using var _ = SqliteDb.OpenExisting(file); } catch (SqliteException e) { two = e.Message; }
                return two?.Contains("баз две", StringComparison.Ordinal) == true ? null : $"баз две, а открытие не отказало: {two}";
            }
            finally
            {
                try { Directory.Delete(sub, true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            }
        });

        io.Print($"версия SQLite: {SqliteNative.Version()}");
        return allOk ? 0 : 1;
    }

    // Шаг проверки: печатает «шаг N: … — сошлось» или «… — НЕ СОШЛОСЬ: причина»; исключение — тоже «не сошлось»
    private static bool RunStep(BodyOutput io, int number, string title, Func<string?> body)
    {
        string? failure;
        try
        {
            failure = body();
        }
        catch (Exception e)
        {
            failure = $"исключение: {OneLine(e.Message)}";
        }
        io.Print(failure is null ? $"шаг {number}: {title} — сошлось" : $"шаг {number}: {title} — НЕ СОШЛОСЬ: {failure}");
        return failure is null;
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
