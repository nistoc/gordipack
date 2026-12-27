namespace GordiWall;

/// <summary>
/// Снимок отметки прочитанного при сохранении памяти роли (до переноса — функция remember модуля read_mark.py). К этому
/// снимку отметку вернёт следующий новый чат роли (FeedWriteBody.ReadTouch.cs). Зовёт его тело memory-write, строка ложится
/// В ТРАНЗАКЦИИ ВЫЗЫВАЮЩЕГО: снимок и текст раздела записываются вместе или никак.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string InsertSnapshot =
        "INSERT INTO phoenix_read_marks (role, at, read_mark, how, chat_id, actor) VALUES (?,?,?,?,?,?)";

    /// <summary>
    /// Записать снимок; возвращает строки для печати. Пустой список — снимку не на чем стоять, и сказать не о чем: рука
    /// чужая, таблиц снимка нет, роль ленту не читает, чат записан только за другой ролью. Чат, за которым не прошла
    /// проверка нового чата (нет строки chat_seen), снимка не пишет и говорит об этом: снимок лёг бы на не возвращённую
    /// отметку. at — час записи памяти: порядок «сохранила → прочитала» решает база.
    /// </summary>
    internal static List<string> RememberMark(CardsConn conn, TouchArgs a, string actor, string how, string at)
    {
        var role = PyText.Upper(a.Role);
        var hand = PyText.Upper(actor);
        if (hand != role || !TouchTables.All(TableNames(conn).Contains)) return [];
        if (conn.One(CursorRow, role)?[0] is not { } cur) return [];
        var chat = ChatOf(a.Chat);
        if (chat is not null)
        {
            var (foreign, mineToo) = ForeignOwners(conn, chat, role);
            if (foreign.Count > 0 && role.Length == 0)
                return !mineToo
                    ? []
                    : [$"⚠️ снимок отметки прочитанного не записан: номер чата {PyText.Head(chat, 8)}… записан в реестре "
                       + $"чатов и за {role}, и за {PyText.JoinStr(", ", foreign)} — такой чат чужой для каждой из них. "
                       + "Оставь номер за одной ролью"];
            if (conn.One(ChatSeenRow, role, chat) is null)
                return ["⚠️ снимок отметки прочитанного НЕ записан: проверка нового чата для этого чата не прошла. "
                        + "Прочитай ленту, затем сохрани state снова: "
                        + $"python {a.ReaderScript} --role {role}{a.DbOption}"];
        }
        conn.Execute(InsertSnapshot, role, at, cur, how, chat, hand);
        return [$"📌 вместе с памятью запомнена отметка прочитанного #{PyText.Show(cur)}: новый чат роли вернётся к ней"];
    }
}
