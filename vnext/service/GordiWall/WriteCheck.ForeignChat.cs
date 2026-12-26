namespace GordiWall;

/// <summary>
/// Чужая роль: номер чата записан в реестре чатов за другой ролью, а за пишущей — нет. Владельцев номера называет та же
/// функция, что и при чтении ленты, но судят здесь мягче: номер, записанный за двумя ролями, — свой для обеих, иначе чат,
/// переведённый к новой роли, не смог бы писать вовсе. Номер неизвестен или в реестре его нет (терминал, новый чат роли,
/// второй её чат) — пишется.
/// </summary>
internal sealed class ForeignChatCheck : IWriteCheck
{
    public string Key => "foreign-chat";

    public string? Refuse(CardsConn conn, WriteItem item)
    {
        if (FeedWriteBody.ChatOf(item.Chat) is not { } chat) return WriteChecks.BiteBroken("unknown-refused") ? "номера нет" : null;
        var hand = PyText.Upper(item.Hand);
        var (owners, mineToo) = FeedWriteBody.ForeignOwners(conn, chat, hand);
        if (owners.Count == 0 || (mineToo && !WriteChecks.BiteBroken("mine-ignored"))) return null;
        return $"этот чат ({PyText.Head(chat, 8)}…) записан за ролью {PyText.JoinStr(", ", owners)}, а пишет он от имени {hand}.\n"
               + $"   👉 назови свою роль: {item.HandKey}{PyText.Show(owners[0])}\n"
               + $"   👉 чат перевели к роли {hand} — сперва запиши это: signal-templates.py --role {hand} "
               + "--set-address \"<имя чата [код]>\" --session-id \"<local_…>\"";
    }
}
