namespace GordiWall;

/// <summary>
/// Готовый сигнал адресату: вызов отправки сообщения в его чат остаётся только скопировать. Служба не знает, открыт ли
/// чат и не в архиве ли он, — об этом рядом говорит сама программа записки. Копиям (--cc) сигнал не положен.
/// </summary>
internal sealed class ReadySignalCheck : IWriteCheck
{
    // Девять записок из десяти адресованы не более чем троим; длинный перечень вызовов заслонил бы ответ о записи
    private const int Most = 3;

    public string Key => "ready-signal";

    public IReadOnlyList<string> After(CardsConn conn, WriteItem item, long number)
    {
        var hand = PyText.Upper(item.Hand);
        var to = item.To.Where(role => role != hand).Distinct().ToList();
        if (to.Count > Most && !WriteChecks.BiteBroken("no-limit"))
            return [$"👉 адресатов {to.Count} — готовый сигнал каждому: signal-templates.py --role {hand} --to <РОЛЬ> --note {number}"];
        var lines = new List<string>();
        foreach (var role in to)
            if (SessionOf(conn, WriteChecks.BiteBroken("own-session") ? hand : role) is { } session)
            {
                lines.Add($"👉 готовый сигнал {role}:");
                lines.Add($"   mcp__ccd_session_mgmt__send_message(session_id=\"{session}\", message=\"{Text(hand, role, number)}\")");
            }
        return lines;
    }

    /// <summary>Слово в слово заготовка «записка» программы signal-templates.py: сходство сверяет приёмка.</summary>
    private static string Text(string from, string role, long number) =>
        $"{from} → {role}: в ленте записка #{number} к тебе. Тело — только в ленте, "
        + (WriteChecks.BiteBroken("text-differs") ? "ответь здесь" : "читай лентой, не этим сообщением. Отвечать — в ленту.");

    /// <summary>Номер сессии чата роли; не записан, либо в базе ещё нет такого столбца или таблицы — null.</summary>
    private static string? SessionOf(CardsConn conn, string role)
    {
        try
        {
            var id = conn.One("SELECT session_id FROM role_sessions WHERE role = ?", role)?[0] as string;
            return string.IsNullOrWhiteSpace(id) ? null : id.Trim();
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            return null;
        }
    }
}
