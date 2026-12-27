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
/// том числе предмет, поставленный рукой; меняются место по порядку, длина раздела и час события, если его теперь видно
/// точнее (HourOf). Новый текст — новая запись, исчезнувший — запись удаляется, и ответ возвращает её целиком: клиент
/// называет человеку поля, которые пропали с ней.
/// Куски с одинаковым текстом узнаются по тексту и порядку: первый такой кусок раздела — первая такая запись по её месту.
/// Стало таких кусков меньше — остаются прежде всего записи с полями, проставленными рукой, а не просто первые.
/// </summary>
internal static partial class MemoryWriteBody
{
    private const string LayerDefault = "hot";

    private const string UpdatePlace =
        "UPDATE phoenix_records SET subject=?, body_chars=?, happened_at=?, ord=?, origin_chars=? WHERE id=?";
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
    /// Свести записи с текстом раздела в точке возврата: сбой назван в ответе (state = "failed"), сохранения не отменяет —
    /// кроме сбоя, вместе с которым пропала вся транзакция: тогда не записано ничего, и служба отказывает.
    /// state: "skipped" — клиент кусков не прислал; "no-table" — таблицы записей в базе нет; "done" — сведено.
    /// </summary>
    private static JsonObject SyncRecords(
        CardsConn conn, Progress p, Caller who, string section, string body, RecordsPart? part)
    {
        if (part is null) return new JsonObject { ["state"] = "skipped" };
        p.Step = "записи раздела";
        if (!BiteBroken("no-table-as-failure") && !HasTable(conn, "phoenix_records")) return new JsonObject { ["state"] = "no-table" };
        conn.Savepoint("memory_records");
        try
        {
            var done = MatchRecords(conn, who, section, body, part);
            conn.Release("memory_records");
            return done;
        }
        catch (Exception e) when (OnlyThisPart(conn, e))
        {
            if (BiteBroken("records-failure-loses-text")) conn.Rollback();
            else conn.RollbackTo("memory_records");
            return new JsonObject { ["state"] = "failed", ["reason"] = OneLine(e.Message) };
        }
    }

