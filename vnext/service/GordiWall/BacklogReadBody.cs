using System.Globalization;
using System.Numerics;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «backlog-read»: читающие подкоманды инструмента карточек (scripts/backlog.py) — list, show, queue и news; пятую,
/// quenched («что погасила записка»), зовёт write-message.py. Ход карточки и «новое» считает CardsTurn.cs.
/// Порядок запросов и печати — как у скрипта, тексты — дословно. Разбор командной строки, путь базы и предупреждение
/// под чужим объявлением о правке остаются в тонком клиенте; сюда приходят готовые аргументы подкоманды.
/// Подкоманды базу не меняют, кроме одной записи: list отмечает показ подсказки «backlog-list-full» (таблица hint_seen).
/// Там, где скрипт падал трассировкой Python, тело отвечает как все тела службы на внутренний сбой: одна строка
/// «тело backlog-read: причина» в потоке ошибок и код 70 (у скрипта были трассировка и код 1). Причина в известных
/// местах падения — ПОСЛЕДНЯЯ строка той трассировки (класс и текст ошибки); напечатанное до падения остаётся.
/// Здесь — запрос, исполнение и подкоманда list; show и queue — в BacklogReadBody.Show.cs.
/// </summary>
internal static partial class BacklogReadBody
{
    /// <summary>Падение скрипта трассировкой Python: в сообщении — последняя строка трассировки.</summary>
    private sealed class PyFailure(string lastLine) : Exception(lastLine);

    // ───────────── запрос ─────────────

    private sealed record ListArgs(string Role, string Status, bool OnlyMine, string? OlderThanDays, bool Full, string? Actor);

    private sealed record QueueArgs(string? Role, string? Since);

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

