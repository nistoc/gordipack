using System.Text.Json;
using System.Text.Json.Nodes;
using static GordiWall.FeedWriteBody;

namespace GordiWall;

/// <summary>
/// Подкоманда archive-move тела «memory-write» — перенос названных кусков раздела памяти в архив (phoenix_archive), прежде
/// запись делал vnext/prototype/memory-archive.py. Куски режет и выбирает клиент; служба под замком сверяет, что раздел
/// тот же, что клиент прочитал, пишет куски в архив, укороченный текст — в раздел, версию — в историю, и сводит записи
/// раздела. Час у всех строк один: read-phoenix.py узнаёт перенос по равенству этих часов.
/// Подтверждать взгляд (confirmed_at) перенос не вправе: роль убирала куски, а не перечитывала раздел.
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string InsertArchived =
        "INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by, origin_saved_at) "
        + "VALUES (?,?,?,?,?,?,?,?)";
    private const string ShortenSection = "UPDATE phoenix SET body=?, saved_at=? WHERE role=? AND section=?";
    private const string ArchiveTotals =
        "SELECT COUNT(*), COALESCE(SUM(body_chars),0) FROM phoenix_archive WHERE role=? AND section=?";

    private sealed record Chunk(string Topic, string Body);

    /// <summary>Ответ: saved_at — час переноса · version — номер новой версии (null — истории нет) · archive_pieces и
    /// archive_chars — сколько всего в архиве этого раздела · records — как у save · stored — что лежит в базе.</summary>
    private static int RunArchiveMove(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "перенос в архив НЕ записан";
        var section = Req(r, "section");
        var seen = ParseSeen(r);
        var rest = Req(r, "body");
        var reason = Req(r, "reason");
        var records = ParseRecords(r);
        if (!r.TryGetProperty("moved", out var list) || list.ValueKind != JsonValueKind.Array || list.GetArrayLength() == 0)
            throw new BodyRequestException("в запросе нужен ключ «moved» (непустой список кусков)");
        var moved = new List<Chunk>();
        foreach (var item in list.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object) throw new BodyRequestException("ключ «moved»: в списке не объект");
            moved.Add(new Chunk(Req(item, "topic"), Req(item, "body")));
        }
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            p.Step = "начало записи";
            Begin(conn);
            p.Step = "сверка прочитанного под замком";
            var (before, savedAt) = CheckSeen(io, conn, p, who, section, seen, lost);
            if (before is null) throw CardsCommon.Die(io, $"{lost}: раздела {who.Role}/{section} нет");
            // Счёт знаков ДО записи: унесённое и оставшееся обязаны составить прежний текст, иначе перенос потерял бы часть
            var total = PyText.Length(rest) + moved.Sum(m => PyText.Length(m.Body));
            if (total != PyText.Length(before))
                throw CardsCommon.Die(io, $"{lost}: унесённое и оставшееся — {total} знаков, а в разделе "
                                          + $"{PyText.Length(before)}. Знаки не сошлись");
            var at = Now(conn);
            p.Step = "куски в архив";
            foreach (var m in moved)
                conn.Execute(InsertArchived, who.Role, section, m.Topic, m.Body, (long)PyText.Length(m.Body), at, who.Actor,
                             savedAt);
            p.Step = "текст раздела";
            conn.Execute(ShortenSection, rest, at, who.Role, section);
            long? version = null;
            if (HasTable(conn, "phoenix_history"))
            {
                p.Step = "версия раздела";
                conn.Execute(InsertVersion, who.Role, section, rest, (long)PyText.Length(rest), at, who.Actor, reason,
                             (long)PyText.Length(before));
                version = conn.LastRowId;
            }
            var synced = SyncRecords(conn, p, who, section, rest, records);
            Commit(conn, p);
            var totals = conn.One(ArchiveTotals, who.Role, section)!;
            return new JsonObject
            {
                ["dry_run"] = who.DryRun,
                ["saved_at"] = at,
                ["version"] = version,
                ["archive_pieces"] = (long)totals[0]!,
                ["archive_chars"] = (long)totals[1]!,
                ["records"] = synced,
                ["stored"] = Stored(conn, who.Role, section),
            };
        });
    }
}
