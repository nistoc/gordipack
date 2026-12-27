using System.Text.Json;
using System.Text.Json.Nodes;
using static GordiWall.FeedWriteBody;

namespace GordiWall;

/// <summary>
/// Какой чат записал версию раздела. Два чата одной роли читают раздел порознь, и второй, сохранив свой текст, молча теряет
/// то, что тем временем записал первый: рука у обоих одна, и проверка чужой правки молчит. Поэтому служба помнит чат каждой
/// версии и по просьбе клиента (ключ «other_chat») отказывает, когда последнюю версию записал другой чат этой роли.
/// Судит она под тем же замком, что и пишет: из двух чатов, сохраняющих разом, проходит один.
///
/// Чат лежит строкой журнала audit_log (action = memory_chat, target = phoenix_history.номер): шаг схемы для этого не нужен.
/// У версий, записанных раньше, чат известен только в разделе state — по снимку отметки прочитанного того же часа.
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string ChatOfVersion =
        "SELECT diff_md FROM audit_log WHERE action = 'memory_chat' AND target = ? ORDER BY id DESC LIMIT 1";
    private const string ChatOfMark =
        "SELECT max(chat_id) FROM phoenix_read_marks WHERE role = ? AND at = ? AND how = 'save' GROUP BY role HAVING count(DISTINCT chat_id) = 1";

    /// <summary>Судьба последней версии: state = none (версий нет) · same · other · foreign (писала другая роль) ·
    /// unknown (чат версии или этого вызова неизвестен).</summary>
    private sealed record LastChat(string State, string? Chat, long? Version, object? SavedAt)
    {
        public JsonObject Json() => new() { ["state"] = State, ["chat"] = Chat, ["version"] = Version };
    }

    /// <summary>Строка ключа, которого программа прежнего выпуска не присылает вовсе.</summary>
    private static string? Later(JsonElement r, string key) => r.TryGetProperty(key, out _) ? OptText(r, key) : null;

    private static LastChat ChatOfLast(CardsConn conn, Caller who, string section, string? mine)
    {
        var last = HasTable(conn, "phoenix_history") ? conn.One(LastVersion, who.Role, section) : null;
        if (last is null) return new LastChat("none", null, null, null);
        var id = (long)last[0]!;
        if (who.Actor != who.Role || !string.Equals(last[2] as string, who.Role, StringComparison.Ordinal))
            return new LastChat("foreign", null, id, last[1]);
        var chat = HasTable(conn, "audit_log") ? conn.One(ChatOfVersion, $"phoenix_history.{id}")?[0] as string : null;
        if (chat is null && section == "state" && HasTable(conn, "phoenix_read_marks"))
            chat = conn.One(ChatOfMark, who.Role, last[1])?[0] as string;
        var state = chat is null || mine is null ? "unknown" : string.Equals(chat, mine, StringComparison.Ordinal) ? "same" : "other";
        return new LastChat(state, chat, id, last[1]);
    }

    /// <summary>Отказ чату, который пишет поверх версии другого чата этой роли, не назвав, что её читал. look — готовая
    /// команда чтения раздела с номером версии: пути знает клиент.</summary>
    private static void OnlySeenChat(BodyOutput io, Caller who, string section, LastChat last, string? look, string lost)
    {
        if (look is null || last.State != "other") return;
        throw CardsCommon.Die(io, $"{lost}: последнюю версию раздела {who.Role}/{section} (id={last.Version}, {last.SavedAt} UTC) "
                                  + $"записал другой чат этой роли — {last.Chat}; его строки пропали бы. Прочитай раздел, внеси "
                                  + $"правку в этот файл и сохрани с --expect-version {last.Version}: {look}");
    }

    /// <summary>Запомнить чат новой версии: только своя рука — у чужой номер чата не этой роли.</summary>
    private static void RememberChat(CardsConn conn, Progress p, Caller who, long? version, string? chat)
    {
        if (chat is null || version is null || who.Actor != who.Role || !HasTable(conn, "audit_log")) return;
        p.Step = "чат версии";
        conn.Execute(InsertAudit, who.Actor, "memory_chat", $"phoenix_history.{version}", chat);
    }
}
