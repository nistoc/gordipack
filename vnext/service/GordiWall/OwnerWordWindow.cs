using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace GordiWall;

/// <summary>
/// Тело «owner-word», команда window: ответ владельца в окне вопроса ложится в owner_words без команды роли. Зовёт её
/// scripts/hooks/owner_answer.py — в конце хода и со следующим сообщением, а не в минуту ответа: тогда ответа в записи
/// разговора ещё нет, и неизвестно, не прервёт ли владелец ход, нажав не туда.
/// Искатель, которым сверяет дословность add, здесь не нужен: текст и час берутся из самой записи разговора.
/// На каждый ответ — строка JSON: tool_use_id, outcome, ids, words (слова для модели; пусто — говорить нечего).
/// </summary>
internal static partial class OwnerWordBody
{
    // Читаем с места, которое hook запомнил в минуту ответа, и немного раньше: рядом писали и другие
    private const int WindowMargin = 1 << 20;

    // Ради номера строки запись читается с начала, а она бывает больше 2 ГБ. Не успели — слово ложится без номера,
    // его допишет owner-word.py source
    private static readonly TimeSpan LineNumberLimit = TimeSpan.FromSeconds(6);

    private const string InterruptMark = "[Request interrupted by user";

    // Ответа владелец не дал — те же начала знает find-owner-word.py (NO_ANSWER_MARKS)
    private static readonly string[] NoAnswerMarks = ["[User did not answer this question", "[No preference]"];

    // С этими знаками текст в двойных кавычках оболочка прочтёт по-своему
    private static readonly char[] ShellSigns = ['"', '$', '`', '\\', '!', '%', '\n', '\r'];

    /// <summary>Last — ждать больше нечего: ответу больше часа.</summary>
    private sealed record WindowAnswer(string Session, string Transcript, string Id, long Offset, bool Last);

    private sealed record WindowArgs(string Tool, List<WindowAnswer> Answers);

    private sealed record WindowRecord(long At, string SaidAt, string? Source, List<(string Text, List<string> Questions)> Words);

    private sealed record WindowOutcome(string Name, string Words = "", List<long>? Ids = null);

    /// <summary>Нарочная поломка приёмки bite-owner-answer.py: включена переменной среды.</summary>
    private static bool BiteBroken(string name) =>
        Environment.GetEnvironmentVariable("BITE_OWNER_ANSWER_BREAK") == name;

    private static WindowArgs ParseWindow(JsonElement request)
    {
        if (Member(request, "answers") is not { ValueKind: JsonValueKind.Array } answers)
            throw new BodyRequestException("в запросе нужен ключ «answers» (массив ответов окна)");
        return new WindowArgs(RequireString(request, "tool"), answers.EnumerateArray().Select(a => new WindowAnswer(
            RequireString(a, "session"), RequireString(a, "transcript"), RequireString(a, "tool_use_id"),
            ToDbInt(RequireInteger(a, "offset")), IsTrue(a, "last"))).ToList());
    }

    private static int Window(SqliteDb conn, BodyOutput io, WindowArgs args)
    {
        var clock = Stopwatch.StartNew();
        foreach (var answer in args.Answers)
        {
            WindowOutcome outcome;
            try
            {
                outcome = Settle(conn, answer, args.Tool, clock);
            }
            catch (Exception e) when (!BiteBroken("one-failure-stops-all"))
            {
                // занятая база и занятый файл освободятся, а негодная запись ответа годной не станет
                var passing = e is SqliteException or IOException or UnauthorizedAccessException;
                outcome = NotRecorded(PyText.Head(answer.Session, 8), e.Message, answer.Last && !passing);
            }
            var ids = new JsonArray();
            foreach (var id in outcome.Ids ?? []) ids.Add((JsonNode?)JsonValue.Create(id));
            io.Print(new JsonObject
            {
                ["tool_use_id"] = answer.Id,
                ["outcome"] = outcome.Name,
                ["ids"] = ids,
                ["words"] = outcome.Words,
            }.ToJsonString(FeedWriteBody.AnswerJson));
        }
        return 0;
    }