    /// <summary>Ответ: before и total — сколько записей было и стало · kept — сохранили номер · added — новых · removed —
    /// удалённые записи целиком; twin_kept у такой записи — осталась ли запись с тем же текстом и теми же полями рукой.
    /// </summary>
    private static JsonObject MatchRecords(CardsConn conn, Caller who, string section, string body, RecordsPart part)
    {
        // Куски обязаны складываться в текст раздела знак в знак: иначе записи помнили бы не то, что лежит в разделе
        var joined = string.Concat(part.Pieces.Select(x => x.Body));
        if (!string.Equals(joined, body, StringComparison.Ordinal) && !BiteBroken("pieces-not-checked"))
            throw new InvalidOperationException($"куски не складываются в текст раздела: {PyText.Length(joined)} знаков "
                                                + $"против {PyText.Length(body)}");
        var layered = HasColumn(conn, "phoenix_records", "layer");
        var rows = conn.Execute(
            "SELECT id, created_at, " + RecordFields + (layered ? ", layer" : "")
            + " FROM phoenix_records WHERE role=? AND section=? ORDER BY "
            + (BiteBroken("twins-order-lost") ? "ord DESC" : "ord, id"), who.Role, section);
        var wanted = part.Pieces.CountBy(x => x.Body, StringComparer.Ordinal).ToDictionary(StringComparer.Ordinal);
        var free = new Dictionary<string, Queue<SqliteRow>>(StringComparer.Ordinal);
        var same = new Dictionary<string, SqliteRow>(StringComparer.Ordinal);
        foreach (var twins in rows.GroupBy(x => TextOf(x["body"], "phoenix_records.body"), StringComparer.Ordinal))
        {
            var stay = twins.OrderBy(x => !BiteBroken("filled-twin-dropped") && HandFields(x, layered) == NoHandFields ? 1 : 0)
                .Take(wanted.GetValueOrDefault(twins.Key)).ToHashSet();
            free[twins.Key] = new Queue<SqliteRow>(twins.Where(stay.Contains));
            same[twins.Key] = twins.First();
        }

        var length = (long)PyText.Length(body);
        var kept = new HashSet<SqliteRow>();
        long place = 0, added = 0;
        foreach (var piece in part.Pieces)
        {
            place++;
            var chars = (long)PyText.Length(piece.Body);
            if (!BiteBroken("records-rebuilt-anew") && free.TryGetValue(piece.Body, out var queue) && queue.TryDequeue(out var row))
            {
                kept.Add(row);
                var subject = BiteBroken("subject-guessed-again") ? piece.Subject : Renamed(row["subject"], part);
                var hour = HourOf(row, piece.HappenedAt);
                if (Equals(row["subject"], subject) && Equals(row["body_chars"], chars) && Equals(row["happened_at"], hour)
                    && Equals(row["ord"], place) && Equals(row["origin_chars"], length)) continue;
                conn.Execute(UpdatePlace, subject, chars, hour, place, length, row["id"]);
                continue;
            }
            added++;
            // Одинаковых кусков больше, чем прежних записей: лишнему куску достаются поля его двойника, а не пустые
            var twin = BiteBroken("twin-fields-empty") ? null : same.GetValueOrDefault(piece.Body);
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
        foreach (var row in rows.Where(x => !kept.Contains(x)).OrderBy(x => (long)x["id"]!))
        {
            conn.Execute(DropRecord, row["id"]);
            var fields = HandFields(row, layered);
            removed.Add((JsonNode)new JsonObject
            {
                ["id"] = (long)row["id"]!,
                ["body"] = row["body"] as string,
                ["subject"] = row["subject"] as string,
                ["source"] = row["source"] as string,
                ["expiry_cond"] = row["expiry_cond"] as string,
                ["alive"] = row["alive"] as string,
                ["layer"] = layered ? row["layer"] as string : null,
                ["twin_kept"] = kept.Any(x => Equals(x["body"], row["body"])
                    && (BiteBroken("twin-fields-not-compared") || HandFields(x, layered) == fields)),
            });
        }
        return new JsonObject
        {
            ["state"] = "done",
            ["before"] = rows.Count,
            ["total"] = part.Pieces.Count,
            ["kept"] = kept.Count,
            ["added"] = added,
            ["removed"] = removed,
        };
    }

    private static object? Renamed(object? subject, RecordsPart part) =>
        !BiteBroken("old-name-kept") && subject is string name && part.Renamed.TryGetValue(name, out var current) ? current : subject;

    private static readonly (string, string, string, string, string) NoHandFields = ("", "", "active", "", LayerDefault);

    /// <summary>Поля, которые проставляет рука: источник, условие снятия, снята ли и почему, слой.</summary>
    private static (string, string, string, string, string) HandFields(SqliteRow row, bool layered) =>
        (row["source"] as string ?? "", row["expiry_cond"] as string ?? "", row["alive"] as string ?? "active",
         row["revoked_note"] as string ?? "", layered ? row["layer"] as string ?? LayerDefault : LayerDefault);

    /// <summary>
    /// Час события у записи с прежним текстом. Клиент угадывает его при каждом вызове, и у даты без года догадка со временем
    /// меняется: «25.12», записанное 24 декабря, сперва читается прошлым годом, а назавтра — нынешним. Новая догадка верна,
    /// пока её год не позже года самой записи: то же «15.01» через год читалось бы уже следующим январём.
    /// </summary>
    private static object? HourOf(SqliteRow row, string? guess)
    {
        var written = row["created_at"] as string ?? "";
        return guess is { Length: >= 4 } && written.Length >= 4 && (BiteBroken("later-year-taken") || string.CompareOrdinal(guess, 0, written, 0, 4) <= 0)
            ? (BiteBroken("old-hour-kept") ? row["happened_at"] : guess)
            : row["happened_at"];
    }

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
            Begin(conn, p);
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
                         conn => conn.Execute(BiteBroken("fields-wiped")
                             ? FieldsUpdate.Replace("COALESCE(?, source)", "?", StringComparison.Ordinal)
                             : FieldsUpdate, source, condition, subject, id, who.Role));
    }

    /// <summary>record-revoke: пометить запись снятой. Текст записи остаётся: чем снято, важнее самого снятия.</summary>
    private static int RunRecordRevoke(BodyOutput io, Caller who, JsonElement r)
    {
        const string lost = "запись НЕ помечена снятой";
        var id = ReqLong(r, "id");
        var note = Req(r, "note");
        OnlyOwn(io, who, lost);
        return OneRecord(io, who, lost, id, conn => conn.Execute(BiteBroken("stranger-record-revoked")
            ? RevokeUpdate.Replace("role=?", "? IS NOT NULL", StringComparison.Ordinal) : RevokeUpdate, Now(conn), note, id, who.Role));
    }

    /// <summary>Правка одной записи. Ответ: changed (1 или 0) и owner — чья это запись, когда у роли такой нет (null — записи
    /// с таким номером нет вовсе). Ноль строк — не успех: клиент обязан сказать «не сделано».</summary>
    private static int OneRecord(BodyOutput io, Caller who, string lost, long id, Action<CardsConn> change) =>
        Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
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
        var ids = ReqIds(r);
        OnlyOwn(io, who, lost);
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
            var at = Now(conn);
            foreach (var id in ids)
            {
                p.Step = $"запись #{id}";
                conn.Execute(LayerUpdate, to, at, who.Actor, id, who.Role, from);
                if (conn.RowCount != 1 && !BiteBroken("layer-half-moved"))
                    throw CardsCommon.Die(io, $"{lost}: запись #{id} роли {who.Role} больше не в слое {from} — память "
                                              + "изменена другим вызовом, пока шёл этот. Повтори вызов");
            }
            Commit(conn, p);
            return new JsonObject { ["dry_run"] = who.DryRun, ["changed"] = ids.Count, ["at"] = at };
        });
    }

    private static List<long> ReqIds(JsonElement r)
    {
        if (!r.TryGetProperty("ids", out var list) || list.ValueKind != JsonValueKind.Array || list.GetArrayLength() == 0)
            throw new BodyRequestException("в запросе нужен ключ «ids» (непустой список номеров)");
        var ids = new List<long>();
        foreach (var item in list.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Number || !item.TryGetInt64(out var id))
                throw new BodyRequestException("ключ «ids»: в списке не целое");
            ids.Add(id);
        }
        return ids;
    }

    private static long ReqLong(JsonElement r, string key) =>
        OptLong(r, key) ?? throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое)");
}
