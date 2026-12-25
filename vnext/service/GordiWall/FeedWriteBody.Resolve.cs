using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Подкоманда resolve тела «feed-write»: пометка «исправлено» (messages.resolved = 1) у записок об ошибке двойной записи
/// (тег DWERR), перенос _resolve из scripts/check-errors.py (вызов с --resolve). Показ открытых ошибок и счёт по ролям читает
/// сам клиент через режим read.
/// На каждый номер по порядку — запись и строка печати; фиксация одна, после всех номеров. Столбца resolved нет (старая база) —
/// он заводится той же транзакцией. Сбой посреди номеров — напечатанные строки остаются, а записанное откатывается закрытием
/// соединения; ответ — «тело feed-write: причина» и код 70, как у прежней трассировки.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string AddResolved = "ALTER TABLE messages ADD COLUMN resolved INTEGER DEFAULT 0";

    /// <summary>Записку без тега DWERR не помечает: номер мог быть набран с ошибкой.</summary>
    private const string MarkResolved = "UPDATE messages SET resolved = 1 WHERE id = ? AND tags LIKE '%\"DWERR\"%'";

    /// <summary>Запрос подкоманды resolve: у неё свой состав полей, разбор broadcast её не касается.</summary>
    private static bool IsResolve(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() == "resolve";

    private static int RunResolve(JsonElement request, BodyOutput io)
    {
        var (db, ids) = (Req(request, "db"), Ids(request));
        try
        {
            return Resolve(io, db, ids);
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    private static int Resolve(BodyOutput io, string db, List<JsonElement> ids)
    {
        // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
        using var conn = CardsCommon.Conn(io, db, dry: false, writes: true);
        conn.Db.Exec("BEGIN IMMEDIATE");
        if (!conn.Db.Query("PRAGMA table_info(messages)").Any(column => column[1] is "resolved")) conn.Db.Exec(AddResolved);
        foreach (var item in ids)
        {
            var id = MessageId(item);
            conn.Execute(MarkResolved, id);
            io.Print(conn.RowCount > 0
                ? $"  ✅ #{PyText.Show(id)} resolved"
                : $"  ⚠️  #{PyText.Show(id)} не найден или не DWERR");
        }
        conn.Commit();
        return 0;
    }
}
