using System.Text.Json;
using System.Text.Json.Nodes;
using static GordiWall.FeedWriteBody;

namespace GordiWall;

/// <summary>
/// Подкоманды save и look тела «memory-write» — перенос записи из scripts/save-phoenix.py.
///
/// save — одна транзакция: сверка прочитанного под замком → касание нового чата (возврат отметки прочитанного) → текст
/// раздела и час (saved_at и, где колонка есть, confirmed_at) → версия в phoenix_history и вынос лишних версий в
/// phoenix_history_archive → журнал → исчезнувшие строки в phoenix_archive → снимок отметки прочитанного → записи раздела →
/// фиксация. Касание, исчезнувшие строки, снимок и записи — в своих точках возврата: их сбой назван в ответе и сохранения
/// не отменяет. Отказанный вызов не меняет ничего: ни памяти, ни отметки.
/// look: текст не менялся, роль его перечитала. how = "confirm" — отметка взгляда по просьбе (со строкой журнала);
/// "same-body" — подан тот же текст (без строки журнала). Записи раздела при этом догоняют текст, если отстали.
///
/// Чего в базе нет (таблиц истории, архива версий, колонки confirmed_at), служба не заводит и говорит об этом полем
/// ответа: что из этого следует, объясняет клиент.
/// </summary>
internal static partial class MemoryWriteBody
{
    // Версии сверх последних keep и самой длинной: их и уносят в архив, под прежними номерами
    private const string OverflowWhere =
        " role=? AND section=? AND id NOT IN (SELECT id FROM phoenix_history WHERE role=? AND section=? "
        + "ORDER BY id DESC LIMIT ?) AND id <> (SELECT id FROM phoenix_history WHERE role=? AND section=? "
        + "ORDER BY body_chars DESC, id DESC LIMIT 1)";
    private const string MoveVersions =
        "INSERT INTO phoenix_history_archive (id, role, section, body, body_chars, saved_at, actor, reason, prev_chars, "
        + "moved_by, rule) SELECT id, role, section, body, body_chars, saved_at, actor, reason, prev_chars, ?, ? "
        + "FROM phoenix_history WHERE" + OverflowWhere;
    private const string DropMovedVersions = "DELETE FROM phoenix_history WHERE" + OverflowWhere;

    private const string UpsertWithLook =
        "INSERT INTO phoenix (role, section, body, saved_at, confirmed_at) VALUES (?, ?, ?, ?, ?) "
        + "ON CONFLICT(role, section) DO UPDATE SET body = excluded.body, saved_at = excluded.saved_at, "
        + "confirmed_at = excluded.confirmed_at";
    private const string UpsertPlain =
        "INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, ?, ?, ?) "
        + "ON CONFLICT(role, section) DO UPDATE SET body = excluded.body, saved_at = excluded.saved_at";
    private const string UpdateLook = "UPDATE phoenix SET confirmed_at = ? WHERE role=? AND section=?";

    private sealed record SaveArgs(
        string Section, Seen Seen, bool Touch, TouchArgs Chat, string Body, string Reason, long KeepVersions,
        string ArchiveRule, string AuditDiff, string? Snapshot, RecordsPart? Records, Chunk? Gone);

    private sealed record LookArgs(
        string Section, Seen Seen, bool Touch, TouchArgs Chat, string How, string? AuditDiff, string? Snapshot,
        RecordsPart? Records);

