using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Подкоманда broadcast-ack тела «feed-write»: подтверждение объявлений, перенос _ack из scripts/read-broadcasts.py
/// (вызов с --ack). Показ и состояние подтверждений — в читающем теле feed-read (FeedReadBody.cs); подтверждение пишет
/// в базу, поэтому оно здесь, среди записей ленты.
/// Порядок — как у скрипта: таблица broadcast_acks заводится до проверки роли (FeedReadBody.EnsureAcksTable), затем на
/// каждый номер по порядку — поиск записки через вид messages_all (живая таблица, история и архив: объявление из архива
/// подтверждается так же, как живое) и строка печати; строки подтверждений пишутся одной транзакцией, которая
/// фиксируется один раз после всех номеров. Сбой посреди номеров (номер не помещается в 64 бита, база занята) —
/// напечатанные строки остаются, а записанное откатывается закрытием соединения; ответ — «тело feed-write: причина»
/// и код 70, как у прежней трассировки.
/// </summary>
internal static partial class FeedWriteBody
{
    /// <summary>Поиск записки по номеру — через вид, как у скрипта.</summary>
    private const string AckSource = "SELECT tags FROM messages_all WHERE id = ?";

    private const string InsertBroadcastAck = "INSERT OR IGNORE INTO broadcast_acks (message_id, role) VALUES (?, ?)";

    private sealed record AckArgs(string Db, string? Role, IReadOnlyList<JsonElement> Ids);

    /// <summary>Запрос подкоманды broadcast-ack: у неё свой состав полей, разбор broadcast её не касается.</summary>
    private static bool IsAck(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() == "broadcast-ack";

    private static AckArgs ParseAck(JsonElement r)
    {
        var db = Req(r, "db");
        var role = OptText(r, "role");
        return new AckArgs(db, role, Ids(r));
    }

    /// <summary>Номера записок из запроса: непустой список целых.</summary>
    private static List<JsonElement> Ids(JsonElement r)
    {
        if (!r.TryGetProperty("ids", out var list) || list.ValueKind != JsonValueKind.Array || list.GetArrayLength() == 0)
            throw new BodyRequestException("в запросе нужен ключ «ids» (непустой список целых)");
        var ids = new List<JsonElement>();
        foreach (var item in list.EnumerateArray())
        {
            // Целое любой длины: номер вне 64 бит у скрипта падал только в своё время, после строк до него
            var raw = item.ValueKind == JsonValueKind.Number ? item.GetRawText() : "";
            if (raw.Length == 0 || raw.Contains('.') || raw.Contains('e') || raw.Contains('E'))
                throw new BodyRequestException("ключ «ids»: в списке не целое");
            ids.Add(item.Clone());
        }
        return ids;
    }

    private static long MessageId(JsonElement item) => item.TryGetInt64(out var id)
        ? id
        : throw new InvalidOperationException("OverflowError: Python int too large to convert to SQLite INTEGER");

    private static int RunAck(JsonElement request, BodyOutput io)
    {
        var a = ParseAck(request);
        try
        {
            return Ack(io, a);
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>
    /// _ack: номер, которого нет в ленте, или записка не объявление и не призыв — строка пропуска и ничего не пишется;
    /// иначе INSERT OR IGNORE (повторное подтверждение строки не добавляет) и строка подтверждения с именем роли
    /// верхним регистром. Базы нет — «ERR: БД не найдена: путь» и код 1 (CardsCommon.Conn); роли нет — строка скрипта и код 1.
    /// </summary>
    private static int Ack(BodyOutput io, AckArgs a)
    {
        // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: true);
        FeedReadBody.EnsureAcksTable(conn);
        if (!PyText.Truthy(a.Role)) throw CardsCommon.Die(io, "ERR: --ack требует --role");
        var role = PyText.Upper(a.Role!);
        foreach (var item in a.Ids)
        {
            var mid = MessageId(item);
            var row = conn.One(AckSource, mid);
            if (row is null || !FeedReadBody.IsAckable(row[0]))
            {
                io.Print($"  ⚠️ #{PyText.Show(mid)} не broadcast — пропуск");
                continue;
            }
            conn.Execute(InsertBroadcastAck, mid, role);
            io.Print($"  ✅ #{PyText.Show(mid)} ACK от {role}");
        }
        conn.Commit();
        return 0;
    }
}
