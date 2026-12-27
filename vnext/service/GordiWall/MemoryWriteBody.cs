using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using static GordiWall.FeedWriteBody;

namespace GordiWall;

/// <summary>
/// Тело «memory-write»: вся запись памяти ролей. Клиенты — scripts/save-phoenix.py (сохранение раздела и отметка взгляда),
/// vnext/prototype/memory-archive.py (перенос кусков раздела в архив, адрес кускам) и vnext/prototype/memory-records.py
/// (записи раздела).
/// Клиент читает раздел, судит новый текст, режет его на записи и печатает; служба пишет — одной транзакцией.
///
/// Главное отличие от прежнего порядка: клиент присылает, ЧТО он прочитал (отпечаток текста раздела и номер его последней
/// версии), а служба сверяет это под замком BEGIN IMMEDIATE. Раздел изменён, пока шёл вызов, — отказ кодом 1, и чужая
/// запись цела. Прежде из двух одновременных сохранений второе молча затирало первое.
///
/// Подкоманды: save — текст раздела (и строки, которых в нём не стало, — в архив); look — раздел перечитан, текст прежний;
/// archive-move — перенос кусков в архив; archive-address — куда ушло дело из куска без адреса; records — записи раздела
/// заново; record-fields, record-revoke, record-layer — поля отдельных записей.
/// Ответ — ровно одна строка JSON в стандартный вывод (поля — у каждой подкоманды), печатает по нему клиент.
///
/// Коды: 0 — записано; 1 — не записано, причина строкой (базы нет, раздел изменён другим вызовом, память чужая); 64 —
/// запрос не принят; 70 — сбой. Строка отказа начинается словами о том, что НЕ записано. Код 70 с другим началом значит,
/// что запись могла состояться: сбой пришёл после фиксации.
/// Холостой прогон (dry_run) — вся работа на копии базы в памяти (CardsCommon.Conn).
/// </summary>
internal static partial class MemoryWriteBody
{
    internal static bool BiteBroken(string name) =>
        Environment.GetEnvironmentVariable("BITE_MEMORY_WRITE_BREAK") == name;

    private static readonly string[] Commands =
        ["save", "look", "archive-move", "archive-address", "records", "record-fields", "record-revoke", "record-layer"];

    private const string TableRow = "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?";
    private const string ColumnRow = "SELECT 1 FROM pragma_table_info(?) WHERE name=?";
    private const string SectionRow = "SELECT body, saved_at FROM phoenix WHERE role=? AND section=?";
    private const string LastVersion =
        "SELECT id, saved_at, actor FROM phoenix_history WHERE role=? AND section=? ORDER BY id DESC LIMIT 1";
    private const string InsertAudit = "INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?, ?, ?, ?)";
    private const string InsertVersion =
        "INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason, prev_chars) "
        + "VALUES (?,?,?,?,?,?,?,?)";

    // ───────────── запрос ─────────────

    /// <summary>Общее у всех подкоманд: база, холостой ли прогон, чья память, чья рука пишет и что — для проверок записи.</summary>
    private sealed record Caller(string Db, bool DryRun, string Role, string Actor, WriteItem Item);

