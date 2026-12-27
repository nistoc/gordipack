using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>Текст, который ляжет в базу: Field — как назвать его место человеку («тело», «критерий»).</summary>
internal sealed record WriteText(string Field, string Value);

/// <summary>
/// Что и чьей рукой пишется — всё, что проверки знают о вызове. Target — «что пишут:команда» для счёта отказов
/// («backlog:claim»). Hand — роль, от имени которой пишут; HandKey — чем её называют программе, вместе со знаком перед
/// именем («--actor »). Chat — номер чата ИЗ ЗАПРОСА, null — неизвестен: своя среда службе не указ, её мог запустить
/// другой чат.
/// </summary>
internal sealed record WriteItem(string Db, bool DryRun, string Target, string Hand, string HandKey, string? Chat,
    IReadOnlyList<WriteText> Texts)
{
    /// <summary>Кому записка обращена (без копий).</summary>
    public IReadOnlyList<string> To { get; init; } = [];

    /// <summary>Карточка, названная ключом записки --task.</summary>
    public long? Card { get; init; }
}

/// <summary>Одна проверка записи. Новая — свой класс в своём файле WriteCheck.*.cs и строка в перечне WriteChecks.All.</summary>
internal interface IWriteCheck
{
    /// <summary>Имя проверки в счёте отказов.</summary>
    string Key { get; }

    /// <summary>Причина не писать, с готовым следующим шагом; null — писать.</summary>
    string? Refuse(CardsConn conn, WriteItem item) => null;

    /// <summary>Строки человеку после записи записки number.</summary>
    IReadOnlyList<string> After(CardsConn conn, WriteItem item, long number) => [];
}

/// <summary>
/// Проверки записки, объявления, карточки и памяти роли: Before — когда база уже открыта, а строки в ней ещё нет; After —
/// после фиксации записки. Отказ — текст в поток ошибок и CardsExit с именами сработавших проверок: код 1 понимают все
/// программы записи.
/// </summary>
internal static class WriteChecks
{
    internal static bool BiteBroken(string name) =>
        Environment.GetEnvironmentVariable("BITE_WRITE_CHECKS_BREAK") == name;

    private static readonly SecretCheck Secret = new();

    private static readonly IWriteCheck[] All =
        [new ForeignChatCheck(), Secret, new RequestWithoutCardCheck(), new ReadySignalCheck()];

    /// <summary>lost — что не записано: этими словами начинается отказ, и по ним его узнают программы.</summary>
    public static void Before(BodyOutput io, CardsConn conn, WriteItem item, string lost) =>
        Judge(io, conn, item, lost, All);

    /// <summary>Только пароль — для карточки-меры: её пишет оценка класса событий, а не команда карточек.</summary>
    public static void BeforeMeasure(BodyOutput io, CardsConn conn, WriteItem item, string lost) =>
        Judge(io, conn, item, lost, [Secret]);

    public static void After(BodyOutput io, CardsConn conn, WriteItem item, long number)
    {
        foreach (var check in All)
            foreach (var line in Run(io, item, check, () => check.After(conn, item, number)) ?? [])
                io.PrintErr(line);
    }

    private static void Judge(BodyOutput io, CardsConn conn, WriteItem item, string lost, IWriteCheck[] checks)
    {
        var found = new List<(string Key, string Reason)>();
        foreach (var check in checks.Where(_ => found.Count == 0 || !WriteChecks.BiteBroken("first-reason-only")))
            if (Run(io, item, check, () => check.Refuse(conn, item)) is { } reason)
                found.Add((check.Key, reason));
        if (found.Count == 0) return;
        // Все причины сразу: по одной роль повторяла бы вызов столько раз, сколько причин
        for (var i = 0; i < found.Count; i++)
            io.PrintErr((i == 0 ? $"{lost}: " : "   и ещё: ") + found[i].Reason);
        throw new CardsExit(1, string.Join(',', found.Select(f => f.Key)));
    }

    /// <summary>Ошибка в самой проверке не вправе отнять у контура ленту: она названа и посчитана, а запись идёт.</summary>
    private static T? Run<T>(BodyOutput io, WriteItem item, IWriteCheck check, Func<T?> judge) where T : class
    {
        try
        {
            return judge();
        }
        catch (Exception e) when (!WriteChecks.BiteBroken("crash-stops-write"))
        {
            io.PrintErr($"⚠️ проверка «{check.Key}» не выполнилась ({e.GetType().Name}); записи это не мешает");
            if (!WriteChecks.BiteBroken("crash-not-counted")) WriteRefusals.Count(item, $"{check.Key}:сбой");
            return null;
        }
    }

    // ───────────── из запроса ─────────────

    /// <summary>Ключ «chat». Программы прежнего выпуска его не шлют: номер неизвестен.</summary>
    public static string? ChatIn(JsonElement r) => r.TryGetProperty("chat", out _) ? FeedWriteBody.OptText(r, "chat") : BiteBroken("chat-from-env")
            ? Environment.GetEnvironmentVariable("CLAUDE_CODE_SESSION_ID") : null;

    /// <summary>
    /// Пара «текст или файл» после чтения файла. Файл читается один раз: проверено ровно то, что ляжет в базу. Не
    /// прочёлся — пара прежняя: об этом своими словами скажет тело, когда дойдёт до него.
    /// </summary>
    public static (string? Text, string? File) ReadOnce(string? text, string? file)
    {
        if (string.IsNullOrEmpty(file) || BiteBroken("file-unread")) return (text, file);
        try
        {
            return (CardsCommon.ReadText(file), null);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or DecoderFallbackException
                                      or ArgumentException or NotSupportedException)
        {
            return (text, file);
        }
    }

    /// <summary>Непустые тексты из пар «место — значение».</summary>
    public static List<WriteText> Texts(params (string Field, string? Value)[] pairs) =>
        [.. pairs.Where(p => !string.IsNullOrEmpty(p.Value)).Select(p => new WriteText(p.Field, p.Value!))];
}
