using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace GordiWall;

/// <summary>
/// Подкоманда note тела «feed-write»: запись записки в ленту, перенесённая из scripts/write-message.py. Переехала ТОЛЬКО
/// запись в базу. Проверки до записи (ключи, незакрытый блок кода, словарь адресатов, повтор тела, своё письмо в
/// --reviewed), подпись времени и вся печать для человека остались в скрипте. Скрипт присылает готовое: тело с подписью,
/// теги текстом json, время строки ленты (то же, что он поставил в подпись), разобранные имена адресатов и писем,
/// заготовку статуса роли с местом номера {id}.
/// Одна транзакция, порядок — как у скрипта: строка ленты; resolved у цели ответа там, где цель лежит (лента, архив по
/// возрасту, ретро-импорт); связь с тредом; связь с задачей; адресаты; отметки разбора писем; статус роли по --poll;
/// подтверждение объявления по --ack. Любой сбой внутри — откат всего, одна строка в поток ошибок, начинающаяся словами
/// «записка НЕ записана» (без записки — «статус роли НЕ записан»), и код 70. Таблиц на ходу служба не заводит: их нет —
/// это сбой, а не повод создать.
/// После фиксации — второй шаг, отдельный: статус роли «записка №: первая строка». Его сбой записку не отменяет: код 0,
/// в ответе status = "failed" и причина словами.
/// Ответ — ровно одна строка JSON в стандартный вывод (поля — в Answer ниже); печатает по нему скрипт.
/// Холостой прогон — копия базы в памяти (CardsCommon.Conn, dry): номер в ответе — тот, который записка получила бы.
/// Время: строка ленты — из запроса; отметка разбора, статус роли и подтверждение — datetime('now') базы в момент
/// вставки, тем же текстом запроса, что был у скрипта.
/// </summary>
internal static partial class FeedWriteBody
{
    /// <summary>Место номера записки в заготовке статуса роли: служба подставляет номер вместо первого вхождения.</summary>
    private const string IdMark = "{id}";

    // Запросы — дословно как у скрипта
    private const string InsertThread = "INSERT OR REPLACE INTO message_thread (message_id, reply_to, thread_id, kind,"
                                        + " linked_by) VALUES (?, ?, COALESCE((SELECT thread_id FROM message_thread"
                                        + " WHERE message_id = ?), ?), ?, ?)";
    private const string InsertTask = "INSERT OR REPLACE INTO message_task (message_id, task_id, linked_by)"
                                      + " VALUES (?, ?, ?)";
    private const string InsertAddressee = "INSERT OR REPLACE INTO message_addressee "
                                           + "(message_id, role, kind, linked_by) VALUES (?, ?, ?, 'field')";
    private const string InsertReviewed = "INSERT OR REPLACE INTO bridge_reviewed (file_name, role, note_id, at)"
                                          + " VALUES (?, ?, ?, datetime('now'))";
    private const string UpsertPoll = "INSERT INTO role_status (role, status, updated_at) VALUES (?, ?, datetime('now')) "
                                      + "ON CONFLICT(role) DO UPDATE SET status=excluded.status, updated_at=datetime('now')";
    private const string AckSeen = "SELECT 1 FROM broadcast_acks WHERE message_id=? AND role=?";
    private const string InsertAck = "INSERT INTO broadcast_acks (message_id, role, acked_at) "
                                     + "VALUES (?, ?, datetime('now'))";
    private const string UpsertStatus = "INSERT INTO role_status (role, status, updated_at) "
                                        + "VALUES (?, ?, datetime('now')) "
                                        + "ON CONFLICT(role) DO UPDATE SET status = excluded.status, "
                                        + "updated_at = excluded.updated_at";

    /// <summary>Где может лежать записка по номеру — как ИСТОЧНИКИ у scripts/mezo_refs.py, в том же порядке.</summary>
    private static readonly (string Name, string Table)[] Sources =
        [("live", "messages"), ("archive", "messages_archive"), ("history", "messages_history")];

