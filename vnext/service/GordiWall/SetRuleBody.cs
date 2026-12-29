using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Тело «set-rule»: перенос с Python (scripts/set-rule.py), инструмента «свод правил».
/// Порядок вычислений и печати — как у скрипта; тексты — дословно. Там, где скрипт падал трассировкой Python,
/// тело отвечает одной строкой причины в поток ошибок и кодом 70 (исключение уходит в Bodies.Run), сделанное до падения остаётся.
/// Разбор командной строки, путь базы, расположение скрипта и приложения правил считает тонкий клиент и присылает готовыми.
/// </summary>
internal static class SetRuleBody
{
    /// <summary>sys.exit(код) или sys.exit(текст): прерывает команду, не трогая уже напечатанное.</summary>
    private sealed class ScriptExit(int code) : Exception
    {
        public int Code { get; } = code;
    }

    // ───────────── виды условия отмены и поля основания ─────────────

    // (имя вида, пояснение) — в порядке вставки словаря скрипта EXPIRY_KINDS
    private static readonly (string Kind, string Why)[] ExpiryKinds =
    [
        ("forever", "отменяется только словом. Считается и печатается числом"),
        ("until_date", "до даты — проверка механически спросит, не прошла ли"),
        ("until_event", "до НАБЛЮДАЕМОГО события («когда портал перестанет звать /v1/labels»)," + " а не «когда станет лучше»"),
        ("while_measured", "пока держится замер: число + чем мерено. Самая сильная форма —" + " проверка перемеряет и говорит, держится ли основание"),
    ];

    // BASIS_FIELDS: (аргумент, что писать человеческими словами); имя колонки в печати не участвует
    private static readonly (string Column, string Arg, string Human)[] BasisFields =
    [
        ("basis", "--basis", "на каком ОСНОВАНИИ правило существует " + "(замер с числом · инцидент · довод)"),
        ("authorized", "--authorized-by", "КТО разрешил (owner · coord · имя роли)"),
        ("source_ref", "--source-ref", "ГДЕ это сказано (#3385 · чат COORD 2026-08-08 10:29 UTC, «слова владельца дословно»)"),
    ];

    private const string StatusMigration = "20260810-rule-status-field.py";
    private const string DeliveryMigration = "20260904-rule-skill-delivery.py";

    // ───────────── запрос ─────────────

    private sealed record Args(
        string? Key, string? Body, string? BodyFile, string? LockedBy, string? Actor, string? Basis, string? Authorized,
        string? SourceRef, string? ExpiryKind, string? ExpiryCond, string? SkillDelivery, string? Reason, string? RevokedBy,
        string? RevokedAt, bool Annex, bool Revoke, bool Show, bool List, bool Apply, string Db, string Python, string Generator,
        string ScriptDirPosix, string? LiveDb, bool? DbIsLive, string? LiveDbError, string? AnnexFile, string? AnnexError,
        string? EnvRole);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var args = new Args(
            Opt(r, "key"), Opt(r, "body"), Opt(r, "body_file"), Opt(r, "locked_by"), Opt(r, "actor"), Opt(r, "basis"),
            Opt(r, "authorized"), Opt(r, "source_ref"), Opt(r, "expiry_kind"), Opt(r, "expiry_cond"), Opt(r, "skill_delivery"),
            Opt(r, "reason"), Opt(r, "revoked_by"), Opt(r, "revoked_at"), Flag(r, "annex"), Flag(r, "revoke"), Flag(r, "show"),
            Flag(r, "list"), Flag(r, "apply"), Req(r, "db"), Req(r, "python"), Req(r, "generator"), Req(r, "script_dir_posix"),
            Opt(r, "live_db"), OptFlag(r, "db_is_live"), Opt(r, "live_db_error"), Opt(r, "annex_file"), Opt(r, "annex_error"),
            Opt(r, "env_role"));
        // живая база названа либо парой (путь, сравнение), либо текстом отказа: иначе клиент прислал негодный запрос
        if (args.LiveDbError is null && (args.LiveDb is null || args.DbIsLive is null))
            throw new BodyRequestException("в запросе нужны «live_db» и «db_is_live» либо «live_db_error»");
        // У этих трёх аргументов разборщик скрипта держит перечень (choices) и отвергает иное ещё до main:
        // тонкий клиент такого прислать не может, а без проверки тело записало бы в базу любое слово
        RequireChoice("locked_by", args.LockedBy, "owner", "coord");
        RequireChoice("skill_delivery", args.SkillDelivery, "yes", "no", "unset");
        RequireChoice("expiry_kind", args.ExpiryKind, ExpiryKinds.Select(k => k.Kind).ToArray());
        return args;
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

