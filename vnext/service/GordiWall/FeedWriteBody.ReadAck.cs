using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Подкоманда read-ack тела «feed-write»: подтверждение прочтения ленты по ключу выдачи, перенос do_ack из
/// scripts/read-messages.py (вызов с --ack). Ключ печатает читающий вызов того же скрипта (выдача — строка read_batches);
/// подтверждение двигает отметку прочитанного роли (read_cursors) и дописывает отрезок прочитанного (cursor_segments).
///
/// Всё подтверждение — одна записывающая транзакция, начатая BEGIN IMMEDIATE, как у скрипта: возврат отметки новым
/// чатом роли (scripts/read_mark.py) ждёт её замка, поэтому ключ прежнего чата, прочитанный до возврата, не сдвинет
/// отметку после него. Внутри транзакции по порядку:
///   ① погашенный ключ — строка read_batch_voids (нет таблицы — нет проверки): три строки отказа, откат, код 1;
///   ② выдача по ключу и роли — строка read_batches;
///   ③ отказы: выдачи нет — две строки «не найден»; у выдачи есть час подтверждения — строка «уже подтверждён»;
///      откат, код 1;
///   ④ новая отметка = max(прежняя, показано выдачей, а если показанное не записано — край выдачи); сдвиг отметки;
///   ⑤ час подтверждения у выдачи;
///   ⑥ отрезки [прежняя + 1 .. новая] в cursor_segments, если отметка выросла: записки, показанные заголовком (их
///      номера присылает клиент полем heads), — видом 'declared' со своим основанием, всё между ними — видом 'read';
///      номеров нет — один отрезок 'read'. Сбой записи — две строки предупреждения, отметку и час выдачи он НЕ
///      откатывает;
///   фиксация и одна строка «[ack] …».
/// События об отказе тело не пишет: его пишет клиент после ответа тела (служба тогда не ждёт замка этой транзакции).
/// Разбор командной строки, имя роли верхним регистром, путь базы, проверку колонок read_batches и печатаемые команды
/// (путь клиента — для строки «не найден»; команду чтения ленты с --db по правилу read_mark._reader_cmd — для строки
/// погашенного ключа) считает клиент и присылает готовыми. Команды чтения ленты нет (null) — у клиента не подключился
/// scripts/read_mark.py, и погашенный ключ не проверяется, как у прежнего скрипта без этого модуля.
/// Где скрипт падал трассировкой Python (база занята дольше пяти секунд, нет таблицы read_cursors или read_batches,
/// нет колонок запросов, отметка или край выдачи не целое, файл не база, путь — каталог, сбой записи отметки или
/// фиксации), тело отвечает одной строкой «тело feed-write: причина» и кодом 70 (исключение уходит в Bodies.Run);
/// незафиксированное откатывается закрытием соединения.
/// </summary>
internal static partial class FeedWriteBody
{
    /// <summary>Есть ли таблица погашенных ключей — как read_mark._tables: имя среди таблиц sqlite_master.</summary>
    private const string VoidsTableSeen = "SELECT name FROM sqlite_master WHERE type='table' AND name = 'read_batch_voids'";

    private const string VoidRow =
        "SELECT voided_at, chat_id, cursor_before, cursor_after FROM read_batch_voids WHERE token = ? AND role = ?";

    private const string BatchRow = "SELECT last_id, shown_max, acked_at FROM read_batches WHERE token = ? AND role = ?";

    private const string CursorRow = "SELECT last_read_id FROM read_cursors WHERE reader_role = ?";

    private const string MoveCursor =
        "UPDATE read_cursors SET last_read_id = ?, updated_at = datetime('now') WHERE reader_role = ?";

    private const string MarkBatch = "UPDATE read_batches SET acked_at = datetime('now') WHERE token = ?";

    private const string InsertSegment =
        "INSERT INTO cursor_segments (role, from_id, to_id, kind, at) VALUES (?, ?, ?, 'read', datetime('now'))";

