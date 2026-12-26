using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «backlog-write»: перенос с Python шести пишущих подкоманд scripts/backlog.py — claim, status, comment, add,
/// criterion, edit. Порядок проверок, запросов и печати — как у скрипта; тексты — дословно.
/// Седьмая подкоманда accept («принято» не автора) и ответ --events при закрытии — план 16, этап 2: их у прежнего
/// скрипта не было, они написаны сразу здесь (BacklogWriteBody.Accept.cs, BacklogWriteBody.Status.cs).
/// Разбор командной строки, отказы до разбора, путь базы и проверку объявлений о правке делает тонкий клиент;
/// он же присылает то, что зависит от расположения скрипта и среды: путь проверки ссылок, интерпретатор, MEZO_ROLE.
/// Там, где скрипт падал трассировкой Python (файла --body-file нет, число не помещается в 64 бита, значение в базе
/// не того вида), тело отвечает одной строкой причины в поток ошибок и кодом 70; сделанное до падения остаётся.
/// </summary>
internal static partial class BacklogWriteBody
{
    /// <summary>Место, где у скрипта исключение Python: имя его класса нужно веткам «except Exception as e», печатающим type(e).__name__.</summary>
    private sealed class PyError(string pyClass, string what) : InvalidOperationException(what)
    {
        public string PyClass { get; } = pyClass;
    }

    // ───────────── запрос ─────────────

    private sealed record Args(
        string Cmd, string Db, bool DryRun, bool Full, BigInteger? Id, string? Actor, string? Role, string? Title, string? Body,
        string? BodyFile, string? Priority, string? Tags, BigInteger? Parent, string? Track, string? DoneWhen, string? DoneWhenFile,
        string? Text, string? TextFile, string? NewStatus, string? Foreign, string? Note, string? NoteFile, bool Interviewed,
        string? Reviewer, BigInteger? Minutes, bool Release, string? OffPool, string? RefsChecker, string Python, string? EnvRole,
        string? Events, string? Turn);

    private static readonly string[] Commands = ["claim", "status", "comment", "add", "criterion", "edit", "accept"];

