using System.Globalization;
using System.Numerics;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «set-registry»: перенос с Python (scripts/set-registry.py) — писатель реестровых таблиц tracks, invariants,
/// backlog_tests, templates и их общий просмотр (list). Порядок вычислений и печати — как у скрипта; тексты — дословно.
/// Там, где скрипт падал трассировкой Python (нет файла, отказ ограничения таблицы), тело отвечает одной строкой причины
/// в поток ошибок и кодом 70 (исключение уходит в Bodies.Run); незавершённая запись при этом откатывается, как у скрипта.
/// Разбор командной строки и путь базы считает тонкий клиент и присылает готовыми.
/// </summary>
internal static class SetRegistryBody
{
    private static readonly string[] Commands = ["track", "invariant", "test", "template", "list"];

    // ───────────── запрос ─────────────

    private sealed record Args(
        string Cmd, string Db, string? Actor, bool Apply, string? EnvRole,
        string? Id, string? Title, string? Status, string? Plan, string? PlanFile, string? OwnerDecision,
        string? Code, string? Desc, string? By,
        BigInteger? BacklogId, string? Method, string? Spec, string? SpecFile, string? Command, string? Expected,
        string? RoleType, string? Name, string? Prompt, string? PromptFile, string? Capabilities, string? Tools,
        string? What);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var a = new Args(
            Req(r, "cmd"), Req(r, "db"), Opt(r, "actor"), Flag(r, "apply"), Opt(r, "env_role"),
            Opt(r, "id"), Opt(r, "title"), Opt(r, "status"), Opt(r, "plan"), Opt(r, "plan_file"), Opt(r, "owner_decision"),
            Opt(r, "code"), Opt(r, "desc"), Opt(r, "by"),
            OptInteger(r, "backlog_id"), Opt(r, "method"), Opt(r, "spec"), Opt(r, "spec_file"), Opt(r, "command"), Opt(r, "expected"),
            Opt(r, "role_type"), Opt(r, "name"), Opt(r, "prompt"), Opt(r, "prompt_file"), Opt(r, "capabilities"), Opt(r, "tools"),
            Opt(r, "what"));
        // Перечни и обязательные аргументы разборщик скрипта проверяет ещё до main: тонкий клиент иного прислать не может,
        // а без проверки тело записало бы в базу любое слово или упало бы на пустом месте
        RequireChoice("cmd", a.Cmd, Commands);
        switch (a.Cmd)
        {
            case "track":
                RequireGiven("id", a.Id);
                RequireGiven("title", a.Title);
                RequireGiven("status", a.Status);
                RequireChoice("status", a.Status, "active", "paused", "done");
                break;
            case "invariant":
                RequireGiven("code", a.Code);
                RequireGiven("desc", a.Desc);
                break;
            case "test":
                if (a.BacklogId is null) throw new BodyRequestException("команде «test» нужен ключ «backlog_id» (целое число)");
                RequireGiven("title", a.Title);
                RequireGiven("method", a.Method);
                break;
            case "template":
                RequireGiven("role_type", a.RoleType);
                RequireGiven("name", a.Name);
                break;
            default:
                RequireChoice("what", a.What, "track", "invariant", "test", "template", "all");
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

    /// <summary>Целое JSON любого размера и знака (у скрипта это int Python без предела) или null.</summary>
    private static BigInteger? OptInteger(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v)) throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        if (v.ValueKind == JsonValueKind.Number
            && BigInteger.TryParse(v.GetRawText(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var n))
            return n;
        throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
    }

    // ───────────── мелочи скрипта ─────────────

    private static InvalidOperationException Trace(string what) => new(what);

    /// <summary>Только текст: значение из базы, от которого скрипт берёт срез; иначе у Python TypeError.</summary>
    private static string TextOnly(object? value, string what) =>
        value as string ?? throw Trace($"{what}: у скрипта здесь TypeError");

    /// <summary>Целое — базе: у Python шире 64 бит это OverflowError при передаче параметра.</summary>
    private static long ToDbInt(BigInteger n) =>
        n >= long.MinValue && n <= long.MaxValue
            ? (long)n
            : throw Trace("целое не помещается в 64 бита: у скрипта здесь OverflowError при передаче базе");

    /// <summary>Файл, если назван (непустой путь), иначе строка из аргумента — как «read_text(...) if файл else строка» у скрипта.</summary>
    private static string? FileOrInline(string? file, string? inline) =>
        !string.IsNullOrEmpty(file) ? CardsCommon.ReadText(file) : inline;