    /// <summary>Основание отрезка, показанного заголовком. От прохода --pass-by-index отличается текстом: там роль
    /// отказалась читать тела, здесь записка обращена не к ней.</summary>
    private const string HeadsBasis = "обычное чтение: показано заголовком — записка не роли, не в копии и не всем";

    private const string HeadsAuthorized = "правило full-scan-every-tick";

    /// <summary>Запрос read-ack: путь базы, роль (уже верхним регистром), ключ как набран, команда чтения ленты или null,
    /// полный путь клиента, номера записок, показанных заголовком (прежний клиент поля не шлёт — пусто).</summary>
    private sealed record ReadAckArgs(string Db, string Role, string Token, string? Reader, string Client,
        List<long> Heads);

    /// <summary>Запрос подкоманды read-ack: у неё свой состав полей, разбор broadcast её не касается.</summary>
    private static bool IsReadAck(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() == "read-ack";

    private static ReadAckArgs ParseReadAck(JsonElement r) =>
        new(Req(r, "db"), Req(r, "role"), Req(r, "token"), OptText(r, "reader"), Req(r, "client"),
            r.TryGetProperty("heads", out var heads) && heads.ValueKind == JsonValueKind.Array
                ? heads.EnumerateArray().Select(e => e.GetInt64()).ToList()
                : []);

    /// <summary>Диапазон, разрезанный на куски подряд: показанное заголовком и всё остальное.</summary>
    private static IEnumerable<(long Low, long High, bool ByHead)> AckPieces(long low, long high, List<long> heads)
    {
        var passed = heads.ToHashSet();
        var start = low;
        for (var id = low; id <= high; id++)
        {
            if (id < high && passed.Contains(id + 1) == passed.Contains(id)) continue;
            yield return (start, id, passed.Contains(id));
            start = id + 1;
        }
    }

    private static int RunReadAck(JsonElement request, BodyOutput io)
    {
        var a = ParseReadAck(request);
        try
        {
            return ReadAck(io, a);
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>do_ack: порядок шагов — в описании класса выше; тексты отказов, предупреждения и строк [ack] — скрипта.
    /// Базы нет — «ERR: БД не найдена: путь» и код 1 (CardsCommon.Conn).</summary>
    private static int ReadAck(BodyOutput io, ReadAckArgs a)
    {
        // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: true);
        conn.Db.Exec("BEGIN IMMEDIATE");

        // ① погашенный ключ — до поиска выдачи: у погашенной выдачи час подтверждения уже стоит, и без этой проверки
        // роль услышала бы «уже подтверждён» вместо «отметку вернул новый чат»
        var refusal = a.Reader is null ? null : VoidRefusal(conn, a);
        if (refusal is not null)
        {
            io.PrintErr(refusal);
            conn.Rollback();
            return 1;
        }

        // ② выдача по ключу и роли
        var row = conn.One(BatchRow, a.Token, a.Role);

        // ③ отказы. «Чужой», «потраченный» и «опечатка» не различаются: ключ одноразовый, честный отказ заставит
        // перечитать выдачу — это дешевле ложного «прочитано»
        if (row is null)
        {
            var client = a.Client;
            io.PrintErr($"⛔ ACK ОТКЛОНЁН: токен «{a.Token}» для роли {a.Role} не найден "
                        + "(уже потрачен, чужой или опечатка). Отметка прочитанного НЕ сдвинута.");
            io.PrintErr($"   Перечитай батч: python {client} --role {a.Role}");
            conn.Rollback();
            return 1;
        }
        if (row[2] is not null)
        {
            io.PrintErr($"⛔ ACK ОТКЛОНЁН: токен «{a.Token}» уже подтверждён {PyText.Show(row[2])} UTC. "
                        + "Отметка прочитанного НЕ сдвинута.");
            conn.Rollback();
            return 1;
        }

        // ④ отметка двигается по ПОКАЗАННОМУ выдачей, а не по её краю: край — только когда показанное не записано.
        // Только вперёд: старая выдача (отметка уже дальше) гасится без отката отметки
        var top = row[1] ?? row[0];
        var cursor = conn.One(CursorRow, a.Role);
        var prev = cursor is null ? 0L : cursor[0];
        if (top is not long shown || prev is not long before)
            throw new InvalidOperationException(
                $"TypeError: '>' not supported between instances of '{PyTypeName(top)}' and '{PyTypeName(prev)}'");
        var next = Math.Max(before, shown);
        conn.Execute(MoveCursor, next, a.Role);

        // ⑤ час подтверждения у выдачи (строка остаётся следом, а не стирается)
        conn.Execute(MarkBatch, a.Token);

        // ⑥ отрезки прочитанного: здесь и только здесь известно, что показано, — диапазон между прежней отметкой и
        // новой. Сбой записи не глотается молча (тихий пропуск — ровно тот дефект, ради которого отрезок
        // пишется), но и главного не рушит: подтверждение чтения важнее учёта
        if (next > before)
        {
            try
            {
                foreach (var (low, high, byHead) in AckPieces(before + 1, next, a.Heads))
                {
                    if (byHead) conn.Execute(InsertDeclared, a.Role, low, high, HeadsBasis, HeadsAuthorized);
                    else conn.Execute(InsertSegment, a.Role, low, high);
                }
            }
            catch (SqliteException e) when (!e.TransactionLost)
            {
                io.PrintErr($"⚠️  отрезок [{PyText.Show(before + 1)}..{PyText.Show(next)}] НЕ записан в cursor_segments: "
                            + e.Message);
                io.PrintErr("   Отметка сдвинута, но след прохождения не сохранён — скажи @PROTO.");
            }
        }

        conn.Commit();
        io.Print(next == before
            ? $"[ack] {a.Role}: токен погашен, отметка прочитанного уже была на {PyText.Show(before)} — без изменений"
            : $"[ack] {a.Role}: {PyText.Show(before)} → {PyText.Show(next)}");
        return 0;
    }

    /// <summary>
    /// read_mark.void_refusal: текст отказа для погашенного ключа или null. Нет таблицы read_batch_voids, нет строки,
    /// сбой запроса — null (у скрипта сбой проверки ловился целиком и проверку пропускал). Номер чата — первые восемь
    /// знаков и «…»; номера нет (NULL или пусто) — «номер неизвестен»; номер не текст — null (у скрипта срез числа
    /// падал, и сбой так же пропускал проверку).
    /// </summary>
    private static string? VoidRefusal(CardsConn conn, ReadAckArgs a)
    {
        SqliteRow? row;
        try
        {
            if (conn.One(VoidsTableSeen) is null) return null;
            row = conn.One(VoidRow, a.Token, a.Role);
        }
        catch (SqliteException e) when (!e.TransactionLost)
        {
            return null;
        }
        if (row is null) return null;
        var chat = row[1];
        string who;
        if (!PyText.Truthy(chat)) who = "номер неизвестен";
        else if (chat is string text) who = $"номер {PyText.Head(text, 8)}…";
        else return null;
        var reader = a.Reader;
        return $"⛔ ACK ОТКЛОНЁН: ключ «{a.Token}» погашен {PyText.Show(row[0])} UTC — отметку прочитанного вернул "
               + $"новый чат роли {a.Role} (#{PyText.Show(row[2])} → #{PyText.Show(row[3])}, {who}). Отметка НЕ сдвинута:\n"
               + "   этот ключ перешагнул бы записки, которых новый чат ещё не видел.\n"
               + $"   👉 перечитай ленту — выдача придёт с новым ключом: {reader}";
    }

    /// <summary>Имя типа значения, как его называет Python в тексте TypeError.</summary>
    private static string PyTypeName(object? value) => value switch
    {
        null => "NoneType",
        long => "int",
        string => "str",
        _ => value.GetType().Name,
    };
}
