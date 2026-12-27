using System.Globalization;
using System.Numerics;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Тело «improve»: события контура (сбой, нехватка инструмента, новый тип задачи, близкий промах) и их классы со
/// счётчиком. Подкоманды: add — записать событие; list — классы одной строкой каждый; show — один класс, его меры и
/// события; assess — первая оценка класса: «меру не вводим» или мера (план 16, этап 3; ImproveBody.Assess.cs);
/// settle — сверка мер: исход verified или failed (план 16, этап 4; ImproveBody.Settle.cs). Сбой класса после его меры
/// add сам отмечает исходом failed (этап 4), если шаг схемы исхода применён. guard — проверка «улучшения» общего прогона
/// guard-all.py; brief — строка стартовой сводки role-brief.py (план 16, этап 5; ImproveBody.Watch.cs). Цена разбора —
/// столбцы cost_tokens (шаг 20261213-improve-cost.py) и cost_kind (шаг 20261219-improve-cost-kind.py) журнала класса:
/// их пишет assess — --tokens N (tokens помощников) либо --own-hand (своей рукой), ровно один ключ; печатает show.
/// pack-body — тело заявки в пакет по мере «инструкция пакета»; у такой меры assess требует получателя карточки --role
/// (план 16, этап 6; ImproveBody.Pack.cs).
/// Таблицы improve_classes, improve_events и improve_class_log заводит шаг схемы scripts/migrations/20261212-improve-events.py,
/// таблицу мер improve_measures — шаг 20261213-improve-measures.py, столбцы исхода меры — шаг 20261213-improve-outcome.py.
/// Разбор командной строки и путь базы считает тонкий клиент scripts/improve.py; молчаливый помощник
/// scripts/mezo_improve.py зовёт add сам, когда программа контура отказывает в названном месте.
/// Пишут add, assess и settle --apply — каждая одной транзакцией. add: класс (если его нет) и строка журнала класса,
/// событие, счётчик класса, а при сбое после меры — исход меры, состояние класса и строка его журнала. assess:
/// состояние класса и строки его журнала, у меры ещё карточка, строка способа проверки и строка меры. settle --apply:
/// исходы мер, состояния классов и строки журнала. list, show, guard, brief, pack-body и settle без --apply базу не меняют
/// вовсе.
/// Коды: 0 — успех; 1 — отказ словами (ничего не записано); 64 — негодный запрос (нет обязательного ключа, вид или
/// источник не из перечня); 70 — внутренний сбой (база не читается) — одной строкой «тело improve: причина» из общего
/// обработчика тел.
/// </summary>
internal static partial class ImproveBody
{
    private static readonly string[] Commands = ["add", "list", "show", "assess", "settle", "guard", "brief", "pack-body"];
    private static readonly string[] Kinds = ["failure", "tool-gap", "new-task", "near-miss"];
    private static readonly string[] Sources = ["role", "tool", "owner", "contour"];
    private static readonly string[] States = ["new", "assessed", "measured", "verified", "failed"];

    /// <summary>Сколько событий show печатает, если предел не назван.</summary>
    private const int DefaultShowLimit = 50;

    /// <summary>Сколько последних событий list --full печатает под каждым классом.</summary>
    private const int FullEventsPerClass = 3;

    /// <summary>Сколько первых знаков текста события list --full печатает.</summary>
    private const int FullTextChars = 120;

    /// <summary>Префикс автора-программы: такой автор пишется как есть, без перевода в верхний регистр.</summary>
    private const string ToolActorPrefix = "tool:";

    // Ключ класса: строчные латинские буквы, цифры и знаки «:._-», длина 3–80, первый знак — буква или цифра.
    // \A и \z, а не ^ и $: «$» у .NET пропускает перевод строки в конце текста
    private static readonly Regex ClassKeyForm = new(@"\A[a-z0-9][a-z0-9:._-]{2,79}\z", RegexOptions.CultureInvariant);

    private const string ClassKeyFormWords = "строчные латинские буквы, цифры и знаки «:._-», длина 3–80, первый знак — буква или цифра";