    private static void Audit(CardsConn conn, string actor, string action, string target, string diff) =>
        conn.Execute("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?,?,?,?)", actor, action, target, diff);

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = Parse(request);
        try
        {
            using var conn = Open(a, io);
            var writes = a.Cmd != "list" && a.Apply;
            var actor = "";
            if (writes)
            {
                // Во всех соединениях, которыми тело пишет, — функция, по которой триггеры узнают запись службы
                conn.Db.RegisterWritesOnlyFunction();
                actor = PickActor(conn, io, a);   // рука нужна только записи, до её первой строки
            }
            switch (a.Cmd)
            {
                case "track": Track(conn, io, a, actor); break;
                case "invariant": Invariant(conn, io, a, actor); break;
                case "test": Test(conn, io, a, actor); break;
                case "template": Template(conn, io, a, actor); break;
                default: List(conn, io, a); break;
            }
            if (a.Cmd != "list" && !a.Apply)
                io.Print("\n[DRY-RUN] Не записано. Для записи — флаг --apply");
            return 0;
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>
    /// sqlite3.connect(f"file:{db}?mode=rw", uri=True): строка как есть, файла нет — «ERR: БД не найдена». Холостого прогона
    /// с копией в памяти у этого скрипта нет: без --apply он просто не пишет.
    /// </summary>
    private static CardsConn Open(Args a, BodyOutput io)
    {
        // нулевой знак в пути у Python — ValueError
        if (a.Db.Contains('\0')) throw Trace("в пути базы нулевой знак: у скрипта здесь ValueError");
        try
        {
            return new CardsConn(SqliteDb.OpenUri($"file:{a.Db}?mode=rw"), io, dry: false);
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            throw CardsCommon.Die(io, $"ERR: БД не найдена: {a.Db}");
        }
    }

    // ───────────── кто пишет ─────────────

    /// <summary>
    /// pick_actor: флаг --actor → MEZO_ROLE (верхний регистр) → координатор контура из данных (одна печатная строка) →
    /// отказ словами, код 1. Отбор названной руки и поиск координатора — те же функции, что у тела set-rule;
    /// текст отказа и код — свои, как у скрипта.
    /// </summary>
    private static string PickActor(CardsConn conn, BodyOutput io, Args a)
    {
        var name = SetRuleBody.NamedActor(a.Actor, a.EnvRole);
        if (!string.IsNullOrEmpty(name)) return name;
        var found = SetRuleBody.FindCoordinator(conn.Db);
        if (!string.IsNullOrEmpty(found.Name))
        {
            io.Print($"пишет: {found.Name} (координатор контура; --actor не дан)");
            return found.Name;
        }
        string why;
        if (!string.IsNullOrEmpty(found.Error))
            why = $"таблицу ролей прочитать не удалось ({found.Error})";
        else if (found.Found.Count > 0)
            why = $"в данных координаторами названы {found.Found.Count} роли: " + $"{string.Join(", ", found.Found)} — выбрать одну нечем";
        else
            why = "ни у одной живой роли в причине нет слова «координатор»";
        throw CardsCommon.Die(io, "⛔ ЗАПИСЬ НЕ СДЕЛАНА — не названа рука: от чьего имени запись попадёт в журнал правок.\n"
                      + "   Назови её флагом --actor <РОЛЬ> или переменной среды MEZO_ROLE=<РОЛЬ>.\n"
                      + $"   Взять координатора контура из данных тоже нельзя: {why}.\n"
                      + "   База не тронута.");
    }

    // ───────────── подкоманды ─────────────

    private static void Track(CardsConn conn, BodyOutput io, Args a, string actor)
    {
        var found = conn.Db.Query("SELECT title, status FROM tracks WHERE track_id=?", a.Id);
        var old = found.Count > 0 ? found[0] : null;
        io.Print($"{(old is not null ? "ОБНОВЛЕНИЕ" : "СОЗДАНИЕ")} трека {a.Id}");
        io.Print($"  title  : {(old is not null ? PyText.Show(old[0]) : "—")} → {a.Title}");
        io.Print($"  status : {(old is not null ? PyText.Show(old[1]) : "—")} → {a.Status}");
        if (!a.Apply) return;
        var plan = FileOrInline(a.PlanFile, a.Plan);
        conn.Execute("INSERT INTO tracks (track_id, title, status, plan_md, owner_decision) VALUES (?,?,?,?,?) "
                   + "ON CONFLICT(track_id) DO UPDATE SET title=excluded.title, status=excluded.status, "
                   + "plan_md=COALESCE(excluded.plan_md, tracks.plan_md), "
                   + "owner_decision=COALESCE(excluded.owner_decision, tracks.owner_decision), "
                   + "updated_at=datetime('now')",
            a.Id, a.Title, a.Status, plan, a.OwnerDecision);
        Audit(conn, actor, old is not null ? "update_track" : "create_track", a.Id!, $"{a.Title} [{a.Status}]");
        conn.Commit();
        io.Print($"✅ трек {a.Id} записан");
    }

    private static void Invariant(CardsConn conn, BodyOutput io, Args a, string actor)
    {
        var found = conn.Db.Query("SELECT description FROM invariants WHERE code=?", a.Code);
        var old = found.Count > 0 ? found[0] : null;
        io.Print($"{(old is not null ? "ОБНОВЛЕНИЕ" : "СОЗДАНИЕ")} инварианта {a.Code}");
        if (old is not null)
            io.Print($"  было : {PyText.Head(TextOnly(old[0], "срез от описания не текстом"), 90)}");
        io.Print($"  стало: {PyText.Head(a.Desc!, 90)}");
        if (!a.Apply) return;
        conn.Execute("INSERT INTO invariants (code, description, established_by) VALUES (?,?,?) "
                   + "ON CONFLICT(code) DO UPDATE SET description=excluded.description",
            a.Code, a.Desc, !string.IsNullOrEmpty(a.By) ? a.By : actor);
        Audit(conn, actor, old is not null ? "update_invariant" : "create_invariant", a.Code!, a.Desc!);
        conn.Commit();
        io.Print($"✅ инвариант {a.Code} записан");
    }

    private static void Test(CardsConn conn, BodyOutput io, Args a, string actor)
    {
        var number = a.BacklogId!.Value;
        var shown = number.ToString(CultureInfo.InvariantCulture);
        var card = conn.Db.Query("SELECT title FROM backlog WHERE id=?", ToDbInt(number));
        if (card.Count == 0)
        {
            io.PrintErr($"ERR: тикета backlog #{shown} нет");
            throw new CardsExit(1);
        }
        io.Print($"ТЕСТ к тикету #{shown} «{PyText.Show(card[0][0])}»");
        io.Print($"  title    : {a.Title}");
        io.Print($"  method   : {a.Method}");
        io.Print($"  command  : {(!string.IsNullOrEmpty(a.Command) ? a.Command : "—")}");
        io.Print($"  expected : {(!string.IsNullOrEmpty(a.Expected) ? a.Expected : "—")}");
        if (!a.Apply) return;
        var spec = FileOrInline(a.SpecFile, a.Spec);
        conn.Execute("INSERT INTO backlog_tests (backlog_id, title, method, spec_md, command, expected, created_by) "
                   + "VALUES (?,?,?,?,?,?,?)",
            ToDbInt(number), a.Title, a.Method, spec, a.Command, a.Expected, actor);
        Audit(conn, actor, "add_backlog_test", $"backlog#{shown}", $"{a.Title} / {a.Method}");
        conn.Commit();
        io.Print($"✅ тест привязан к #{shown}");
    }

    private static void Template(CardsConn conn, BodyOutput io, Args a, string actor)
    {
        var found = conn.Db.Query("SELECT display_name FROM templates WHERE role_type=?", a.RoleType);
        var old = found.Count > 0;
        io.Print($"{(old ? "ОБНОВЛЕНИЕ" : "СОЗДАНИЕ")} шаблона роли {a.RoleType}");
        if (!a.Apply) return;
        var prompt = FileOrInline(a.PromptFile, a.Prompt);
        conn.Execute("INSERT INTO templates (role_type, display_name, launcher_prompt, capabilities, tools_needed, version) "
                   + "VALUES (?,?,?,?,?,1) "
                   + "ON CONFLICT(role_type) DO UPDATE SET display_name=excluded.display_name, "
                   + "launcher_prompt=excluded.launcher_prompt, version=templates.version+1, updated_at=datetime('now')",
            a.RoleType, a.Name, prompt, a.Capabilities, a.Tools);
        Audit(conn, actor, old ? "update_template" : "create_template", a.RoleType!, a.Name!);
        conn.Commit();
        io.Print($"✅ шаблон {a.RoleType} записан");
    }

    private static void List(CardsConn conn, BodyOutput io, Args a)
    {
        var what = !string.IsNullOrEmpty(a.What) ? a.What : "all";
        if (what is "track" or "all")
        {
            io.Print("=== TRACKS ===");
            foreach (var r in conn.Db.Query("SELECT track_id,title,status FROM tracks ORDER BY status,track_id"))
                io.Print($"  {(r[2] is string status && status == "active" ? "🟢" : "⚪")} {SetRuleBody.Width(r[0], 22)} {PyText.Show(r[1])}  [{PyText.Show(r[2])}]");
        }
        if (what is "invariant" or "all")
        {
            io.Print("=== INVARIANTS ===");
            foreach (var r in conn.Db.Query("SELECT code,description FROM invariants ORDER BY code"))
                io.Print($"  🛡️ {SetRuleBody.Width(r[0], 28)} {PyText.Head(TextOnly(r[1], "срез от описания не текстом"), 80)}");
        }
        if (what is "test" or "all")
        {
            io.Print("=== BACKLOG_TESTS ===");
            foreach (var r in conn.Db.Query("SELECT t.id,t.backlog_id,t.title,t.method,t.status FROM backlog_tests t ORDER BY t.backlog_id"))
                io.Print($"  #{PyText.Show(r[0])} →backlog#{PyText.Show(r[1])} [{PyText.Show(r[4])}] {PyText.Show(r[2])}  ({PyText.Show(r[3])})");
        }
        if (what is "template" or "all")
        {
            io.Print("=== TEMPLATES ===");
            foreach (var r in conn.Db.Query("SELECT role_type,display_name,version FROM templates ORDER BY role_type"))
                io.Print($"  {SetRuleBody.Width(r[0], 8)} {PyText.Show(r[1])}  v{PyText.Show(r[2])}");
        }
    }
}
