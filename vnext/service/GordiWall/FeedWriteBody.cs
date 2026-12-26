using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «feed-write»: запись в общую ленту messages. Подкоманда broadcast — перенос с Python (scripts/broadcast.py):
/// объявление всем ролям строкой ленты с тегом ALL (при призыве к действию ещё CTA и priority=high). Порядок проверок,
/// запроса и печати — как у скрипта; тексты — дословно. Подкоманда note — запись записки, перенесённая из
/// scripts/write-message.py (FeedWriteBody.Note.cs: свой состав запроса, ответ одной строкой JSON). Подкоманда broadcast-ack —
/// подтверждение объявлений, перенесённое из scripts/read-broadcasts.py (FeedWriteBody.Ack.cs; показ — в теле feed-read).
/// Подкоманда resolve — пометка исправленных ошибок двойной записи, перенесённая из scripts/check-errors.py
/// (FeedWriteBody.Resolve.cs).
/// Подкоманда read-ack — подтверждение прочтения ленты по ключу выдачи, перенесённое из scripts/read-messages.py (вызов
/// с --ack; FeedWriteBody.ReadAck.cs): одна транзакция BEGIN IMMEDIATE — сдвиг отметки прочитанного и отрезок прочитанного.
/// Подкоманды чтения ленты перенесены из того же скрипта (FeedWriteBody.ReadMode.cs и соседние файлы FeedWriteBody.Read*.cs,
/// FeedWriteBody.Urgency.cs): read-feed — обычное чтение с выдачей ключа; read-to-me и read-index — режимы БЕЗ ключа (вызовы
/// с --to-me, --index, --pass-by-index --basis и обе половины --wake). Порядок общий: касание нового чата своей транзакцией,
/// отбор, запись режима своей транзакцией; последней строкой stdout — служебная строка JSON для клиента.
/// Разбор командной строки, имя роли верхним регистром и путь базы (от расположения скрипта) считает тонкий клиент
/// и присылает готовыми.
/// Список тегов в базу — как json.dumps(список, ensure_ascii=False), на экран — как print() списка у Python
/// (PyText.JsonDumpsList и PyText.ReprList; признак «печатаемый знак» — таблицей, снятой с Python).
/// Подкоманда refusal — счёт отказа, который программа записи дала сама, до вызова службы (WriteRefusals.cs).
/// Записку и объявление до записи судят общие проверки (WriteChecks.cs).
/// Там, где скрипт падал трассировкой Python (нет таблицы messages, файл не база, путь — каталог, база занята дольше
/// пяти секунд), тело отвечает одной строкой причины в поток ошибок и кодом 70 (исключение уходит в Bodies.Run);
/// незавершённая запись откатывается закрытием соединения.
/// </summary>
internal static partial class FeedWriteBody
{
    private static readonly string[] Commands =
        ["broadcast", "note", "broadcast-ack", "resolve", "read-ack", "read-feed", "read-to-me", "read-index", "refusal"];

    /// <summary>Запрос INSERT — как у скрипта.</summary>
    private const string InsertBroadcast = "INSERT INTO messages (writer_role, body_md, tags, priority) VALUES (?,?,?,?)";

    // ───────────── запрос ─────────────

    private sealed record Args(string Cmd, string Db, string Role, string Body, string Tags, bool Cta);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var a = new Args(Req(r, "cmd"), Req(r, "db"), Req(r, "role"), Req(r, "body"), Req(r, "tags"), Flag(r, "cta"));
        if (Array.IndexOf(Commands, a.Cmd) < 0)
            throw new BodyRequestException($"ключ «cmd»: подкоманда «{a.Cmd}» не из перечня ({string.Join(", ", Commands)})");
        return a;
    }

    internal static string Req(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка)");
        return v.GetString()!;
    }

    internal static bool Flag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true или false)");
        return v.ValueKind == JsonValueKind.True;
    }

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        // note разбирает свой запрос сама (FeedWriteBody.Note.cs): полей broadcast у неё нет
        if (IsNote(request)) return RunNote(request, io);
        // broadcast-ack — тоже свой запрос (FeedWriteBody.Ack.cs)
        if (IsAck(request)) return RunAck(request, io);
        // resolve — тоже свой запрос (FeedWriteBody.Resolve.cs)
        if (IsResolve(request)) return RunResolve(request, io);
        // read-ack — тоже свой запрос (FeedWriteBody.ReadAck.cs)
        if (IsReadAck(request)) return RunReadAck(request, io);
        // read-feed, read-to-me и read-index — свой запрос на троих (FeedWriteBody.ReadMode.cs)
        if (IsReadMode(request)) return RunReadMode(request, io);
        // refusal — тоже свой запрос (WriteRefusals.cs)
        if (WriteRefusals.IsCommand(request)) return WriteRefusals.RunCommand(request);
        var a = Parse(request);
        var item = new WriteItem(a.Db, false, "feed:broadcast", a.Role, "--role ", WriteChecks.ChatIn(request),
            WriteChecks.Texts(("текст", a.Body)));
        try
        {
            // остальные подкоманды ушли выше, а Parse отказал всему, что не из перечня Commands: здесь только broadcast
            return Broadcast(io, a, item);
        }
        catch (CardsExit e)
        {
            return WriteRefusals.Count(item, e);
        }
    }

    /// <summary>
    /// broadcast: теги ALL, затем CTA при призыве, затем дополнительные через запятую — каждый со срезанными пробельными
    /// знаками (str.strip), пустые и повторы пропускаются. Строка ленты, фиксация, номер строки — и две строки печати.
    /// Базы нет — «ERR: БД не найдена: путь» в поток ошибок и код 1 (CardsCommon.Conn, текст как у скрипта).
    /// </summary>
    private static int Broadcast(BodyOutput io, Args a, WriteItem item)
    {
        var tags = new List<string> { "ALL" };
        if (a.Cta) tags.Add("CTA");
        foreach (var piece in a.Tags.Split(','))
        {
            var t = PyText.Strip(piece);
            if (t.Length > 0 && !tags.Contains(t)) tags.Add(t);
        }
        var priority = a.Cta ? "high" : "normal";

        long id;
        // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
        using (var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: true))
        {
            if (!WriteChecks.BiteBroken("no-call-broadcast")) WriteChecks.Before(io, conn, item, "⛔ объявление НЕ записано");
            conn.Execute(InsertBroadcast, a.Role, a.Body, PyText.JsonDumpsList(tags), priority);
            conn.Commit();
            id = conn.LastRowId;
        }

        var kind = a.Cta ? "CTA (ждёт ACK)" : "FYI";
        io.Print($"📣 BROADCAST #{id} [{a.Role}] {kind} tags={PyText.ReprList(tags)}");
        if (a.Cta)
            io.Print("   Роли увидят через read-broadcasts.py и ACK'нут; статус — read-broadcasts.py --status");
        return 0;
    }
}
