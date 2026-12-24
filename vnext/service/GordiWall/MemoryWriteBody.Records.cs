using System.Text.Json;
using System.Text.Json.Nodes;
using static GordiWall.FeedWriteBody;

namespace GordiWall;

/// <summary>
/// Записи раздела памяти (таблица phoenix_records): тот же текст, разрезанный на куски с полями — предмет, час события,
/// источник, условие снятия, снята ли, слой. Режет текст и угадывает предмет с часом клиент; служба сводит присланные куски
/// с тем, что лежит в таблице.
///
/// Правило сведения: кусок, чей текст совпал с прежней записью дословно, — та же запись. Она сохраняет номер и ВСЕ поля, в
/// том числе предмет, поставленный рукой; меняются только место по порядку и длина раздела. Новый текст — новая запись,
/// исчезнувший — запись удаляется, и ответ возвращает её целиком: клиент называет человеку поля, которые пропали с ней.
/// Куски с одинаковым текстом узнаются по тексту и порядку: первый такой кусок раздела — первая такая запись по её месту.
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string LayerDefault = "hot";

    private const string UpdatePlace =
        "UPDATE phoenix_records SET subject=?, body_chars=?, ord=?, origin_chars=? WHERE id=?";
    private const string RecordFields =
        "role, section, subject, body, body_chars, happened_at, source, expiry_cond, alive, revoked_at, revoked_note, "
        + "ord, origin_chars, created_by";
    private const string InsertRecord =
        "INSERT INTO phoenix_records (" + RecordFields + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)";
    private const string InsertRecordWithLayer =
        "INSERT INTO phoenix_records (" + RecordFields + ", layer) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)";
    private const string DropRecord = "DELETE FROM phoenix_records WHERE id=?";
    private const string RecordOwner = "SELECT role FROM phoenix_records WHERE id=?";

    /// <summary>Кусок раздела от клиента: текст дословно, угаданный предмет и час события (null — даты в тексте нет).</summary>
    private sealed record Piece(string Body, string Subject, string? HappenedAt);

    /// <summary>Куски раздела и прежние имена предметов (прежнее → нынешнее): переименованный предмет — тот же предмет.</summary>
    private sealed record RecordsPart(IReadOnlyList<Piece> Pieces, IReadOnlyDictionary<string, string> Renamed);

    // ───────────── запрос ─────────────

    /// <summary>Ключ «records»: null (записи не трогать) или объект с кусками и прежними именами предметов.</summary>
    private static RecordsPart? ParseRecords(JsonElement r)
    {
        if (!r.TryGetProperty("records", out var v) || v.ValueKind is not (JsonValueKind.Object or JsonValueKind.Null))
            throw new BodyRequestException("в запросе нужен ключ «records» (объект или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (!v.TryGetProperty("pieces", out var list) || list.ValueKind != JsonValueKind.Array)
            throw new BodyRequestException("в «records» нужен ключ «pieces» (список кусков)");
        if (!v.TryGetProperty("renamed", out var names) || names.ValueKind != JsonValueKind.Object)
            throw new BodyRequestException("в «records» нужен ключ «renamed» (объект: прежнее имя → нынешнее)");
        var pieces = new List<Piece>();
        foreach (var item in list.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object) throw new BodyRequestException("ключ «pieces»: в списке не объект");
            pieces.Add(new Piece(Req(item, "body"), Req(item, "subject"), OptText(item, "happened_at")));
        }
        var renamed = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var pair in names.EnumerateObject())
        {
            if (pair.Value.ValueKind != JsonValueKind.String)
                throw new BodyRequestException($"ключ «renamed»: у имени «{pair.Name}» значение не строка");
            renamed[pair.Name] = pair.Value.GetString()!;
        }
        return new RecordsPart(pieces, renamed);
    }

    // ───────────── сведение ─────────────

    /// <summary>
    /// Свести записи с текстом раздела в точке возврата: сбой назван в ответе (state = "failed"), сохранения не отменяет.
    /// state: "skipped" — клиент кусков не прислал; "no-table" — таблицы записей в базе нет; "done" — сведено.
    /// </summary>
    private static JsonObject SyncRecords(
        CardsConn conn, Progress p, Caller who, string section, string body, RecordsPart? part)
    {
        if (part is null) return new JsonObject { ["state"] = "skipped" };
        p.Step = "записи раздела";
        if (!HasTable(conn, "phoenix_records")) return new JsonObject { ["state"] = "no-table" };
        conn.Db.Exec("SAVEPOINT memory_records");
        try
        {
            var done = MatchRecords(conn, who, section, body, part);
            conn.Db.Exec("RELEASE memory_records");
            return done;
        }
        catch (Exception e) when (e is not CardsExit)
        {
            conn.Db.Exec("ROLLBACK TO memory_records");
            conn.Db.Exec("RELEASE memory_records");
            return new JsonObject { ["state"] = "failed", ["reason"] = OneLine(e.Message) };
        }
    }

    /// <summary>Ответ: before и total — сколько записей было и стало · kept — сохранили номер · added — новых · removed —
    /// удалённые записи целиком.</summary>
    private static JsonObject MatchRecords(CardsConn conn, Caller who, string section, string body, RecordsPart part)
    {
        // Куски обязаны складываться в текст раздела знак в знак: иначе записи помнили бы не то, что лежит в разделе
        var joined = string.Concat(part.Pieces.Select(x => x.Body));
        if (!string.Equals(joined, body, StringComparison.Ordinal))
            throw new InvalidOperationException($"куски не складываются в текст раздела: {PyText.Length(joined)} знаков "
                                                + $"против {PyText.Length(body)}");
        var layered = HasColumn(conn, "phoenix_records", "layer");
        var rows = conn.Execute(
            "SELECT id, " + RecordFields + (layered ? ", layer" : "")
            + " FROM phoenix_records WHERE role=? AND section=? ORDER BY ord, id", who.Role, section);
        var free = new Dictionary<string, Queue<SqliteRow>>(StringComparer.Ordinal);
        var same = new Dictionary<string, SqliteRow>(StringComparer.Ordinal);
        foreach (var row in rows)
        {
            var text = TextOf(row["body"], "phoenix_records.body");
            if (!free.TryGetValue(text, out var queue)) free[text] = queue = new Queue<SqliteRow>();
            queue.Enqueue(row);
            same.TryAdd(text, row);
        }

        var length = (long)PyText.Length(body);
        long place = 0, kept = 0, added = 0;
        foreach (var piece in part.Pieces)
        {
            place++;
            var chars = (long)PyText.Length(piece.Body);
            if (free.TryGetValue(piece.Body, out var queue) && queue.TryDequeue(out var row))
            {
                kept++;
                var subject = Renamed(row["subject"], part);
                if (Equals(row["subject"], subject) && Equals(row["body_chars"], chars) && Equals(row["ord"], place)
                    && Equals(row["origin_chars"], length)) continue;
                conn.Execute(UpdatePlace, subject, chars, place, length, row["id"]);
                continue;
            }
            added++;
            // Одинаковых кусков больше, чем прежних записей: лишнему куску достаются поля его двойника, а не пустые
            var twin = same.GetValueOrDefault(piece.Body);
            object?[] fields =
            [
                who.Role, section, twin is null ? piece.Subject : Renamed(twin["subject"], part), piece.Body, chars,
                twin is null ? piece.HappenedAt : twin["happened_at"], twin?["source"], twin?["expiry_cond"],
                twin?["alive"] ?? "active", twin?["revoked_at"], twin?["revoked_note"], place, length, who.Actor,
            ];
            if (layered) conn.Execute(InsertRecordWithLayer, [.. fields, twin?["layer"] ?? LayerDefault]);
            else conn.Execute(InsertRecord, fields);
        }

        var removed = new JsonArray();
        foreach (var row in free.Values.SelectMany(q => q).OrderBy(r => (long)r["id"]!))
        {
            conn.Execute(DropRecord, row["id"]);
            removed.Add((JsonNode)new JsonObject
            {
                ["id"] = (long)row["id"]!,
                ["body"] = row["body"] as string,
                ["subject"] = row["subject"] as string,
                ["source"] = row["source"] as string,
                ["expiry_cond"] = row["expiry_cond"] as string,
                ["alive"] = row["alive"] as string,
                ["layer"] = layered ? row["layer"] as string : null,
            });
        }
        return new JsonObject
        {
            ["state"] = "done",
            ["before"] = rows.Count,
            ["total"] = part.Pieces.Count,
            ["kept"] = kept,
            ["added"] = added,
            ["removed"] = removed,
        };
    }

    private static object? Renamed(object? subject, RecordsPart part) =>
        subject is string name && part.Renamed.TryGetValue(name, out var current) ? current : subject;

    // ───────────── подкоманды ─────────────

    /// <summary>records: свести записи с тем текстом, что лежит в разделе. Здесь сбой сведения — отказ: другого дела у вызова
    /// нет.</summary>
    private static int RunRecords(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "записи раздела НЕ записаны";
        var section = Req(r, "section");
        var seen = ParseSeen(r);
        var part = ParseRecords(r) ?? throw new BodyRequestException("ключ «records»: у этой подкоманды нужен объект");
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn);
            p.Step = "сверка прочитанного под замком";
            var (body, _) = CheckSeen(io, conn, who, section, seen, lost);
            if (body is null) throw CardsCommon.Die(io, $"{lost}: раздела {who.Role}/{section} нет");
            p.Step = "записи раздела";
            var done = MatchRecords(conn, who, section, body, part);
            Commit(conn, p);
            done["dry_run"] = who.DryRun;
            return done;
        });
    }

    private const string FieldsUpdate =
        "UPDATE phoenix_records SET source=COALESCE(?, source), expiry_cond=COALESCE(?, expiry_cond), "
        + "subject=COALESCE(?, subject) WHERE id=? AND role=?";
    private const string RevokeUpdate =
        "UPDATE phoenix_records SET alive='revoked', revoked_at=?, revoked_note=? WHERE id=? AND role=?";
    private const string LayerUpdate =
        "UPDATE phoenix_records SET layer=?, layer_moved_at=?, layer_moved_by=? WHERE id=? AND role=? AND layer=?";

    /// <summary>record-fields: дописать источник, условие снятия или предмет одной записи; null — поле не трогать.</summary>
    private static int RunRecordFields(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "поля записи НЕ дописаны";
        var id = ReqLong(r, "id");
        string? source = OptText(r, "source"), condition = OptText(r, "expiry_cond"), subject = OptText(r, "subject");
        if (source is null && condition is null && subject is null)
            throw new BodyRequestException("в запросе нет ни источника, ни условия, ни предмета — дописывать нечего");
        OnlyOwn(io, who, lost);
        return OneRecord(io, who, lost, id,
                         conn => conn.Execute(FieldsUpdate, source, condition, subject, id, who.Role));
    }

    /// <summary>record-revoke: пометить запись снятой. Текст записи остаётся: чем снято, важнее самого снятия.</summary>
    private static int RunRecordRevoke(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "запись НЕ помечена снятой";
        var id = ReqLong(r, "id");
        var note = Req(r, "note");
        OnlyOwn(io, who, lost);
        return OneRecord(io, who, lost, id, conn => conn.Execute(RevokeUpdate, Now(conn), note, id, who.Role));
    }

    /// <summary>Правка одной записи. Ответ: changed (1 или 0) и owner — чья это запись, когда у роли такой нет (null — записи
    /// с таким номером нет вовсе). Ноль строк — не успех: клиент обязан сказать «не сделано».</summary>
    private static int OneRecord(BodyOutput io, Caller who, string lost, long id, Action<CardsConn> change) =>
        Write(io, who, lost, (conn, p) =>
        {
            Begin(conn);
            p.Step = "правка записи";
            change(conn);
            var changed = conn.RowCount;
            var owner = changed == 0 ? conn.One(RecordOwner, id)?[0] as string : null;
            Commit(conn, p);
            return new JsonObject { ["dry_run"] = who.DryRun, ["changed"] = changed, ["owner"] = owner };
        });

    /// <summary>
    /// record-layer: перенести названные записи из слоя from в слой layer одной транзакцией. Хоть одна к этому часу не в
    /// прежнем слое (или её уже нет) — отказ целиком: перечень составлен по прочитанному, и половина переноса читалась бы
    /// как весь.
    /// </summary>
    private static int RunRecordLayer(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "слой записей НЕ изменён";
        string[] layers = [LayerDefault, "warm", "permanent"];
        var to = OneOf(r, "layer", layers) ?? throw new BodyRequestException("в запросе нужен ключ «layer» (строка)");
        var from = OneOf(r, "from", layers) ?? throw new BodyRequestException("в запросе нужен ключ «from» (строка)");
        if (!r.TryGetProperty("ids", out var list) || list.ValueKind != JsonValueKind.Array || list.GetArrayLength() == 0)
            throw new BodyRequestException("в запросе нужен ключ «ids» (непустой список номеров)");
        var ids = new List<long>();
        foreach (var item in list.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Number || !item.TryGetInt64(out var id))
                throw new BodyRequestException("ключ «ids»: в списке не целое");
            ids.Add(id);
        }
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn);
            var at = Now(conn);
            foreach (var id in ids)
            {
                p.Step = $"запись #{id}";
                conn.Execute(LayerUpdate, to, at, who.Actor, id, who.Role, from);
                if (conn.RowCount != 1)
                    throw CardsCommon.Die(io, $"{lost}: запись #{id} роли {who.Role} больше не в слое {from} — память "
                                              + "изменена другим вызовом, пока шёл этот. Повтори вызов");
            }
            Commit(conn, p);
            return new JsonObject { ["dry_run"] = who.DryRun, ["changed"] = ids.Count, ["at"] = at };
        });
    }

    private static long ReqLong(JsonElement r, string key) =>
        OptLong(r, key) ?? throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое)");
}
