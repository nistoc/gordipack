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
/// Чат лежит строкой журнала audit_log (target = phoenix_history.номер): шаг схемы для этого не нужен. Действий два: сохранил
/// раздел — memory_chat, перенёс кусок в архив — memory_move. Свой перенос не значит, что чат прочитал раздел: чьи строки в нём
/// лежат, говорит прежняя версия.
/// У версий, записанных раньше, чат известен только в разделе state — по снимку отметки прочитанного того же часа.
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string BySave = "memory_chat", ByMove = "memory_move";
    private const string VersionsBack = "SELECT id, saved_at, actor FROM phoenix_history WHERE role=? AND section=? ORDER BY id DESC";
    private const string ChatOfVersion =
        $"SELECT diff_md, action FROM audit_log WHERE action IN ('{BySave}', '{ByMove}') AND target = ? ORDER BY id DESC LIMIT 1";
    private const string ChatOfMark =
        "SELECT max(chat_id) FROM phoenix_read_marks WHERE role = ? AND at = ? AND how = 'save' GROUP BY role HAVING count(DISTINCT chat_id) = 1";

    /// <summary>Чья запись в разделе последняя, не считая своих переносов: state = none (версий нет) · same · other · foreign
    /// (писала другая роль) · unknown (чат версии или этого вызова неизвестен). Version и SavedAt — этой записи, Latest — номер
    /// последней версии раздела: его и называют в --expect-version.</summary>
    private sealed record LastChat(string State, string? Chat, long? Version, object? SavedAt, long? Latest)
    {
        public JsonObject Json() => new() { ["state"] = State, ["chat"] = Chat, ["version"] = Version };
    }

    /// <summary>Строка ключа, которого программа прежнего выпуска не присылает вовсе.</summary>
    private static string? Later(JsonElement r, string key) => r.TryGetProperty(key, out _) ? OptText(r, key) : null;

    private static LastChat ChatOfLast(CardsConn conn, Caller who, string section, string? mine)
    {
        List<SqliteRow> versions = HasTable(conn, "phoenix_history") ? conn.Execute(VersionsBack, who.Role, section) : [];
        if (versions.Count == 0) return new LastChat("none", null, null, null, null);
        var latest = (long)versions[0][0]!;
        foreach (var version in versions)
        {
            var (id, at) = ((long)version[0]!, version[1]);
            if (who.Actor != who.Role || !string.Equals(version[2] as string, who.Role, StringComparison.Ordinal))
                return new LastChat("foreign", null, id, at, latest);
            var written = HasTable(conn, "audit_log") ? conn.One(ChatOfVersion, $"phoenix_history.{id}") : null;
            var chat = written?[0] as string;
            if (chat is null && section == "state" && HasTable(conn, "phoenix_read_marks"))
                chat = conn.One(ChatOfMark, who.Role, at)?[0] as string;
            var state = chat is null || mine is null ? "unknown" : string.Equals(chat, mine, StringComparison.Ordinal) ? "same" : "other";
            if (state != "same" || written?[1] is not ByMove) return new LastChat(state, chat, id, at, latest);
        }
        return new LastChat("unknown", null, latest, versions[0][1], latest);      // раньше своих переносов версий нет
    }

    /// <summary>Отказ чату, который пишет поверх версии другого чата этой роли, не назвав, что её читал. look — готовая
    /// команда чтения раздела с номером версии: пути знает клиент.</summary>
    private static void OnlySeenChat(BodyOutput io, Caller who, string section, LastChat last, string? look, string lost)
    {
        if (look is null || last.State != "other") return;
        throw CardsCommon.Die(io, $"{lost}: раздел {who.Role}/{section} менял другой чат этой роли — {last.Chat}, версия {last.Version} "
                                  + $"от {last.SavedAt} UTC; его строки пропали бы. Прочитай раздел, внеси правку в этот файл и "
                                  + $"сохрани с --expect-version {last.Latest}: {look}");
    }

    /// <summary>Запомнить чат новой версии: только своя рука — у чужой номер чата не этой роли.</summary>
    private static void RememberChat(CardsConn conn, Progress p, Caller who, long? version, string? chat, string action)
    {
        if (chat is null || version is null || who.Actor != who.Role || !HasTable(conn, "audit_log")) return;
        p.Step = "чат версии";
        conn.Execute(InsertAudit, who.Actor, action, $"phoenix_history.{version}", chat);
    }
}