    /// <summary>
    /// Ответ save: saved_at · version (номер новой версии или null — истории нет) · archived (сколько версий унесено или
    /// null — нет архивной таблицы) · looked (есть ли колонка взгляда) · touch и mark (строки для печати) · records
    /// (см. SyncRecords) · lost (см. ArchiveGone; null — исчезнувших строк клиент не называл) · stored (что лежит в базе
    /// после записи).
    /// </summary>
    private static int RunSave(BodyOutput io, Caller who, JsonElement r)
    {
        var a = new SaveArgs(Req(r, "section"), ParseSeen(r), Flag(r, "touch"), ParseTouch(r, who.Role), Req(r, "body"),
                             Req(r, "reason"), OptLong(r, "keep_versions") ?? 0, Req(r, "archive_rule"),
                             Req(r, "audit_diff"), OneOf(r, "snapshot", "save"), ParseRecords(r), ParseGone(r));
        if (a.KeepVersions < 1) throw new BodyRequestException("ключ «keep_versions»: нужно целое не меньше 1");
        if (PyText.Strip(a.Body).Length == 0 && !BiteBroken("empty-text-saved")) throw new BodyRequestException("ключ «body»: текст раздела пуст");
        const string lost = "память роли НЕ записана";
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
            p.Step = "сверка прочитанного под замком";
            if (BiteBroken("touch-survives-refusal"))
            {
                Touch(conn, p, who, a.Touch, a.Chat);
                conn.Commit();
                Begin(conn, p);
            }
            var (before, savedAt) = CheckSeen(io, conn, who, a.Section, a.Seen, lost);
            CheckGone(io, before, a.Gone, lost);
            if (BiteBroken("snapshot-before-touch"))
            {
                Snapshot(conn, p, a.Chat, who.Actor, a.Snapshot, Now(conn));
                a = a with { Snapshot = null };
            }
            var touched = Touch(conn, p, who, a.Touch, a.Chat);
            var at = Now(conn);

            p.Step = "текст раздела";
            var looked = HasColumn(conn, "phoenix", "confirmed_at");
            if (looked) conn.Execute(UpsertWithLook, who.Role, a.Section, a.Body, at, at);
            else conn.Execute(UpsertPlain, who.Role, a.Section, a.Body, at);

            p.Step = "версия раздела";
            long? version = null, archived = null;
            if (HasTable(conn, "phoenix_history"))
            {
                conn.Execute(InsertVersion, who.Role, a.Section, a.Body, (long)PyText.Length(a.Body), at, who.Actor, a.Reason,
                             before is null ? null : (long)PyText.Length(before));
                version = conn.LastRowId;
                if (HasTable(conn, "phoenix_history_archive"))
                {
                    p.Step = "вынос лишних версий в архив";
                    if (!BiteBroken("versions-not-archived")) conn.Execute(MoveVersions, who.Actor, a.ArchiveRule, who.Role, a.Section, who.Role, a.Section,
                                 a.KeepVersions, who.Role, a.Section);
                    conn.Execute(BiteBroken("longest-version-lost")
                        ? DropMovedVersions.Replace("body_chars DESC", "body_chars", StringComparison.Ordinal)
                        : DropMovedVersions, who.Role, a.Section, who.Role, a.Section, a.KeepVersions, who.Role,
                                 a.Section);
                    archived = conn.RowCount;
                }
            }

            if (BiteBroken("save-in-parts"))
            {
                conn.Commit();
                Begin(conn, p);
            }
            p.Step = "журнал";
            conn.Execute(InsertAudit, who.Actor, "save_phoenix", $"phoenix.{who.Role}.{a.Section}", a.AuditDiff);
            var gone = ArchiveGone(conn, p, who, a.Section, a.Gone, savedAt, at);
            var mark = Snapshot(conn, p, a.Chat, who.Actor, a.Snapshot, at);
            var records = SyncRecords(conn, p, who, a.Section, a.Body, a.Records);
            Commit(conn, p);
            return new JsonObject
            {
                ["dry_run"] = who.DryRun,
                ["saved_at"] = at,
                ["version"] = version,
                ["archived"] = archived,
                ["looked"] = looked,
                ["touch"] = Lines(touched),
                ["mark"] = Lines(mark),
                ["records"] = records,
                ["lost"] = gone,
                ["stored"] = Stored(conn, who.Role, a.Section),
            };
        });
    }

    /// <summary>Ключ «lost» (необязательный): строки прежнего текста, которых в памяти роли больше нет, — кусок для архива.
    /// Какие строки исчезли, судит клиент.</summary>
    private static Chunk? ParseGone(JsonElement r)
    {
        if (!r.TryGetProperty("lost", out var part) || part.ValueKind == JsonValueKind.Null) return null;
        if (part.ValueKind != JsonValueKind.Object) throw new BodyRequestException("ключ «lost»: нужен объект (topic и body)");
        var gone = new Chunk(Req(part, "topic"), Req(part, "body"));
        if (!gone.Topic.StartsWith(NoAddress, StringComparison.Ordinal))
            throw new BodyRequestException($"ключ «lost»: тема куска обязана начинаться с «{NoAddress}»");
        if (PyText.Strip(gone.Body).Length == 0) throw new BodyRequestException("ключ «lost»: текст куска пуст");
        return gone;
    }

    /// <summary>Каждая строка куска обязана стоять в прежнем тексте раздела, знак в знак: иначе архив утверждал бы, что роль
    /// это помнила.</summary>
    private static void CheckGone(BodyOutput io, string? before, Chunk? gone, string lost)
    {
        if (gone is null) return;
        var known = new HashSet<string>(PyText.SplitLines(before ?? ""), StringComparer.Ordinal);
        if (PyText.SplitLines(gone.Body).Find(line => !known.Contains(line)) is { } foreign)
            throw CardsCommon.Die(io, $"{lost}: среди исчезнувших строк названа та, которой в прежнем тексте раздела нет — "
                                      + $"«{PyText.Head(foreign, 100)}»");
    }

    /// <summary>Исчезнувшие строки — одним куском без адреса в архив памяти, часом сохранения; точка возврата своя: сбой
    /// назван, а раздел сохраняется. Ответ: state = done (id — номер куска) · no-table (архива в базе нет) · failed (reason).</summary>
    private static JsonObject? ArchiveGone(CardsConn conn, Progress p, Caller who, string section, Chunk? gone, object? savedAt,
                                           string at)
    {
        if (gone is null) return null;
        if (!HasTable(conn, "phoenix_archive")) return new JsonObject { ["state"] = "no-table" };
        p.Step = "исчезнувшие строки в архив";
        conn.Savepoint("memory_gone");
        try
        {
            conn.Execute(InsertArchived, who.Role, section, gone.Topic, gone.Body, (long)PyText.Length(gone.Body), at,
                         who.Actor, savedAt);
            var id = conn.LastRowId;
            conn.Release("memory_gone");
            return new JsonObject { ["state"] = "done", ["id"] = id };
        }
        catch (Exception e) when (OnlyThisPart(conn, e))
        {
            conn.RollbackTo("memory_gone");
            return new JsonObject { ["state"] = "failed", ["reason"] = OneLine(e is PyError py ? py.Text : e.Message) };
        }
    }

    /// <summary>Ответ look: at — час взгляда · looked (записан ли он: колонки confirmed_at может не быть) · touch, mark и
    /// records — как у save.</summary>
    private static int RunLook(BodyOutput io, Caller who, JsonElement r)
    {
        var a = new LookArgs(Req(r, "section"), ParseSeen(r), Flag(r, "touch"), ParseTouch(r, who.Role),
                             OneOf(r, "how", "confirm", "same-body")
                             ?? throw new BodyRequestException("в запросе нужен ключ «how» (confirm или same-body)"),
                             OptText(r, "audit_diff"), OneOf(r, "snapshot", "confirm", "same-body"), ParseRecords(r));
        const string lost = "отметка взгляда НЕ записана";
        return Write(io, who, lost, (conn, p) =>
        {
            Begin(conn, p);
            p.Step = "сверка прочитанного под замком";
            var (body, _) = CheckSeen(io, conn, who, a.Section, a.Seen, lost);
            if (body is null) throw CardsCommon.Die(io, $"{lost}: раздела {who.Role}/{a.Section} нет — смотреть нечего");
            var touched = Touch(conn, p, who, a.Touch, a.Chat);
            var at = Now(conn);
            p.Step = "отметка взгляда";
            var looked = HasColumn(conn, "phoenix", "confirmed_at");
            if (looked) conn.Execute(BiteBroken("look-renews-text-age")
                ? UpdateLook.Replace("confirmed_at = ?", "confirmed_at = ?1, saved_at = ?1", StringComparison.Ordinal)
                : UpdateLook, at, who.Role, a.Section);
            if (a.AuditDiff is not null)
            {
                p.Step = "журнал";
                conn.Execute(InsertAudit, who.Actor, "confirm_phoenix", $"phoenix.{who.Role}.{a.Section}", a.AuditDiff);
            }
            var mark = Snapshot(conn, p, a.Chat, who.Actor, a.Snapshot, at);
            var records = SyncRecords(conn, p, who, a.Section, body, a.Records);
            Commit(conn, p);
            return new JsonObject
            {
                ["dry_run"] = who.DryRun,
                ["at"] = at,
                ["looked"] = looked,
                ["touch"] = Lines(touched),
                ["mark"] = Lines(mark),
                ["records"] = records,
            };
        });
    }

    /// <summary>Касание нового чата — в той же транзакции ДО снимка отметки прочитанного: снимок обязан лечь на уже возвращённую
    /// отметку, иначе окно прежнего чата пропало бы. Чужая рука и холостой прогон не касаются. Возвращает строки для
    /// печати: они верны только после фиксации, поэтому при отказе и сбое их не печатают.</summary>
    private static List<string> Touch(CardsConn conn, Progress p, Caller who, bool wanted, TouchArgs chat)
    {
        if (!wanted || who.DryRun) return [];
        p.Step = "проверка нового чата";
        var lines = TouchNewChat(conn, chat).Lines;
        // Тяжёлый сбой (диск, повреждённая база) SQLite гасит откатом всей транзакции: писать дальше без замка нельзя
        if (!conn.InTransaction)
            throw new InvalidOperationException("транзакция записи оборвалась: " + string.Join(" ", lines));
        return lines;
    }

    /// <summary>Отменил ли сбой только свою часть записи. Транзакции уже нет — отменено всё, и продолжать нельзя.</summary>
    private static bool OnlyThisPart(CardsConn conn, Exception e) =>
        e is not CardsExit && (BiteBroken("disk-failure-as-part") || conn.InTransaction);

    /// <summary>Снимок отметки прочитанного в точке возврата: его сбой — строка, память сохраняется без него.</summary>
    private static List<string> Snapshot(CardsConn conn, Progress p, TouchArgs chat, string actor, string? how, string at)
    {
        if (how is null) return [];
        p.Step = "снимок отметки прочитанного";
        conn.Savepoint("memory_snapshot");
        try
        {
            var lines = RememberMark(conn, chat, actor, how, at);
            conn.Release("memory_snapshot");
            return lines;
        }
        catch (Exception e) when (OnlyThisPart(conn, e))
        {
            conn.RollbackTo("memory_snapshot");
            return [$"⚠️ снимок отметки прочитанного НЕ записан ({OneLine(e is PyError py ? py.Text : e.Message)}) — "
                    + "память сохранена без него"];
        }
    }
}
