using System.Numerics;
using System.Security.Cryptography;

namespace GordiWall;

/// <summary>
/// Подкоманда read-feed тела «feed-write»: обычное чтение ленты — выдача записок с ключом подтверждения (вызов
/// read-messages.py --role без режимов; --tag и --limit сужают отбор).
///
/// Порядок: ① касание нового чата — своей транзакцией, как у соседних режимов (FeedWriteBody.ReadMode.cs); ② выдача —
/// одна транзакция BEGIN IMMEDIATE: отметка прочитанного, отбор, чистка выдач старше семи суток, поиск неподтверждённой
/// выдачи, ключ и весь текст вывода; ③ фиксация; ④ печать. Текст собирается ДО фиксации, а печатается после неё: код 70
/// поэтому значит «ключа не было», а напечатанный ключ всегда есть в базе.
///
/// Ключ разрезан: первая половина — в первой строке вывода, вторая — в последней, --ack требует обе. Обрезанный с любого
/// конца вывод подтвердить нечем. Последнюю строку печатает клиент: между записками и ею стоит его строка о новом
/// с прошлого чтения (scripts/sync_backoff.py). Поэтому конец вывода уходит полем tail служебной строки; ключа нет
/// (читать нечего, роли нет) — tail пуст.
///
/// Телом печатается записка роли, копия ей, объявление всем и записка без адресата; остальное — заголовком. Те же виды
/// считает клиент (note_kinds в scripts/read-messages.py): по ним --ack называет службе показанное заголовком.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string DropOldBatches =
        "DELETE FROM read_batches WHERE role = ? AND issued_at < datetime('now', '-7 days')";

    private const string NoteIdsUpTo = "SELECT id FROM messages WHERE id > ? AND id <= ? ORDER BY id";

    private const string UnackedBatch =
        "SELECT token FROM read_batches WHERE role = ? AND last_id = ? AND acked_at IS NULL";

    private const string InsertBatch = "INSERT INTO read_batches (token, role, last_id, shown_max) VALUES (?, ?, ?, ?)";

    private const string SetBatchTop = "UPDATE read_batches SET last_id = ?, shown_max = ? WHERE token = ?";

    private const string NoteAddressees =
        "SELECT message_id, UPPER(role), kind FROM message_addressee WHERE message_id BETWEEN ? AND ? "
        + "ORDER BY message_id, kind DESC, role";

    private const string RoleCards =
        "SELECT t.message_id, MIN(t.task_id) FROM message_task t JOIN backlog b ON b.id = t.task_id "
        + "WHERE t.message_id BETWEEN ? AND ? AND ? IN (UPPER(b.role), UPPER(b.reviewer)) GROUP BY t.message_id";

    /// <summary>Виды, которые печатаются телом, и их слова в шапке записки. Прочие — own (своя) и other (чужая).</summary>
    private static readonly (string Kind, string Word)[] BodyKinds =
        [("to", "вам"), ("cc", "копия"), ("all", "всем"), ("none", "адресат не назван")];

    /// <summary>Первая строка записки в разделе заголовков — не длиннее этого, в знаках Unicode.</summary>
    private const int HeadChars = 240;

    /// <summary>Ответ чтения: код, строки вывода и конец вывода, который печатает клиент.</summary>
    private sealed record FeedAnswer(int Code, List<string> Text, string Tail = "");

    /// <summary>Шаги ②–④ и служебная строка.</summary>
    private static int ShowFeed(BodyOutput io, CardsConn conn, ReadModeArgs a, TouchResult touch, bool markReturned)
    {
        FeedAnswer answer;
        try
        {
            answer = IssueFeed(io, conn, a, touch.Lines);
        }
        catch (Exception)
        {
            // Выдача откатится закрытием соединения, а касание уже записано: без этих строк о возврате отметки
            // не узнал бы никто
            foreach (var line in touch.Lines) io.Print(line);
            PrintServiceLine(io, a, done: false, touch.Touched, markReturned);
            throw;
        }
        foreach (var line in answer.Text) io.Print(line);
        PrintServiceLine(io, a, done: true, touch.Touched, markReturned, answer.Tail);
        return answer.Code;
    }

    /// <summary>Выдача под замком записи: параллельный вызов той же роли ждёт и получает тот же ключ.</summary>
    private static FeedAnswer IssueFeed(BodyOutput io, CardsConn conn, ReadModeArgs a, List<string> touchLines)
    {
        var text = new List<string>();
        conn.Db.Exec("BEGIN IMMEDIATE");
        var cursor = conn.One(CursorRow, a.Role);
        if (cursor is null)
        {
            if (!a.Register)
            {
                PrintUnknownRole(io, conn, a.Role);
                conn.Rollback();
                return new FeedAnswer(1, text);
            }
            conn.Execute(RegisterReader, a.Role);
            text.Add(RegisteredLine(a.Role));
        }
        var lastRead = cursor is null ? 0L : cursor[0];

        var (conditions, parameters) = Conditions(a, lastRead);
        var where = string.Join(" AND ", conditions);
        // В базе ранней схемы колонки broadcast нет: объявления ею там не записаны, вместо неё — ноль
        var broadcast = conn.Execute("PRAGMA table_info(messages)").Any(c => c[1] is "broadcast") ? "broadcast" : "0";
        var rows = conn.Execute($"SELECT id, writer_role, timestamp, body_md, tags, priority, {broadcast} FROM messages "
                                + $"WHERE {where} ORDER BY timestamp ASC, id ASC LIMIT {a.Limit}", parameters.ToArray())
            .Select(r => NoteRow.Of(r) with { Broadcast = PyText.Truthy(r[6]) })
            .ToList();
        if (BrokenChronologyLine(conn) is { } warning) text.Add(warning);

        if (rows.Count == 0)
        {
            text.AddRange(touchLines);
            text.AddRange(EmptyFeed(conn, a, lastRead));
            conn.Commit();
            return new FeedAnswer(0, text);
        }

        // id > ? отбирает записки только по целой отметке
        var mark = (long)lastRead!;
        // Чистка — до поиска прежней выдачи: иначе перевыдавался бы ключ, строку которого стирает этот же вызов
        conn.Execute(DropOldBatches, a.Role);
        // Пока выдача не подтверждена, повторный вызов отдаёт её же: половинки ключа из двух выводов тогда сходятся.
        // Новое, пришедшее после неё, ждёт следующей
        var issued = conn.One(OpenIssue, a.Role, mark);
        var cut = false;
        if (issued is not null)
        {
            var edge = issued[1];
            var kept = rows.Where(r => PyLess("<=", r.Id, edge)).ToList();
            if (kept.Count == 0) issued = null;
            else
            {
                cut = kept.Count < rows.Count;
                rows = kept;
            }
        }

        // Подтверждается только показанное подряд: отбор --tag пропускает записки, и отметка встаёт перед первой
        // непоказанной — перечитать дешевле, чем потерять
        var shown = rows.Select(r => r.Id).ToHashSet();
        var batchMax = shown.Max();
        var firstUnshown = conn.Execute(NoteIdsUpTo, mark, batchMax)
            .Select(r => (long?)r[0])
            .FirstOrDefault(id => !shown.Contains(id!.Value));
        var confirmMax = firstUnshown - 1 ?? batchMax;

        // Остаток — тем же отбором, но выше показанного: им отличается «всё» от «упёрлось в предел»
        parameters[0] = batchMax;
        var rest = conn.One($"SELECT COUNT(*), MAX(id) FROM messages WHERE {where}", parameters.ToArray())!;
        var restCount = (long)rest[0]!;

        // Неподтверждённая выдача с тем же верхом — тоже та же выдача: вторую строку с ним база не примет
        var token = conn.One(UnackedBatch, a.Role, confirmMax)?[0] as string ?? issued?[0] as string;
        if (token is null)
        {
            token = NewHalf() + "-" + NewHalf();
            conn.Execute(InsertBatch, token, a.Role, confirmMax, confirmMax);
        }
        else
        {
            // Показано меньше прежнего (меньший --limit, отбор --tag) — ключ подтверждает не больше показанного
            conn.Execute(SetBatchTop, confirmMax, confirmMax, token);
        }
        var (first, second) = Halves(token);
        // Остаток держит прежняя выдача, если срезан её верхом или ключ — её же; иначе его держит --limit
        var held = issued is not null && (cut || token == issued[0] as string);

        var names = AddresseesOf(conn, shown.Min(), batchMax);
        var kinds = rows.ToDictionary(r => r.Id, r => names is null ? "" : KindOf(r, a.Role, names));
        var heads = rows.Where(r => kinds[r.Id] is "own" or "other").ToList();
        var bodies = rows.Where(r => kinds[r.Id] is not ("own" or "other")).ToList();

        text.Add($"[begin-of-batch] {rows.Count} нот, #{rows[0].Id}…#{batchMax} (cursor={mark}). "
                 + $"Токен разрезан: ПЕРВАЯ половина {first}, вторая — в ПОСЛЕДНЕЙ строке.");
        text.AddRange(touchLines);
        text.Add(names is null
            ? "⚠️ поле адресата не прочитано (таблицы message_addressee в базе нет) — показано всё целиком."
            : $"📖 Телами {bodies.Count}: "
              + string.Join(" · ", BodyKinds.Select(k => $"{k.Word} {bodies.Count(r => kinds[r.Id] == k.Kind)}"))
              + $". Заголовками {heads.Count}: чужих {heads.Count(r => kinds[r.Id] == "other")} · "
              + $"своих {heads.Count(r => kinds[r.Id] == "own")}.");
        if (firstUnshown is not null)
        {
            var filter = PyText.Truthy(a.Tag) ? $" (отбор --tag {a.Tag})" : "";
            var effect = confirmMax <= mark
                ? $"не сдвинет отметку прочитанного (она на #{mark})"
                : $"поднимет отметку прочитанного только до #{confirmMax}";
            text.Add($"⚠️  ПОКАЗАНО НЕ ПОДРЯД: записка #{firstUnshown} в этот вывод не попала{filter}. Подтверждение "
                     + $"{effect}: через непоказанное отметка не перескакивает, остальное придёт обычным чтением без отбора.");
        }
        if (restCount > 0)
        {
            // Причин остатка две, и совет у них разный: у перевыдачи --limit бесполезен до подтверждения
            text.Add(held
                ? $"⚠️  БАТЧ ПЕРЕВЫДАН (R16): прежний батч роли НЕ подтверждён, поэтому отданы те же {rows.Count} нот и тот "
                  + "же токен. **--limit здесь ни при чём** — любой лимит вернёт этот же батч.\n"
                  + $"   За ним ещё {restCount} нот (последняя #{PyText.Show(rest[1])}).\n"
                  + $"   ⇒ ПОДТВЕРДИ ack (ниже) — отметка встанет на #{confirmMax}, и СЛЕДУЮЩИЙ вызов отдаст остаток. "
                  + "Менять --limit до ack бессмысленно."
                : $"⚠️  БАТЧ УПЁРСЯ В ЛИМИТ (--limit {a.Limit}): за ним ещё {restCount} нот "
                  + $"(последняя #{PyText.Show(rest[1])}). Это НЕ «всё» — это «упёрлось».\n"
                  + $"   Подтвердишь этот батч — отметка встанет на #{confirmMax}, остаток НЕ пропадёт: зови ридер снова. "
                  + $"Нужен весь хвост сразу — --limit {restCount + rows.Count}.");
        }
        text.Add("");

        var urgency = Annotate(conn, rows, a.RoleArg);
        foreach (var row in bodies)
        {
            var word = BodyKinds.FirstOrDefault(k => k.Kind == kinds[row.Id]).Word;
            var whom = word is null ? "" : $" · {word}";
            text.Add($"--- #{row.Id} [{PyText.Show(row.Writer)}] {LocalTime.UtcToLocal(row.Ts)}"
                     + $"{BodyMark(urgency[row.Id], row.Priority)}{whom} {TagsText(row.Tags)}");
            text.Add(PyText.Show(row.Body));
            text.Add("");
        }
        if (heads.Count > 0)
        {
            var cards = RoleCardsOf(conn, a.Role, heads);
            text.Add($"── ЗАГОЛОВКАМИ ({heads.Count}): записки не вам, не в копии и не всем; свои — тоже ──");
            foreach (var row in heads)
                text.Add(FeedHead(row, urgency[row.Id], names!.GetValueOrDefault(row.Id), a.Role,
                    cards.GetValueOrDefault(row.Id)));
            text.Add($"   Тело — по номеру: python {a.DbQ}{a.DbOption} \"SELECT id, writer_role, body_md "
                     + $"FROM messages_all WHERE id IN ({string.Join(", ", heads.Take(3).Select(r => r.Id))})\"");
            text.Add("");
        }

        text.AddRange(a.Reminder!);
        text.Add("");

        // Остаток называется и здесь: «я всё прочитал» роль решает у команды подтверждения, а не в начале вывода
        if (restCount > 0)
        {
            var why = held
                ? "батч ПЕРЕВЫДАН (R16, прежний не подтверждён) — --limit ни при чём, ack откроет остаток"
                : $"батч упёрся в --limit {a.Limit}";
            text.Add($"⚠️  И ПОМНИ: за этим батчем ещё {restCount} нот (последняя #{PyText.Show(rest[1])}) — {why}, "
                     + "это НЕ конец ленты. ACK честен (показанное прочитано), но хвост НЕ прочитан.");
        }
        if (firstUnshown is not null)
            text.Add($"⚠️  И ПОМНИ: показано не подряд (первая непоказанная — #{firstUnshown}); "
                     + $"ack поднимет отметку прочитанного не выше #{confirmMax}.");

        conn.Commit();
        return new FeedAnswer(0, text,
            "[end-of-batch] Прочитал ЦЕЛИКОМ — подтверди СКЛЕЙКОЙ обеих половин (первая — в ПЕРВОЙ строке вывода):\n"
            + $"  python {a.Client} --role {a.Role}{a.DbOption} --ack <первая>-{second}");
    }

    /// <summary>В отборе пусто. Долг считается по всей ленте, поэтому никакое сужение отбора не выдаётся за
    /// дочитанную ленту.</summary>
    private static List<string> EmptyFeed(CardsConn conn, ReadModeArgs a, object? lastRead)
    {
        var unread = (long)conn.One(UnreadAfter, lastRead)![0]!;
        if (unread == 0) return [$"[{a.Role}] Нет непрочитанных сообщений (cursor={PyText.Show(lastRead)})"];
        var narrow = PyText.Truthy(a.Tag) ? $"--tag {a.Tag} · --limit {a.Limit}" : $"--limit {a.Limit}";
        return
        [
            $"[{a.Role}] В ЭТОМ ОТБОРЕ пусто ({narrow}) — но это НЕ значит, что лента дочитана.",
            $"   ⚠️ В ЛЕНТЕ непрочитанных: {unread} (cursor={PyText.Show(lastRead)}) — лента не дочитана.",
            $"   👉 читать: python {a.Client} --role {a.Role}",
        ];
    }

    /// <summary>Половина ключа — случайная: из состояния базы ключ не вычисляется.</summary>
    private static string NewHalf() => RandomNumberGenerator.GetHexString(6, lowercase: true);

    private static (string First, string Second) Halves(string token)
    {
        var cut = token.IndexOf('-');
        return cut >= 0
            ? (token[..cut], token[(cut + 1)..])
            : throw new InvalidOperationException($"ключ выдачи «{token}» в read_batches не из двух половин");
    }

    // ───────────── кому записка ─────────────

    /// <summary>Кому адресованы записки диапазона: имя верхним регистром и вид ('to' или 'cc'). Таблицы адресатов
    /// в базе нет — null: различить нечем, и всё показывается телами.</summary>
    private static Dictionary<long, List<(string Who, string Kind)>>? AddresseesOf(CardsConn conn, long low, long high)
    {
        List<SqliteRow> found;
        try
        {
            found = conn.Execute(NoteAddressees, low, high);
        }
        catch (SqliteException e) when (e.Message.Contains("no such table", StringComparison.Ordinal))
        {
            return null;
        }
        return found.GroupBy(r => (long)r[0]!)
            .ToDictionary(g => g.Key, g => g.Select(r => (PyText.Show(r[1]), PyText.Show(r[2]))).ToList());
    }

    /// <summary>Вид записки для роли: первый подошедший сверху вниз.</summary>
    private static string KindOf(NoteRow row, string role, Dictionary<long, List<(string Who, string Kind)>> names)
    {
        var to = names.GetValueOrDefault(row.Id) ?? [];
        if (IsWrittenBy(row, role)) return "own";
        if (to.Contains((role, "to"))) return "to";
        if (to.Any(n => n.Who == role)) return "cc";
        // «Всем» пишут по-разному: колонкой broadcast, меткой ALL или CTA, словом в поле адресата
        if (row.Broadcast || IsTaggedForAll(row.Tags) || to.Any(n => n.Who is "ALL" or "ВСЕ" or "ВСЕМ")) return "all";
        return to.Count > 0 ? "other" : "none";
    }

    private static bool IsWrittenBy(NoteRow row, string role) => row.Writer is string writer && PyText.Upper(writer) == role;

    /// <summary>Есть ли среди меток ALL или CTA. Пустое по Python (null, false, ноль) — меток нет.</summary>
    private static bool IsTaggedForAll(object? tags)
    {
        if (!PyText.Truthy(tags)) return false;
        var root = TagsRoot(tags);
        return root is not (null or false or 0.0) && !(root is BigInteger number && number.IsZero)
               && TagItems(root).Any(t => t is "ALL" or "CTA");
    }

    // ───────────── строка заголовка ─────────────

    /// <summary>Номер · час · срочность · автор → кому: первая непустая строка · пометки. Пометки и погасшая срочность —
    /// только у чужих записок.</summary>
    private static string FeedHead(NoteRow row, (bool Burn, string? Why) state, List<(string Who, string Kind)>? to,
        string role, object? card)
    {
        var first = HeadLine(row.Body);
        if (PyText.Length(first) > HeadChars) first = PyText.Head(first, HeadChars) + "…";
        var whom = to is null ? "" : $" → {string.Join(", ", to.Select(n => n.Who))}";
        var urgent = MarkFor(state, row.Priority);
        var marks = "";
        if (!IsWrittenBy(row, role))
        {
            // правило велит открывать critical и тогда, когда пометка уже погасла
            if (row.Priority is "critical" && !state.Burn) urgent = "critical·снято";
            if (row.Body is string body && NamesRole(body, role)) marks += " · вы названы";
            if (card is not null) marks += $" · ваша карточка #{PyText.Show(card)}";
        }
        return $"  #{row.Id} {PyText.Head(PyText.Show(row.Ts), 16)} {urgent} [{PyText.FormatWidth(row.Writer, 6)}]{whom}: "
               + first + marks;
    }

    /// <summary>Имя роли в тексте отдельным словом: (?&lt;!\w)ИМЯ(?!\w) у Python; знаки слова — по его таблице.</summary>
    private static bool NamesRole(string body, string role)
    {
        for (var at = body.IndexOf(role, StringComparison.Ordinal); at >= 0;
             at = body.IndexOf(role, at + 1, StringComparison.Ordinal))
        {
            var before = at > 1 && char.IsSurrogatePair(body[at - 2], body[at - 1]) ? at - 2 : at - 1;
            var after = at + role.Length;
            if ((before < 0 || !RuleStatus.IsWordChar(PyText.CodePointAt(body, before, out _)))
                && (after == body.Length || !RuleStatus.IsWordChar(PyText.CodePointAt(body, after, out _))))
                return true;
        }
        return false;
    }

    /// <summary>Номер карточки по номеру записки: записка приложена к карточке, у которой роль — хозяин или приёмщик.
    /// Таблиц или колонки приёмщика нет — пусто: пометка вспомогательная.</summary>
    private static Dictionary<long, object?> RoleCardsOf(CardsConn conn, string role, List<NoteRow> heads)
    {
        try
        {
            return conn.Execute(RoleCards, heads.Min(r => r.Id), heads.Max(r => r.Id), role)
                .ToDictionary(r => (long)r[0]!, r => r[1]);
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            return new Dictionary<long, object?>();
        }
    }
}