    // ───────────── слова для человека ─────────────

    private static string KindWords(object? kind) => kind switch
    {
        "failure" => "сбой",
        "tool-gap" => "не хватило инструмента",
        "new-task" => "новый тип задачи",
        "near-miss" => "близкий промах",
        _ => Show(kind),
    };

    private static string SourceWords(object? source) => source switch
    {
        "role" => "роль",
        "tool" => "инструмент",
        "owner" => "владелец",
        "contour" => "другой контур",
        _ => Show(source),
    };

    private static string StateWords(object? state) => state switch
    {
        "new" => "новый",
        "assessed" => "оценён",
        "measured" => "мера внесена",
        "verified" => "проверена",
        "failed" => "не удержала",
        _ => Show(state),
    };

    /// <summary>Значение поля для печати: текст как есть, число десятичным, пусто — «—».</summary>
    private static string Show(object? value) => value switch
    {
        null => "—",
        string s => s,
        long l => l.ToString(CultureInfo.InvariantCulture),
        _ => "?",
    };

    private static string Number(long n) => n.ToString(CultureInfo.InvariantCulture);

    // ───────────── запрос ─────────────

    private sealed record Args(
        string Cmd, string Db, bool DryRun, string? Actor, string? Kind, string? Source, string? ClassKey, string? Text,
        string? TextFile, string? Tool, long? ExitCode, long? Card, long? Note, bool Full, string? State, long Limit,
        AssessArgs? Assess = null, bool Apply = false);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var cmd = Req(r, "cmd");
        var db = Req(r, "db");
        if (Array.IndexOf(Commands, cmd) < 0)
            throw new BodyRequestException($"ключ «cmd»: подкоманда «{cmd}» не из перечня ({string.Join(", ", Commands)})");
        // Поля читаются по подкоманде: ключей чужой подкоманды в запросе может не быть вовсе
        switch (cmd)
        {
            case "add":
            {
                var actor = Req(r, "actor");
                if (PyText.Strip(actor).Length == 0)
                    throw new BodyRequestException("ключ «actor»: пусто — назови, кто записывает событие");
                var kind = Req(r, "kind");
                RequireChoice("kind", kind, Kinds);
                var source = Req(r, "source");
                RequireChoice("source", source, Sources);
                return new Args(cmd, db, Flag(r, "dry_run"), actor, kind, source, Opt(r, "class_key"), Opt(r, "text"),
                    Opt(r, "text_file"), Opt(r, "tool"), OptInteger(r, "exit_code"), OptInteger(r, "card"),
                    OptInteger(r, "note"), false, null, 0);
            }
            case "list":
            {
                var state = Opt(r, "state");
                if (state is not null) RequireChoice("state", state, States);
                return new Args(cmd, db, false, null, null, null, null, null, null, null, null, null, null,
                    Flag(r, "full"), state, 0);
            }
            case "assess":
                return ParseAssess(r, cmd, db);
            case "settle":
            {
                var actor = Req(r, "actor");
                if (PyText.Strip(actor).Length == 0)
                    throw new BodyRequestException("ключ «actor»: пусто — назови, кто сверяет меры");
                return new Args(cmd, db, false, actor, null, null, Opt(r, "class_key"), null, null, null, null, null, null,
                    false, null, 0, null, Flag(r, "apply"));
            }
            case "guard":
            case "brief":
                // Проверка общего прогона и строка сводки: кроме базы, ключей нет
                return new Args(cmd, db, false, null, null, null, null, null, null, null, null, null, null, false, null, 0);
            case "pack-body":
                // Тело заявки в пакет (этап 6): кроме базы — только класс; файл вывода остаётся у клиента
                return new Args(cmd, db, false, null, null, null, Req(r, "class_key"), null, null, null, null, null, null,
                    false, null, 0);
            default:
            {
                var key = Req(r, "class_key");
                var limit = OptInteger(r, "limit") ?? DefaultShowLimit;
                if (limit <= 0) throw new BodyRequestException("ключ «limit»: нужно целое число больше нуля");
                return new Args(cmd, db, false, null, null, null, key, null, null, null, null, null, null, false, null, limit);
            }
        }
    }

    private static void RequireChoice(string key, string value, string[] allowed)
    {
        if (Array.IndexOf(allowed, value) < 0)
            throw new BodyRequestException($"ключ «{key}»: значение «{value}» не из перечня ({string.Join(", ", allowed)})");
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

    /// <summary>Флаг подкоманды: true или false; null — флага не дали (значит «нет»).</summary>
    private static bool Flag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true, false или null)");
        return v.ValueKind == JsonValueKind.True;
    }

    /// <summary>Целое JSON в пределах 64 бит или null; шире 64 бит — негодный запрос (базе такое число не передать).</summary>
    private static long? OptInteger(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (!BigInteger.TryParse(v.GetRawText(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var n)
            || n < long.MinValue || n > long.MaxValue)
            throw new BodyRequestException($"ключ «{key}»: нужно целое число в пределах 64 бит");
        return (long)n;
    }

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = Parse(request);
        WriteItem? measure = null;
        if (a.Assess is { Skip: false } m)
        {
            // Карточка-мера идёт мимо команды карточек: текст из файла читается здесь один раз, как у неё
            var (body, bodyFile) = WriteChecks.ReadOnce(m.Body, m.BodyFile);
            a = a with { Assess = m with { Body = body, BodyFile = bodyFile } };
            measure = new WriteItem(a.Db, false, "improve:assess", a.Actor!, "--actor ", null,
                WriteChecks.Texts(("название", m.Title), ("тело", body), ("способ проверки", m.Check)));
        }
        try
        {
            return a.Cmd switch
            {
                "add" => Add(io, a),
                "list" => List(io, a),
                "assess" => Assess(io, a, measure),
                "settle" => Settle(io, a),
                "guard" => Guard(io, a),
                "brief" => BriefLine(io, a),
                "pack-body" => PackBody(io, a),
                _ => ShowClass(io, a),
            };
        }
        catch (CardsExit e)
        {
            // Отказов записи здесь считается только отказ проверки: прочие отказы improve — не о том, что ложится в карточку
            return measure is null || e.Check is null ? e.Code : WriteRefusals.Count(measure, e);
        }
        // Остальное (нет таблиц, ошибка библиотеки SQLite, текст не в UTF-8, файла --text-file нет) здесь НЕ ловится:
        // внутренний сбой печатает общий обработчик тел (Bodies.Run) — строка «тело improve: причина» и код 70
    }

    /// <summary>Автор события: роль — в верхнем регистре; программа («tool:&lt;имя&gt;») — как есть.</summary>
    private static string ActorName(string raw)
    {
        var actor = PyText.Strip(raw);
        return actor.StartsWith(ToolActorPrefix, StringComparison.Ordinal) ? actor : PyText.Upper(actor);
    }

    /// <summary>Где искать записку: в представлении messages_all (лента вместе с архивом), а где его нет — в messages.</summary>
    private static string MessagesSource(CardsConn conn) =>
        conn.One("SELECT 1 FROM sqlite_master WHERE type IN ('view', 'table') AND name = 'messages_all'") is not null
            ? "messages_all"
            : "messages";

    // ───────────── add ─────────────

    /// <summary>
    /// Записать событие. Холостой прогон — как у карточек: копия базы в памяти, строки начала и конца в потоке ошибок,
    /// номера в выводе — то, что получилось бы. Любой отказ — до записи: событие не записано, счётчик не тронут.
    /// </summary>
    private static int Add(BodyOutput io, Args a)
    {
        // Соединение открыто ДО проверок, как у карточек: в холостом прогоне текст отказа стоит между строками
        // начала и конца прогона. writes: соединение несёт функцию, по которой триггеры узнают запись службы
        using var conn = CardsCommon.Conn(io, a.Db, a.DryRun, writes: true);
        try
        {
            return AddEvent(conn, io, a);
        }
        catch (Exception e) when (a.DryRun && e is not CardsExit && e is not BodyRequestException)
        {
            // Строка причины — отсюда, чтобы строка завершения холостого прогона осталась последней
            io.PrintErr($"тело improve: {e.Message.Replace("\r", " ").Replace("\n", " ")}");
            return Bodies.InternalErrorCode;
        }
    }

    private static int AddEvent(CardsConn conn, BodyOutput io, Args a)
    {
        var key = PyText.Strip(a.ClassKey ?? "");
        if (key.Length == 0)
            throw CardsCommon.Die(io, "⛔ событие НЕ записано — не назван класс: --class <ключ>");
        if (!ClassKeyForm.IsMatch(key))
            throw CardsCommon.Die(io, $"⛔ событие НЕ записано — ключ класса «{key}» не по форме: {ClassKeyFormWords}");
        var text = CardsCommon.Text(a.Text, a.TextFile);
        if (PyText.Strip(text).Length == 0)
            throw CardsCommon.Die(io, "⛔ событие НЕ записано — текст пуст: --text <текст> или --text-file <файл>");
        if (a.Card is long card && conn.One("SELECT 1 FROM backlog WHERE id = ?", card) is null)
            throw CardsCommon.Die(io, $"⛔ событие НЕ записано — карточки #{Number(card)} нет");
        if (a.Note is long note && conn.One($"SELECT 1 FROM {MessagesSource(conn)} WHERE id = ?", note) is null)
            throw CardsCommon.Die(io, $"⛔ событие НЕ записано — записки #{Number(note)} нет");
        var actor = ActorName(a.Actor!);

        // Одна транзакция под замком записи с самого начала: два одновременных «первых» события одного класса иначе оба
        // решили бы, что класса нет, и второе упало бы на ключе таблицы. Отказ ниже — откат закрытием соединения
        conn.Db.Exec("BEGIN IMMEDIATE");
        var now = Show(conn.One("SELECT datetime('now')")![0]);
        var isNew = conn.One("SELECT 1 FROM improve_classes WHERE class_key = ?", key) is null;
        if (isNew)
        {
            conn.Execute("INSERT INTO improve_classes (class_key, state, events_count, first_at, last_at, created_by) "
                         + "VALUES (?, 'new', 0, ?, ?, ?)", key, now, now, actor);
            conn.Execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note) "
                         + "VALUES (?, ?, ?, NULL, 'new', ?)", key, now, actor, "класс заведён первым событием");
        }
        conn.Execute("INSERT INTO improve_events (at, actor_role, kind, source, class_key, body_md, tool, exit_code, "
                     + "backlog_id, message_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            now, actor, a.Kind, a.Source, key, text, a.Tool, a.ExitCode, a.Card, a.Note);
        var eventId = conn.LastRowId;
        conn.Execute("UPDATE improve_classes SET events_count = events_count + 1, last_at = ? WHERE class_key = ?", now, key);
        var count = conn.One("SELECT events_count FROM improve_classes WHERE class_key = ?", key)![0];
        // Сбой класса после его меры — мера не удержала (этап 4, ImproveBody.Settle.cs); шаг схемы исхода не применён —
        // переход не судится, событие пишется как прежде
        var fell = FailOnEvent(conn, key, eventId, a.Kind!, now, actor);
        conn.Commit();
        io.Print($"✅ событие #{Number(eventId)} [{actor}] класс «{key}» (вид: {KindWords(a.Kind)}, "
                 + $"источник: {SourceWords(a.Source)}) · событий в классе: {Show(count)}");
        if (isNew) io.Print("   🆕 класс заведён, состояние: новый");
        if (fell is not null) io.Print($"   {fell}");
        return 0;
    }

    // ───────────── list ─────────────

    /// <summary>Текст события одной строкой: пробельные знаки слиты в один пробел, первые N знаков, «…» при обрезке.</summary>
    private static string Brief(object? body, int chars)
    {
        var flat = PyText.JoinWords(Show(body));
        return PyText.Length(flat) > chars ? PyText.Head(flat, chars) + "…" : flat;
    }

    private static int List(BodyOutput io, Args a)
    {
        List<SqliteRow> classes;
        long allClasses;
        var latest = new Dictionary<string, List<SqliteRow>>(StringComparer.Ordinal);
        using (var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: false))
        {
            const string selectSql = "SELECT class_key, events_count, state, substr(last_at, 1, 16) FROM improve_classes";
            classes = a.State is null
                ? conn.Db.Query(selectSql + " ORDER BY events_count DESC, class_key")
                : conn.Db.Query(selectSql + " WHERE state = ? ORDER BY events_count DESC, class_key", a.State);
            allClasses = conn.One("SELECT COUNT(*) FROM improve_classes")![0] as long? ?? 0;
            if (a.Full)
                foreach (var c in classes)
                {
                    var key = Show(c[0]);
                    latest[key] = conn.Db.Query("SELECT id, substr(at, 1, 16), actor_role, kind, body_md FROM improve_events "
                                                + "WHERE class_key = ? ORDER BY id DESC LIMIT ?", key, FullEventsPerClass);
                }
        }

        if (classes.Count == 0)
        {
            // Граница набора называется: «нет в этом состоянии» и «не записано ни одного» — разные ответы
            if (a.State is not null && allClasses > 0)
                io.Print($"📋 КЛАССОВ СОБЫТИЙ В СОСТОЯНИИ «{StateWords(a.State)}» НЕТ — всего классов {Number(allClasses)}");
            else
                io.Print("📋 КЛАССОВ СОБЫТИЙ НЕТ — ни одного события ещё не записано");
        }
        else
        {
            long events = 0, waiting = 0;
            foreach (var c in classes)
            {
                events += c[1] as long? ?? 0;
                if (c[2] is "new") waiting++;
            }
            var filter = a.State is null ? "" : $" · отбор: состояние «{StateWords(a.State)}»";
            io.Print($"📋 КЛАССЫ СОБЫТИЙ: {Number(classes.Count)} · событий всего {Number(events)} · ждут первой оценки "
                     + $"{Number(waiting)}{filter}");
            foreach (var c in classes)
            {
                var key = Show(c[0]);
                io.Print($"  «{key}»  событий {Show(c[1])} · состояние: {StateWords(c[2])} · последнее {Show(c[3])} UTC");
                if (!a.Full) continue;
                foreach (var e in latest[key])
                    io.Print($"      #{Show(e[0])} {Show(e[1])} UTC · {Show(e[2])} · {KindWords(e[3])} · {Brief(e[4], FullTextChars)}");
            }
        }
        io.Print("подробно о классе — подкоманда show <ключ>; три последних события под каждым классом — list --full");
        return 0;
    }

    // ───────────── show ─────────────

    private static int ShowClass(BodyOutput io, Args a)
    {
        var key = PyText.Strip(a.ClassKey!);
        SqliteRow head;
        long rows;
        List<SqliteRow> events;
        List<SqliteRow> measures = [];
        List<SqliteRow> costs = [];
        using (var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: false))
        {
            head = conn.One("SELECT state, events_count, substr(first_at, 1, 16), substr(last_at, 1, 16), created_by "
                            + "FROM improve_classes WHERE class_key = ?", key)
                   ?? throw CardsCommon.Die(io, $"⛔ класса «{key}» нет");
            rows = conn.One("SELECT COUNT(*) FROM improve_events WHERE class_key = ?", key)![0] as long? ?? 0;
            events = conn.Db.Query("SELECT id, substr(at, 1, 16), actor_role, kind, source, tool, exit_code, backlog_id, "
                                   + "message_id, body_md FROM improve_events WHERE class_key = ? ORDER BY id DESC LIMIT ?",
                key, a.Limit);
            // Меры класса (план 16, этап 3) — от новых к старым; шаг схемы этапа 3 не применён — строк мер нет.
            // Исход меры и «срок вышел» (этап 4) — только при применённом шаге схемы исхода
            var outcomeColumns = HasOutcome(conn)
                ? "m.outcome, m.outcome_note, m.outcome_at, datetime(m.check_due) <= datetime('now')"
                : "NULL, NULL, NULL, 0";
            if (HasTable(conn, "improve_measures"))
                measures = conn.Db.Query("SELECT m.backlog_id, b.status, m.check_due, m.layer, m.kind, m.owner, "
                                         + outcomeColumns + " FROM improve_measures m LEFT JOIN backlog b ON b.id = m.backlog_id "
                                         + "WHERE m.class_key = ? ORDER BY m.id DESC", key);
            // Цена разбора (этап 5) — у строк журнала класса, где она записана: число tokens помощников либо «своей рукой»
            // (выпуск 19.12). Шаг схемы цены не применён — строк нет; шаг вида цены не применён — только строки с числом
            var ownHandRows = HasCostKind(conn) ? $" OR cost_kind = '{CostKindOwnHand}'" : "";
            if (HasCost(conn))
                costs = conn.Db.Query("SELECT substr(at, 1, 16), from_state, to_state, cost_tokens FROM improve_class_log "
                                      + $"WHERE class_key = ? AND (cost_tokens IS NOT NULL{ownHandRows}) ORDER BY id", key);
        }

        io.Print($"📋 КЛАСС «{key}» · состояние: {StateWords(head[0])} · событий {Show(head[1])}");
        io.Print($"   первое {Show(head[2])} UTC · последнее {Show(head[3])} UTC · завёл {Show(head[4])}");
        foreach (var measure in measures)
        {
            var line = $"   мера: карточка {Show(measure[0])} ({Show(measure[1])}) · срок проверки {Show(measure[2])} UTC · "
                       + $"слой {Show(measure[3])} · вид {Show(measure[4])} · чья {Show(measure[5])}";
            // Исход и чем он решён; исхода нет, а срок вышел — мера ждёт сверки
            if (measure[6] is not null)
                line += $" · исход: {Show(measure[6])} ({Show(measure[7])}), {Show(measure[8])} UTC";
            // Карточка снята — сверка меру не проверяет (этап 5): ждать её незачем, срок тут ни при чём
            else if (measure[1] is "dropped")
                line += " · не проверяется: карточка снята (dropped)";
            else if (measure[9] is 1L)
                line += " · срок вышел — ждёт сверки: improve.py settle";
            io.Print(line);
        }
        foreach (var cost in costs)
            io.Print((cost[3] is null ? "   цена разбора: своей рукой (помощников не было)"
                         : $"   цена разбора: {Show(cost[3])} tokens помощников")
                     + $" · оценка {Show(cost[0])} UTC ({Show(cost[1])} → {Show(cost[2])})");
        // Счётчик класса и число строк событий обязаны совпадать; расхождение называется, а не сглаживается
        if ((head[1] as long?) != rows)
            io.Print($"   ⚠️ счётчик класса ({Show(head[1])}) не равен числу его событий в базе ({Number(rows)})");
        io.Print(events.Count < rows
            ? $"   события от новых к старым: показано {Number(events.Count)} из {Number(rows)} — все: --limit {Number(rows)}"
            : $"   события от новых к старым: {Number(rows)}");
        foreach (var e in events)
        {
            var line = $"  #{Show(e[0])} {Show(e[1])} UTC · {Show(e[2])} · {KindWords(e[3])} · источник: {SourceWords(e[4])}";
            if (e[5] is not null) line += $" · программа {Show(e[5])}";
            if (e[6] is not null) line += $" · код {Show(e[6])}";
            if (e[7] is not null) line += $" · карточка #{Show(e[7])}";
            if (e[8] is not null) line += $" · записка #{Show(e[8])}";
            io.Print(line);
            foreach (var textLine in PyText.SplitLines(Show(e[9])))
                io.Print($"     {textLine}");
        }
        return 0;
    }
}