    /// <summary>Ответ --events при закрытии карточки: перечень choices разбора аргументов клиента.</summary>
    private static readonly string[] EventsAnswers = ["yes", "none"];

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var a = new Args(
            Req(r, "cmd"), Req(r, "db"), Flag(r, "dry_run"), Flag(r, "full"), Int(r, "id"), Opt(r, "actor"), Opt(r, "role"),
            Opt(r, "title"), Opt(r, "body"), Opt(r, "body_file"), Opt(r, "priority"), Opt(r, "tags"), Int(r, "parent"),
            Opt(r, "track"), Opt(r, "done_when"), Opt(r, "done_when_file"), Opt(r, "text"), Opt(r, "text_file"),
            Opt(r, "new_status"), Opt(r, "foreign"), Opt(r, "note"), Opt(r, "note_file"), Flag(r, "interviewed"),
            Opt(r, "reviewer"), Int(r, "minutes"), Flag(r, "release"), Opt(r, "off_pool"), Opt(r, "refs_checker"),
            Req(r, "python"), Opt(r, "env_role"), Opt(r, "events"),
            // Прежний клиент ключа не шлёт: служба ставится раньше скриптов, и до их обновления карточки должны писаться
            r.TryGetProperty("turn", out _) ? Opt(r, "turn") : null);
        if (Array.IndexOf(Commands, a.Cmd) < 0)
            throw new BodyRequestException($"ключ «cmd»: подкоманда «{a.Cmd}» не из перечня ({string.Join(", ", Commands)})");
        // То, что разбор аргументов скрипта требует сам (required, значения по умолчанию, перечень choices): тонкий клиент
        // иного прислать не может, а без проверки тело упало бы на пустом месте или записало бы в базу любое слово
        if (a.Cmd == "add")
        {
            Need(a.Role, "role");
            Need(a.Title, "title");
            Need(a.Body, "body");
            Need(a.Tags, "tags");
            Need(a.DoneWhen, "done_when");
            if (a.Priority is not ("low" or "normal" or "high" or "critical"))
                throw new BodyRequestException("ключ «priority»: значение не из перечня (low, normal, high, critical)");
        }
        else
        {
            if (a.Id is null) throw new BodyRequestException("в запросе нужен ключ «id» (целое)");
            Need(a.Actor, "actor");
        }
        if (a.Cmd is "claim" or "edit" or "status" or "accept") Need(a.Note, "note");
        if (a.Cmd == "status") Need(a.NewStatus, "new_status");
        if (a.Events is not null && Array.IndexOf(EventsAnswers, a.Events) < 0)
            throw new BodyRequestException($"ключ «events»: значение не из перечня ({string.Join(", ", EventsAnswers)})");
        if (a.Cmd == "comment") Need(a.Body, "body");
        if (a.Cmd == "criterion") Need(a.Text, "text");
        return a;
    }

    private static void Need(string? value, string key)
    {
        if (value is null) throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка) для этой подкоманды");
    }

    private static string Req(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка)");
        return v.GetString()!;
    }

    private static string? Opt(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.String or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка или null)");
        return v.ValueKind == JsonValueKind.Null ? null : v.GetString();
    }

    private static bool Flag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true или false)");
        return v.ValueKind == JsonValueKind.True;
    }

    /// <summary>Целое Python: без предела в 64 бита (разбор аргументов с type=int принимает любое), поэтому большое целое.</summary>
    private static BigInteger? Int(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (!BigInteger.TryParse(v.GetRawText(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var number))
            throw new BodyRequestException($"ключ «{key}»: нужно целое число");
        return number;
    }

    // ───────────── мелочи скрипта ─────────────

    /// <summary>sys.exit(текст): текст в поток ошибок, код 1.</summary>
    private static CardsExit Die(BodyOutput io, string text) => CardsCommon.Die(io, text);

    /// <summary>
    /// _event общим куском. Номер карточки сюда приходит уже проверенным 64-битным целым; прежнее и новое состояние —
    /// текст поля либо пусто (поле состояния текстовое).
    /// </summary>
    private static void Event(CardsConn cards, object? id, string actor, string type, string? body = "", object? from = null, object? to = null) =>
        CardsCommon.Event(cards, (long)id!, actor, type, body, from as string, to as string);

    /// <summary>Значение для привязки к запросу: целое шире 64 бит у Python — OverflowError при передаче базе.</summary>
    private static object? Bind(BigInteger? value)
    {
        if (value is not { } big) return null;
        if (big < long.MinValue || big > long.MaxValue)
            throw new PyError("OverflowError", "целое не помещается в 64 бита: у скрипта здесь OverflowError при передаче базе");
        return (long)big;
    }

    /// <summary>Только текст: значение из базы, у которого скрипт зовёт метод строки или берёт срез.</summary>
    private static string TextOf(object? value, string what) => value switch
    {
        string s => s,
        null => throw new PyError("TypeError", $"{what}: в базе пусто, у скрипта здесь исключение Python"),
        _ => throw new PyError("AttributeError", $"{what}: в базе не текст, у скрипта здесь исключение Python"),
    };

    /// <summary>(x or ""): ложное значение — пустая строка; непустое не-строка дальше у скрипта падает на методе строки.</summary>
    private static string OrEmpty(object? value, string what) => PyText.Truthy(value) ? TextOf(value, what) : "";

    /// <summary>Имя класса исключения модуля sqlite3 по коду SQLite (таблица CPython: основной код, не расширенный).</summary>
    private static string PyErrorClass(int code) => (code & 0xFF) switch
    {
        2 or 12 => "InternalError",
        7 => "MemoryError",
        1 or 3 or 4 or 5 or 6 or 8 or 9 or 10 or 13 or 14 or 15 or 16 or 17 => "OperationalError",
        19 or 20 => "IntegrityError",
        18 => "DataError",
        21 or 25 => "InterfaceError",
        _ => "DatabaseError",
    };

    /// <summary>type(e).__name__ для веток «except Exception as e»: что у Python было бы на месте исключения тела.</summary>
    private static string PyClassOf(Exception e) => e switch
    {
        SqliteException s => PyErrorClass(s.Code),
        PyError p => p.PyClass,
        DecoderFallbackException => "OperationalError",   // текст из базы не UTF-8: у модуля sqlite3 это OperationalError
        _ => "Exception",
    };

    /// <summary>Исключения, которые ветка «except Exception» скрипта поймала бы; негодный запрос и тип вне перечня службы — нет.</summary>
    private static bool IsScriptException(Exception e) => e is SqliteException or PyError or DecoderFallbackException;

    /// <summary>
    /// re.match(r"до (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC", текст): срок объявления в начале тела события или null.
    /// \d — любая десятичная цифра Unicode, как у Python.
    /// </summary>
    private static string? ClaimUntil(string text)
    {
        const string head = "до ";
        if (!text.StartsWith(head, StringComparison.Ordinal)) return null;
        var i = head.Length;
        var start = i;
        bool Digits(int n)
        {
            for (var k = 0; k < n; k++)
            {
                if (i >= text.Length) return false;
                var cp = PyText.CodePointAt(text, i, out var width);
                if (PyText.DecimalValue(cp) < 0) return false;
                i += width;
            }
            return true;
        }
        bool Literal(char c)
        {
            if (i >= text.Length || text[i] != c) return false;
            i++;
            return true;
        }
        if (!(Digits(4) && Literal('-') && Digits(2) && Literal('-') && Digits(2) && Literal(' ')
              && Digits(2) && Literal(':') && Digits(2) && Literal(':') && Digits(2)))
            return null;
        var until = text[start..i];
        return text.AsSpan(i).StartsWith(" UTC", StringComparison.Ordinal) ? until : null;
    }

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = ReadOnce(Parse(request));
        var item = ItemOf(a, WriteChecks.ChatIn(request));
        try
        {
            // Соединение открыто ВНУТРИ try: текст отказа печатается раньше строки завершения холостого прогона,
            // как у скрипта. writes: соединение несёт функцию, по которой триггеры таблиц узнают запись службы
            using var cards = CardsCommon.Conn(io, a.Db, a.DryRun, writes: true);
            try
            {
                if (!WriteChecks.BiteBroken("no-call-card")) WriteChecks.Before(io, cards, item, a.Cmd == "add" ? "⛔ карточка НЕ заведена" : $"⛔ карточка #{a.Id} НЕ изменена");
                Dispatch(cards, io, a);
            }
            catch (Exception e) when (a.DryRun && e is not CardsExit && e is not BodyRequestException)
            {
                // У скрипта здесь трассировка Python, а строка завершения холостого прогона всё равно печатается последней:
                // строка причины идёт отсюда, чтобы строка завершения осталась после неё
                io.PrintErr($"тело backlog-write: {e.Message.Replace("\r", " ").Replace("\n", " ")}");
                return Bodies.InternalErrorCode;
            }
            return 0;
        }
        catch (CardsExit e)
        {
            return WriteRefusals.Count(item, e);
        }
    }

    /// <summary>Файлы с текстами читаются один раз, до проверок: проверено ровно то, что запишет подкоманда.</summary>
    private static Args ReadOnce(Args a)
    {
        var (body, bodyFile) = WriteChecks.ReadOnce(a.Body, a.BodyFile);
        var (doneWhen, doneWhenFile) = WriteChecks.ReadOnce(a.DoneWhen, a.DoneWhenFile);
        var (text, textFile) = WriteChecks.ReadOnce(a.Text, a.TextFile);
        var (note, noteFile) = WriteChecks.ReadOnce(a.Note, a.NoteFile);
        return a with
        {
            Body = body, BodyFile = bodyFile, DoneWhen = doneWhen, DoneWhenFile = doneWhenFile, Text = text, TextFile = textFile,
            Note = note, NoteFile = noteFile,
        };
    }

    /// <summary>Чья рука: --actor, а у add без него — роль карточки, как и у самой записи.</summary>
    private static WriteItem ItemOf(Args a, string? chat) =>
        new(a.Db, a.DryRun, $"backlog:{a.Cmd}", string.IsNullOrEmpty(a.Actor) || WriteChecks.BiteBroken("role-not-hand") ? a.Role ?? "" : a.Actor, "--actor ", chat,
            WriteChecks.Texts(("название", a.Title), ("тело", a.Body), ("критерий", WriteChecks.BiteBroken("criterion-unread") ? null : a.DoneWhen), ("критерий", a.Text),
                ("пояснение", a.Note), ("причина вне набора", a.OffPool)));

    private static void Dispatch(CardsConn cards, BodyOutput io, Args a)
    {
        // Ход и погашенное «новое» — одним местом на все пишущие подкоманды; у add номер появляется только после записи
        var last = CardsTurn.LastEvent(cards);
        switch (a.Cmd)
        {
            case "claim": Claim(cards, io, a); break;
            case "status": Status(cards, io, a); break;
            case "comment": Comment(cards, io, a); break;
            case "add": Add(cards, io, a); break;
            case "criterion": Criterion(cards, io, a); break;
            case "accept": Accept(cards, io, a); break;
            default: Edit(cards, io, a); break;
        }
        if (a.Id is { } id) CardsTurn.PrintAfter(cards, io, (long)id, a.Actor!, last);
    }

    /// <summary>
    /// Запись «чем занята роль» тем же вызовом: INSERT … ON CONFLICT в role_status и фиксация. Текст запроса — как у скрипта.
    /// </summary>
    private static void WriteRoleStatus(CardsConn cards, string role, string status)
    {
        cards.Execute(
            "INSERT INTO role_status (role, status, updated_at) "
            + "VALUES (?, ?, datetime('now')) "
            + "ON CONFLICT(role) DO UPDATE SET status = excluded.status, "
            + "updated_at = excluded.updated_at", role, status);
        cards.Commit();
    }
}
