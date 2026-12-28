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
/// Строки ключа «kept» (запреты) стоят и в архиве, и в оставшемся тексте: счёт знаков их вычитает.
///
/// Подкоманда archive-address — адрес кускам, которые легли в архив сами: строки, исчезнувшие при сохранении раздела
/// (ArchiveGone). Пока роль не назвала, куда ушло дело, их тема начинается словами «⟨без адреса⟩».
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string InsertArchived =
        "INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by, origin_saved_at) "
        + "VALUES (?,?,?,?,?,?,?,?)";
    private const string ShortenSection = "UPDATE phoenix SET body=?, saved_at=? WHERE role=? AND section=?";
    private const string ArchiveTotals =
        "SELECT COUNT(*), COALESCE(SUM(body_chars),0) FROM phoenix_archive WHERE role=? AND section=?";

    // Обе пометки знает и запрос чтения (ReadQueries.cs, memory-archive-lost и memory-archive-origins)
    private const string NoAddress = "⟨без адреса⟩ ";
    private const string PieceRow = "SELECT role, topic FROM phoenix_archive WHERE id=?";
    private const string NameAddress = "UPDATE phoenix_archive SET topic = ? || substr(topic, ?) WHERE id=?";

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
        var kept = ParseKept(r);
        var chat = Later(r, "chat");
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
            p.Step = "сверка прочитанного под замком";
            var (before, savedAt) = CheckSeen(io, conn, who, section, seen, lost);
            if (before is null) throw CardsCommon.Die(io, $"{lost}: раздела {who.Role}/{section} нет");
            // Счёт знаков ДО записи: унесённое и оставшееся обязаны составить прежний текст, иначе перенос потерял бы часть
            if (kept.Find(line => !rest.Contains(line, StringComparison.Ordinal)
                                  || !moved.Exists(m => m.Body.Contains(line, StringComparison.Ordinal))) is { } stray)
                throw CardsCommon.Die(io, $"{lost}: строка «{PyText.Head(stray.Trim(), 100)}» названа оставшейся, но стоит не в "
                                          + "обоих текстах — унесённом и оставшемся");
            var total = PyText.Length(rest) + moved.Sum(m => PyText.Length(m.Body)) - kept.Sum(line => PyText.Length(line));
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
                RememberChat(conn, p, who, version, chat, ByMove);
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

    /// <summary>Ключ «kept» (необязательный): строки унесённых кусков, оставленные в разделе, — вместе с концом строки.</summary>
    private static List<string> ParseKept(JsonElement r)
    {
        if (!r.TryGetProperty("kept", out var list) || list.ValueKind == JsonValueKind.Null) return [];
        if (list.ValueKind != JsonValueKind.Array) throw new BodyRequestException("ключ «kept»: нужен список строк");
        var kept = new List<string>();
        foreach (var item in list.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.String || item.GetString() is not { Length: > 0 } line)
                throw new BodyRequestException("ключ «kept»: в списке не строка или строка пуста");
            kept.Add(line);
        }
        return kept;
    }

    /// <summary>Назвать адрес кускам без адреса — всем названным или ни одному: половина прочиталась бы как все. Кусок с
    /// адресом второй раз не правят: прежний ответ «куда ушло» пропал бы. Ответ: changed — сколько кусков, at — час.</summary>
    private static int RunArchiveAddress(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "адрес куска архива НЕ назван";
        var address = Req(r, "address");
        if (address.Length == 0 || PyText.JoinWords(address) != address)
            throw new BodyRequestException("ключ «address»: нужна непустая строка без переводов строки и лишних пробелов");
        var ids = ReqIds(r).Distinct().ToList();
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
            p.Step = "сверка кусков";
            if (!HasTable(conn, "phoenix_archive")) throw CardsCommon.Die(io, $"{lost}: архива памяти в этой базе нет");
            var wrong = new List<string>();
            foreach (var id in ids)
            {
                var row = conn.One(PieceRow, id);
                if (row is null) wrong.Add($"#{id} — такого куска в архиве нет");
                else if (!string.Equals(row[0] as string, who.Role, StringComparison.Ordinal))
                    wrong.Add($"#{id} — кусок роли {row[0]}");
                else if ((row[1] as string)?.StartsWith(NoAddress, StringComparison.Ordinal) is not true)
                    wrong.Add($"#{id} — не из кусков без адреса, его тема «{PyText.Head(row[1] as string ?? "", 60)}»");
            }
            if (wrong.Count > 0) throw CardsCommon.Die(io, $"{lost}, не изменено ничего: {string.Join("; ", wrong)}");
            p.Step = "адрес кусков";
            var at = Now(conn);
            foreach (var id in ids) conn.Execute(NameAddress, $"⟨адрес: {address}⟩ ", (long)NoAddress.Length + 1, id);
            p.Step = "журнал";
            conn.Execute(InsertAudit, who.Actor, "archive_address", $"phoenix_archive.{who.Role}",
                         $"куски #{string.Join(", #", ids)} — адрес: {address}");
            Commit(conn, p);
            return new JsonObject { ["dry_run"] = who.DryRun, ["changed"] = ids.Count, ["at"] = at };
        });
    }
}
