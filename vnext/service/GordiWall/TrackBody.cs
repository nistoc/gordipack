using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «track»: перенос с Python (scripts/track.py) — набор связанных задач как рабочая единица: open, plan, view,
/// verdict, close, triage. Порядок вычислений и печати — как у скрипта; тексты — дословно.
/// Там, где скрипт падал трассировкой Python (нет файла плана, отказ ограничения таблицы), тело отвечает одной строкой
/// причины в поток ошибок и кодом 70 (исключение уходит в Bodies.Run); незавершённая запись при этом откатывается.
/// Разбор командной строки, путь базы и каталог скриптов считает тонкий клиент и присылает готовыми.
/// Общее с телом карточек (открытие базы с холостым прогоном, живые и просроченные объявления) — в CardsCommon.
/// </summary>
internal static class TrackBody
{
    // Свои перечни скрипта track.py (у него они объявлены в самом файле, не взяты из backlog.py)
    private static readonly string[] OpenStatuses = ["open", "in_progress", "blocked", "awaiting_word", "in_review"];
    private static readonly string[] ClosedStatuses = ["done", "failed", "dropped"];
    private static readonly string[] VerdictKinds = ["documentation", "process"];
    private static readonly string[] Commands = ["open", "plan", "view", "verdict", "close", "triage"];

