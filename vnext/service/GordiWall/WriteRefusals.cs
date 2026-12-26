using System.Text.Json;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Счёт отказов записи: строка журнала audit_log на каждый — actor_role: чья рука; action = 'write_refused'; target:
/// «что пишут:команда»; diff_md: имена проверок через запятую, «other» — прочий отказ, «имя:сбой» — проверка не
/// выполнилась, а запись прошла. Ни текста отказа, ни того, что писали, в строке нет.
/// Не журнал сбоев (improve_events): там каждый новый вид надо оценить, а отказ проверки — её работа.
/// Не считаются холостой прогон и вызов, для которого базы нет.
/// </summary>
internal static class WriteRefusals
{
    private const string Insert =
        "INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?, 'write_refused', ?, ?)";

    // Счёт — не запись роли: ждать занятую базу дольше ради него незачем
    private const int BusyMs = 1000;

    private static readonly Regex TargetForm = new(@"\A[a-z][a-z-]{0,39}:[a-z][a-z-]{0,39}\z", RegexOptions.CultureInvariant);
    private static readonly Regex CheckForm = new(@"\A[a-z0-9][a-z0-9-]{0,39}\z", RegexOptions.CultureInvariant);

    /// <summary>Посчитать отказ тела и вернуть его код выхода.</summary>
    public static int Count(WriteItem item, CardsExit e)
    {
        Count(item, e.Check ?? "other");
        return e.Code;
    }

    public static void Count(WriteItem item, string check)
    {
        try
        {
            Write(item.Db, item.DryRun, item.Hand, item.Target, check);
        }
        catch (Exception) when (!WriteChecks.BiteBroken("count-failure-loud"))
        {
            // сбой счёта молчит: он не вправе заслонить отказ, который человек читает этими же строками
        }
    }

    public static bool IsCommand(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() == "refusal";

    /// <summary>
    /// Подкоманда refusal тела «feed-write»: программа записи отказала сама, до вызова службы. Запрос: db · dry_run ·
    /// role · target · check. Форма обоих слов судится: в журнал не должен попасть кусок текста, который не записали.
    /// Не посчитано — сбой тела, код 70: показывать ли его, решает программа.
    /// </summary>
    public static int RunCommand(JsonElement r)
    {
        var (db, dry, role) = (FeedWriteBody.Req(r, "db"), FeedWriteBody.Flag(r, "dry_run"), FeedWriteBody.Req(r, "role"));
        var (target, check) = (FeedWriteBody.Req(r, "target"), FeedWriteBody.Req(r, "check"));
        if (PyText.Strip(role).Length == 0) throw new BodyRequestException("ключ «role»: имя роли не может быть пустым");
        if (!TargetForm.IsMatch(target) && !WriteChecks.BiteBroken("any-target"))
            throw new BodyRequestException("ключ «target»: нужно «что пишут:команда» строчной латиницей, например backlog:claim");
        if (!CheckForm.IsMatch(check))
            throw new BodyRequestException("ключ «check»: нужно короткое имя — строчная латиница, цифры и «-»");
        Write(db, dry, PyText.Strip(role), target, check);
        return 0;
    }

    /// <summary>Своё короткое соединение: соединение тела к этому часу закрыто, и отказанная запись откачена.</summary>
    private static void Write(string db, bool dryRun, string hand, string target, string check)
    {
        if ((dryRun && !WriteChecks.BiteBroken("dry-counted")) || !File.Exists(db)) return;
        using var conn = SqliteDb.OpenExisting(db);
        conn.RegisterWritesOnlyFunction();
        conn.Exec($"PRAGMA busy_timeout={BusyMs}");
        if (!WriteChecks.BiteBroken("count-off")) conn.Query(Insert, PyText.Upper(hand), target, check);
    }
}