    /// <summary>Целое JSON любого размера и знака в десятичной записи Python (int у скрипта не ограничен 64 битами); null — нет значения.</summary>
    private static string? OptInteger(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (!BigInteger.TryParse(v.GetRawText(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var n))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
        return n.ToString(CultureInfo.InvariantCulture);
    }

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var cmd = Req(request, "cmd");
        var db = Req(request, "db");
        var envRole = Opt(request, "env_role");

        // Разбор полей подкоманды идёт ДО базы: негодный запрос не должен успеть что-либо напечатать
        Action<CardsConn> command;
        switch (cmd)
        {
            case "list":
            {
                var a = new ListArgs(Req(request, "role"), Req(request, "status"), Flag(request, "only_mine"),
                    OptInteger(request, "older_than_days"), Flag(request, "full"), Opt(request, "actor"));
                command = conn => List(conn, io, a, envRole);
                break;
            }
            case "show":
            {
                var id = OptInteger(request, "id") ?? throw new BodyRequestException("в запросе нужен ключ «id» (целое число)");
                command = conn => Show(conn, io, id, envRole);
                break;
            }
            case "queue":
            {
                var a = new QueueArgs(Opt(request, "role"), Opt(request, "since"));
                command = conn => Queue(conn, io, a);
                break;
            }
            case "news":
            {
                var role = Req(request, "role");
                var full = Flag(request, "full");
                command = conn => CardsTurn.PrintNews(conn, io, role, full);
                break;
            }
            case "quenched":
            {
                var note = OptInteger(request, "note") ?? throw new BodyRequestException("в запросе нужен ключ «note» (целое число)");
                command = conn => CardsTurn.PrintQuenchedByNote(conn, io, CardNumber(note));
                break;
            }
            default:
                throw new BodyRequestException($"подкоманда «{cmd}» не читающая; есть: list, news, quenched, queue, show");
        }

        try
        {
            using var conn = CardsCommon.Conn(io, db, dry: false, writes: false);
            command(conn);
            return 0;
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
        // Остальное (PyFailure, ошибка библиотеки SQLite, текст не в UTF-8) здесь НЕ ловится: внутренний сбой
        // печатает общий обработчик тел (Bodies.Run) — строка «тело backlog-read: причина» и код 70, один вид на все тела.
    }

    // ───────────── срез критерия для списка ─────────────

    // Признаки ЗАПРЕЩЁННОГО способа пройти приёмку: если он назван, в списке показывается он, а не начало критерия
    private static readonly string[] BanMarkers =
        ["⛔", "не считается", "нельзя", "запрещ", "задним числом", "не засчит", "не закрыв", "не подмен"];

    /// <summary>re.split(r"(?&lt;=[.;])\s+", chunk): разрез по пробельным знакам, стоящим сразу после точки или точки с запятой.</summary>
    private static List<string> SplitSentences(string chunk)
    {
        var pieces = new List<string>();
        var start = 0;
        var i = 0;
        while (i < chunk.Length)
        {
            if (i > 0 && chunk[i - 1] is '.' or ';' && PyText.IsSpace(chunk[i]))
            {
                var end = i;
                while (end < chunk.Length && PyText.IsSpace(chunk[end])) end++;
                pieces.Add(chunk[start..i]);
                start = end;
                i = end;
            }
            else
            {
                i++;
            }
        }
        pieces.Add(chunk[start..]);
        return pieces;
    }

    /// <summary>str.strip(" -•\t"): срез четырёх заданных знаков с обоих концов.</summary>
    private static string StripListMarks(string s)
    {
        var start = 0;
        var end = s.Length;
        while (start < end && s[start] is ' ' or '-' or '•' or '\t') start++;
        while (end > start && s[end - 1] is ' ' or '-' or '•' or '\t') end--;
        return s[start..end];
    }

    /// <summary>
    /// Срез критерия приёмки для списка (_criterion_digest): запрещённый способ пройти приёмку, если он назван, иначе начало;
    /// не длиннее <paramref name="width"/> знаков. Пустой критерий — null; срез может выйти пустой строкой.
    /// </summary>
    private static string? CriterionDigest(object? doneWhen, int width = 64)
    {
        if (!PyText.Truthy(doneWhen)) return null;
        var text = PyText.Show(doneWhen);
        var parts = new List<string>();
        foreach (var chunk in PyText.SplitLines(text))
            foreach (var piece in SplitSentences(chunk))
                if (PyText.Strip(piece).Length > 0) parts.Add(StripListMarks(piece));
        string? head = null;
        foreach (var part in parts)
        {
            var low = PyText.Lower(part);
            if (BanMarkers.Any(m => part.Contains(m, StringComparison.Ordinal) || low.Contains(m, StringComparison.Ordinal)))
            {
                head = part;
                break;
            }
        }
        head ??= parts.Count > 0 ? parts[0] : text;
        head = PyText.JoinWords(head);
        return PyText.Length(head) <= width ? head : PyText.Head(head, width - 1) + "…";
    }

    // ───────────── list ─────────────

    private const int DroppedActivityDays = 7;

    private const string CriterionHiddenText = "ℹ️ срез критерия у карточек скрыт — полный вид: " + "backlog.py list … --full";

    private static string StatusIcon(string status) => status switch
    {
        "open" => "○",
        "in_progress" => "◐",
        "blocked" => "⛔",
        "awaiting_word" => "🙋",
        "in_review" => "👀",
        "done" => "✅",
        "failed" => "💥",
        "dropped" => "✗",
        "frozen" => "🧊",
        _ => "?",
    };

    private static string PriorityIcon(object? priority) => (priority as string) switch
    {
        "critical" => "‼️",
        "high" => "⬆️",
        "low" => "⬇️",
        _ => "·",
    };

    /// <summary>Номера снятых с хода (dropped) карточек роли, у которых есть события за последние 7 суток.</summary>
    private static List<long> DroppedWithRecentEvents(CardsConn conn, string role) =>
        conn.Execute(
            "SELECT DISTINCT b.id FROM backlog b JOIN backlog_events e ON e.backlog_id = b.id "
            + "WHERE b.role = ? AND b.status = 'dropped' "
            + "AND e.at >= strftime('%Y-%m-%d %H:00:00', 'now', ?) ORDER BY b.id",
            role, $"-{DroppedActivityDays} days").Select(r => (long)r[0]!).ToList();

    /// <summary>Вторая строка счёта: снятые с хода, но с недавними событиями. При нуле и в отборе dropped / all не печатается.</summary>
    private static void PrintDroppedActivityLine(CardsConn conn, BodyOutput io, ListArgs a)
    {
        if (a.Status is "dropped" or "all") return;
        var ids = DroppedWithRecentEvents(conn, PyText.Upper(a.Role));
        if (ids.Count > 0)
            io.Print($"👁 снятых с хода, но с событиями за {DroppedActivityDays} суток: {ids.Count} "
                     + $"(карточки {string.Join(" · ", ids.Select(i => $"#{i}"))})");
    }

    private static void List(CardsConn conn, BodyOutput io, ListArgs a, string? envRole)
    {
        string whereStatus;
        var statusParams = new List<object?>();
        if (a.Status == "all")
        {
            whereStatus = "1=1";
        }
        else if (a.Status == "open")
        {
            whereStatus = $"status IN ({string.Join(",", CardsCommon.OpenStatuses.Select(_ => "?"))})";
            statusParams.AddRange(CardsCommon.OpenStatuses);
        }
        else
        {
            whereStatus = "status = ?";
            statusParams.Add(a.Status);
        }

        var roleUpper = PyText.Upper(a.Role);
        var roles = new List<object?> { roleUpper };
        if (!a.OnlyMine) roles.Add("SHARED");
        var whereRole = $"role IN ({string.Join(",", roles.Select(_ => "?"))})";
        var parameters = roles.Concat(statusParams).ToArray();

        // Отбор «старше N суток»: свежие не показываются, и подпись говорит об этом сама
        var whereAge = "1=1";
        var ageNote = "";
        if (a.OlderThanDays is not null)
        {
            whereAge = $"created_at <= datetime('now', '-{a.OlderThanDays} days')";
            ageNote = $" · старше {a.OlderThanDays} сут (свежие скрыты)";
        }

        var pools = CardsCommon.ActivePoolTracks(conn);
        var rows = conn.Execute(
            "SELECT id, role, title, status, priority, tags, done_when, parent_track FROM backlog "
            + $"WHERE {whereRole} AND {whereStatus} AND {whereAge}", parameters);
        // Порядок — как у list.sort с ключом pool_sort_key: карточки набора первыми, затем срочность, затем номер
        rows = rows.OrderBy(r => CardsCommon.PoolSortKey(pools, r[7], r[4], (long)r[0]!)).ToList();
        var turns = new CardsTurn(conn);
        // Чужие карточки с ходом этой роли — над своими; в перечне, суженном отбором, им не место
        void PrintMyTurns()
        {
            if (a.Status is "open" or "all" && !a.OnlyMine && a.OlderThanDays is null) turns.PrintMyTurns(io, roleUpper, a.Full);
        }

        if (rows.Count == 0)
        {
            io.Print($"📭 [{roleUpper}] backlog пуст (status={a.Status}{ageNote}).");
            PrintDroppedActivityLine(conn, io, a);
            PrintMyTurns();
            return;
        }

        // Подпись называет ФАКТИЧЕСКИЙ состав: отбор «open» — группа состояний. Порядок — по убыванию числа,
        // равные — в порядке первого появления в списке (Counter.most_common у Python)
        var statusCounts = new List<(string Status, int Count)>();
        foreach (var r in rows)
        {
            var status = PyText.Show(r[3]);
            var at = statusCounts.FindIndex(c => c.Status == status);
            if (at < 0) statusCounts.Add((status, 1));
            else statusCounts[at] = (status, statusCounts[at].Count + 1);
        }
        var summaryLine = statusCounts.Count > 1
            ? string.Join(" · ", statusCounts.OrderByDescending(c => c.Count).Select(c => $"{c.Status} {c.Count}"))
            : $"status={statusCounts[0].Status}";
        io.Print($"📋 backlog [{roleUpper}{(a.OnlyMine ? "" : " + SHARED")}] — {rows.Count} задач ({summaryLine}{ageNote})");
        PrintDroppedActivityLine(conn, io, a);
        PrintMyTurns();
        io.Print();

        // Карточки активного набора стоят в начале списка; у роли без таких карточек это сказано словами
        if (pools.Count > 0)
        {
            var inPool = rows.Count(r => r[7] is string track && pools.Contains(track));
            var poolNames = string.Join(", ", PyText.Sorted(pools));
            if (pools.Count > 1)
                io.Print($"⚠️ активных пулов {pools.Count} ({poolNames}) — норма нового порядка: ОДИН");
            if (inPool > 0)
                io.Print($"🎯 пул {poolNames}: твоих карточек {inPool} — они первыми");
            else
                io.Print($"🎯 в пуле ({poolNames}) твоих карточек нет");
            // Просроченные объявления о работе по карточкам набора — при каждом чтении, у любой роли
            var (_, overdue) = CardsCommon.LiveAndOverdue(conn, CardsCommon.PoolOpenIds(conn, pools));
            foreach (var o in overdue)
                io.Print($"⏰ {PyText.Show(o.Actor)} молчит над карточкой #{o.Id} — шаг истёк {PyText.Show(o.Hours)} ч назад "
                         + $"({PyText.Head(o.Note, 60)})");
            io.Print();
        }

        var noCriterion = 0;
        var digestHidden = false;
        foreach (var r in rows)
        {
            var bid = (long)r[0]!;
            var status = PyText.Show(r[3]);
            var doneWhen = r[6];
            var tagItems = TagItems(r[5], out var scalarType)
                           ?? throw new PyFailure($"TypeError: '{scalarType}' object is not iterable");
            var tg = string.Join(" ", tagItems.Select(t => $"#{t.Text}"));
            var shared = r[1] as string == "SHARED" ? " (SHARED)" : "";
            // ✎ — подсветка «критерия нет»: подсветить, не блокировать
            var mark = PyText.Truthy(doneWhen) ? "  " : " ✎";
            if (!PyText.Truthy(doneWhen) && CardsCommon.OpenStatuses.Contains(status)) noCriterion++;
            var poolMark = pools.Count > 0 && r[7] is string track && pools.Contains(track) ? "🎯" : "";
            io.Print($"  {poolMark}#{bid} {StatusIcon(status)} {PriorityIcon(r[4])}{mark} {PyText.Show(r[2])}{shared}  {tg}"
                     + $"{(tg.Length > 0 ? " " : "")}· {turns.Short(bid, roleUpper)}");
            var digest = CriterionDigest(doneWhen);
            if (!string.IsNullOrEmpty(digest))
            {
                // Срез — вторая строка карточки только под --full; без флага запоминается, что было что скрыть
                if (a.Full) io.Print($"        🎯 {digest}");
                else digestHidden = true;
            }
            // Причина снятия с хода — в списке, не только в истории; её отсутствие сказано словами
            if (status == "dropped")
            {
                var why = conn.Execute(
                    "SELECT body_md FROM backlog_events WHERE backlog_id=? "
                    + "AND event_type='status_change' AND to_status='dropped' "
                    + "AND body_md IS NOT NULL AND TRIM(body_md) != '' "
                    + "ORDER BY id DESC LIMIT 1", bid);
                var reason = why.Count > 0
                    ? PyText.Head(PyText.Show(why[0][0]), 140)
                    : "НЕ ЗАПИСАНА (карточка закрыта до того, как причину стали требовать, 14.08)";
                io.Print($"        ✗ причина: {reason}");
            }
            // Замороженная показывает, что её разбудит
            if (status == "frozen")
            {
                var cond = conn.Execute("SELECT blocked_reason FROM backlog WHERE id=?", bid);
                var wake = cond.Count > 0 && PyText.Truthy(cond[0][0])
                    ? PyText.Head(PyText.Show(cond[0][0]), 140)
                    : "условие разморозки НЕ ЗАПИСАНО — так быть не должно, полный прогон проверок его требует";
                io.Print($"        🧊 {wake}");
            }
        }
        if (noCriterion > 0)
        {
            io.Print($"\n✎ без критерия готовности: {noCriterion} из {rows.Count} " + "— чем докажешь, что сделано?");
            io.Print("   пока открыта — подсветка. Закрыть как done без критерия НЕЛЬЗЯ (07.08).");
            io.Print("   записать: backlog.py criterion <id> --actor <РОЛЬ> --text \"...\"");
        }

        // Срез критерия скрыт по умолчанию: подсказка об этом печатается, только если у какой-то карточки было что скрыть.
        // Текст постоянный — иначе отпечаток менялся бы при каждом вызове, и подсказка всегда печаталась бы целиком.
        if (digestHidden)
            Hints.Show(io, conn, Hints.Reader(a.Actor, a.Role, envRole), "backlog-list-full", CriterionHiddenText, full: a.Full);
    }
}
