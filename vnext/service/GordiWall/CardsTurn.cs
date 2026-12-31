using System.Globalization;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// «Чей ход» и «новое» у карточек — единственное место расчёта. Нигде не хранится: считается при чтении по журналу
/// backlog_events, состоянию карточки и запискам, которые назвали её номер. Хранится одно — явная передача хода: событие
/// turn с телом «ход: РОЛЬ (прежде: …)», его пишет ключ --turn.
/// Хозяин — роль, чья карточка; владелец — человек. Состояние берётся из самой карточки: взятие переводит open в
/// in_progress без события. Из двух живых взятий действует последнее: снято или истекло оно — ход идёт по состоянию, прежнее
/// взятие уже не помнится.
/// Таблиц записок и столбца reviewer в базе может не быть: «новое» тогда считается по одним событиям, и это говорит строка;
/// приёмщик считается неназванным.
/// </summary>
internal sealed class CardsTurn
{
    private const int NoteDays = 30;       // чужие записки старше — не новое; событиям карточки срока нет
    private const int Shown = 5;           // строк в перечне без --full
    private const int FastSeconds = 180;   // погашено раньше — спросить, ответ ли это

    private const string Nobody = "нет", HumanOwner = "владелец", Unknown = "неизвестно", NoOwner = "любая роль (хозяина у карточки нет)";

    /// <summary>Чей ход: кто · каким событием · с какого часа.</summary>
    internal sealed record Turn(string Who, string What, string Since);

    /// <summary>Чужая запись после последнего следа хозяина: событие карточки или записка с её номером.</summary>
    internal sealed record Entry(string Who, string What, string At, string Text, bool IsNote);

    private sealed record CardEvent(long Id, string At, string Actor, string Type, string To, string Body);

    private sealed record Note(long Id, string Writer, string At, string Body);

    private sealed record Card(long Id, string Owner, string Title, string Status, string Reason, string Reviewer,
        string CreatedAt, string UpdatedAt, List<CardEvent> Events);

    private static readonly Regex ClaimBody = new(@"\Aдо (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC", RegexOptions.CultureInvariant);

    private static readonly Regex TurnBody = new(@"\Aход: (\S+)", RegexOptions.CultureInvariant);