    /// <summary>Значок состояния карточки (словарь icon у скрипта); чужое состояние — null.</summary>
    private static string? Icon(object? status) => status is string s
        ? s switch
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
            _ => null,
        }
        : null;

    // ───────────── запрос ─────────────

    private sealed record Args(
        string Cmd, string Db, bool DryRun, string? Id, string? Title, string? Actor, string? PlanFile, string? Skills,
        string? Word, string? File, string? Role, string? Kind, string? Verdict, string? BodyFile, bool NoVerdicts,
        string? Reason, string ScriptDirPosix);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var a = new Args(
            Req(r, "cmd"), Req(r, "db"), Flag(r, "dry_run"), Opt(r, "id"), Opt(r, "title"), Opt(r, "actor"), Opt(r, "plan_file"),
            Opt(r, "skills"), Opt(r, "word"), Opt(r, "file"), Opt(r, "role"), Opt(r, "kind"), Opt(r, "verdict"), Opt(r, "body_file"),
            Flag(r, "no_verdicts"), Opt(r, "reason"), Req(r, "script_dir_posix"));
        // Перечни и обязательные аргументы разборщик скрипта проверяет ещё до main: тонкий клиент иного прислать не может,
        // а без проверки тело записало бы в базу любое слово или упало бы на пустом месте
        RequireChoice("cmd", a.Cmd, Commands);
        switch (a.Cmd)
        {
            case "open":
                RequireGiven("id", a.Id);
                RequireGiven("title", a.Title);
                RequireGiven("actor", a.Actor);
                break;
            case "plan":
                RequireGiven("actor", a.Actor);
                RequireGiven("file", a.File);
                break;
            case "verdict":
                RequireGiven("role", a.Role);
                RequireGiven("kind", a.Kind);
                RequireChoice("kind", a.Kind, VerdictKinds);
                RequireGiven("verdict", a.Verdict);
                break;
            case "close":
                RequireGiven("actor", a.Actor);
                break;
        }
        return a;
    }

    private static void RequireGiven(string key, string? value)
    {
        if (value is null) throw new BodyRequestException($"этой команде нужен ключ «{key}» (строка)");
    }

    private static void RequireChoice(string key, string? value, params string[] allowed)
    {
        if (value is not null && Array.IndexOf(allowed, value) < 0)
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

    private static bool Flag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true или false)");
        return v.ValueKind == JsonValueKind.True;
    }

    // ───────────── мелочи скрипта ─────────────

    private static InvalidOperationException Trace(string what) => new(what);

    /// <summary>Только текст: значение из базы, у которого скрипт вызывает метод строки или берёт срез; иначе у Python ошибка типа.</summary>
    private static string TextOnly(object? value, string what) =>
        value as string ?? throw Trace($"{what}: у скрипта здесь ошибка типа");

    /// <summary>Срез [from:to] у Python по знакам Unicode (не по единицам UTF-16); границы за концом строки допустимы.</summary>
    private static string Slice(string s, int from, int to)
    {
        var head = PyText.Head(s, to);
        return head[PyText.Head(head, from).Length..];
    }

    /// <summary>Состояние карточки входит в перечень (оператор in у Python: не текст — не входит).</summary>
    private static bool In(object? status, string[] list) => status is string s && Array.IndexOf(list, s) >= 0;

    /// <summary>
    /// re.match(r"\s*обновить", текст, re.I): пробельные знаки Unicode, затем слово без учёта регистра. Сравнение — как у
    /// модуля re: знак текста приводится к строчному и сверяется с буквой образца либо с её парой из перечня равнозначных
    /// строчных (у «о», «в» и «т» такие пары есть в блоке расширенной кириллицы).
    /// </summary>
    private static bool StartsWithUpdateWord(string text)
    {
        var i = 0;
        // все пробельные знаки лежат в основной плоскости, поэтому единицы UTF-16 годятся
        while (i < text.Length && PyText.IsSpace(text[i])) i++;
        foreach (var letter in UpdateWordLetters)
        {
            if (i >= text.Length) return false;
            var cp = PyText.CodePointAt(text, i, out var width);
            var lower = PyText.Lower(char.ConvertFromUtf32(cp));
            if (lower.Length != 1 || Array.IndexOf(letter, lower[0]) < 0) return false;
            i += width;
        }
        return true;
    }

    // «обновить» по буквам: сама буква и её равнозначные строчные (U+1C80 «в», U+1C82 «о», U+1C84 и U+1C85 «т»)
    private static readonly char[][] UpdateWordLetters =
    [
        ['о', '\u1c82'], ['б'], ['н'], ['о', '\u1c82'], ['в', '\u1c80'], ['и'], ['т', '\u1c84', '\u1c85'], ['ь'],
    ];

    // ───────────── соединение и запись ─────────────

    /// <summary>Команда в работе: соединение карточек (правила транзакций модуля sqlite3 Python — в нём), вывод и запрос.</summary>
    private sealed record Session(CardsConn Conn, BodyOutput Io, Args A)
    {
        /// <summary>_audit: строка журнала правок; имя руки — в верхнем регистре.</summary>
        public void Audit(string actor, string action, string target, string diff = "") =>
            Conn.Execute("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?,?,?,?)",
                PyText.Upper(actor), action, target, diff);
    }

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = Parse(request);
        try
        {
            // Пишущие подкоманды регистрируют функцию, по которой триггеры узнают запись службы (и в копии холостого прогона).
            // Соединение закрывается ВНУТРИ try: строка завершения холостого прогона идёт после текста отказа, как у скрипта.
            using var conn = CardsCommon.Conn(io, a.Db, a.DryRun, writes: a.Cmd is "open" or "plan" or "verdict" or "close");
            var s = new Session(conn, io, a);
            switch (a.Cmd)
            {
                case "open": Open(s); break;
                case "plan": Plan(s); break;
                case "view": View(s); break;
                case "verdict": Verdict(s); break;
                case "close": Close(s); break;
                default: Triage(s); break;
            }
            return 0;
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>_active: имена наборов задач в работе, в порядке базы.</summary>
    private static List<string> Active(SqliteDb conn) =>
        conn.Query("SELECT track_id FROM tracks WHERE status='active'")
            .Select(r => TextOnly(r[0], "имя набора задач не текст")).ToList();

    /// <summary>
    /// _pick: набор для команды — названный --id, иначе единственный в работе. Несколько в работе — назвать все и
    /// потребовать выбора: угаданный набор хуже отказа.
    /// </summary>
    private static string Pick(Session s)
    {
        var id = s.A.Id;
        if (!string.IsNullOrEmpty(id))
        {
            if (s.Conn.Db.Query("SELECT track_id FROM tracks WHERE track_id=?", id).Count == 0)
                throw CardsCommon.Die(s.Io, $"⛔ пула {id} нет. Какие есть: "
                                            + string.Join(", ", s.Conn.Db.Query("SELECT track_id FROM tracks")
                                                .Select(r => TextOnly(r[0], "имя набора задач не текст"))));
            return id;
        }
        var act = Active(s.Conn.Db);
        if (act.Count == 1) return act[0];
        if (act.Count == 0)
            throw CardsCommon.Die(s.Io, "⛔ активного пула нет — назови --id или открой пул (track.py open)");
        throw CardsCommon.Die(s.Io, $"⛔ активных пулов {act.Count} ({string.Join(", ", act)}) — норма ОДИН; назови --id");
    }

    // ───────────── open ─────────────

    private static void Open(Session s)
    {
        var a = s.A;
        var io = s.Io;
        if (s.Conn.Db.Query("SELECT 1 FROM tracks WHERE track_id=?", a.Id).Count > 0)
            throw CardsCommon.Die(io, $"⛔ пул {a.Id} уже есть — открыть повторно нельзя, смотри: track.py view --id {a.Id}");
        var act = Active(s.Conn.Db);
        var plan = !string.IsNullOrEmpty(a.PlanFile) ? CardsCommon.ReadText(a.PlanFile) : null;
        s.Conn.Execute("INSERT INTO tracks (track_id, title, status, plan_md, owner_decision, skills) "
                       + "VALUES (?,?,'active',?,?,?)",
            a.Id, a.Title, plan, a.Word, a.Skills);
        s.Audit(a.Actor!, "open_track", a.Id!,
            $"открыт пул «{a.Title}»" + (!string.IsNullOrEmpty(a.Word) ? $"; слово: {PyText.Head(a.Word, 120)}" : ""));
        s.Conn.Commit();
        io.Print($"✅ пул {a.Id} открыт: «{a.Title}»");
        if (act.Count > 0)
            io.Print($"⚠️ активных пулов теперь {act.Count + 1} ({string.Join(", ", act)} + новый) — "
                     + "норма нового порядка: ОДИН. Судьба прежнего — слово владельца.");
        if (string.IsNullOrEmpty(a.Word))
            io.Print("✎ слово, которым пул открыт (с часом UTC), не записано — запиши: "
                     + "track.py open …  --word \"…\" (или обнови поле решения позже)");
        if (string.IsNullOrEmpty(a.Skills))
            io.Print("✎ скиллы под задачу не названы — стартовая сводка новой сессии скажет это словами");
        // Порядок пересоздания чатов печатается при открытии набора задач; принуждения нет
        io.Print("📖 порядок для участниц (принуждения нет, свежесть меряется):");
        io.Print("   1) сохранить память (save-phoenix) — сохранение старше открытия пула видно при просмотре пула");
        io.Print("   2) пересоздать чат   3) начать со стартовой сводки: role-brief + выжимка пула + скиллы");
    }

    // ───────────── plan ─────────────

    private static void Plan(Session s)
    {
        var a = s.A;
        var tid = Pick(s);
        var body = CardsCommon.ReadText(a.File!);
        var old = s.Conn.Db.Query("SELECT COALESCE(LENGTH(plan_md),0) FROM tracks WHERE track_id=?", tid)[0][0];
        s.Conn.Execute("UPDATE tracks SET plan_md=?, updated_at=datetime('now') WHERE track_id=?", body, tid);
        s.Audit(a.Actor!, "update_track_plan", tid, $"план {PyText.Show(old)} → {PyText.Length(body)} знаков");
        s.Conn.Commit();
        s.Io.Print($"✅ план пула {tid} записан ({PyText.Length(body)} знаков; было {PyText.Show(old)})");
        s.Io.Print("⚖️ план ПИШЕТ инициатор, СУДИТ координатор — чужую работу чужая рука");
    }

    // ───────────── view ─────────────

    private static void View(Session s)
    {
        var conn = s.Conn.Db;
        var io = s.Io;
        var tid = Pick(s);
        var head = conn.Query("SELECT title, status, plan_md, owner_decision, skills FROM tracks WHERE track_id=?", tid);
        if (head.Count == 0) throw Trace("строка набора задач пропала между двумя чтениями: у скрипта здесь TypeError");
        var title = head[0][0];
        var status = head[0][1];
        var plan = head[0][2];
        var word = head[0][3];
        var skills = head[0][4];
        io.Print($"═══ ПУЛ {tid} [{PyText.Show(status)}] — {PyText.Show(title)}");
        if (PyText.Truthy(word))
        {
            var wordText = TextOnly(word, "срез от слова открытия не текстом");
            io.Print($"🗣 слово открытия: {PyText.Head(wordText, 160)}{(PyText.Length(wordText) > 160 ? "…" : "")}");
        }
        io.Print($"🧰 скиллы под задачу: {(PyText.Truthy(skills) ? PyText.Show(skills) : "— НЕ НАЗВАНЫ (стартовая сводка скажет это словами)")}");
        if (PyText.Truthy(plan))
        {
            var lines = PyText.SplitLines(PyText.Strip(TextOnly(plan, "план не текст")));
            io.Print("📋 план (голова):");
            foreach (var line in lines.Take(8))
                io.Print($"   {PyText.Head(line, 110)}");
            if (lines.Count > 8)
                io.Print($"   … и ещё {lines.Count - 8} строк (полностью — в поле plan_md)");
        }
        else
            io.Print("📋 план: ⚠️ НЕ ЗАПИСАН — замысел живёт только в головах");

        var cards = conn.Query("SELECT id, role, title, status, priority, done_when FROM backlog "
                               + "WHERE parent_track=? ORDER BY role, id", tid);
        if (cards.Count == 0)
        {
            io.Print("🃏 карточек в пуле НЕТ — пул без частей, розданность мерить нечем");
            return;
        }
        var openCards = cards.Where(c => In(c[3], OpenStatuses)).ToList();
        var closed = cards.Where(c => In(c[3], ClosedStatuses)).ToList();
        io.Print($"🃏 части по ролям ({cards.Count} карточек, открыто {openCards.Count}):");
        foreach (var (role, rows) in GroupByRole(cards))
        {
            var mark = role == "SHARED" ? " ⚠️ БЕЗ ХОЗЯИНА" : "";
            io.Print($"   {role}{mark}:");
            foreach (var c in rows)
                io.Print($"      #{PyText.Show(c[0])} {Icon(c[3]) ?? "?"} {PyText.Head(TextOnly(c[2], "срез от названия не текстом"), 80)}");
        }

        var (alive, overdue) = CardsCommon.LiveAndOverdue(conn, openCards.Select(c => (long)c[0]!).ToList());
        if (alive.Count > 0)
        {
            io.Print("🔧 живые объявления (кто где):");
            foreach (var (bid, actor, until, note) in alive)
                io.Print($"   {PyText.Show(actor)} над #{bid} до {Slice(until, 11, 16)} UTC: {PyText.Head(note, 80)}");
        }
        if (overdue.Count > 0)
        {
            io.Print("⏰ ПРОСРОЧЕННЫЕ объявления (истекло, и от роли ни события — предикат вычислен сейчас):");
            foreach (var (bid, actor, _, note, hours) in overdue)
                io.Print($"   ⚠️ {PyText.Show(actor)} молчит над #{bid}, шаг истёк {PyText.Show(hours)} ч назад ({PyText.Head(note, 60)})");
        }
        var stuck = openCards.Where(c => c[3] is "blocked" or "awaiting_word").ToList();
        if (stuck.Count > 0)
        {
            io.Print("🚧 застрявшее (розданность и движение — разные предикаты):");
            foreach (var c in stuck)
            {
                var found = conn.Query("SELECT blocked_reason FROM backlog WHERE id=?", c[0]);
                if (found.Count == 0) throw Trace("карточка пропала между двумя чтениями: у скрипта здесь TypeError");
                var why = found[0][0];
                io.Print($"   #{PyText.Show(c[0])} [{PyText.Show(c[1])}] {Icon(c[3])} "
                         + $"{PyText.Head(TextOnly(c[2], "срез от названия не текстом"), 60)} — "
                         + (PyText.Truthy(why) ? PyText.Show(why) : "причина не записана"));
            }
        }
        // Счётчик состояний: sorted(Counter(...).items()) — по имени состояния, по знакам Unicode
        var counts = cards.GroupBy(c => TextOnly(c[3], "состояние карточки не текст"), StringComparer.Ordinal)
            .OrderBy(g => g.Key, PyText.CodePointOrder)
            .Select(g => $"{g.Key} {g.Count()}");
        io.Print($"📈 прогресс: закрыто {closed.Count} из {cards.Count} "
                 + $"({string.Join(", ", counts)})");
        var verdicts = conn.Query("SELECT role, kind, COUNT(*) FROM track_verdicts WHERE track_id=? "
                                  + "GROUP BY role, kind", tid);
        if (verdicts.Count > 0)
            io.Print("⚖️ вердикты: " + string.Join(" · ",
                verdicts.Select(v => $"{PyText.Show(v[0])}/{PyText.Show(v[1])}×{PyText.Show(v[2])}")));
    }

    /// <summary>Строки по ролям: словарь в порядке появления, затем sorted(ключи) — по знакам Unicode, устойчиво.</summary>
    private static List<(string Role, List<SqliteRow> Rows)> GroupByRole(List<SqliteRow> rows)
    {
        var groups = new List<(string Role, List<SqliteRow> Rows)>();
        var index = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var row in rows)
        {
            var role = TextOnly(row[1], "имя роли карточки не текст");
            if (!index.TryGetValue(role, out var at))
            {
                at = groups.Count;
                index[role] = at;
                groups.Add((role, []));
            }
            groups[at].Rows.Add(row);
        }
        return groups.OrderBy(g => g.Role, PyText.CodePointOrder).ToList();
    }

    // ───────────── verdict ─────────────

    private static void Verdict(Session s)
    {
        var a = s.A;
        var io = s.Io;
        var tid = Pick(s);
        var body = !string.IsNullOrEmpty(a.BodyFile) ? CardsCommon.ReadText(a.BodyFile) : null;
        var verdict = a.Verdict!;
        var role = PyText.Upper(a.Role!);
        if (PyText.Strip(verdict).Length == 0)
            throw CardsCommon.Die(io, "⛔ пустой вердикт не вердикт: «чисто» — тоже слово, скажи его явно");
        s.Conn.Execute("INSERT INTO track_verdicts (track_id, role, kind, verdict, body) "
                       + "VALUES (?,?,?,?,?)", tid, role, a.Kind, verdict, body);
        long born = 0;
        // Вердикт «обновить …» рождает карточку тем же ходом — оценка не остаётся только словами
        if (a.Kind == "documentation" && StartsWithUpdateWord(verdict))
        {
            s.Conn.Execute("INSERT INTO backlog (role, title, body_md, status, priority, tags, parent_track, "
                           + "created_by, done_when) VALUES (?,?,?,?,?,?,?,?,?)",
                role, PyText.Head(PyText.Strip(verdict), 140),
                (!string.IsNullOrEmpty(body) ? body : verdict) + $"\n\nРождена вердиктом закрытия пула {tid} (kind=documentation).",
                // json.dumps(["doc-verdict"], ensure_ascii=False): одна строка в списке, без пробелов
                "open", "normal", "[\"doc-verdict\"]", tid,
                role,
                "Названный документ обновлён; правка показана строкой/коммитом; вердикт пула погашен ссылкой");
            born = s.Conn.LastRowId;
        }
        s.Audit(a.Role!, "track_verdict", tid, $"{a.Kind}: {PyText.Head(verdict, 120)}");
        s.Conn.Commit();
        io.Print($"✅ вердикт записан: {tid} · {role} · {a.Kind}: {PyText.Head(verdict, 90)}");
        if (born != 0)
            io.Print($"🃏 рождена карточка #{born} — оценка не умирает прозой");
    }

    // ───────────── close ─────────────

    /// <summary>
    /// _participants: состав участников замером — хозяева карточек набора и роли, оставившие события на его карточках;
    /// из них только живые роли (если таблица ролей вообще называет живых). Не участвовавшая роль в обязанных не появляется.
    /// </summary>
    private static List<string> Participants(SqliteDb conn, string tid)
    {
        var all = new HashSet<string>(StringComparer.Ordinal);
        foreach (var r in conn.Query("SELECT DISTINCT role FROM backlog WHERE parent_track=?", tid))
            if (r[0] is not "SHARED")
                all.Add(PyText.Upper(TextOnly(r[0], "имя роли карточки не текст")));
        foreach (var r in conn.Query("SELECT DISTINCT e.actor_role FROM backlog_events e JOIN backlog b ON b.id=e.backlog_id "
                                     + "WHERE b.parent_track=?", tid))
            all.Add(PyText.Upper(TextOnly(r[0], "имя роли события не текст")));
        var alive = new HashSet<string>(StringComparer.Ordinal);
        foreach (var r in conn.Query("SELECT role FROM roles WHERE COALESCE(lifecycle,'alive')='alive'"))
            alive.Add(PyText.Upper(TextOnly(r[0], "имя роли не текст")));
        return PyText.Sorted(alive.Count > 0 ? all.Where(alive.Contains) : all);
    }

    private static void Close(Session s)
    {
        var a = s.A;
        var io = s.Io;
        var conn = s.Conn.Db;
        var tid = Pick(s);
        var state = conn.Query("SELECT status FROM tracks WHERE track_id=?", tid);
        if (state.Count == 0) throw Trace("строка набора задач пропала между двумя чтениями: у скрипта здесь TypeError");
        if (state[0][0] is "done")
            throw CardsCommon.Die(io, $"⚖️ пул {tid} уже закрыт");
        var who = Participants(conn, tid);
        var have = new HashSet<(string Role, string Kind)>();
        foreach (var r in conn.Query("SELECT DISTINCT role, kind FROM track_verdicts WHERE track_id=?", tid))
            if (r[0] is string role && r[1] is string kind)
                have.Add((role, kind));
        var missing = new List<(string Role, string Kind)>();
        foreach (var role in who)
            foreach (var kind in VerdictKinds)
                if (!have.Contains((role, kind)))
                    missing.Add((role, kind));
        if (missing.Count > 0 && !a.NoVerdicts)
        {
            io.PrintErr($"⛔ пул {tid} НЕ закрыт: вердиктов не хватает ПОИМЁННО "
                        + "(участие и есть назначение — состав замерен по карточкам и событиям):");
            foreach (var (role, kind) in missing)
                io.PrintErr($"   {role}: нет вердикта «{kind}» — "
                            + $"track.py verdict --id {tid} --role {role} --kind {kind} --verdict \"чисто\" "
                            + "(или тело проблемы)");
            io.PrintErr("   Лазейка: --no-verdicts --reason \"…\" — причина обязательна, след в журнале");
            throw new CardsExit(1);
        }
        if (a.NoVerdicts)
        {
            if (PyText.Strip(a.Reason ?? "").Length == 0)
                throw CardsCommon.Die(io, "⛔ --no-verdicts без причины не бывает: недособранные вердикты — "
                                          + "решение, у решения есть почему");
            s.Audit(a.Actor!, "close_track_no_verdicts", tid,
                $"закрыт БЕЗ полного набора вердиктов: {a.Reason}; не хватало: "
                + string.Join(", ", missing.Select(m => $"{m.Role}/{m.Kind}")));
        }
        s.Conn.Execute("UPDATE tracks SET status='done', updated_at=datetime('now') WHERE track_id=?", tid);
        s.Audit(a.Actor!, "close_track", tid, $"закрыт рукой {a.Actor}");
        s.Conn.Commit();
        io.Print($"✅ пул {tid} закрыт");
        var problems = conn.Query("SELECT role, verdict FROM track_verdicts WHERE track_id=? "
                                  + "AND kind='process' AND TRIM(LOWER(verdict))<>'чисто'", tid);
        if (problems.Count > 0)
        {
            io.Print($"📮 вердиктов «процесс» с проблемами: {problems.Count} — сырьё канала issues; "
                     + "писатель канала ОДИН — координатор (П⑤):");
            foreach (var p in problems)
                io.Print($"   {PyText.Show(p[0])}: {PyText.Head(TextOnly(p[1], "срез от вердикта не текстом"), 100)}");
        }
        else
            io.Print("📮 проблем процесса не названо — канал issues не шумит («чисто» — явные)");
    }

    // ───────────── triage ─────────────

    private static void Triage(Session s)
    {
        var conn = s.Conn.Db;
        var io = s.Io;
        var pools = Active(conn);
        if (pools.Count == 0)
            throw CardsCommon.Die(io, "⛔ активного пула нет — триаж меряет остаток ОТНОСИТЕЛЬНО пула");
        var poolMarks = string.Join(",", pools.Select(_ => "?"));
        var statusMarks = string.Join(",", OpenStatuses.Select(_ => "?"));
        var rows = conn.Query(
            "SELECT id, role, title, status, "
            + "  COALESCE((SELECT MAX(at) FROM backlog_events e WHERE e.backlog_id=backlog.id), created_at) "
            + $"FROM backlog WHERE status IN ({statusMarks}) "
            + $"AND (parent_track IS NULL OR parent_track NOT IN ({poolMarks})) ORDER BY role, id",
            OpenStatuses.Concat(pools).Cast<object?>().ToArray());
        var now = TextOnly(conn.Query("SELECT datetime('now', '-21 days')")[0][0], "час базы не текст");
        var toFinish = rows.Where(r => r[3] is "in_progress" or "in_review" or "awaiting_word" or "blocked").ToList();
        // Сравнение часа последнего события с порогом — как у строк Python, по знакам
        var toClose = rows.Where(r => r[3] is "open"
                                      && PyText.CompareCodePoints(TextOnly(r[4], "час последнего события не текст"), now) <= 0).ToList();
        var taken = new HashSet<SqliteRow>(toFinish.Concat(toClose));
        var toFreeze = rows.Where(r => !taken.Contains(r)).ToList();
        var total = rows.Count;
        io.Print($"═══ ТРИАЖ остатка вне пула ({string.Join(", ", pools)}) — открытых вне пула: {total}");
        if (toFinish.Count + toClose.Count + toFreeze.Count != total)
            throw CardsCommon.Die(io, "🔴 корзины не сходятся с числом открытых дня "
                                      + $"({toFinish.Count}+{toClose.Count}+{toFreeze.Count} ≠ {total}) — триаж НЕ ЗАКОНЧЕН, "
                                      + "свод владельцу не уходит");
        io.Print($"   ДОДЕЛАТЬ {toFinish.Count} · ЗАКРЫТЬ {toClose.Count} · ЗАМОРОЗИТЬ {toFreeze.Count} "
                 + $"(сумма = {total} ✅)");
        io.Print("⚖️ триаж НИЧЕГО НЕ МЕНЯЕТ: ниже — корзины и ГОТОВЫЕ команды, решение рукой "
                 + "роли-хозяина за одну переходную сверку; свод — COORD владельцу");
        var scripts = s.A.ScriptDirPosix;
        Block(io, "ДОДЕЛАТЬ — до критерия приёмки или ближайшей записанной точки", toFinish, (_, _) => null);
        // Печатаемые команды — прямыми косыми: смешанные «C:\…\scripts/имя.py» в оболочке bash не работают
        Block(io, "ЗАКРЫТЬ — открыта без событий >21 суток («отпала», с причиной)", toClose,
            (id, role) => $"python {scripts}/backlog.py status {id} dropped --actor {role} --note \"отпала: <почему>\"");
        Block(io, "ЗАМОРОЗИТЬ — вне пула, с ОБЯЗАТЕЛЬНЫМ условием разморозки", toFreeze,
            (id, role) => $"python {scripts}/backlog.py status {id} frozen --actor {role} --note \"условие разморозки: <какое>\"");
    }

    /// <summary>block: одна корзина разбора остатка — заголовок, роли по алфавиту, карточки и готовая команда под каждой.</summary>
    private static void Block(BodyOutput io, string name, List<SqliteRow> items, Func<string, string, string?> commandOf)
    {
        if (items.Count == 0) return;
        io.Print($"\n── {name} ({items.Count}):");
        foreach (var (role, rows) in GroupByRole(items))
        {
            io.Print($"   [{role}]");
            foreach (var r in rows)
            {
                var id = PyText.Show(r[0]);
                io.Print($"      #{id} ({PyText.Show(r[3])}, последнее событие "
                         + $"{PyText.Head(TextOnly(r[4], "срез от часа события не текстом"), 10)}) "
                         + $"{PyText.Head(TextOnly(r[2], "срез от названия не текстом"), 70)}");
                var command = commandOf(id, role);
                if (!string.IsNullOrEmpty(command))
                    io.Print($"         {command}");
            }
        }
    }
}