    // Кириллица в ответе — как есть, без \uXXXX: ответ читает и человек, разбирая сбой
    internal static readonly JsonSerializerOptions AnswerJson = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        WriteIndented = false,
    };

    // ───────────── запрос ─────────────

    private sealed record NoteArgs(string Db, bool DryRun, string Role, NotePart? Note, string? Poll);

    private sealed record NotePart(
        string Body, string Tags, string Priority, string Timestamp, string? AddressedBy, bool Broadcast,
        long? ReplyTo, bool Resolves, long? Task, IReadOnlyList<string> To, IReadOnlyList<string> Cc,
        IReadOnlyList<string> Reviewed, long? Ack, string? StatusTemplate);

    /// <summary>Запрос подкоманды note: у неё свой состав полей, разбор broadcast её не касается.</summary>
    private static bool IsNote(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() == "note";

    private static NoteArgs ParseNote(JsonElement r)
    {
        var db = Req(r, "db");
        var dry = Flag(r, "dry_run");
        var role = Req(r, "role");
        if (!r.TryGetProperty("note", out var n) || n.ValueKind is not (JsonValueKind.Object or JsonValueKind.Null))
            throw new BodyRequestException("в запросе нужен ключ «note» (объект или null)");
        NotePart? note = null;
        if (n.ValueKind == JsonValueKind.Object)
        {
            note = new NotePart(Req(n, "body"), Req(n, "tags"), Req(n, "priority"), Req(n, "timestamp"),
                                OptText(n, "addressed_by"), Flag(n, "broadcast"), OptLong(n, "reply_to"),
                                Flag(n, "resolves"), OptLong(n, "task"), Texts(n, "to"), Texts(n, "cc"),
                                Texts(n, "reviewed"), OptLong(n, "ack"), OptText(n, "status_template"));
            if (note.StatusTemplate is { } template && !template.Contains(IdMark, StringComparison.Ordinal))
                throw new BodyRequestException($"ключ «status_template»: в заготовке нет места номера {IdMark}");
        }
        var poll = OptText(r, "poll");
        if (note is null && poll is null)
            throw new BodyRequestException("в запросе нет ни записки («note»), ни статуса роли («poll») — писать нечего");
        return new NoteArgs(db, dry, role, note, poll);
    }

    internal static string? OptText(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.String or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка или null)");
        return v.ValueKind == JsonValueKind.Null ? null : v.GetString();
    }

    internal static long? OptLong(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (!v.TryGetInt64(out var number))
            throw new BodyRequestException($"ключ «{key}»: нужно целое, которое помещается в 64 бита");
        return number;
    }

    private static List<string> Texts(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.Array)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (список строк)");
        var list = new List<string>();
        foreach (var item in v.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.String)
                throw new BodyRequestException($"ключ «{key}»: в списке не строка");
            list.Add(item.GetString()!);
        }
        return list;
    }

    // ───────────── исполнение ─────────────

    private static int RunNote(JsonElement request, BodyOutput io)
    {
        var a = ParseNote(request);
        var item = new WriteItem(a.Db, a.DryRun, a.Note is null ? "feed:poll" : "feed:note", a.Role, "--role ",
            WriteChecks.ChatIn(request), WriteChecks.Texts(("текст", a.Note?.Body), ("статус роли", a.Poll)))
        {
            To = a.Note is null ? [] : WriteChecks.BiteBroken("copies-too") ? [.. a.Note.To, .. a.Note.Cc] : a.Note.To,
            Card = a.Note?.Task,
        };
        try
        {
            return Note(io, a, item);
        }
        catch (CardsExit e)
        {
            return WriteRefusals.Count(item, e);
        }
    }

    /// <summary>
    /// Запись одной транзакцией и второй шаг. Базы нет — «ERR: БД не найдена: путь» и код 1 (CardsCommon.Conn); прочие
    /// сбои — строка Refuse и код 70. Ответ — одна строка JSON:
    /// id (номер записки или null без записки) · dry_run · resolves ("set", "missing" или null — не просили) и
    /// resolves_source (live, archive, history или null) · thread и task (записана ли связь) · addressees (сколько строк
    /// адресатов) · reviewed (имена писем, отмеченных разобранными, по порядку) · poll (записан ли статус по --poll) ·
    /// ack ("set", "already", "missing" или null — не просили) · status ("set", "failed" или null — второго шага не было)
    /// и status_reason (причина словами при "failed").
    /// </summary>
    private static int Note(BodyOutput io, NoteArgs a, WriteItem item)
    {
        var lost = a.Note is null ? "статус роли НЕ записан" : "записка НЕ записана";
        CardsConn conn;
        try
        {
            // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
            conn = CardsCommon.Conn(io, a.Db, dry: a.DryRun, writes: true);
        }
        catch (Exception e) when (e is not CardsExit)
        {
            return Refuse(io, lost, "открытие базы", e);
        }
        using (conn)
        {
            long? id = null;
            string? resolves = null, resolvesSource = null, ack = null, status = null, statusReason = null;
            bool thread = false, task = false, polled = false;
            var addressees = 0;
            var reviewed = new List<string>();
            var step = "запись";
            try
            {
                if (!WriteChecks.BiteBroken("no-call-note")) WriteChecks.Before(io, conn, item, $"⛔ {lost}");
                if (a.Note is { } n)
                {
                    step = "строка ленты";
                    var noteId = InsertNote(conn, a.Role, n);
                    id = noteId;
                    if (n.Resolves && n.ReplyTo is { } target)
                    {
                        // resolved ставится ТАМ, где цель лежит: UPDATE одной живой ленты менял бы у унесённой ноль строк
                        step = "отметка resolved у цели ответа";
                        if (FindNote(conn, target) is { } source)
                        {
                            conn.Execute($"UPDATE {source.Table} SET resolved = 1 WHERE id = ?", target);
                            resolves = "set";
                            resolvesSource = source.Name;
                        }
                        else resolves = "missing";
                    }
                    if (n.ReplyTo is { } replyTo)
                    {
                        step = "связь с тредом";
                        conn.Execute(InsertThread, noteId, replyTo, replyTo, replyTo, "answer", "field");
                        thread = true;
                    }
                    if (n.Task is { } taskId)
                    {
                        step = "связь с задачей";
                        conn.Execute(InsertTask, noteId, taskId, "field");
                        task = true;
                    }
                    step = "адресаты";
                    foreach (var (kind, names) in new[] { ("to", n.To), ("cc", n.Cc) })
                        foreach (var name in names)
                        {
                            if (name.Length == 0) continue;
                            conn.Execute(InsertAddressee, noteId, name, kind);
                            addressees++;
                        }
                    step = "отметка разбора письма";
                    foreach (var name in n.Reviewed)
                    {
                        conn.Execute(InsertReviewed, name, a.Role, noteId);
                        reviewed.Add(name);
                    }
                }
                if (a.Poll is { } poll)
                {
                    step = "статус роли по --poll";
                    conn.Execute(UpsertPoll, a.Role, poll);
                    polled = true;
                }
                if (a.Note?.Ack is { } ackId)
                {
                    step = "подтверждение объявления";
                    if (FindNote(conn, ackId) is null) ack = "missing";
                    else if (conn.One(AckSeen, ackId, a.Role) is not null) ack = "already";
                    else
                    {
                        conn.Execute(InsertAck, ackId, a.Role);
                        ack = "set";
                    }
                }
                step = "фиксация";
                conn.Commit();
            }
            catch (Exception e) when (e is not CardsExit)
            {
                try { conn.Rollback(); } catch (SqliteException) { }
                return Refuse(io, lost, step, e);
            }

            // Второй шаг: отправка записки и есть событие «чем занята роль». Сбой здесь записку не отменяет — только слова.
            if (id is { } written && a.Note?.StatusTemplate is { } template)
            {
                try
                {
                    conn.Execute(UpsertStatus, a.Role, WithId(template, written));
                    conn.Commit();
                    status = "set";
                }
                catch (Exception e) when (e is not CardsExit)
                {
                    try { conn.Rollback(); } catch (SqliteException) { }
                    status = "failed";
                    statusReason = Line(e.Message);
                }
            }
            if (id is { } number && (!a.DryRun || WriteChecks.BiteBroken("dry-run-speaks"))) WriteChecks.After(io, conn, item, number);

            var answer = new JsonObject
            {
                ["id"] = id,
                ["dry_run"] = a.DryRun,
                ["resolves"] = resolves,
                ["resolves_source"] = resolvesSource,
                ["thread"] = thread,
                ["task"] = task,
                ["addressees"] = addressees,
                ["reviewed"] = new JsonArray(reviewed.Select(name => (JsonNode?)name).ToArray()),
                ["poll"] = polled,
                ["ack"] = ack,
                ["status"] = status,
                ["status_reason"] = statusReason,
            };
            io.Print(answer.ToJsonString(AnswerJson));
            return 0;
        }
    }

    /// <summary>Строка ленты: те же столбцы, что у скрипта; addressed_by и broadcast — только когда заданы.</summary>
    private static long InsertNote(CardsConn conn, string role, NotePart n)
    {
        var columns = "INSERT INTO messages (writer_role, body_md, tags, priority, timestamp";
        var values = new List<object?> { role, n.Body, n.Tags, n.Priority, n.Timestamp };
        if (n.AddressedBy is not null)
        {
            columns += ", addressed_by";
            values.Add(n.AddressedBy);
        }
        if (n.Broadcast)
        {
            columns += ", broadcast";
            values.Add(1);
        }
        conn.Execute(columns + ") VALUES (" + string.Join(", ", Enumerable.Repeat("?", values.Count)) + ")",
                     values.ToArray());
        return conn.LastRowId;
    }

    /// <summary>mezo_refs.resolve: первая из таблиц ленты (из тех, что есть в базе), где лежит строка с этим номером.</summary>
    private static (string Name, string Table)? FindNote(CardsConn conn, long id)
    {
        var tables = new HashSet<string>(StringComparer.Ordinal);
        foreach (var row in conn.Execute("SELECT name FROM sqlite_master WHERE type='table'"))
            if (row[0] is string name) tables.Add(name);
        foreach (var source in Sources)
            if (tables.Contains(source.Table) && conn.One($"SELECT 1 FROM {source.Table} WHERE id=?", id) is not null)
                return source;
        return null;
    }

    private static string WithId(string template, long id)
    {
        var at = template.IndexOf(IdMark, StringComparison.Ordinal);
        return template[..at] + id.ToString(CultureInfo.InvariantCulture) + template[(at + IdMark.Length)..];
    }

    /// <summary>Отказ: одна строка в поток ошибок и код 70. Первые слова — что НЕ записано: по ним судит скрипт и человек.</summary>
    private static int Refuse(BodyOutput io, string lost, string step, Exception e)
    {
        io.PrintErr($"{lost} — сбой на шаге «{step}»: {Line(e.Message)}; служба отменила всю запись, "
                    + "в базе не изменилось ничего");
        return Bodies.InternalErrorCode;
    }

    private static string Line(string text) => text.Replace("\r", " ").Replace("\n", " ");
}