    // Номер карточки в записке: слово «карточка» в любой форме вплотную к «#N» и номера перечисления за ним. Разбор — тот же, что
    // у проверки ссылок (check-dangling-refs.py), но знак «#» обязателен; голое «#N» и «записка #N» — не карточка
    private static readonly Regex CardRefs = new(
        @"(?<![а-яё])карточ(?:к|ек)\w*(?:[^\S\n]*\.{2,}[^\S\n]+|\s+)#(?<n>[0-9]{1,5})\b"
        + @"(?:[^\S\n]*(?:\n[^\S\n]*(?:(?:[·,;/&+—–-]|и|или)[^\S\n]*)?|(?:(?:[·,;/&+—–-]|и|или)[^\S\n]*)?(?:\n[^\S\n]*)?)#(?<n>[0-9]{1,5})\b)*",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    // События, которые для хозяина — новое. Взятие, его снятие, набор и название — нет
    private static readonly Dictionary<string, string> NewTypes = new(StringComparer.Ordinal)
    {
        ["comment"] = "комментарий", ["status_change"] = "состояние→", ["accepted"] = "принято", ["created"] = "завела карточку",
        ["criterion_set"] = "критерий", ["reviewer_set"] = "приёмщик", ["turn"] = "передала ход",
    };

    private readonly SqliteDb _db;
    private readonly string _now;
    private readonly List<string> _alive;                 // живые роли; таблицы ролей нет — пусто
    private readonly string? _notesFrom;                  // лента вместе с архивом, без архива или null — таблиц записок нет
    private readonly Dictionary<long, Card> _cards;

    /// <summary>Прочесть карточки с журналом: все или одну.</summary>
    public CardsTurn(SqliteDb db, long? only = null)
    {
        _db = db;
        _now = Text(db.Query("SELECT datetime('now')")[0][0]);
        _alive = HasColumn(db, "roles", "lifecycle")
            ? db.Query("SELECT role FROM roles WHERE lifecycle = 'alive' ORDER BY role").Select(r => PyText.Upper(Text(r[0]))).ToList()
            : [];
        _notesFrom = new[] { "messages_all", "messages" }.FirstOrDefault(t => HasColumn(db, t, "writer_role"));
        var events = db.Query(
                "SELECT backlog_id, id, at, actor_role, event_type, to_status, substr(body_md, 1, 400) FROM backlog_events "
                + "WHERE ?1 IS NULL OR backlog_id = ?1 ORDER BY id", only)
            .ToLookup(r => r[0] as long? ?? 0,
                r => new CardEvent((long)r[1]!, Text(r[2]), PyText.Upper(Text(r[3])), Text(r[4]), Text(r[5]), Text(r[6])));
        var reviewer = HasColumn(db, "backlog", "reviewer") ? "reviewer" : "NULL";
        _cards = db.Query(
                $"SELECT id, role, title, status, blocked_reason, {reviewer}, created_at, updated_at FROM backlog "
                + "WHERE ?1 IS NULL OR id = ?1", only)
            .Select(r => new Card((long)r[0]!, Text(r[1]) is { Length: > 0 } owner ? PyText.Upper(owner) : NoOwner, Text(r[2]), Text(r[3]), Text(r[4]), PyText.Strip(Text(r[5])),
                Text(r[6]), Text(r[7]), events[(long)r[0]!].ToList()))
            .ToDictionary(c => c.Id);
    }

    private static string Text(object? value) => value is null ? "" : PyText.Show(value);

    private static bool HasColumn(SqliteDb db, string table, string column) =>
        db.Query("SELECT 1 FROM pragma_table_info(?) WHERE name = ?", table, column).Count > 0;

    /// <summary>Начало текста одной строкой.</summary>
    private static string Brief(string text)
    {
        var line = PyText.JoinWords(text);
        return PyText.Length(line) <= 60 ? line : PyText.Head(line, 59) + "…";
    }

    private static string Minute(string at) => $"{PyText.Head(at, 16)} UTC";

    private static bool IsWork(string state) => state is "open" or "in_progress";

    private static bool IsClosed(string state) => state is "done" or "failed" or "dropped";

    private static bool HasNoTurn(string state) => IsClosed(state) || state == "frozen";

    // ───────────── чей ход ─────────────

    private static string AnyBut(string owner) => owner == NoOwner ? NoOwner : $"любая роль, кроме {owner}";

    private bool ReviewerIsRole(Card card) => _alive.Contains(PyText.Upper(card.Reviewer));

    /// <summary>Куда ход велит состояние. Приёмщик, записанный словами, — «любая роль, кроме хозяина», без догадок.</summary>
    private string ByState(Card card, string state) => state switch
    {
        "awaiting_word" => HumanOwner,
        "blocked" => Unknown,
        "in_review" => ReviewerIsRole(card) ? PyText.Upper(card.Reviewer) : AnyBut(card.Owner),
        _ => HasNoTurn(state) ? Nobody : card.Owner,
    };

    private string StateText(Card card, string state) => state switch
    {
        "in_review" => "сдана на приёмку"
                       + (card.Reviewer.Length == 0 || ReviewerIsRole(card) ? "" : $", приёмщик словами: «{Brief(card.Reviewer)}»"),
        "awaiting_word" => "ждёт слова владельца",
        "blocked" => card.Reason.Length > 0 ? $"заблокирована: «{Brief(card.Reason)}»" : "заблокирована, причина не записана",
        "frozen" => "заморожена",
        _ => $"состояние→{state}",
    };

    private Turn Of(Card card)
    {
        var owner = card.Owner;
        var state = "open";
        string? holder = null, until = null;   // чьё взятие последнее и до какого часа; срок вышел — until пуст, holder остаётся
        var passed = false;                    // ход стоит по событию turn
        var turn = new Turn(owner, "заведена", card.CreatedAt);

        void Go(string who, string what, string since)
        {
            turn = new Turn(who, what, since);
            passed = false;
        }

        void Expire(string at)
        {
            if (until is null || string.CompareOrdinal(at, until) <= 0) return;
            Go(ByState(card, state), $"взятие {holder} истекло без итога", until);
            until = null;
        }

        foreach (var e in card.Events)
        {
            Expire(e.At);
            if (e.Type is "created" or "status_change")
            {
                if (e.To.Length > 0) state = e.To;
                // Живое взятие переживает переход в работу: ход до срока у взявшей
                if (until is not null && IsWork(state)) continue;
                holder = until = null;
                Go(ByState(card, state), e.Type == "created" && IsWork(state) ? "заведена" : StateText(card, state), e.At);
                continue;
            }
            if (HasNoTurn(state)) continue;
            switch (e.Type)
            {
                case "claim" when ClaimBody.Match(e.Body) is { Success: true } claim:
                    holder = e.Actor;
                    until = claim.Groups[1].Value;
                    Go(e.Actor, $"взятие до {Minute(until)}", e.At);
                    break;
                case "claim_release" when e.Actor == holder:
                    holder = until = null;
                    Go(state == "in_review" && e.Actor != owner ? owner : ByState(card, state), $"взятие снято ({e.Actor})", e.At);
                    break;
                case "accepted":
                    holder = until = null;
                    Go(owner, $"принято ({e.Actor}), осталось закрыть", e.At);
                    break;
                case "turn" when TurnBody.Match(e.Body) is { Success: true } pass:
                    // Передача сильнее взятия, даже взятия самой названной роли: иначе просьба погасла бы вместе с его сроком
                    holder = until = null;
                    Go(pass.Groups[1].Value, $"передала {e.Actor}", e.At);
                    passed = true;
                    break;
                default:
                    // Комментарий того, у кого был ход, возвращает ход хозяину — если у автора нет живого взятия.
                    // Переданный ключом ход держится до ЛЮБОЙ следующей записи названной роли
                    if (e.Actor == owner || (e.Actor == holder && until is not null)) break;
                    if ((e.Type == "comment" || passed) && (e.Actor == turn.Who || turn.Who == AnyBut(owner)))
                        Go(owner, $"ответила {e.Actor}", e.At);
                    break;
            }
        }
        Expire(_now);
        if (state != card.Status && !(IsWork(state) && IsWork(card.Status)))
            Go(ByState(card, card.Status), StateText(card, card.Status) + ", события об этом нет", card.UpdatedAt);
        return turn;
    }

    private static string Named(string who, string reader) => $"ход: {who}{(who == reader ? " (ты)" : "")}";

    private static string Say(Turn turn, string reader) => $"{Named(turn.Who, reader)}, {turn.What}, с {Minute(turn.Since)}";

    /// <summary>Коротко, для перечня: «ход: РОЛЬ»; у самой роли — «ход: РОЛЬ (ты)».</summary>
    public string Short(long id, string reader) => Named(Of(_cards[id]).Who, reader);

    /// <summary>Целиком: кто, каким событием, с какого часа.</summary>
    public string Line(long id, string reader) => Say(Of(_cards[id]), reader);

    /// <summary>Кому передан ход событием turn; тело не того вида — null.</summary>
    public static string? PassedTo(string body) => TurnBody.Match(body) is { Success: true } m ? m.Groups[1].Value : null;

    // ───────────── передача хода: ключ --turn ─────────────

    /// <summary>
    /// Проверить --turn до первой записи и вернуть тело события turn; ключа нет — null. Состояние — то, в котором карточка
    /// окажется: <paramref name="newState"/> у status, нынешнее у comment.
    /// </summary>
    public static string? CheckTurn(SqliteDb db, BodyOutput io, string? asked, long id, string actorArg, string? newState)
    {
        if (asked is null) return null;
        var actor = PyText.Upper(actorArg);
        var to = PyText.Upper(PyText.Strip(asked));
        var turns = new CardsTurn(db, id);
        var card = turns._cards[id];
        var state = newState ?? card.Status;
        if (to.StartsWith("ВЛАДЕЛ", StringComparison.Ordinal))
            throw Refuse(io, "владелец — человек, ход ему передаёт состояние, а не ключ",
                $"backlog.py status {id} awaiting_word --actor {actor} --note \"вопрос владельцу\"");
        if (to == actor)
            throw Refuse(io, $"{to} — ты сама, ход передают другой роли",
                $"делаешь сама: backlog.py claim {id} --actor {actor} --note \"что делаешь\"");
        if (!turns._alive.Contains(to))
            throw Refuse(io, $"роли «{asked}» среди живых нет",
                "живые роли: " + (turns._alive.Count > 0 ? string.Join(" · ", turns._alive) : "в базе не названы"));
        if (newState == "in_review")
            throw Refuse(io, "при сдаче на приёмку ход передаёт имя приёмщика",
                $"backlog.py status {id} in_review --actor {actor} --reviewer {to}");
        if (HasNoTurn(state) || state == "awaiting_word")
            throw Refuse(io, $"в состоянии «{state}» ход не передаётся — ход: {turns.ByState(card, state)}",
                "ключ работает на карточке open, in_progress, blocked, а у comment — ещё и in_review");
        return $"ход: {to} (прежде: {turns.Of(card).Who})";
    }

    private static CardsExit Refuse(BodyOutput io, string why, string hint)
    {
        io.PrintErr($"⛔ --turn: {why}. Ничего не записано.");
        return CardsCommon.Die(io, $"   {hint}");
    }

    // ───────────── новое на карточках хозяина ─────────────

    private static IEnumerable<long> CardsIn(string text) =>
        CardRefs.Matches(text).SelectMany(m => m.Groups["n"].Captures).Select(c => long.Parse(c.Value, CultureInfo.InvariantCulture)).Distinct();

    /// <summary>
    /// Записки, где встречается <paramref name="mark"/>: роли <paramref name="owner"/> — все, вместе с архивом; чужие — за 30 суток
    /// и без объявлений всем. null — таблиц записок в базе нет.
    /// </summary>
    private List<Note>? ReadNotes(string owner, string mark)
    {
        if (_notesFrom is null) return null;
        var toAll = new[] { "messages", "messages_archive" }.Where(t => HasColumn(_db, t, "broadcast"))
            .SelectMany(t => _db.Query($"SELECT id FROM {t} WHERE broadcast = 1")).Select(r => (long)r[0]!).ToHashSet();
        return _db.Query(
                $"SELECT id, writer_role, timestamp, body_md FROM {_notesFrom} WHERE instr(body_md, ?) > 0 "
                + "AND (upper(writer_role) = ? OR timestamp >= datetime('now', ?))", mark, owner, $"-{NoteDays} days")
            .Select(r => new Note((long)r[0]!, PyText.Upper(Text(r[1])), Text(r[2]), Text(r[3])))
            .Where(n => n.Writer == owner || !toAll.Contains(n.Id)).ToList();
    }

    /// <summary>Чужие записи позже последнего следа хозяина — его события на карточке или записки с её номером; по возрастанию часа.</summary>
    private static List<Entry> FreshOn(Card card, IEnumerable<Note> named)
    {
        var notes = named.OrderBy(n => n.At, StringComparer.Ordinal).ThenBy(n => n.Id).ToList();
        var ownEvent = card.Events.LastOrDefault(e => e.Actor == card.Owner);
        var ownNote = notes.LastOrDefault(n => n.Writer == card.Owner);
        var fresh = new List<Entry>();
        CardEvent? previous = null;
        foreach (var e in card.Events)
        {
            // Критерий новой карточки, приёмщик и передача хода ложатся второй строкой той же записи — это не ещё одна новость
            var second = e.Type is "criterion_set" or "reviewer_set" or "turn"
                         && previous is not null && previous.Actor == e.Actor && previous.At == e.At;
            previous = e;
            if (second || e.Actor == card.Owner || !NewTypes.TryGetValue(e.Type, out var what)) continue;
            if (e.Id < (ownEvent?.Id ?? 0) || string.CompareOrdinal(e.At, ownNote?.At ?? "") <= 0) continue;
            // У «принято» первая строка — служебная, у «заведена» текст повторяет заголовок
            var text = e.Type switch
            {
                "accepted" => e.Body.Contains('\n') ? e.Body[(e.Body.IndexOf('\n') + 1)..] : "",
                "created" => "",
                _ => e.Body,
            };
            fresh.Add(new Entry(e.Actor, e.Type == "status_change" ? what + e.To : what, e.At, Brief(text), IsNote: false));
        }
        var ownNoteAt = ownNote is null ? -1 : notes.IndexOf(ownNote);
        fresh.AddRange(notes.Where((n, i) => i > ownNoteAt && n.Writer != card.Owner
                                             && string.CompareOrdinal(n.At, ownEvent?.At ?? "") > 0)
            .Select(n => new Entry(n.Writer, $"записка #{n.Id}", n.At, Brief(PyText.Head(n.Body, 400)), IsNote: true)));
        return fresh.OrderBy(e => e.At, StringComparer.Ordinal).ToList();
    }

    /// <summary>«Новое» одной карточки; записка <paramref name="without"/> в счёт не идёт.</summary>
    private List<Entry> FreshOn(Card card, long? without = null) =>
        FreshOn(card, (ReadNotes(card.Owner, $"#{card.Id}") ?? []).Where(n => n.Id != without && CardsIn(n.Body).Contains(card.Id)));

    /// <summary>Два раздела сводки роли: «новое на твоих карточках» и «ход твой на чужих». Подкоманда news.</summary>
    public static void PrintNews(SqliteDb db, BodyOutput io, string roleArg, bool full)
    {
        var role = PyText.Upper(PyText.Strip(roleArg));
        var turns = new CardsTurn(db);
        if (HasColumn(db, "roles", "role") && db.Query("SELECT 1 FROM roles WHERE upper(role) = ?", role).Count == 0
            && !turns._cards.Values.Any(c => c.Owner == role))
            io.Print($"⚠️ роли «{role}» в базе нет, карточек у неё тоже — проверь имя");
        var notes = turns.ReadNotes(role, "#");
        var byCard = (notes ?? []).SelectMany(n => CardsIn(n.Body).Select(id => (Id: id, Note: n))).ToLookup(x => x.Id, x => x.Note);
        var fresh = turns._cards.Values.Where(c => c.Owner == role && !IsClosed(c.Status))
            .Select(c => (Card: c, Entries: FreshOn(c, byCard[c.Id]))).Where(x => x.Entries.Count > 0)
            .OrderByDescending(x => x.Entries[^1].At, StringComparer.Ordinal).ToList();
        if (fresh.Count > 0)
        {
            io.Print($"🆕 НОВОЕ НА ТВОИХ КАРТОЧКАХ: {fresh.Count} (чужие записи после твоего последнего следа на карточке; "
                     + $"записки — окно {NoteDays} суток)");
            PrintCapped(io, fresh.Select(x => $"   карточка #{x.Card.Id} {PyText.Head(x.Card.Title, 70)} — {NewsText(x.Entries[^1])}"
                                              + (x.Entries.Count > 1 ? $" и ещё {x.Entries.Count - 1}" : "")).ToList(), role, full);
        }
        else
            io.Print(notes is null ? "🆕 новых событий на твоих карточках нет" : $"🆕 нового на твоих карточках нет (окно {NoteDays} суток)");
        if (notes is null) io.Print("   " + NotesMissing);
        if (!turns.PrintMyTurns(io, role, full)) io.Print("🫱 твоего хода на чужих карточках нет");
    }

    private const string NotesMissing = "⚠️ записки не посчитаны: таблиц записок в базе нет, учтены только события карточек";

    private static string NewsText(Entry e) => e.IsNote
        ? $"{e.What} ({e.Who}, {PyText.Head(e.At, 10)})"
        : $"{e.Who}: {e.What}, {Minute(e.At)}" + (e.Text.Length > 0 ? $" «{e.Text}»" : "");

    /// <summary>Чужие карточки, где ход у роли: давние первыми. Нет таких — не печатает ничего и возвращает false.</summary>
    public bool PrintMyTurns(BodyOutput io, string role, bool full)
    {
        var mine = _cards.Values.Where(c => c.Owner != role && !HasNoTurn(c.Status)).Select(c => (Card: c, Turn: Of(c)))
            .Where(x => x.Turn.Who == role).OrderBy(x => x.Turn.Since, StringComparer.Ordinal).ToList();
        if (mine.Count == 0) return false;
        io.Print($"🫱 ХОД ТВОЙ НА ЧУЖИХ КАРТОЧКАХ: {mine.Count}");
        PrintCapped(io, mine.Select(x => $"   карточка #{x.Card.Id} [{x.Card.Owner}] {PyText.Head(x.Card.Title, 70)} — {Say(x.Turn, role)}")
            .ToList(), role, full);
        return true;
    }

    private static void PrintCapped(BodyOutput io, List<string> lines, string role, bool full)
    {
        foreach (var line in full ? lines : lines.Take(Shown)) io.Print(line);
        if (!full && lines.Count > Shown) io.Print($"   … и ещё {lines.Count - Shown} — backlog.py news --role {role} --full");
    }

    // ───────────── что погасила запись ─────────────

    /// <summary>Последнее событие журнала: берётся до записи и отделяет от неё прежний след хозяина.</summary>
    public static long LastEvent(SqliteDb db) => (long)db.Query("SELECT coalesce(max(id), 0) FROM backlog_events")[0][0]!;

    /// <summary>
    /// После записи: чей теперь ход и что погашено. «Новое» до записи считается здесь же — без событий хозяина позже
    /// <paramref name="last"/>: чужая запись, которая легла, пока подкоманда работала, тоже погашена и обязана быть названа.
    /// </summary>
    public static void PrintAfter(SqliteDb db, BodyOutput io, long id, string actorArg, long last)
    {
        var actor = PyText.Upper(actorArg);
        try
        {
            var turns = new CardsTurn(db, id);
            var card = turns._cards[id];
            io.Print("   " + Say(turns.Of(card), actor));
            if (card.Owner != actor) return;
            if (turns._notesFrom is null) io.Print("   " + NotesMissing);
            var was = card with { Events = card.Events.Where(e => e.Id <= last || e.Actor != actor).ToList() };
            PrintQuenched(io, card, turns.FreshOn(was), turns.FreshOn(card), turns._now);
        }
        catch (Exception e)     // любой сбой: запись уже состоялась, и код отказа заставил бы роль повторить её
        {
            io.PrintErr($"⚠️ запись состоялась, а ход и погашенное не посчитаны: {e.Message}");
        }
    }

    /// <summary>Что погасила уже отправленная записка на карточках своей роли. Подкоманда quenched, зовёт write-message.py.</summary>
    public static void PrintQuenchedByNote(SqliteDb db, BodyOutput io, long noteId)
    {
        var found = db.Query("SELECT writer_role, timestamp, body_md FROM messages WHERE id = ?", noteId);
        if (found.Count == 0) throw CardsCommon.Die(io, $"записки #{noteId} в базе нет");
        var writer = PyText.Upper(Text(found[0][0]));
        var turns = new CardsTurn(db);
        foreach (var id in CardsIn(Text(found[0][2])))
            if (turns._cards.TryGetValue(id, out var card) && card.Owner == writer && !IsClosed(card.Status))
                PrintQuenched(io, card, turns.FreshOn(card, without: noteId), turns.FreshOn(card), Text(found[0][1]));
    }

    private static void PrintQuenched(BodyOutput io, Card card, List<Entry> before, List<Entry> after, string now)
    {
        var gone = before.Where(e => !after.Contains(e)).ToList();
        if (gone.Count == 0) return;
        io.Print($"   👁 погашено «новое» на карточке #{card.Id}: {gone.Count}");
        foreach (var e in gone.TakeLast(Shown))
            io.Print($"   · {e.Who} · {Minute(e.At)} · {e.What}" + (e.Text.Length > 0 ? $" «{e.Text}»" : ""));
        if (gone.Count > Shown) io.Print($"   … и ещё {gone.Count - Shown}, раньше этих");
        if (Hour(now) - Hour(gone[^1].At) is { } passed && passed.TotalSeconds is >= 0 and < FastSeconds)
            io.Print($"   ⚠️ погашено через {(int)passed.TotalSeconds} с после записи {gone[^1].Who} — ответ ли это?");
    }

    private static DateTime? Hour(string at) =>
        DateTime.TryParseExact(PyText.Head(at, 19), "yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture, DateTimeStyles.None, out var hour)
            ? hour : null;
}
