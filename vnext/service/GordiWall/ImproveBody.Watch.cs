namespace GordiWall;

/// <summary>
/// Счёт механизма улучшений (план 16, этап 5 «Контроль и числа») — только чтение, базу не меняет. Одни и те же функции
/// служат трём местам, второй копии запросов нет:
///   guard — проверка «улучшения» общего прогона guard-all.py: класс без первой оценки, чьё первое событие СТРОГО
///     старше трёх суток, и мера без способа проверки — находки, код 1; таблиц механизма нет — проверять нечего, код 0;
///   brief — одна строка стартовой сводки role-brief.py: классы без оценки и меры без исхода с вышедшим сроком; при
///     нулях и без таблиц механизма — ничего;
///   settle (ImproveBody.Settle.cs) — первая строка сверки: то же число мер без исхода с вышедшим сроком.
/// Час «сейчас» — datetime('now') SQLite, то есть UTC, тем же запросом, что у сверки (NowText).
/// </summary>
internal static partial class ImproveBody
{
    /// <summary>Класс без первой оценки просрочен, когда его первое событие СТРОГО старше стольких суток.</summary>
    private const int OverdueDays = 3;

    /// <summary>Класс в состоянии new: ключ, час первого события, событий, возраст в целых сутках, просрочен ли.</summary>
    private sealed record NewClass(string Key, string FirstAt, long Events, long AgeDays, bool Overdue);

    /// <summary>Мера без способа проверки: класс и номер карточки-меры.</summary>
    private sealed record MethodlessMeasure(string Key, long Card);

    /// <summary>Час «сейчас» базы (UTC) — один запрос для сверки, проверки и строки сводки.</summary>
    private static string NowText(CardsConn conn) => Show(conn.One("SELECT datetime('now')")![0]);

    /// <summary>Таблицы событий и классов механизма на месте (шаг схемы 20261212-improve-events).</summary>
    private static bool HasEventTables(CardsConn conn) =>
        HasTable(conn, "improve_classes") && HasTable(conn, "improve_events") && HasTable(conn, "improve_class_log");

    /// <summary>
    /// Классы в состоянии new — от старшего к младшему. Возраст — целые сутки от первого события до «сейчас»; просрочен —
    /// первое событие СТРОГО раньше, чем «сейчас» минус три сутки (ровно трое суток — ещё не просрочен).
    /// </summary>
    private static List<NewClass> NewClasses(CardsConn conn, string now)
    {
        var found = new List<NewClass>();
        foreach (var c in conn.Db.Query(
                     "SELECT class_key, first_at, events_count, CAST(julianday(?) - julianday(first_at) AS INTEGER), "
                     + "datetime(first_at) < datetime(?, ?) FROM improve_classes WHERE state = 'new' "
                     + "ORDER BY datetime(first_at), class_key", now, now, $"-{OverdueDays} days"))
            found.Add(new NewClass(Show(c[0]), Show(c[1]), c[2] as long? ?? 0, c[3] as long? ?? 0, c[4] is 1L));
        return found;
    }

    /// <summary>Кто записывал события класса: разные авторы (роль или «tool:&lt;файл&gt;»), по алфавиту.</summary>
    private static List<string> EventAuthors(CardsConn conn, string key) =>
        conn.Db.Query("SELECT DISTINCT actor_role FROM improve_events WHERE class_key = ? ORDER BY actor_role", key)
            .Select(r => Show(r[0]))
            .ToList();

    /// <summary>
    /// Меры без способа проверки, по порядку записи: у карточки-меры нет ни одной непустой строки способа в backlog_tests.
    /// Строка из одних пробелов — пустая, тем же правилом, каким оценка assess судит --check (PyText.Strip).
    /// </summary>
    private static List<MethodlessMeasure> MeasuresWithoutMethod(CardsConn conn)
    {
        var order = new List<long>();
        var measures = new Dictionary<long, MethodlessMeasure>();
        var withMethod = new HashSet<long>();
        foreach (var r in conn.Db.Query("SELECT m.id, m.class_key, m.backlog_id, t.title FROM improve_measures m "
                                        + "LEFT JOIN backlog_tests t ON t.backlog_id = m.backlog_id ORDER BY m.id, t.id"))
        {
            var id = (long)r[0]!;
            if (!measures.ContainsKey(id))
            {
                order.Add(id);
                measures[id] = new MethodlessMeasure(Show(r[1]), r[2] as long? ?? 0);
            }
            if (r[3] is string title && PyText.Strip(title).Length > 0)
                withMethod.Add(id);
        }
        return order.Where(id => !withMethod.Contains(id)).Select(id => measures[id]).ToList();
    }