    /// <summary>Что клиент прочитал перед записью: отпечаток текста (null — раздела не было) и номер последней версии
    /// (null — версий нет или нет самой истории).</summary>
    private sealed record Seen(string? BodySha, long? Version);

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var cmd = Req(request, "cmd");
        var (db, dry, actor) = (Req(request, "db"), Flag(request, "dry_run"), Req(request, "actor"));
        var who = new Caller(db, dry, Req(request, "role"), actor, ItemOf(request, cmd, db, dry, actor));
        if (who.Role.Length == 0 || who.Actor.Length == 0)
            throw new BodyRequestException("ключи «role» и «actor»: имя роли не может быть пустым");
        try
        {
            return cmd switch
            {
                "save" => RunSave(io, who, request),
                "look" => RunLook(io, who, request),
                "archive-move" => RunArchiveMove(io, who, request),
                "archive-address" => RunArchiveAddress(io, who, request),
                "records" => RunRecords(io, who, request),
                "record-fields" => RunRecordFields(io, who, request),
                "record-revoke" => RunRecordRevoke(io, who, request),
                "record-layer" => RunRecordLayer(io, who, request),
                _ => throw new BodyRequestException(
                    $"ключ «cmd»: подкоманда «{cmd}» не из перечня ({string.Join(", ", Commands)})"),
            };
        }
        catch (CardsExit e)
        {
            return WriteRefusals.Count(who.Item, e);
        }
    }

    private static Seen ParseSeen(JsonElement r)
    {
        if (!r.TryGetProperty("seen", out var s) || s.ValueKind != JsonValueKind.Object)
            throw new BodyRequestException("в запросе нужен ключ «seen» (объект: body_sha256 и version_id)");
        return new Seen(OptText(s, "body_sha256"), OptLong(s, "version_id"));
    }

    /// <summary>Номер чата и куски команд для подсказок. При номере чата нужны все три куска: иначе подсказка вышла бы
    /// с пустым местом вместо команды.</summary>
    private static TouchArgs ParseTouch(JsonElement r, string role)
    {
        var a = new TouchArgs(OptText(r, "chat"), role, "save-phoenix", OptText(r, "reader_script"),
                              OptText(r, "db_option"), OptText(r, "dbq"), Inside: true);
        if (a.Chat is not null && (a.ReaderScript is null || a.DbOption is null || a.DbQ is null))
            throw new BodyRequestException("при номере чата нужны ключи «reader_script», «db_option» и «dbq» (строки)");
        return a;
    }

    private static string? OneOf(JsonElement r, string key, params string[] allowed)
    {
        var value = OptText(r, key);
        if (value is not null && Array.IndexOf(allowed, value) < 0)
            throw new BodyRequestException($"ключ «{key}»: «{value}» не из перечня ({string.Join(", ", allowed)})");
        return value;
    }

    // ───────────── исполнение ─────────────

    /// <summary>Ход записи: имя текущего шага — для строки сбоя; прошла ли фиксация.</summary>
    private sealed class Progress
    {
        public string Step = "открытие базы";
        public bool Committed;
    }

    /// <summary>
    /// Открыть базу, выполнить работу и напечатать ответ. Сбой до фиксации откатывает всю запись: строка «{lost} — сбой на
    /// шаге …» и код 70. Сбой после фиксации — тот же код, но строка о том, что запись состоялась.
    /// </summary>
    private static int Write(BodyOutput io, Caller who, string lost, Func<CardsConn, Progress, JsonObject> work)
    {
        var p = new Progress();
        CardsConn conn;
        try
        {
            // writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы (так у всех пишущих тел)
            conn = CardsCommon.Conn(io, who.Db, dry: who.DryRun, writes: true);
        }
        catch (Exception e) when (e is not CardsExit)
        {
            return Refuse(io, lost, p, e);
        }
        JsonObject answer;
        using (conn)
        {
            try
            {
                WriteChecks.Before(io, conn, who.Item, lost);
                answer = work(conn, p);
            }
            catch (Exception e) when (e is not CardsExit)
            {
                try
                {
                    conn.Rollback();
                }
                catch (SqliteException)
                {
                    // откатить нечем — соединение закроется с откатом
                }
                return Refuse(io, lost, p, e);
            }
        }
        io.Print(answer.ToJsonString(AnswerJson));
        return 0;
    }

    private static int Refuse(BodyOutput io, string lost, Progress p, Exception e)
    {
        var reason = OneLine(e is PyError py ? py.Text : e.Message);
        if (p.Committed)
        {
            io.PrintErr($"запись состоялась, но ответ о ней собрать не удалось — шаг «{p.Step}»: {reason}");
        }
        else
        {
            io.PrintErr($"{lost} — сбой на шаге «{p.Step}»: {reason}; служба отменила всю запись, текст раздела и его "
                        + "записи прежние");
        }
        return Bodies.InternalErrorCode;
    }

    private static string OneLine(string text) => text.Replace("\r", " ").Replace("\n", " ");

    /// <summary>
    /// Раздел тот же, что прочитал клиент? Нет — отказ кодом 1, ничего не записано. Возвращает текст раздела и час его
    /// сохранения (null — раздела нет). Судят оба признака: отпечаток ловит другой текст, номер версии — правку с
    /// возвратом, после которой текст прежний, а чужая запись между чтением и этим вызовом была.
    /// </summary>
    private static (string? Body, object? SavedAt) CheckSeen(
        BodyOutput io, CardsConn conn, Caller who, string section, Seen seen, string lost)
    {
        var row = conn.One(SectionRow, who.Role, section);
        var body = row is null ? null : TextOf(row[0], "phoenix.body");
        var last = HasTable(conn, "phoenix_history") ? conn.One(LastVersion, who.Role, section) : null;
        var version = last?[0] as long?;
        if (!BiteBroken("seen-not-checked")
            && (!string.Equals(Sha(body), seen.BodySha, StringComparison.Ordinal)
                || (version != seen.Version && !BiteBroken("version-not-checked"))))
        {
            // Называем версию, которая успела раньше: по номеру и часу её находят одной командой. Номер прежний —
            // значит, текст сменили мимо истории версий: называть прочитанную версию «последней» было бы неправдой
            var now = version is { } v && v != seen.Version ? (BiteBroken("winner-not-named") ? "версия уже другая"
                    : $"последняя версия id={v}, сохранена {last![1]} UTC (сохранил {last[2]})")
                : row is null ? "раздела больше нет"
                : $"текст сохранён {row[1]} UTC, новой версии у него нет";
            io.PrintErr($"{lost}: раздел {who.Role}/{section} изменён другим вызовом, пока шёл этот — {now}; "
                        // по словам «версии id=» договор узнаёт исход «расхождение» (memory_write, mismatch_when)
                        + $"запись готовилась от {(seen.Version is { } s ? (BiteBroken("read-version-not-named") ? "прежнего текста" : $"версии id={s}") : "версии без номера")}. "
                        + "Прочитай раздел заново, внеси правку и повтори");
            throw new CardsExit(1);
        }
        return (body, row?[1]);
    }

    /// <summary>Роль разбирает и сжимает только свою память; правка чужого раздела — только подкомандой save.</summary>
    private static void OnlyOwn(BodyOutput io, Caller who, string lost)
    {
        if (BiteBroken("foreign-hand-allowed") || string.Equals(who.Actor, who.Role, StringComparison.Ordinal)) return;
        throw CardsCommon.Die(io, $"{lost}: {who.Actor} правит память роли {who.Role}, а роль разбирает только свою");
    }

    private static void Begin(CardsConn conn, Progress p)
    {
        p.Step = "начало записи";
        // в холостом прогоне фиксации нет, и транзакция прежнего шага может быть ещё открыта
        if (!conn.InTransaction) conn.Db.Exec(BiteBroken("lock-not-taken") ? "BEGIN" : "BEGIN IMMEDIATE");
    }

    private static void Commit(CardsConn conn, Progress p)
    {
        p.Step = "фиксация";
        conn.Commit();
        p.Committed = true;
        p.Step = "ответ";
    }

    /// <summary>Час записи — один на весь вызов: его сличают строками в тексте раздела, в версии и в архиве.</summary>
    private static string Now(CardsConn conn) => (string)conn.One("SELECT datetime('now')")![0]!;

    private static bool HasTable(CardsConn conn, string name) => conn.One(TableRow, name) is not null;

    private static bool HasColumn(CardsConn conn, string table, string column) =>
        conn.One(ColumnRow, table, column) is not null;

    private static string TextOf(object? value, string field) =>
        value as string ?? throw new InvalidOperationException($"в поле {field} лежит не текст");

    /// <summary>Отпечаток текста: sha256 по UTF-8, строчными шестнадцатеричными — как у клиента.</summary>
    private static string? Sha(string? text) =>
        text is null ? null : Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text)));

    private static JsonArray Lines(List<string> lines) => new([.. lines.Select(l => (JsonNode?)JsonValue.Create(l))]);

    /// <summary>Что лежит в базе после записи: клиент сличает это с тем, что посылал. Раздел мог не прочитаться — null, и
    /// судить клиент обязан сам.</summary>
    private static JsonObject? Stored(CardsConn conn, string role, string section)
    {
        if (conn.One(SectionRow, role, section)?[0] is not string body) return null;
        return new JsonObject { ["chars"] = PyText.Length(body), ["sha256"] = Sha(body) };
    }
}
