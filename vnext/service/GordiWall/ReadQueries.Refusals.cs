namespace GordiWall;

/// <summary>Запрос к счёту отказов записи (WriteRefusals.cs). Договор имён — ReadQueries.cs.</summary>
internal static partial class ReadQueries
{
    private static Dictionary<string, string> Refusals() => new()
    {
        // отказы записи за :days суток: что писали, чья рука, какие проверки (через запятую) и сколько раз
        ["write-refusals"] = """
            SELECT target, actor_role, diff_md, COUNT(*) AS number FROM audit_log
             WHERE action = 'write_refused' AND timestamp >= datetime('now', '-' || :days || ' days')
             GROUP BY target, actor_role, diff_md ORDER BY number DESC, target, actor_role, diff_md
            """,
    };
}