    private static bool? OptFlag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true, false или null)");
        return v.ValueKind == JsonValueKind.Null ? null : v.ValueKind == JsonValueKind.True;
    }

    // ───────────── мелочи скрипта ─────────────

    /// <summary>sys.exit(текст): текст в поток ошибок, код 1.</summary>
    private static ScriptExit Die(BodyOutput io, string text)
    {
        io.PrintErr(text);
        return new ScriptExit(1);
    }

    private static InvalidOperationException Trace(string what) => new(what);

    /// <summary>datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"): час берётся запросом к системе.</summary>
    private static string NowHour() => DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture) + " UTC";

    /// <summary>Path(...).read_text(encoding="utf-8"): строгий UTF-8, метка порядка байтов остаётся знаком, «\r\n» и «\r» → «\n».</summary>
    private static string ReadTextFile(string path)
    {
        var text = SqliteNative.StrictUtf8.GetString(File.ReadAllBytes(path));
        return text.Replace("\r\n", "\n").Replace('\r', '\n');
    }

    /// <summary>(x or "").strip(): ложное значение — пустая строка; непустое не-строка у Python — AttributeError.</summary>
    private static string OrEmptyStrip(object? value)
    {
        if (!PyText.Truthy(value)) return "";
        return value is string text ? PyText.Strip(text) : throw Trace("у значения из базы нет strip(): у скрипта здесь AttributeError");
    }

    /// <summary>{x or 'запасное'}: ложное значение заменяется запасным, иначе печатается как есть.</summary>
    private static string OrElse(object? value, string fallback) => PyText.Truthy(value) ? PyText.Show(value) : fallback;

    /// <summary>Равенство значений Python: None с None, текст с текстом, число с числом; разные виды не равны.</summary>
    private static bool PyEq(object? x, object? y) => (x, y) switch
    {
        (null, null) => true,
        (string a, string b) => string.Equals(a, b, StringComparison.Ordinal),
        (long a, long b) => a == b,
        _ => false,
    };

    /// <summary>f"{значение:N}": текст прижат влево, число вправо, ширина в знаках Unicode, длинное не режется; None — TypeError.</summary>
    internal static string Width(object? value, int width)
    {
        switch (value)
        {
            case string s:
                return s + new string(' ', Math.Max(0, width - PyText.Length(s)));
            case long l:
                var digits = l.ToString(CultureInfo.InvariantCulture);
                return new string(' ', Math.Max(0, width - digits.Length)) + digits;
            default:
                throw Trace("формат с шириной к значению без такого формата: у скрипта здесь TypeError");
        }
    }

    /// <summary>Только текст: значение из базы, у которого скрипт вызывает метод или берёт длину; иначе у Python TypeError.</summary>
    private static string TextOnly(object? value, string what) =>
        value as string ?? throw Trace($"{what}: у скрипта здесь TypeError");

    /// <summary>Значение для привязки: большое целое шире 64 бит у Python — OverflowError при передаче базе.</summary>
    private static object? Bind(object? value)
    {
        if (value is not BigInteger big) return value;
        if (big < long.MinValue || big > long.MaxValue)
            throw Trace("целое не помещается в 64 бита: у скрипта здесь OverflowError при передаче базе");
        return (long)big;
    }

    /// <summary>Значение + 1: число; None и текст у Python — TypeError.</summary>
    private static object AddOne(object? value)
    {
        if (value is not long l) throw Trace("к значению версии нельзя прибавить число: у скрипта здесь TypeError");
        return l == long.MaxValue ? new BigInteger(l) + 1 : (object)(l + 1);
    }

    /// <summary>Имя класса исключения модуля sqlite3 по коду SQLite (таблица CPython: основной код, не расширенный).
    /// Зовёт и тело role-rights: отказ записи пометки координатора называет класс так же.</summary>
    internal static string PyErrorClass(int code) => (code & 0xFF) switch
    {
        2 or 12 => "InternalError",
        7 => "MemoryError",
        1 or 3 or 4 or 5 or 6 or 8 or 9 or 10 or 13 or 14 or 15 or 16 or 17 => "OperationalError",
        19 or 20 => "IntegrityError",
        18 => "DataError",
        21 or 25 => "InterfaceError",
        _ => "DatabaseError",   // CORRUPT, NOTADB и всё неназванное
    };

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = Parse(request);
        try
        {
            Execute(a, io);
            return 0;
        }
        catch (ScriptExit e)
        {
            return e.Code;
        }
    }

    private static void Execute(Args a, BodyOutput io)
    {
        // нулевой знак в пути у Python — ValueError
        if (a.Db.Contains('\0')) throw Trace("в пути базы нулевой знак: у скрипта здесь ValueError");
        SqliteDb conn;
        try
        {
            conn = SqliteDb.OpenExisting(a.Db);
        }
        catch (SqliteException e) when (PyErrorClass(e.Code) == "OperationalError")
        {
            throw Die(io, $"ERR: БД не найдена: {a.Db}{e.InBrackets}");
        }
        using (conn)
        {
            // Во всех соединениях, которыми тело пишет, — функция, по которой позже триггеры узнают запись службы
            if (a.Apply) conn.RegisterWritesOnlyFunction();
            Dispatch(conn, io, a);
        }
    }

    private static void Dispatch(SqliteDb conn, BodyOutput io, Args a)
    {
        if (a.List)
        {
            ListRules(conn, io);
            return;
        }
        if (string.IsNullOrEmpty(a.Key))
        {
            io.PrintErr("ERR: нужен --key");
            throw new ScriptExit(1);
        }
        if (a.Revoke)
        {
            RevokeRule(conn, io, a);
            return;
        }
        if (a.Annex)
        {
            ShowAnnex(conn, io, a);
            return;
        }
        if (!string.IsNullOrEmpty(a.SkillDelivery))
        {
            SetDelivery(conn, io, a);
            return;
        }
        WriteOrShow(conn, io, a);
    }

    // ───────────── кто пишет ─────────────

    /// <summary>named_actor: флаг --actor (как дан, без крайних пробелов) либо MEZO_ROLE в верхнем регистре; иначе null. Базу не читает.</summary>
    private static string? NamedActor(Args a) => NamedActor(a.Actor, a.EnvRole);

    /// <summary>То же по двум значениям запроса: флаг --actor и переменная среды MEZO_ROLE. Зовёт и тело set-registry.</summary>
    internal static string? NamedActor(string? actorFlag, string? envRole)
    {
        var flag = PyText.Strip(actorFlag ?? "");
        if (flag.Length > 0) return flag;
        var env = PyText.Upper(PyText.Strip(envRole ?? ""));
        return env.Length > 0 ? env : null;
    }

    internal sealed record Coordinator(string? Name, List<string> Found, string? Error);

    /// <summary>find_coordinator(conn): кто назван координатором из данных (живые роли, слово «координатор» без учёта регистра).</summary>
    internal static Coordinator FindCoordinator(SqliteDb conn)
    {
        List<SqliteRow> rows;
        try
        {
            rows = conn.Query("SELECT role, lifecycle_reason FROM roles WHERE lifecycle='alive' AND lifecycle_reason IS NOT NULL");
        }
        catch (SqliteException e)
        {
            return new Coordinator(null, [], PyErrorClass(e.Code));
        }
        catch (DecoderFallbackException)
        {
            // текст из базы не UTF-8: у модуля sqlite3 это OperationalError
            return new Coordinator(null, [], "OperationalError");
        }
        // Всё, что стоит ПОСЛЕ try у скрипта, при негодном значении падает трассировкой
        var names = new List<string>();
        foreach (var row in rows)
        {
            var reason = row[1];
            if (!PyText.Truthy(reason)) continue;
            if (reason is not string text) throw Trace("причина роли не текст: у скрипта здесь AttributeError");
            // слово «координатор»: кодовыми точками, чтобы сравнение не зависело от кодировки исходника
            if (!CaseFold.Apply(text).Contains("координатор", StringComparison.Ordinal)) continue;
            if (row[0] is not string role) throw Trace("имя роли не текст: у скрипта здесь AttributeError");
            names.Add(PyText.Upper(role));
        }
        var found = PyText.Sorted(names);
        return new Coordinator(found.Count == 1 ? found[0] : null, found, null);
    }

    /// <summary>resolve_writer: названный вызовом, иначе координатор контура из данных, иначе отказ словами (код 2).</summary>
    private static string ResolveWriter(SqliteDb conn, BodyOutput io, Args a)
    {
        var name = NamedActor(a);
        if (!string.IsNullOrEmpty(name)) return name;
        var found = FindCoordinator(conn);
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
        io.PrintErr("⛔ ЗАПИСЬ НЕ СДЕЛАНА — не названа рука: от чьего имени правка попадёт в журнал правок.\n"
                    + "   Назови её флагом --actor <РОЛЬ> или переменной среды MEZO_ROLE=<РОЛЬ>.\n"
                    + $"   Взять координатора контура из данных тоже нельзя: {why}.\n"
                    + "   База не тронута.");
        throw new ScriptExit(2);
    }

    // ───────────── --list ─────────────

    private static void ListRules(SqliteDb conn, BodyOutput io)
    {
        var hasStatus = RuleStatus.HasStatusField(conn);
        var rows = conn.Query("SELECT rule_key, locked_by, version, LENGTH(body), basis, expiry_kind, body"
                              + (hasStatus ? ", status" : ", NULL")
                              + " FROM rules ORDER BY rule_key");
        long live = 0, tomb = 0, blind = 0;
        // kinds: порядок вставки как у словаря скрипта; ключ — текст или число (число и текст с тем же видом — разные ключи)
        var kinds = new List<(bool IsInt, object Key, long Count)>();
        foreach (var row in rows)
        {
            var key = row[0];
            var lockedBy = row[1];
            var version = row[2];
            var bodyLength = row[3];
            var basis = row[4];
            var kind = row[5];
            var isTomb = RuleStatus.RevokedOf(row[6], row[7], hasStatus);
            if (isTomb)
                tomb++;
            else
            {
                live++;
                if (OrEmptyStrip(basis).Length == 0) blind++;
                object kindKey = PyText.Truthy(kind) ? kind! : "—";
                var at = kinds.FindIndex(k => k.IsInt == (kindKey is long) && PyEq(k.Key, kindKey));
                if (at >= 0) kinds[at] = (kinds[at].IsInt, kinds[at].Key, kinds[at].Count + 1);
                else kinds.Add((kindKey is long, kindKey, 1));
            }
            var mark = isTomb ? "⚰️" : (OrEmptyStrip(basis).Length > 0 ? " " : "🔴");
            io.Print($"  {mark}{Width(key, 33)} 🔒{Width(lockedBy, 6)} v{PyText.Show(version)}  {Width(bodyLength, 5)}b  {KindMark(kind, " ")}");
        }
        io.Print($"\n  живых {live} · с пометкой о снятии {tomb} · 🔴 без основания {blind} из {live}");
        // Распределение видов печатается ВСЕГДА, когда есть живые: это защита самого поля
        if (kinds.Count > 0)
            io.Print("  условие отмены: " + string.Join(" · ",
                kinds.OrderByDescending(k => k.Count).Select(k => $"{KindMark(k.Key, "")}{PyText.Show(k.Key)} {k.Count}")));
    }

    // KIND_MARK.get(вид, запасное): значок вида отмены; число или чужой вид — запасное
    private static string KindMark(object? kind, string fallback) => kind is string s
        ? s switch
        {
            "forever" => "∞",
            "until_date" => "📅",
            "until_event" => "👁",
            "while_measured" => "📏",
            _ => fallback,
        }
        : fallback;

    // ───────────── --annex ─────────────

    /// <summary>KEY_FORM.match(ключ): ^[a-z0-9][a-z0-9-]*$ — строчная латиница и цифры, затем те же и дефис; «$» стоит и перед последним «\n».</summary>
    private static bool KeyFormMatches(string key)
    {
        var end = key.Length;
        if (end > 0 && key[end - 1] == '\n') end--;
        if (end == 0) return false;
        for (var i = 0; i < end; i++)
        {
            var c = key[i];
            var ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || (i > 0 && c == '-');
            if (!ok) return false;
        }
        return true;
    }

    private static void ShowAnnex(SqliteDb conn, BodyOutput io, Args a)
    {
        var key = a.Key!;
        if (!KeyFormMatches(key))
            throw Die(io, $"⛔ «{key}» не похоже на ключ правила (строчные латинские буквы, цифры, дефис)");
        if (conn.Query("SELECT 1 FROM rules WHERE rule_key=?", key).Count == 0)
        {
            io.PrintErr($"ERR: правила {key} нет");
            throw new ScriptExit(1);
        }
        var path = AnnexPath(io, a);
        if (!File.Exists(path))
        {
            io.Print($"📎 у правила {key} приложения нет в этом контуре (искала: {path})");
            io.Print($"   Норма целиком — в тексте правила: set-rule.py --key {key} --show");
            throw new ScriptExit(3);
        }
        var text = ReadTextFile(path);
        io.Print($"📎 приложение к правилу {key} — {PyText.Length(text)} знаков · {path}");
        io.Print("   ⚖️ Норма — в тексте правила (--show); здесь разбор случаев и полный перечень.");
        io.Print("      Разошлись — верх у текста правила: приложение его поясняет, а не отменяет.");
        io.Print();
        io.Print(text);
    }

    /// <summary>annex_path(db, ключ): путь посчитал клиент; отказ места приложений — его текст, код 1.</summary>
    private static string AnnexPath(BodyOutput io, Args a)
    {
        if (a.AnnexError is not null) throw Die(io, a.AnnexError);
        return a.AnnexFile ?? throw new BodyRequestException("в запросе нужен «annex_file» либо «annex_error»");
    }

    // ───────────── --skill-delivery ─────────────

    private static void SetDelivery(SqliteDb conn, BodyOutput io, Args a)
    {
        var key = a.Key!;
        var hasColumn = false;
        foreach (var row in conn.Query("PRAGMA table_info(rules)"))
            if (row[1] is string name && string.Equals(name, "skill_delivery", StringComparison.Ordinal)) hasColumn = true;
        if (!hasColumn)
        {
            // путь шага — от расположения скрипта: печатаемую команду роль копирует как есть
            var mig = $"{a.ScriptDirPosix}/migrations/{DeliveryMigration}";
            throw Die(io, "⛔ В этой базе нет поля решения о доставке. Накати шаг:\n" + $"   python {mig}");
        }
        var before = conn.Query("SELECT skill_delivery FROM rules WHERE rule_key=?", key);
        if (before.Count == 0)
            throw Die(io, $"⛔ Правила «{key}» в своде нет — решать нечего о чём.");
        var after = a.SkillDelivery == "unset" ? null : a.SkillDelivery;
        io.Print($"  правило   : {key}");
        io.Print($"  доставка  : {OrElse(before[0][0], "не решено")} → {(string.IsNullOrEmpty(after) ? "не решено" : after)}");
        io.Print("  ⚖️ тело правила, редакция и час правки НЕ трогаются — навыки не устареют");
        if (!a.Apply)
        {
            io.Print("\n[DRY-RUN] Не записано. Для записи — флаг --apply");
            return;
        }
        // Как у модуля sqlite3 Python: перед первым UPDATE неявно открывается транзакция
        conn.Exec("BEGIN");
        conn.Query("UPDATE rules SET skill_delivery=? WHERE rule_key=?", after, key);
        conn.Exec("COMMIT");
        io.Print("✅ ЗАПИСАНО.");
        if (after == "yes")
            io.Print("👉 Дальше ДВА хода, и первый рукой: внеси ключ в нужный пакет " + "в vnext-tools/rules-to-skills.py, затем пересобери навыки (--write).\n"
                     + "   ⚠️ Одно «да» правило до роли НЕ довозит — проверка будет проваливаться " + "«обещано и не доехало», пока пакет не назовёт ключ.");
    }

    // ───────────── создание, правка и показ ─────────────

    private static readonly Regex OwnerLockForm = new(@"\A\s*owner\b", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    /// <summary>Заперто ли правило владельцем: замок бывает и датированным, «owner-2026-07-29». Тот же вопрос у программ —
    /// rule_status.owner_locked.</summary>
    internal static bool OwnerLocked(object? lockedBy) => lockedBy is string said && OwnerLockForm.IsMatch(said);

    /// <summary>Строка правила: body, locked_by, version, basis, authorized, source_ref, expiry_kind, expiry_cond; правила нет — null.</summary>
    internal static SqliteRow? RuleRow(SqliteDb conn, string key)
    {
        var found = conn.Query("SELECT body, locked_by, version, basis, authorized, source_ref, expiry_kind, expiry_cond "
                               + "FROM rules WHERE rule_key = ?", key);
        return found.Count > 0 ? found[0] : null;
    }

    /// <summary>
    /// Строка журнала правок о только что записанном правиле: версии, прежний и новый текст с основанием. old — строка правила до
    /// правки; новое берётся из базы: журнал называет то, что легло. Зовёт и тело rules-transfer.
    /// </summary>
    internal static void LogEdit(SqliteDb conn, string actor, string key, SqliteRow? old)
    {
        static string Basis(SqliteRow r) =>
            $"основание: {PyText.Show(r[3])}\nразрешил: {PyText.Show(r[4])}\nсказано: {PyText.Show(r[5])}\nотмена: {PyText.Show(r[6])}"
            + (PyText.Truthy(r[7]) ? $" — {PyText.Show(r[7])}" : "");
        var now = RuleRow(conn, key)!;
        conn.Query("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?,?,?,?)",
            actor, old is not null ? "update_rule" : "create_rule", key,
            $"v{(old is not null ? PyText.Show(old[2]) : "0")} → v{PyText.Show(now[2])}"
            + $"\n\n--- БЫЛО ---\n{(old is not null ? PyText.Show(old[0]) : "(нет)")}"
            + $"\n\n[основание было]\n{(old is not null ? Basis(old) : "(нет)")}"
            + $"\n\n--- СТАЛО ---\n{PyText.Show(now[0])}\n\n[основание стало]\n{Basis(now)}");
    }

    private static void WriteOrShow(SqliteDb conn, BodyOutput io, Args a)
    {
        var key = a.Key!;
        var old = RuleRow(conn, key);

        if (a.Show)
        {
            if (old is null)
            {
                io.PrintErr($"ERR: правила {key} нет");
                throw new ScriptExit(1);
            }
            ShowRule(conn, io, a, old);
            return;
        }

        var body = !string.IsNullOrEmpty(a.BodyFile) ? PyText.Strip(ReadTextFile(a.BodyFile)) : a.Body;
        if (string.IsNullOrEmpty(body))
        {
            io.PrintErr("ERR: нужен --body или --body-file");
            throw new ScriptExit(1);
        }

        object? lockedBy = !string.IsNullOrEmpty(a.LockedBy) ? a.LockedBy : old is not null ? old[1] : "coord";

        // ПЯТЬ ПОЛЕЙ: новое значение ИЛИ уже стоящее в базе (порядок колонок как у скрипта)
        string?[] given = [a.Basis, a.Authorized, a.SourceRef, a.ExpiryKind, a.ExpiryCond];
        var prev = new object?[5];
        for (var i = 0; i < 5; i++) prev[i] = old?[3 + i];
        var eff = new string?[5];
        for (var i = 0; i < 5; i++)
        {
            object? pick = !string.IsNullOrEmpty(given[i]) ? given[i] : PyText.Truthy(prev[i]) ? prev[i] : "";
            var stripped = OrEmptyStrip(pick);
            eff[i] = stripped.Length > 0 ? stripped : null;
        }

        var missing = new List<(string Arg, string Human)>();
        for (var i = 0; i < BasisFields.Length; i++)
            if (string.IsNullOrEmpty(eff[i])) missing.Add((BasisFields[i].Arg, BasisFields[i].Human));
        string? badKind = null;
        if (string.IsNullOrEmpty(eff[3]))
            missing.Add(("--expiry-kind", "ПРИ КАКОМ УСЛОВИИ правило отменяется: "
                                           + string.Join(" · ", ExpiryKinds.Select(k => k.Kind).OrderBy(k => k, PyText.CodePointOrder))));
        else if (!ExpiryKinds.Any(k => k.Kind == eff[3]))
            badKind = eff[3];
        // Деталь нужна всем видам, кроме «бессрочно»
        var needDetail = eff[3] is "until_date" or "until_event" or "while_measured" && string.IsNullOrEmpty(eff[4]);
        if (missing.Count > 0 || badKind is not null || needDetail)
            RefuseWithoutBasis(io, key, eff[3], missing, badKind, needDetail);

        var fieldsChanged = false;
        if (old is not null)
            for (var i = 0; i < 5; i++)
                if (!string.Equals(OrEmptyStrip(prev[i]), eff[i] ?? "", StringComparison.Ordinal))
                {
                    fieldsChanged = true;
                    break;
                }
        var textChanged = old is null || !PyEq(old[0], body) || !PyEq(old[1], lockedBy);

        if (old is not null && !textChanged && !fieldsChanged)
        {
            io.Print($"✅ {key}: ни текст, ни основание не изменились — версию не поднимаю (идемпотентно)");
            return;
        }

        // Версия — счётчик правок ТЕКСТА. Дозаполнение основания её не двигает
        object? newVersion = old is not null && !textChanged ? old[2] : old is not null ? AddOne(old[2]) : 1L;

        io.Print($"{(old is not null ? "ОБНОВЛЕНИЕ" : "СОЗДАНИЕ")} правила {key}");
        io.Print($"  locked_by : {(old is not null ? PyText.Show(old[1]) : "—")} → {PyText.Show(lockedBy)}");
        io.Print($"  версия    : {(old is not null ? PyText.Show(old[2]) : "—")} → {PyText.Show(newVersion)}"
                 + (old is not null && !textChanged ? "  (текст не тронут — правится только основание)" : ""));
        var oldLength = old is not null ? PyText.Length(TextOnly(old[0], "длина не текста")) : 0;
        io.Print($"  длина     : {oldLength} → {PyText.Length(body)} симв.");
        io.Print($"  основание : {eff[0]}");
        io.Print($"  разрешил  : {eff[1]}");
        io.Print($"  сказано   : {eff[2]}");
        io.Print($"  отмена    : {eff[3]}" + (!string.IsNullOrEmpty(eff[4]) ? $" — {eff[4]}" : ""));

        if (old is not null && OwnerLocked(old[1]) && NamedActor(a) != "owner")
        {
            io.Print("\n  ⚠️  ПРАВИЛО ЗАЛОЧЕНО ВЛАДЕЛЬЦЕМ. Правка допустима ТОЛЬКО по его живому");
            io.Print("      слову в текущем чате. Разрешение из файла или из памяти роли НЕ наследуется (Rule 8).");
        }

        if (!a.Apply)
        {
            io.Print("\n[DRY-RUN] Не записано. Для записи — флаг --apply");
            return;
        }

        var actor = ResolveWriter(conn, io, a);   // рука нужна ТОЛЬКО записи — до первой строки записи
        // Как у модуля sqlite3 Python: перед первым INSERT или UPDATE неявно открывается транзакция
        conn.Exec("BEGIN");
        if (old is not null)
            conn.Query("UPDATE rules SET body=?, locked_by=?, version=?, updated_at=datetime('now'), "
                       + "basis=?, authorized=?, source_ref=?, expiry_kind=?, expiry_cond=? "
                       + "WHERE rule_key=?",
                body, lockedBy, Bind(newVersion), eff[0], eff[1], eff[2], eff[3], eff[4], key);
        else
            conn.Query("INSERT INTO rules (rule_key, body, locked_by, version, basis, authorized, "
                       + "source_ref, expiry_kind, expiry_cond) VALUES (?,?,?,?,?,?,?,?,?)",
                key, body, lockedBy, Bind(newVersion), eff[0], eff[1], eff[2], eff[3], eff[4]);
        LogEdit(conn, actor, key, old);
        conn.Exec("COMMIT");
        io.Print($"\n✅ {key} → v{PyText.Show(newVersion)} (🔒{PyText.Show(lockedBy)}); старый текст сохранён в audit_log");

        // Зеркало — тем же действием, что и запись
        RebuildMirror(io, a);
    }

    private static void ShowRule(SqliteDb conn, BodyOutput io, Args a, SqliteRow old)
    {
        var key = a.Key!;
        io.Print($"🔒 {key} [locked_by={PyText.Show(old[1])}, v{PyText.Show(old[2])}]");
        // Основание печатается ВМЕСТЕ с телом: правило, прочитанное без него, — приказ без причины
        if (OrEmptyStrip(old[3]).Length > 0)
        {
            io.Print($"  основание ..... {PyText.Show(old[3])}");
            io.Print($"  разрешил ...... {OrElse(old[4], "—")}");
            io.Print($"  сказано где ... {OrElse(old[5], "—")}");
            var ck = OrElse(old[6], "—");
            io.Print($"  отменяется .... {ck}" + (OrEmptyStrip(old[7]).Length > 0 ? $" — {PyText.Show(old[7])}" : ""));
        }
        else
        {
            io.Print("  🔴 ОСНОВАНИЕ НЕ ЗАПОЛНЕНО — правило старше отказа (08.08 10:44 UTC).");
            io.Print("     Задним числом не восстанавливаем: заполнится при следующем касании.");
        }
        if (RuleStatus.HasStatusField(conn))
        {
            var rows = conn.Query("SELECT status, revoked_at, revoked_by FROM rules WHERE rule_key=?", key);
            if (rows.Count == 0) throw Trace("строка правила пропала между двумя чтениями: у скрипта здесь TypeError");
            var st = rows[0];
            if (RuleStatus.IsRevokedStatus(st[0]))
                io.Print($"  статус ........ СНЯТО {OrElse(st[1], "")} · решил: {OrElse(st[2], "—")}");
        }
        var annex = AnnexPath(io, a);
        if (File.Exists(annex))
            io.Print($"  приложение .... разбор случаев, {PyText.Length(ReadTextFile(annex))} знаков:"
                     + $" set-rule.py --key {key} --annex");
        io.Print();
        io.Print(PyText.Show(old[0]));
    }

    /// <summary>refuse_without_basis: ОТКАЗ человеческими словами и выход с кодом 2. Не просьба, а отказ: просьбы не позваны ни разу.</summary>
    private static void RefuseWithoutBasis(BodyOutput io, string key, string? expiryKind,
        List<(string Arg, string Human)> missing, string? badKind, bool needDetail)
    {
        io.PrintErr($"\n⛔ ПРАВИЛО {key} НЕ СОХРАНЕНО: правило свода без объяснения — приказ без причины.");
        if (badKind is not null)
        {
            io.PrintErr($"\n  Вид условия отмены «{badKind}» не из списка. Допустимые:");
            foreach (var (kind, why) in ExpiryKinds)
                io.PrintErr($"    --expiry-kind {Width(kind, 14)} {why}");
        }
        if (needDetail)
        {
            io.PrintErr($"\n  Для вида «{expiryKind}» нужна ДЕТАЛЬ: --expiry-cond «...»");
            io.PrintErr("    until_date .... дата · until_event .... наблюдаемое событие ·" + " while_measured .. число и чем мерено");
        }
        if (missing.Count > 0)
        {
            io.PrintErr("\n  Не хватает:");
            foreach (var (arg, human) in missing)
                io.PrintErr($"    {Width(arg, 18)} {human}");
            io.PrintErr("\n  ⚠️ Задним числом по памяти не восстанавливай: основание, вспомненное" + " спустя время,\n     выглядит доказательством, не будучи им. Если основания нет —"
                        + " его и напиши\n     («основания нет, заведено на глаз»): это честный факт," + " и он тоже читается.");
        }
        throw new ScriptExit(2);
    }

    // ───────────── --revoke ─────────────

    /// <summary>REVOKE_AT_FORM.match(час): ^\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})? UTC$ — цифры любые десятичные Unicode, «$» стоит и перед последним «\n».</summary>
    private static bool RevokeAtFormMatches(string s)
    {
        var i = 0;
        bool Digits(int n)
        {
            for (var k = 0; k < n; k++)
            {
                if (i >= s.Length) return false;
                var cp = PyText.CodePointAt(s, i, out var width);
                if (PyText.DecimalValue(cp) < 0) return false;
                i += width;
            }
            return true;
        }
        bool Literal(string text)
        {
            if (!s.AsSpan(i).StartsWith(text, StringComparison.Ordinal)) return false;
            i += text.Length;
            return true;
        }
        if (!(Digits(4) && Literal("-") && Digits(2) && Literal("-") && Digits(2) && Literal(" ") && Digits(2) && Literal(":") && Digits(2)))
            return false;
        // необязательная группа секунд: если двоеточие есть, секунды обязаны быть (без группы дальше стоит пробел, а не «:»)
        if (i < s.Length && s[i] == ':' && !(Literal(":") && Digits(2))) return false;
        if (!Literal(" UTC")) return false;
        return i == s.Length || (i == s.Length - 1 && s[i] == '\n');
    }

    private static string RevokeMark(string at, string by, string src, string reason)
    {
        var head = $"⛔ ОТОЗВАНО {at} · решил: {by}" + (src.Length > 0 ? $" · сказано: {src}" : "");
        return $"{head}\nПРИЧИНА: {reason}\n" + "Текст ниже оставлен как след прежнего решения, а НЕ как приказ — не исполнять.";
    }

    /// <summary>field_and_text: (снято по полю, снято по тексту) — оба ответа общим признаком контура; поле считается первым.</summary>
    private static (bool ByField, bool ByText) FieldAndText(object? body, object? status)
    {
        var byField = RuleStatus.RevokedOf(body, status, true);
        return (byField, RuleStatus.IsRevokedBodyValue(body));
    }

    private static void RevokeRule(SqliteDb conn, BodyOutput io, Args a)
    {
        var key = a.Key!;
        var mixed = new List<string>();
        if (!string.IsNullOrEmpty(a.Body)) mixed.Add("--body");
        if (!string.IsNullOrEmpty(a.BodyFile)) mixed.Add("--body-file");
        if (a.Show) mixed.Add("--show");
        if (a.Annex) mixed.Add("--annex");
        if (!string.IsNullOrEmpty(a.SkillDelivery)) mixed.Add("--skill-delivery");
        if (!string.IsNullOrEmpty(a.LockedBy)) mixed.Add("--locked-by");
        if (mixed.Count > 0)
        {
            io.PrintErr($"⛔ --revoke не сочетается с {string.Join(" ", mixed)}: снятие меняет только статус и"
                        + " пометку в начале текста. Правка текста — отдельным вызовом.");
            throw new ScriptExit(2);
        }
        if (!RuleStatus.HasStatusField(conn))
        {
            var mig = $"{a.ScriptDirPosix}/migrations/{StatusMigration}";
            throw Die(io, "⛔ В этой базе нет поля статуса правила — снятие было бы только прозой, а её\n"
                          + $"   поле не видит. Накати шаг схемы: python {mig}");
        }
        var rows = conn.Query("SELECT body, locked_by, version, status, revoked_at, revoked_by "
                              + "FROM rules WHERE rule_key=?", key);
        if (rows.Count == 0)
        {
            io.PrintErr($"ERR: правила {key} нет — снимать нечего");
            throw new ScriptExit(1);
        }
        var row = rows[0];
        var body = row[0];
        var lockedBy = row[1];
        var version = row[2];
        var status = row[3];
        if (RuleStatus.IsRevokedStatus(status))
        {
            io.Print($"✅ {key}: уже снято ({OrElse(row[4], "час не записан")}, решил: {OrElse(row[5], "—")})"
                     + " — ничего не меняю");
            return;
        }

        var reason = PyText.Strip(a.Reason ?? "");
        var by = PyText.Strip(a.RevokedBy ?? "");
        var at = PyText.Strip(a.RevokedAt ?? "");
        if (at.Length == 0) at = NowHour();   // «сейчас» берётся только когда час не назван
        var missing = new List<string>();
        if (reason.Length == 0) missing.Add("--reason      почему снято");
        if (by.Length == 0) missing.Add("--revoked-by  кто решил снять (owner · coord · имя роли)");
        var formOk = RevokeAtFormMatches(at);
        if (missing.Count > 0 || !formOk)
        {
            io.PrintErr($"\n⛔ ПРАВИЛО {key} НЕ СНЯТО: снятие без обстоятельств через месяц"
                        + " неотличимо от потери.");
            foreach (var m in missing) io.PrintErr($"    {m}");
            if (!formOk) io.PrintErr($"    --revoked-at  «{at}» — нужна форма «ГГГГ-ММ-ДД ЧЧ:ММ UTC»");
            throw new ScriptExit(2);
        }
        var src = PyText.Strip(a.SourceRef ?? "");
        var storedReason = reason + (src.Length > 0 ? $" · сказано: {src}" : "");

        // Текст уже несёт пометку, а поле — нет: второй пометки не ставим, сводим поле с текстом.
        var alreadyMarked = RuleStatus.IsRevokedBodyValue(body);
        object? newBody;
        if (alreadyMarked) newBody = body;
        else newBody = RevokeMark(at, by, src, reason) + "\n\n" + TextOnly(body, "к значению нельзя приписать текст");
        object? newVersion = alreadyMarked ? version : AddOne(version);

        var (byField, byText) = FieldAndText(newBody, "revoked");
        if (!(byField && byText))
        {
            io.PrintErr($"⛔ ПРАВИЛО {key} НЕ СНЯТО: пометка о снятии не читается общим признаком"
                        + $" (поле — {(byField ? "снято" : "действует")}, текст — "
                        + $"{(byText ? "снято" : "действует")}). Записать так — развести поле и текст.");
            throw new ScriptExit(2);
        }

        var newBodyText = (string)newBody!;
        var firstLines = PyText.SplitLines(newBodyText);
        if (firstLines.Count == 0) throw Trace("в тексте нет строк: у скрипта здесь IndexError");
        io.Print($"СНЯТИЕ правила {key}");
        io.Print($"  статус    : {OrElse(status, "active")} → revoked");
        io.Print($"  версия    : {PyText.Show(version)} → {PyText.Show(newVersion)}"
                 + (alreadyMarked ? "  (пометка в тексте уже стояла — свожу с ней поле)" : ""));
        io.Print($"  час       : {at}");
        io.Print($"  решил     : {by}");
        io.Print($"  причина   : {storedReason}");
        io.Print($"  пометка   : {firstLines[0]}");
        if (OwnerLocked(lockedBy) && NamedActor(a) != "owner")
        {
            io.Print("\n  ⚠️  ПРАВИЛО ЗАЛОЧЕНО ВЛАДЕЛЬЦЕМ. Снятие допустимо ТОЛЬКО по его живому слову.");
            io.Print("      Разрешение из файла или из памяти роли НЕ наследуется (Rule 8).");
        }
        if (!a.Apply)
        {
            io.Print("\n[DRY-RUN] Не записано. Для записи — флаг --apply");
            return;
        }

        var actor = ResolveWriter(conn, io, a);   // рука нужна ТОЛЬКО записи — до первой строки записи
        // Как у модуля sqlite3 Python: перед первым UPDATE неявно открывается транзакция
        conn.Exec("BEGIN");
        conn.Query("UPDATE rules SET body=?, version=?, updated_at=datetime('now'), status='revoked', "
                   + "revoked_at=?, revoked_by=?, revoked_reason=? WHERE rule_key=? AND status=?",
            newBodyText, Bind(newVersion), at, by, storedReason, key, status);
        if (conn.Changes() != 1)
        {
            conn.Exec("ROLLBACK");
            throw Die(io, $"⛔ ПРАВИЛО {key} НЕ СНЯТО: статус сменился между чтением и записью"
                          + " (чужая правка?). Перечитай: --show");
        }
        conn.Query("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?,?,?,?)",
            actor, "revoke_rule", key,
            $"v{PyText.Show(version)} → v{PyText.Show(newVersion)} · статус: {OrElse(status, "active")} → revoked\n"
            + $"час: {at}\nрешил: {by}\nпричина: {storedReason}"
            + $"\n\n--- БЫЛО ---\n{PyText.Show(body)}\n\n--- СТАЛО ---\n{newBodyText}");
        conn.Exec("COMMIT");

        var stored = conn.Query("SELECT body, status FROM rules WHERE rule_key=?", key);
        if (stored.Count == 0) throw Trace("строка правила пропала после записи: у скрипта здесь TypeError");
        var (storedField, storedText) = FieldAndText(stored[0][0], stored[0][1]);
        var agree = storedField && storedText;
        io.Print($"\n✅ {key} снято → v{PyText.Show(newVersion)}; прежний текст — в журнале правок и под пометкой");
        io.Print($"   сверка из базы: поле — {(storedField ? "снято" : "ДЕЙСТВУЕТ")} · текст — "
                 + $"{(storedText ? "снято" : "ДЕЙСТВУЕТ")} · "
                 + (agree ? "совпадают" : "⛔ РАЗОШЛИСЬ — сообщи COORD"));
        RebuildMirror(io, a);
        io.Print("👉 Если правило доставлялось в навыки ролей — пересобери их: rules-to-skills.py --write");
        if (!agree) throw new ScriptExit(4);
    }

    // ───────────── зеркало ─────────────

    /// <summary>
    /// rebuild_mirror: пересобирает зеркало правил после записи в ЖИВУЮ базу. Запись в базе уже состоялась и не откатывается.
    /// Чья база живая — посчитал клиент; отказ этого расчёта (live_db_error) печатается здесь, где скрипт его считает.
    /// </summary>
    private static void RebuildMirror(BodyOutput io, Args a)
    {
        if (a.LiveDbError is not null) throw Die(io, a.LiveDbError);
        if (a.DbIsLive != true)
        {
            io.Print($"🪞 зеркало НЕ пересобрано — БАЗА НЕ ЖИВАЯ: {a.Db}");
            io.Print($"   живая: {a.LiveDb}. Производное живого репо не собирают из песочницы.");
            return;
        }
        var gen = a.Generator;
        if (!File.Exists(gen) && !Directory.Exists(gen))
        {
            io.PrintErr($"⚠️ зеркало НЕ пересобрано: не найден {gen}");
            return;
        }
        var (stdout, stderr, code) = RunGenerator(io, a.Python, gen, a.Db);
        if (code == 0)
        {
            var tail = PyText.SplitLines(stdout ?? "").Where(l => PyText.Strip(l).Length > 0).ToList();
            io.Print("🪞 " + (tail.Count > 0 ? PyText.Strip(tail[^1]) : "зеркало пересобрано"));
        }
        else
        {
            io.PrintErr($"⚠️ ЗЕРКАЛО НЕ ПЕРЕСОБРАНО (код {code}). Правило в БД ЗАПИСАНО.");
            io.PrintErr((stdout ?? "") + (stderr ?? ""));
            io.PrintErr($"   позови руками: python {gen} --apply");
        }
    }

    /// <summary>
    /// subprocess.run([python, генератор, "--db", база, "--apply"], capture_output=True, text=True, encoding="utf-8"):
    /// аргументы списком, среда и каталог унаследованы, оба потока читаются одновременно, универсальные переводы строк.
    /// Замены испорченных байтов НЕТ: поток, не читающийся как UTF-8, у Python становится None целиком, а его трассировку
    /// печатает сам поток чтения; тело на месте каждой такой трассировки печатает ровно одну строку в поток ошибок.
    /// </summary>
    private static (string? Stdout, string? Stderr, long Code) RunGenerator(BodyOutput io, string python, string generator, string db)
    {
        foreach (var arg in new[] { python, generator, db })
            if (arg.Contains('\0'))
                throw Trace("в аргументе запуска генератора есть нулевой знак: у скрипта здесь ValueError");
        var start = new ProcessStartInfo
        {
            FileName = python,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
        };
        start.ArgumentList.Add(generator);
        start.ArgumentList.Add("--db");
        start.ArgumentList.Add(db);
        start.ArgumentList.Add("--apply");
        using var process = Process.Start(start) ?? throw Trace("генератор зеркала не запустился");
        var outTask = Task.Run(() => ReadAll(process.StandardOutput.BaseStream));
        var errTask = Task.Run(() => ReadAll(process.StandardError.BaseStream));
        process.WaitForExit();
        var outBytes = outTask.GetAwaiter().GetResult();
        var errBytes = errTask.GetAwaiter().GetResult();
        // Python на Windows отдаёт код выхода как целое без знака
        long code = OperatingSystem.IsWindows() ? (uint)process.ExitCode : process.ExitCode;
        var stdout = DecodeStream(outBytes);
        var stderr = DecodeStream(errBytes);
        if (stdout is null) io.PrintErr("тело set-rule: вывод генератора зеркала не читается как UTF-8 (поток вывода)");
        if (stderr is null) io.PrintErr("тело set-rule: вывод генератора зеркала не читается как UTF-8 (поток ошибок)");
        return (stdout, stderr, code);
    }

    // Строгий UTF-8 с универсальными переводами строк; нечитаемое — null целиком
    private static string? DecodeStream(byte[] bytes)
    {
        try
        {
            return SqliteNative.StrictUtf8.GetString(bytes).Replace("\r\n", "\n").Replace('\r', '\n');
        }
        catch (DecoderFallbackException)
        {
            return null;
        }
    }

    private static byte[] ReadAll(Stream stream)
    {
        using var memory = new MemoryStream();
        stream.CopyTo(memory);
        return memory.ToArray();
    }
}
