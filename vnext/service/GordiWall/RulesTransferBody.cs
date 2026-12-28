using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «rules-transfer»: правила соседнего контура ложатся в базу этого — запись, которую прежде делал сам
/// scripts/share-rules.py (--apply --invited). Клиент зовёт службу ПОЛУЧАТЕЛЯ: его базу пишет его служба.
/// Правила ложатся одной транзакцией, целиком или никак: новое появляется, у прежнего меняются текст, основание и источник, версия
/// растёт на единицу; замок, срок и статус прежнего правила остаются. Чем получатель попросил (invited) — часть основания, поэтому
/// слова эти видны и в правиле, и в журнале. На каждое правило — строка журнала правок того же вида, что у set-rule
/// (SetRuleBody.LogEdit), с именем контура-донора вместо роли. Замок донора не переносится: владелец получателя его не ставил,
/// и новое правило ложится с замком coord.
/// ⛔ Правило, которое у получателя заперто его владельцем, перенос не меняет: просьба роли — не слово её владельца. Есть хоть одно
/// такое — не ложится ничего, код 1 и их имена; сосед применяет такое правило у себя сам, своим set-rule.py.
/// Любой сбой — «тело rules-transfer: причина» и код 70, в базе не изменено ничего.
/// </summary>
internal static class RulesTransferBody
{
    private const string PutRule =
        "INSERT INTO rules (rule_key, body, locked_by, version, basis, authorized, source_ref, expiry_kind, status) "
        + "VALUES (?,?,'coord',1,?,?,?,'forever','active') "
        + "ON CONFLICT(rule_key) DO UPDATE SET body=excluded.body, basis=excluded.basis, source_ref=excluded.source_ref, "
        + "version=rules.version+1, updated_at=datetime('now')";

    public static int Run(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var (db, donor, when) = (FeedWriteBody.Req(request, "db"), FeedWriteBody.Req(request, "donor"), FeedWriteBody.Req(request, "when"));
        var invited = FeedWriteBody.Req(request, "invited");
        if (string.IsNullOrWhiteSpace(invited)) throw new BodyRequestException("ключ «invited» пуст: чем попросили, не названо");
        if (!request.TryGetProperty("rules", out var list) || list.ValueKind != JsonValueKind.Array || list.GetArrayLength() == 0)
            throw new BodyRequestException("в запросе нужен ключ «rules» (непустой список правил)");
        var rules = list.EnumerateArray()
            .Select(r => (Key: FeedWriteBody.Req(r, "key"), Body: FeedWriteBody.Req(r, "body")))
            .ToList();
        try
        {
            // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
            using var conn = CardsCommon.Conn(io, db, dry: false, writes: true);
            conn.Db.Exec("BEGIN IMMEDIATE");
            var ownerLocked = rules.Where(r => SetRuleBody.RuleRow(conn, r.Key) is { } row && SetRuleBody.OwnerLocked(row[1])).Select(r => r.Key).ToList();
            if (ownerLocked.Count > 0)
            {
                io.PrintErr($"заперто владельцем получателя: {string.Join(", ", ownerLocked)}");
                return 1;                 // транзакция не закреплена: с закрытием соединения её нет
            }
            foreach (var (key, body) in rules)
            {
                var old = SetRuleBody.RuleRow(conn, key);
                conn.Execute(PutRule, key, body, $"перенос из контура-донора {donor}; чем попросили: {invited}", "просьба получателя",
                    $"запрос соседа, перенос {when}");
                SetRuleBody.LogEdit(conn, $"контур {donor}", key, old);
            }
            conn.Commit();
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
        io.Print($"✅ Перенесено правил: {rules.Count} → {db}");
        return 0;
    }
}
