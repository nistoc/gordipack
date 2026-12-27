namespace GordiWall;

/// <summary>
/// Касание нового чата роли — перенос read_mark.first_touch (scripts/read_mark.py). Зовут его два тела: чтение ленты
/// (read-feed, read-to-me, read-index; источник 'read-messages') и запись памяти роли (memory-write; источник
/// 'save-phoenix'). Источник ложится в chat_seen и в журнал.
///
/// Новый чат — номер чата (значение CLAUDE_CODE_SESSION_ID, присланное клиентом; strip и lower, пустое — нет номера),
/// которого ещё нет в chat_seen за этой ролью и который не записан в реестре чатов за другой ролью. Своему новому чату
/// отметка прочитанного возвращается к снимку при сохранении памяти (последняя строка phoenix_read_marks), если прежний
/// чат успел подтвердить ленту дальше снимка; неподтверждённые выдачи ключей прежнего чата гасятся; строка chat_seen
/// пишется всегда, даже без снимка. Всё это — одна транзакция BEGIN IMMEDIATE, а проверка chat_seen повторяется уже под
/// её замком: параллельные вызовы одного чата дают один возврат. Запись памяти зовёт касание ВНУТРИ своей транзакции
/// (Inside): возврат отметки, текст раздела и снимок отметки записываются вместе или никак.
///
/// Сбой касания ДО фиксации (база занята дольше пяти секунд, не целое там, где сравнивают, и прочее) становится одной
/// строкой «⚠️ проверка нового чата НЕ выполнилась (причина) — отметка прочитанного не тронута», и чтение идёт дальше —
/// как у клиента. Сбой ПОСЛЕ фиксации (подсчёт окна возврата) тоже заменяет все строки одной, но она говорит, что
/// записано: при возврате — что отметка уже возвращена назад, а строки о возврате собрать не удалось (FailLine).
/// Признаки touched и mark_returned тогда true — по исходу, а не по строкам.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string TouchSource = "read-messages";

    /// <summary>Что нужно касанию от запроса: номер чата, роль, источник и три куска команд для подсказок (они
    /// печатаются только при номере чата, без него — null). Inside — транзакция уже открыта вызывающим: касание идёт в
    /// точке возврата, а фиксирует его вызывающий.</summary>
    internal sealed record TouchArgs(
        string? Chat, string Role, string Source, string? ReaderScript, string? DbOption, string? DbQ,
        bool Inside = false);

    private const string TablesList = "SELECT name FROM sqlite_master WHERE type='table'";

    private const string ChatSeenRow = "SELECT 1 FROM chat_seen WHERE role = ? AND chat_id = ?";

    private const string ChatOwners =
        "SELECT DISTINCT upper(role) FROM role_sessions WHERE lower(trim(transcript_id)) = ? ORDER BY 1";

    private const string ChatOwnerHistory =
        "SELECT role FROM role_sessions_history WHERE lower(trim(transcript_id)) = ? ORDER BY id DESC LIMIT 1";

    private const string LatestMark =
        "SELECT id, read_mark, at, how FROM phoenix_read_marks WHERE role = ? ORDER BY id DESC LIMIT 1";

    private const string OpenBatches =
        "SELECT token, last_id FROM read_batches WHERE role = ? AND acked_at IS NULL AND last_id > ?";

    private const string InsertVoid =
        "INSERT OR IGNORE INTO read_batch_voids (token, role, chat_id, cursor_before, cursor_after, batch_last_id) "
        + "VALUES (?,?,?,?,?,?)";

    private const string InsertReturnAudit =
        "INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?, 'read_mark_return', ?, ?)";

    private const string InsertChatSeen =
        "INSERT INTO chat_seen (role, chat_id, cursor_before, cursor_after, mark_id, source) VALUES (?,?,?,?,?,?)";

    private const string WindowInFeed =
        "SELECT COUNT(*), COALESCE(SUM(length(CAST(body_md AS BLOB))), 0) FROM messages WHERE id > ? AND id <= ?";

    private const string WindowInArchive = "SELECT COUNT(*) FROM messages_archive WHERE id > ? AND id <= ?";

    /// <summary>Таблицы, без которых касания нет: снимки отметки, касания чатов, погашенные ключи.</summary>
    private static readonly string[] TouchTables = ["phoenix_read_marks", "chat_seen", "read_batch_voids"];

    /// <summary>Окно возврата больше этого — строка с советом начать с обзора.</summary>
    private const long BigWindowNotes = 50;

    private const long BigWindowBytes = 200 * 1024;

    /// <summary>
    /// Строки касания и исход: Touched — касание записано в этом вызове; Returned — оно вернуло отметку
    /// прочитанного назад. Признак возврата берётся из исхода, а не из текста строк: при сбое после фиксации строки
    /// заменены одной ⚠️, а возврат уже записан.
    /// </summary>
    internal sealed record TouchResult(List<string> Lines, bool Touched, bool Returned)
    {
        public static readonly TouchResult None = new([], false, false);
    }

    /// <summary>Касание при чтении ленты.</summary>
    private static TouchResult TouchNewChat(CardsConn conn, ReadModeArgs a) =>
        TouchNewChat(conn, new TouchArgs(a.Chat, a.Role, TouchSource, a.ReaderScript, a.DbOption, a.DbQ));

    /// <summary>Касание; сбой — одна строка ⚠️, вызов идёт дальше.</summary>
    internal static TouchResult TouchNewChat(CardsConn conn, TouchArgs a)
    {
        var committed = false;
        var returned = false;
        try
        {
            var lines = FirstTouch(conn, a, lowered =>
            {
                committed = true;
                returned = lowered;
            });
            return new TouchResult(lines, committed, returned);
        }
        catch (Exception e)
        {
            // Транзакция касания не должна пережить сбой: дальше идёт своя запись вызова, и её фиксация унесла бы
            // недописанное касание. Внутри FirstTouch откат уже был; здесь — на случай, если сам откат не прошёл.
            // Чужую транзакцию (Inside) касание не трогает: её судьбу решает вызывающий
            try
            {
                if (!a.Inside) conn.Rollback();
            }
            catch (SqliteException)
            {
                // откатить нечем — соединение закроется с откатом
            }
            var text = e is PyError py ? py.Text : e.Message;
            return new TouchResult([FailLine(text, committed, returned)], committed, returned);
        }
    }

    /// <summary>Строка сбоя касания. До фиксации не записано ничего; после фиксации касание записано, а при возврате
    /// отметка прочитанного уже возвращена назад — сказать «не тронута» тогда было бы неправдой.</summary>
    private static string FailLine(string text, bool committed, bool returned) =>
        !committed
            ? $"⚠️ проверка нового чата НЕ выполнилась ({text}) — отметка прочитанного не тронута"
            : returned
                ? $"⚠️ возврат отметки прочитанного новым чатом ЗАПИСАН, но строки о нём собрать не удалось ({text}) — "
                  + "отметка уже возвращена назад и повторно не придёт"
                : $"⚠️ касание нового чата записано, но его строки собрать не удалось ({text}) — отметка прочитанного "
                  + "не тронута";

    /// <summary>read_mark.chat_id: номер чата без пробелов по краям и в нижнем регистре; пустой — нет номера.</summary>
    internal static string? ChatOf(string? raw)
    {
        var value = PyText.Lower(PyText.Strip(raw ?? ""));
        return value.Length == 0 ? null : value;
    }

    /// <summary>Отменить касание: своя транзакция откатывается целиком, внутри чужой — только до точки возврата.</summary>
    private static void CancelTouch(CardsConn conn, bool inside)
    {
        if (!inside)
        {
            conn.Rollback();
            return;
        }
        conn.RollbackTo("new_chat");
    }

    private static void KeepTouch(CardsConn conn, bool inside)
    {
        if (inside) conn.Release("new_chat");
        else conn.Commit();
    }

    private static HashSet<string> TableNames(CardsConn conn) =>
        conn.Execute(TablesList).Select(r => r[0]).OfType<string>().ToHashSet(StringComparer.Ordinal);

    /// <summary>read_mark.first_touch(conn, role, источник): строки для печати; пустой список — ничего не случилось.
    /// onCommit зовётся сразу после записи касания; его значение — вернуло ли оно отметку назад.</summary>
    private static List<string> FirstTouch(CardsConn conn, TouchArgs a, Action<bool> onCommit)
    {
        var chat = ChatOf(a.Chat);
        if (chat is null) return [];
        var have = TableNames(conn);
        if (!TouchTables.All(have.Contains)) return [];
        var role = PyText.Upper(a.Role);
        if (conn.One(ChatSeenRow, role, chat) is not null) return [];
        var (foreign, mineToo) = ForeignOwners(conn, chat, role);
        // чужой чат: ни возврата, ни строки chat_seen
        if (foreign.Count > 0)
        {
            if (!mineToo) return [];
            return [$"⚠️ отметка прочитанного не возвращается: номер чата {PyText.Head(chat, 8)}… записан в реестре чатов "
                    + $"и за {role}, и за {PyText.JoinStr(", ", foreign)} — такой чат чужой для каждой из них. "
                    + "Оставь номер за одной ролью"];
        }

        if (a.Inside) conn.Savepoint("new_chat");
        else conn.Db.Exec("BEGIN IMMEDIATE");
        object? cur;
        SqliteRow? mark;
        object? fresh;
        bool lower;
        var voided = 0;
        try
        {
            // повторная проверка под замком: параллельные вызовы одного чата дают один возврат
            if (conn.One(ChatSeenRow, role, chat) is not null)
            {
                CancelTouch(conn, a.Inside);
                return [];
            }
            cur = conn.One(CursorRow, role)?[0];
            // роль не заведена — заводит только --register
            if (cur is null)
            {
                CancelTouch(conn, a.Inside);
                return [];
            }
            mark = conn.One(LatestMark, role);
            // new = min(cur, mark[1]): min у Python сравнивает «mark[1] < cur»; без снимка — cur
            lower = mark is not null && PyLess("<", mark[1], cur);
            fresh = lower ? mark![1] : cur;
            if (lower)
            {
                conn.Execute(MoveCursor, fresh, role);
                if (TableNames(conn).Contains("read_batches"))
                {
                    var open = conn.Execute(OpenBatches, role, fresh);
                    foreach (var batch in open)
                    {
                        conn.Execute(InsertVoid, batch[0], role, chat, cur, fresh, batch[1]);
                        conn.Execute(MarkBatch, batch[0]);
                    }
                    voided = open.Count;
                }
                var snap = mark!;
                conn.Execute(InsertReturnAudit, role, $"read_cursors.{role}",
                    $"новый чат {chat} ({a.Source}): отметка #{PyText.Show(cur)} → #{PyText.Show(fresh)} по снимку "
                    + $"id={PyText.Show(snap[0])} ({PyText.Show(snap[2])} UTC, {PyText.Show(snap[3])}); погашено выдач: {voided}");
            }
            conn.Execute(InsertChatSeen, role, chat, cur, fresh, mark?[0], a.Source);
            KeepTouch(conn, a.Inside);
        }
        catch (Exception)
        {
            CancelTouch(conn, a.Inside);
            throw;
        }
        onCommit(lower);

        var number = PyText.Head(chat, 8);
        if (mark is null)
            return [$"↩ новый чат роли {role} (номер {number}…): снимка отметки прочитанного ещё нет — "
                    + "он появится с первым сохранением раздела state"];
        if (!lower)
            return [$"↩ новый чат роли {role} (номер {number}…): возвращать нечего — после сохранения "
                    + $"памяти ({PyText.Show(mark[2])} UTC) прежний чат ленту дальше #{PyText.Show(cur)} не подтверждал"];
        var lines = new List<string>
        {
            $"{ReturnedPrefix} #{PyText.Show(cur)} → #{PyText.Show(fresh)}: это новый чат роли {role} "
            + $"(номер {number}…), а прежний подтверждал ленту после сохранения памяти ({PyText.Show(mark[2])} UTC).",
        };
        if (voided > 0)
            lines.Add($"   погашено неподтверждённых выдач прежнего чата: {voided} — их ключи отметку больше не сдвинут");
        lines.AddRange(WindowLines(conn, a, role, fresh, cur));
        // у чтения ленты этой строки нет: вызов и есть чтение ленты
        if (a.Source is not "read-messages")
            lines.Add($"   👉 прочитай ленту: python {a.ReaderScript} --role {role}{a.DbOption}");
        return lines;
    }

    /// <summary>
    /// read_mark.foreign_owners: (роли, за которыми номер записан, кроме этой; записан ли он и за этой). Текущие записи
    /// role_sessions решают; история — только последняя запись номера и только когда в role_sessions его нет. Нет колонки
    /// или таблицы (OperationalError) — владельцев нет.
    /// </summary>
    internal static (List<object?> Foreign, bool MineToo) ForeignOwners(CardsConn conn, string chat, string role)
    {
        List<object?> owners;
        try
        {
            var rows = conn.Execute(conn.One(ChatOwnerHistory, chat) is null ? ChatOwners : ChatOwnerHistory, chat);
            if (rows.Count > 0)
            {
                owners = rows.Select(r => r[0]).ToList();
            }
            else
            {
                var row = conn.One(ChatOwnerHistory, chat);
                owners = [];
                if (row is not null) owners.Add(UpperOf(row[0]));
            }
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            owners = [];
        }
        return (owners.Where(o => !(o is string s && s == role)).ToList(), owners.Any(o => o is string s && s == role));
    }

    /// <summary>значение.upper() у Python: у не-строки метода нет — AttributeError.</summary>
    private static string UpperOf(object? value) =>
        value is string s
            ? PyText.Upper(s)
            : throw new PyError("AttributeError", $"'{PyText.TypeName(value)}' object has no attribute 'upper'");

    /// <summary>
    /// a &lt; b (или &lt;=) у Python для значений полей: два целых — по значению, две строки — по кодовым точкам, иначе
    /// TypeError с видами обоих, как у Python.
    /// </summary>
    private static bool PyLess(string op, object? a, object? b)
    {
        var orEqual = op == "<=";
        return (a, b) switch
        {
            (long x, long y) => orEqual ? x <= y : x < y,
            (string x, string y) => orEqual ? PyText.CompareCodePoints(x, y) <= 0 : PyText.CompareCodePoints(x, y) < 0,
            _ => throw new PyError("TypeError",
                $"'{op}' not supported between instances of '{PyText.TypeName(a)}' and '{PyText.TypeName(b)}'"),
        };
    }

    /// <summary>low + 1 у Python: целое — следующее; строка — TypeError склейки.</summary>
    private static string NextOf(object? low) => low switch
    {
        long x => (x + 1).ToString(System.Globalization.CultureInfo.InvariantCulture),
        string => throw new PyError("TypeError", "can only concatenate str (not \"int\") to str"),
        _ => throw new PyError("TypeError",
            $"unsupported operand type(s) for +: '{PyText.TypeName(low)}' and 'int'"),
    };

    /// <summary>read_mark._window_lines: что станет с окном (low, high] после возврата отметки.</summary>
    private static List<string> WindowLines(CardsConn conn, TouchArgs a, string role, object? low, object? high)
    {
        var feed = conn.One(WindowInFeed, low, high)!;
        var n = (long)feed[0]!;
        var size = (long)feed[1]!;
        long archived;
        try
        {
            archived = (long)conn.One(WindowInArchive, low, high)![0]!;
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            archived = 0;
        }
        var lines = new List<string>();
        if (n != 0)
        {
            var tail = archived != 0 ? " (кроме ушедших в архив — строка ниже)" : "";
            lines.Add($"   записки #{NextOf(low)}…#{PyText.Show(high)} придут снова{tail} — их читал прежний чат, этот их не видел");
        }
        // окно ушло из ленты мимо архива (строки удалены): обещать «придут снова» было бы неправдой
        if (n == 0 && archived == 0)
            lines.Add($"   ⚠️ записок окна #{NextOf(low)}…#{PyText.Show(high)} нет ни в ленте, ни в архиве — показать нечего; "
                      + $"отметка всё равно на #{PyText.Show(low)}");
        if (archived != 0)
            lines.Add($"   📦 из окна уже в архиве: {archived} — лента их не покажет, читать запросом:\n"
                      + $"      python {a.DbQ}{a.DbOption} \"SELECT id, writer_role, timestamp, body_md "
                      + $"FROM messages_archive WHERE id > {PyText.Show(low)} AND id <= {PyText.Show(high)} ORDER BY id\"");
        if (n > BigWindowNotes || size > BigWindowBytes)
            lines.Add($"   ⚠️ окно большое: {n} записок, {size / 1024} КБ — начни с обзора: "
                      + $"python {a.ReaderScript} --role {role} --wake{a.DbOption}");
        return lines;
    }
}