    private static WindowOutcome Settle(SqliteDb conn, WindowAnswer answer, string tool, Stopwatch clock)
    {
        var roles = conn.Query("SELECT role FROM role_sessions WHERE transcript_id = ?", answer.Session);
        var chat = roles.Count == 1 ? Stringify(roles[0][0]) : PyText.Head(answer.Session, 8);
        if (!File.Exists(answer.Transcript))
            return NotRecorded(chat, $"записи разговора нет — {answer.Transcript}", answer.Last);

        // Claude Code эту запись сейчас дописывает: чужую запись и переименование не запрещаем
        using var file = new FileStream(answer.Transcript, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        var needle = Encoding.UTF8.GetBytes(answer.Id);
        WindowRecord? found = null;
        bool? interrupted = null;
        foreach (var (at, line) in LinesFrom(file, Math.Min(answer.Offset, file.Length) - WindowMargin))
        {
            if (found is null) found = ReadAnswer(line, at, needle);
            else if ((interrupted = Interrupts(line)) is not null) break;
        }
        if (found is null)
            return NotRecorded(chat, $"в записи разговора его нет — {answer.Transcript}", answer.Last);
        if (found.Words.Count == 0) return new WindowOutcome("empty");

        var byProgram = found.Source is not null && !BiteBroken("source-not-checked") && !found.Source.StartsWith("user", StringComparison.Ordinal);
        var doubt = byProgram ? $"его дала программа, а не человек (источник «{found.Source}»)"
            : interrupted == true ? "сразу после него ход прерван, а так бывает и при случайном нажатии"
            : interrupted is null && answer.Last && !BiteBroken("old-answer-waits") ? "разговор на нём оборвался"
            : null;
        if (doubt is not null)
            return new WindowOutcome(byProgram ? "not-owner" : "interrupted", AskOwner(found, chat, doubt, tool));
        if (interrupted is null) return new WindowOutcome("waiting");       // за ответом ещё ничего нет: решит конец хода

        var number = LineNumber(file, found.At, clock);
        var ids = new List<long>();
        foreach (var (text, questions) in found.Words)
        {
            // Снятый по сроку вызов повторится: та же тройка «чат, час, текст» второй строкой не ляжет
            conn.Query("INSERT INTO owner_words (said_at, chat, text_verbatim, source_file, source_line,"
                       + " verified_by, heard_by, noted_at, note) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                found.SaidAt, chat, text, answer.Transcript, number, $"запись разговора, окно вопроса {answer.Id}", chat,
                NowUtc(), "Вопрос окна: " + string.Join(" / ", questions));
            ids.Add((long)conn.Query("SELECT id FROM owner_words WHERE chat = ? AND said_at = ? AND text_verbatim = ?",
                chat, found.SaidAt, text)[0][0]!);
        }
        return new WindowOutcome("recorded", Ids: ids);
    }

    // ───────────── слова для модели ─────────────

    private static WindowOutcome NotRecorded(string chat, string why, bool last) => last
        ? new WindowOutcome("lost", $"Ответ владельца в окне вопроса (чат {chat}) в базу НЕ записан: {why}. "
                                    + "Спроси владельца окном, что он выбрал: новый ответ запишется сам.")
        : new WindowOutcome("waiting", $"Ответ владельца в окне вопроса (чат {chat}) в базу пока не записан: {why}. "
                                       + "Программа повторит на следующем ходе.");

    /// <summary>Записывать ли такой ответ, знает только владелец: слова с причиной и готовая команда на случай «да».</summary>
    private static string AskOwner(WindowRecord found, string chat, string doubt, string tool) =>
        string.Join("\n", found.Words.Select(w =>
            $"Ответ в окне вопроса «{PyText.Head(w.Text, 200)}{(PyText.Length(w.Text) > 200 ? "…" : "")}» ({found.SaidAt}, чат {chat}) "
            + $"в базу НЕ записан: {doubt}. Был ли это выбор владельца, спроси его; был — запиши: "
            + $"python \"{tool}\" add --said-at \"{found.SaidAt}\" --chat {chat} --heard-by {chat} "
            + (w.Text.IndexOfAny(ShellSigns) < 0 ? $"--text \"{w.Text}\"" : "--text-file <файл с дословным текстом ответа>")));

    // ───────────── запись разговора ─────────────

    /// <summary>Строки файла с их местом. Строка без перевода в конце не отдаётся: её ещё пишут. Память строки живёт до следующей.</summary>
    private static IEnumerable<(long At, ReadOnlyMemory<byte> Line)> LinesFrom(FileStream file, long start)
    {
        var partial = start > 0;        // с середины файла первая строка почти всегда — обрывок
        var at = Math.Max(0, start);
        file.Position = at;
        var buffer = new byte[WindowMargin];
        var have = 0;
        while (true)
        {
            if (have == buffer.Length) Array.Resize(ref buffer, buffer.Length * 2);
            var read = file.Read(buffer, have, buffer.Length - have);
            if (read == 0) yield break;
            have += read;
            var from = 0;
            for (var end = Array.IndexOf(buffer, (byte)'\n', 0, have); end >= 0; end = Array.IndexOf(buffer, (byte)'\n', from, have - from))
            {
                if (!partial) yield return (at + from, new ReadOnlyMemory<byte>(buffer, from, end - from));
                partial = false;
                from = end + 1;
            }
            Buffer.BlockCopy(buffer, from, buffer, 0, have - from);
            at += from;
            have -= from;
        }
    }

    /// <summary>Номер строки, начинающейся с байта at; null — не уложились в срок.</summary>
    private static long? LineNumber(FileStream file, long at, Stopwatch clock)
    {
        file.Position = BiteBroken("line-number-off") ? at / 2 : 0;
        var buffer = new byte[8 << 20];
        long number = 1;
        for (var left = at; left > 0;)
        {
            if (clock.Elapsed > LineNumberLimit) return null;
            var read = file.Read(buffer, 0, (int)Math.Min(buffer.Length, left));
            if (read == 0) return null;
            number += new ReadOnlySpan<byte>(buffer, 0, read).Count((byte)'\n');
            left -= read;
        }
        return number;
    }

    /// <summary>Ответ этого окна, если он в этой строке. Одинаковые ответы на разные вопросы — одно слово с несколькими вопросами.</summary>
    private static WindowRecord? ReadAnswer(ReadOnlyMemory<byte> line, long at, byte[] id)
    {
        if (line.Span.IndexOf("\"toolUseResult\""u8) < 0 || line.Span.IndexOf(id.AsSpan()) < 0) return null;
        using var doc = ParseLine(line);
        if (doc is null) return null;
        var record = doc.RootElement;
        var result = Member(record, "toolUseResult");
        if (Member(result, "answers") is not { ValueKind: JsonValueKind.Object } answers) return null;
        if (TextMember(record, "timestamp") is not { Length: > 19 } stamp || !stamp.EndsWith('Z'))
            throw new InvalidOperationException("у записи ответа нет часа UTC");

        var words = new List<(string Text, List<string> Questions)>();
        foreach (var answer in answers.EnumerateObject())
        {
            var parts = new List<string?>();
            if (answer.Value.ValueKind == JsonValueKind.Array)
                parts.AddRange(answer.Value.EnumerateArray().Take(BiteBroken("choices-lost") ? 1 : 99).Select(choice => choice.GetString()));
            else
                parts.Add(answer.Value.GetString());
            parts.Add(TextMember(Member(Member(result, "annotations"), answer.Name), "notes"));     // приписка владельца к выбору
            var text = string.Join("\n", parts.Where(IsOwnersText));
            if (text.Length == 0) continue;
            var same = words.FindIndex(w => string.Equals(w.Text, text, StringComparison.Ordinal));
            if (same < 0 || BiteBroken("questions-not-joined")) words.Add((text, [answer.Name]));
            else words[same].Questions.Add(answer.Name);
        }
        return new WindowRecord(at, BiteBroken("hour-is-now") ? NowUtc() + " UTC" : stamp[..19].Replace('T', ' ') + " UTC",
            TextMember(Member(record, "permissionDecision"), "source"), words);
    }

    private static bool IsOwnersText(string? text) =>
        !string.IsNullOrWhiteSpace(text) && !Array.Exists(BiteBroken("silence-as-answer") ? [] : NoAnswerMarks, mark => text.StartsWith(mark, StringComparison.Ordinal));

    /// <summary>
    /// Прервал ли владелец ход этой строкой: true — да, false — разговор пошёл дальше (пишет модель, пришло сообщение,
    /// разговор сжат), null — по строке не видно: вложение, результат другого инструмента, работа помощника.
    /// </summary>
    private static bool? Interrupts(ReadOnlyMemory<byte> line)
    {
        using var doc = ParseLine(line);
        if (doc is null) return null;
        var record = doc.RootElement;
        if (IsTrue(record, "isMeta") || (IsTrue(record, "isSidechain") && !BiteBroken("helper-as-model"))) return null;
        var type = TextMember(record, "type");
        if (type == "assistant") return false;
        if (type != "user" || Member(Member(record, "message"), "content") is not { } content) return null;
        var text = content.ValueKind switch
        {
            JsonValueKind.String => content.GetString() ?? "",
            JsonValueKind.Array => string.Concat(content.EnumerateArray().Select(part => TextMember(part, "text"))),
            _ => "",
        };
        if (IsTrue(record, "isCompactSummary") && BiteBroken("compaction-as-refusal")) return true;
        return text.Length == 0 ? null : (text.StartsWith(InterruptMark, StringComparison.Ordinal) && !BiteBroken("interruption-not-seen"));
    }

    // Повреждённая строка разговора — не ответ и не решение: смотрим следующую
    private static JsonDocument? ParseLine(ReadOnlyMemory<byte> line)
    {
        try
        {
            return JsonDocument.Parse(line);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    private static JsonElement? Member(JsonElement? owner, string name) =>
        owner is { ValueKind: JsonValueKind.Object } o && o.TryGetProperty(name, out var value) ? value : null;

    private static string? TextMember(JsonElement? owner, string name) =>
        Member(owner, name) is { ValueKind: JsonValueKind.String } value ? value.GetString() : null;

    private static bool IsTrue(JsonElement owner, string name) => Member(owner, name) is { ValueKind: JsonValueKind.True };
}