    /// <summary>
    /// Мер без исхода с вышедшим сроком: те же условия, что у кандидатов сверки (последняя мера своего класса —
    /// LastMeasureFilter; исход пуст и класс «мера внесена» — UndecidedFilter), срок проверки не позже «сейчас», карточка
    /// не снята (dropped). key — только этот класс. Шаг схемы исхода не применён — 0: исхода у мер ещё нет вовсе.
    /// </summary>
    private static long PastDueUndecided(CardsConn conn, string now, string? key)
    {
        if (!HasEventTables(conn) || !HasOutcome(conn)) return 0;
        var sql = "SELECT COUNT(*) FROM improve_measures m JOIN improve_classes c ON c.class_key = m.class_key "
                  + "LEFT JOIN backlog b ON b.id = m.backlog_id WHERE " + LastMeasureFilter + " AND " + UndecidedFilter
                  + " AND datetime(m.check_due) <= datetime(?) AND b.status IS NOT 'dropped'";
        var row = key is null ? conn.One(sql, now) : conn.One(sql + " AND m.class_key = ?", now, key);
        return row![0] as long? ?? 0;
    }

    // ───────────── guard ─────────────

    /// <summary>
    /// Проверка общего прогона. Находки — строки со знаком 🔴; последняя строка всегда «ИТОГО улучшения: …» (общий
    /// прогон берёт её в строку проверки). Код 0 — находок нет; 1 — есть просроченный класс или мера без способа.
    /// </summary>
    private static int Guard(BodyOutput io, Args a)
    {
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: false);
        if (!HasEventTables(conn))
        {
            io.Print("ИТОГО улучшения: механизм улучшений не установлен — проверять нечего");
            return 0;
        }
        var now = NowText(conn);
        var classes = NewClasses(conn, now);
        var overdue = classes.Where(c => c.Overdue).ToList();
        foreach (var c in overdue)
            io.Print($"🔴 класс «{c.Key}» без первой оценки {Number(c.AgeDays)} сут: первое событие {c.FirstAt} UTC, "
                     + $"событий {Number(c.Events)}, записали: {string.Join(", ", EventAuthors(conn, c.Key))} — "
                     + $"improve.py assess {c.Key} --actor <РОЛЬ> --skip --reason \"…\" либо --measure …, "
                     + "с ценой разбора: --tokens N либо --own-hand");
        long methodless = 0;
        if (HasTable(conn, "improve_measures"))
        {
            var measures = MeasuresWithoutMethod(conn);
            methodless = measures.Count;
            foreach (var m in measures)
                io.Print($"🔴 мера класса «{m.Key}» (карточка {Number(m.Card)}) без способа проверки");
        }
        else
            io.Print("ℹ️ меры без способа проверки не проверялись: нет таблицы мер");
        io.Print($"ИТОГО улучшения: классов без оценки {Number(classes.Count)}, из них старше трёх суток "
                 + $"{Number(overdue.Count)} · мер без способа проверки {Number(methodless)}");
        return overdue.Count > 0 || methodless > 0 ? 1 : 0;
    }

    // ───────────── brief ─────────────

    /// <summary>
    /// Строка стартовой сводки: одна строка либо ничего (нули или таблиц механизма нет). Код всегда 0. Возраст старшего
    /// класса — целые сутки; при нуле классов скобки с возрастом нет: старшего нет.
    /// </summary>
    private static int BriefLine(BodyOutput io, Args a)
    {
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: false);
        if (!HasEventTables(conn)) return 0;
        var now = NowText(conn);
        var classes = NewClasses(conn, now);
        var pastDue = PastDueUndecided(conn, now, null);
        if (classes.Count == 0 && pastDue == 0) return 0;
        var oldest = classes.Count == 0 ? "" : $" (старшему {Number(classes.Max(c => c.AgeDays))} сут)";
        io.Print($"🔧 УЛУЧШЕНИЯ: классов без оценки {Number(classes.Count)}{oldest} · мер без исхода с вышедшим сроком "
                 + $"{Number(pastDue)} — improve.py list --state new · improve.py settle --actor <РОЛЬ>");
        return 0;
    }
}
