using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «role-rights»: перенос с Python (scripts/role-rights.py) — права роли полями: выдать (grant), потратить разовое
/// (spend), отозвать (revoke), исправить свидетельство (amend), показать (list) и пометка координатора контура в таблице
/// ролей (coordinator). Порядок вычислений и печати — как у скрипта; тексты — дословно.
/// Там, где скрипт падал трассировкой Python (номер шире 64 бит, нет таблицы или представления, файл не база, негодное
/// значение поля), тело отвечает одной строкой причины в поток ошибок и кодом 70 (исключение уходит в Bodies.Run);
/// незавершённая запись при этом откатывается закрытием соединения, как у скрипта.
/// Разбор командной строки и путь базы по умолчанию считает тонкий клиент и присылает готовыми.
/// </summary>
internal static class RoleRightsBody
{
    private static readonly string[] Commands = ["grant", "spend", "revoke", "amend", "list", "coordinator"];

    /// <summary>sqlite3.connect(db, timeout=10) у скрипта: занятую базу ждёт 10 секунд, а не 5, как прочие тела.</summary>
    private const int BusyTimeoutMs = 10000;

    private static readonly string Rule = new('=', 78);

    // Чего не хватает праву, по порядку словаря MISSING у скрипта: ключ, имя флага, слова подсказки.
    // ⚰️ В подсказке «когда» у скрипта стоял образцом час «2026-08-08 15:56 UTC» — такого часа НЕ БЫЛО (перемерено
    // пятью руками 2026-08-30 по записям разговоров). Образец с настоящим часом опаснее выдуманного: роль копирует то,
    // что читает. Поэтому часа в подсказке нет вовсе.
    private static readonly (string Key, string Words)[] Missing =
    [
        ("authorized_by", "КТО разрешил (owner · coord · имя роли)"),
        ("granted_at", "КОГДА сказано (ГГГГ-ММ-ДД ЧЧ:ММ UTC; не владелец — довольно дня) — час бери ИЗ ЗАПИСИ РАЗГОВОРА, не из памяти о нём"),
        ("source_ref", "ГДЕ сказано (чат <РОЛЬ>, «слова владельца дословно» · не владелец — записка #N)"),
    ];

    private const string CoordinatorDisclaimer =
        "⚠️ Слова владельца и их час сверяет с записью чата программа role-rights.py, а не служба; не сверила программа — пометка стоит в самом слове. "
        + "Про это ли назначение слово, инструмент НЕ проверяет: это дело того, кто назначает.";

    // ───────────── запрос ─────────────

    private sealed record Args(
        string Cmd, string Db,
        string? Role, string? Right, string? Scope, string? Kind, string? AuthorizedBy, string? GrantedAt, string? SourceRef,
        string? DeclaredBy, string? Note, bool Force,
        BigInteger? Id, string? On, string? By, string? Why, bool Foreign, string? RevokedWhy, string? NoteAppend,
        bool All, string? SetRole, string? Actor, string? Word, bool Apply);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var a = new Args(
            Req(r, "cmd"), Req(r, "db"),
            Opt(r, "role"), Opt(r, "right"), Opt(r, "scope"), Opt(r, "kind"), Opt(r, "authorized_by"), Opt(r, "granted_at"),
            Opt(r, "source_ref"), Opt(r, "declared_by"), Opt(r, "note"), Flag(r, "force"),
            OptInteger(r, "id"), Opt(r, "on"), Opt(r, "by"), Opt(r, "why"), Flag(r, "foreign"), Opt(r, "revoked_why"),
            Opt(r, "note_append"),
            Flag(r, "all"), Opt(r, "set_role"), Opt(r, "actor"), Opt(r, "word"), Flag(r, "apply"));
        // Перечни и обязательные аргументы разборщик скрипта проверяет ещё до main: тонкий клиент иного прислать не может,
        // а без проверки тело записало бы в базу любое слово или упало бы на пустом месте
        RequireChoice("cmd", a.Cmd, Commands);
        switch (a.Cmd)
        {
            case "grant":
                RequireGiven("role", a.Role);
                RequireGiven("right", a.Right);
                RequireGiven("kind", a.Kind);
                RequireChoice("kind", a.Kind, "standing", "once");
                RequireGiven("declared_by", a.DeclaredBy);
                RequireChoice("declared_by", a.DeclaredBy, "field", "backfill");
                break;
            case "spend":
            case "revoke":
            case "amend":
                if (a.Id is null) throw new BodyRequestException($"команде «{a.Cmd}» нужен ключ «id» (целое число)");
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

    /// <summary>Флаг подкоманды: true или false; null — флага у этой подкоманды нет (значит «не дан»).</summary>
    private static bool Flag(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.True or JsonValueKind.False or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (true, false или null)");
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

    /// <summary>Целое — базе: у Python шире 64 бит это OverflowError при передаче параметра.</summary>
    private static long ToDbInt(BigInteger n) =>
        n >= long.MinValue && n <= long.MaxValue
            ? (long)n
            : throw Trace("целое не помещается в 64 бита: у скрипта здесь OverflowError при передаче базе");

    /// <summary>Номер права так, как его печатает f-строка: целое Python любого размера.</summary>
    private static string Number(BigInteger n) => n.ToString(CultureInfo.InvariantCulture);

    /// <summary>Истинность по Python, включая bytes (пустые — ложь).</summary>
    private static bool Truthy(object? value) => value is byte[] bytes ? bytes.Length > 0 : PyText.Truthy(value);

    /// <summary>Как f-строка печатает значение поля; bytes — в виде b'…', как repr у Python.</summary>
    private static string ShowValue(object? value) => value is byte[] bytes ? BytesRepr(bytes) : PyText.Show(value);

    /// <summary>«значение or '—'» у скрипта.</summary>
    private static string OrDash(object? value) => Truthy(value) ? ShowValue(value) : "—";

    /// <summary>«значение or '(пусто)'» у скрипта.</summary>
    private static string OrEmpty(object? value) => Truthy(value) ? ShowValue(value) : "(пусто)";

    /// <summary>Равенство «строка из базы == строка аргумента» по Python: значение другого вида строке не равно.</summary>
    private static bool SameText(object? value, string text) => value is string s && string.Equals(s, text, StringComparison.Ordinal);

    /// <summary>Только текст: значение из базы, у которого скрипт зовёт метод строки; иначе у Python AttributeError или TypeError.</summary>
    private static string TextOnly(object? value, string what) => value as string ?? throw Trace($"{what}: у скрипта здесь AttributeError");

    /// <summary>repr(bytes) у Python: кавычка одинарная, если внутри нет одинарной при отсутствии двойной; экраны \\ \t \n \r \xhh.</summary>
    private static string BytesRepr(byte[] bytes)
    {
        var quote = Array.IndexOf(bytes, (byte)'\'') >= 0 && Array.IndexOf(bytes, (byte)'"') < 0 ? '"' : '\'';
        var sb = new StringBuilder("b").Append(quote);
        foreach (var b in bytes)
        {
            if (b == quote || b == '\\') sb.Append('\\').Append((char)b);
            else if (b == '\t') sb.Append("\\t");
            else if (b == '\n') sb.Append("\\n");
            else if (b == '\r') sb.Append("\\r");
            else if (b < 0x20 || b >= 0x7f) sb.Append("\\x").Append(b.ToString("x2", CultureInfo.InvariantCulture));
            else sb.Append((char)b);
        }
        return sb.Append(quote).ToString();
    }

    /// <summary>Срез [:16] и печать результата: текст — 16 знаков Unicode, bytes — 16 байт; иному у Python срез — TypeError.</summary>
    private static string Head16(object? value, string what) => value switch
    {
        string s => PyText.Head(s, 16),
        byte[] bytes => BytesRepr(bytes[..Math.Min(16, bytes.Length)]),
        _ => throw Trace($"{what}: срез от значения без среза — у скрипта здесь TypeError"),
    };

    /// <summary>f"{значение:&lt;N}": и текст, и число прижаты влево; прочее у Python — TypeError формата.</summary>
    private static string LeftWidth(object? value, int width)
    {
        var text = value switch
        {
            string s => s,
            long l => l.ToString(CultureInfo.InvariantCulture),
            _ => throw Trace("формат с шириной к значению без такого формата: у скрипта здесь TypeError"),
        };
        return text + new string(' ', Math.Max(0, width - PyText.Length(text)));
    }

    /// <summary>bytes.strip(): срезать по краям пробельные знаки ASCII (пробел, \t, \n, \r, \v, \f).</summary>
    private static byte[] StripAscii(byte[] bytes)
    {
        static bool IsSpace(byte b) => b is (byte)' ' or (byte)'\t' or (byte)'\n' or (byte)'\r' or 0x0b or 0x0c;
        var start = 0;
        var end = bytes.Length;
        while (start < end && IsSpace(bytes[start])) start++;
        while (end > start && IsSpace(bytes[end - 1])) end--;
        return bytes[start..end];
    }

    /// <summary>strftime('%Y-%m-%d %H:%M','now') — час от самой базы, как у скрипта.</summary>
    private static string Now(CardsConn conn) =>
        PyText.Show(conn.One("SELECT strftime('%Y-%m-%d %H:%M', 'now')")![0]);

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        var a = Parse(request);
        try
        {
            return a.Cmd switch
            {
                "grant" => Grant(io, a),
                "spend" => Spend(io, a),
                "revoke" => Revoke(io, a),
                "amend" => Amend(io, a),
                "list" => List(io, a),
                _ => Coordinator(io, a),
            };
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>
    /// connect(db) у скрипта: «Path(db).exists()» — иначе отказ «⛔ базы нет» (путь — как дан), затем
    /// sqlite3.connect(db, timeout=10): строка как есть, флаги чтения, записи и создания (создавать нечего — файл есть).
    /// Пустой путь у Python — «.», он существует, и библиотека открывает временную базу; здесь так же.
    /// </summary>
    private static CardsConn Connect(BodyOutput io, string db, bool writes)
    {
        var exists = db.Length == 0 || (!db.Contains('\0') && (File.Exists(db) || Directory.Exists(db) || SqliteDb.MovedAway(db)));
        if (!exists) throw CardsCommon.Die(io, $"⛔ базы нет: {db}");
        var opened = SqliteDb.CreateNew(db);
        try
        {
            // срок ожидания — вызовом библиотеки, а не PRAGMA: PRAGMA прочла бы файл, а скрипт до первого запроса его не читает
            var rc = SqliteNative.sqlite3_busy_timeout(opened.Handle, BusyTimeoutMs);
            if (rc != 0) throw new SqliteException(rc, "срок ожидания занятой базы не установлен");
            // Во всех соединениях, которыми тело пишет, — функция, по которой триггеры узнают запись службы
            if (writes) opened.RegisterWritesOnlyFunction();
        }
        catch
        {
            opened.Dispose();
            throw;
        }
        return new CardsConn(opened, io, dry: false);
    }

    /// <summary>coordinator_state_words: что нашёл поиск координатора — словами (никто · один · несколько · не прочитать).</summary>
    private static string CoordinatorStateWords(SetRuleBody.Coordinator lookup)
    {
        // Три разных беды названы РАЗНЫМИ словами: «никто не помечен», «помечено несколько» и «таблицу ролей не
        // прочитать» читаются по-разному
        if (!string.IsNullOrEmpty(lookup.Error)) return $"таблицу ролей прочитать не удалось ({lookup.Error})";
        if (lookup.Found.Count == 0) return "ни у одной живой роли в причине нет слова «координатор»";
        if (lookup.Found.Count == 1) return $"координатор — {lookup.Found[0]}";
        return "слово «координатор» стоит у нескольких живых ролей: " + string.Join(", ", lookup.Found);
    }

    // ───────────── grant ─────────────

    /// <summary>
    /// Выдать право. ⛔ Отказ, а не ворчание: право без «кто разрешил · когда · где сказано» не сохраняется вовсе —
    /// необязательное поле у контура умирало четыре раза подряд. Отказ по полям — раньше взгляда на базу.
    /// </summary>
    private static int Grant(BodyOutput io, Args a)
    {
        var given = new Dictionary<string, string?>
        {
            ["authorized_by"] = a.AuthorizedBy, ["granted_at"] = a.GrantedAt, ["source_ref"] = a.SourceRef,
        };
        var miss = Missing.Where(m => string.IsNullOrEmpty(given[m.Key]))
            .Select(m => $"  --{m.Key.Replace('_', '-')}    {m.Words}").ToList();
        if (miss.Count > 0)
        {
            io.Print($"⛔ ПРАВО «{a.Right}» НЕ ЗАПИСАНО: право без источника — это слух.\n");
            io.Print("  Не хватает:");
            io.Print(string.Join("\n", miss));
            io.Print("\n  ⚠️ Задним числом по памяти НЕ восстанавливай: источник, вспомненный спустя");
            io.Print("     время, выглядит доказательством, не будучи им. Не помнишь — так и напиши");
            io.Print("     («source_ref: источник неизвестен»): это честный факт, и он тоже читается.");
            io.Print("     Право дал владелец, а слов его нет — ещё и --word-hour-reason: почему их нет.");
            return 2;
        }
        using var conn = Connect(io, a.Db, writes: true);
        var role = PyText.Upper(a.Role!);
        var scopeNamed = !string.IsNullOrEmpty(a.Scope);
        var dup = conn.One("SELECT id, kind FROM role_rights_live WHERE role=? AND right_key=? "
                           + "AND COALESCE(scope,'') = COALESCE(?,'')", role, a.Right, a.Scope);
        if (dup is not null && !a.Force)
        {
            io.Print($"⚠️ У роли {role} УЖЕ ЕСТЬ живое право «{a.Right}»"
                     + $"{(scopeNamed ? " в области " + a.Scope : "")} — запись #{ShowValue(dup[0])} ({ShowValue(dup[1])}).");
            io.Print("   Второе такое же право не усилит первое, а раздвоит ответ на вопрос «а можно ли».");
            io.Print("   Если это НОВОЕ слово владельца поверх старого — повтори с --force.");
            return 1;
        }
        conn.Execute("INSERT INTO role_rights (role, right_key, scope, kind, authorized_by, granted_at, "
                     + "source_ref, declared_by, note) VALUES (?,?,?,?,?,?,?,?,?)",
            role, a.Right, a.Scope, a.Kind, a.AuthorizedBy, a.GrantedAt, a.SourceRef, a.DeclaredBy, a.Note);
        conn.Commit();
        io.Print($"✅ {role} · {a.Right}"
                 + $"{(scopeNamed ? " · область " + a.Scope : " · область НЕ НАЗВАНА")} · "
                 + $"{(a.Kind == "standing" ? "СТОЯЧЕЕ" : "РАЗОВОЕ")} · разрешил {a.AuthorizedBy} "
                 + $"{a.GrantedAt}");
        if (!scopeNamed)
            io.Print("   ⚠️ Область не названа. Право без области расползается — сегодня этот класс "
                     + "поймали трижды на разных правилах.");
        return 0;
    }

    // ───────────── spend ─────────────

    /// <summary>Потратить РАЗОВОЕ право: разовое разрешение без следа расхода — это стоячее, которым пользуются, пока не постесняются.</summary>
    private static int Spend(BodyOutput io, Args a)
    {
        using var conn = Connect(io, a.Db, writes: true);
        var id = a.Id!.Value;
        var row = conn.One("SELECT id, kind, spent_at FROM role_rights WHERE id=?", ToDbInt(id));
        if (row is null) throw CardsCommon.Die(io, $"⛔ права #{Number(id)} нет");
        if (!SameText(row[1], "once"))
            throw CardsCommon.Die(io, $"⛔ право #{Number(id)} СТОЯЧЕЕ — его нельзя потратить. Тратятся только разовые.");
        if (Truthy(row[2]))
            throw CardsCommon.Die(io, $"⛔ право #{Number(id)} УЖЕ потрачено {ShowValue(row[2])} — второй раз им пользоваться нельзя.");
        conn.Execute("UPDATE role_rights SET spent_at = datetime('now'), "
                     + "note = COALESCE(note || ' | ', '') || ? WHERE id=?", a.On ?? "", ToDbInt(id));
        conn.Commit();
        io.Print($"✅ право #{Number(id)} ПОТРАЧЕНО. Больше оно не действует — и это видно запросом, "
                 + "а не по памяти.");
        return 0;
    }

    // ───────────── revoke ─────────────

    /// <summary>
    /// Отозвать право — только роль-владелец записи либо координатор контура ЯВНО (--foreign).
    /// ⚡ Граница заведена 2026-09-13: до неё отозвать чужое право могла любая роль, назвав чужой номер. --by обязателен
    /// той же фразой отказа, что у amend. ⚡ Координатор — ИЗ ДАННЫХ (2026-10-05, карточка #677): тот, кого называет
    /// таблица ролей; не определён (никто или несколько) — чужое право не отзывается вовсе.
    /// </summary>
    private static int Revoke(BodyOutput io, Args a)
    {
        if (string.IsNullOrEmpty(a.Why))
            throw CardsCommon.Die(io, "⛔ отзыв без причины — это пропажа. Нужен --why: отозванное право спрашивают "
                                      + "именно тогда, когда что-то пошло не так.");
        if (string.IsNullOrEmpty(a.By))
            throw CardsCommon.Die(io, "⛔ нужен --by: кто правит. Правка без руки неотличима от того, что запись "
                                      + "всегда была такой.");
        using var conn = Connect(io, a.Db, writes: true);
        var id = a.Id!.Value;
        var row = conn.One("SELECT role, revoked_at FROM role_rights WHERE id=?", ToDbInt(id));
        if (row is null) throw CardsCommon.Die(io, $"⛔ права #{Number(id)} нет. Ничего не изменено.");
        var ownerRole = ShowValue(row[0]);
        var by = PyText.Upper(a.By);
        // ⛔ Отзывать вправе роль-владелец записи («ALL» включительно) либо координатор контура ЯВНО (--foreign).
        // Владелец отзывает своё без вопросов; координатор — чужое, но только назвав это явно: молчаливое право гасить
        // что угодно — ровно та дыра, которую находка AIA и назвала.
        if (PyText.Upper(TextOnly(row[0], "владелец права не текст")) != by)
        {
            var coordinator = SetRuleBody.FindCoordinator(conn.Db);
            if (coordinator.Name is null)
                throw CardsCommon.Die(io, $"⛔ ОТКАЗ: право #{Number(id)} принадлежит роли {ownerRole}, а отозвать "
                                          + $"просит {by}. Координатор контура не определён: "
                                          + $"{CoordinatorStateWords(coordinator)}. Пока он не определён, чужое "
                                          + "право не отзывается вовсе — его отзывает только роль-владелец записи. "
                                          + "Посмотреть пометку: подкоманда coordinator без флагов.");
            if (by != coordinator.Name)
                throw CardsCommon.Die(io, $"⛔ ОТКАЗ: право #{Number(id)} принадлежит роли {ownerRole}, а отозвать "
                                          + $"просит {by}. Отзывать вправе роль-владелец записи либо координатор "
                                          + $"контура ({coordinator.Name}) ЯВНО (--foreign). Чужое право не гасят молча.");
            if (!a.Foreign)
                throw CardsCommon.Die(io, $"⛔ ОТКАЗ: право #{Number(id)} принадлежит роли {ownerRole}, не координатору. "
                                          + "Координатор отзывает ЧУЖОЕ право только ЯВНО — с флагом --foreign. "
                                          + "Без него отзыв неотличим от ошибки в --id.");
        }
        conn.Execute("UPDATE role_rights SET revoked_at = datetime('now'), revoked_why = ?, "
                     + "revoked_by = ? WHERE id=? AND revoked_at IS NULL", a.Why, by, ToDbInt(id));
        var changed = conn.RowCount;
        conn.Commit();
        io.Print(changed != 0
            ? $"✅ право #{Number(id)} отозвано ролью {by}"
            : $"⚠️ право #{Number(id)} не найдено или уже отозвано");
        return changed != 0 ? 0 : 1;
    }

    // ───────────── coordinator ─────────────

    /// <summary>План назначения: прежний текст причины роли, итог поиска ДО правки, прочие помеченные роли с их текстами
    /// и признак «роль уже единственный координатор» (тогда менять нечего).</summary>
    private sealed record Plan(object? OldReason, SetRuleBody.Coordinator Lookup, List<(string Name, object? Reason)> Others, bool Already);

    /// <summary>
    /// plan_coordinator: что изменится при назначении роли координатором — БЕЗ записи. → (слова отказа или null, план).
    /// Отказ базы (SqliteException) отсюда уходит наверх: вызывающий называет его своими словами.
    /// </summary>
    private static (string? Problem, Plan? Plan) PlanCoordinator(CardsConn conn, string role)
    {
        var current = conn.One("SELECT lifecycle, lifecycle_reason FROM roles WHERE role = ?", role);
        if (current is null)
            return (MissingRoleWords(conn, role), null);
        var lifecycle = current[0];
        if (!SameText(lifecycle, "alive"))
            return ($"роль {role} не живая (состояние: {ShowValue(lifecycle)}) — координатором может быть "
                    + "только живая роль: поиск закрытых и спящих ролей не смотрит.", null);
        var lookup = SetRuleBody.FindCoordinator(conn.Db);
        if (!string.IsNullOrEmpty(lookup.Error)) return (CoordinatorStateWords(lookup), null);
        var others = new List<(string, object?)>();
        foreach (var name in lookup.Found)
        {
            if (name == role) continue;
            // у скрипта «.fetchone()[0]»: строки нет (имя найдено в другом регистре) — TypeError
            var reason = conn.One("SELECT lifecycle_reason FROM roles WHERE role = ?", name)
                         ?? throw Trace($"роли {name} нет под этим именем: у скрипта здесь TypeError");
            others.Add((name, reason[0]));
        }
        var already = lookup.Found.Count == 1 && lookup.Found[0] == role;
        return (null, new Plan(current[1], lookup, others, already));
    }

    /// <summary>Отказ «роли нет в таблице ролей» с перечнем живых ролей.</summary>
    private static string MissingRoleWords(CardsConn conn, string role)
    {
        var alive = conn.Db.Query("SELECT role FROM roles WHERE lifecycle = 'alive' ORDER BY role")
            .Select(r => r[0] as string ?? throw Trace("имя живой роли не текст: у скрипта здесь TypeError")).ToList();
        var list = alive.Count > 0 ? string.Join(", ", alive) : "";
        return $"роли {role} в таблице ролей нет — пометку ставить некому. "
               + $"Живые роли: {(list.Length > 0 ? list : "нет ни одной")}.";
    }

    /// <summary>Текст пометки, которую получает назначенная роль. Прежний текст причины остаётся ПОСЛЕ неё.</summary>
    private static string CoordinatorMarkText(string hour, string actor) => $"координатор контура (назначен {hour} UTC рукой {actor})";

    // 🪤 ЛОВУШКА КОРНЯ. Текст, которым заменяется снятая пометка, НЕ ДОЛЖЕН содержать корень «координатор»: поиск идёт по
    // подстроке без учёта регистра, и «бывший координатор» пометку НЕ снимает — прежняя роль осталась бы найденной, и
    // координаторов вышло бы двое.
    private static string FormerMarkText(string hour) => $"прежняя ведущая роль контура; пометка снята {hour} UTC";

    /// <summary>coordinator_texts: новые тексты причин — (текст назначенной роли, текст снятой пометки).</summary>
    private static (string NewReason, string FormerReason) CoordinatorTexts(Plan plan, string hour, string actor)
    {
        var mark = CoordinatorMarkText(hour, actor);
        var newReason = mark;
        if (Truthy(plan.OldReason))
            newReason = $"{mark}; {ShowValue(plan.OldReason)}";
        return (newReason, FormerMarkText(hour));
    }

    /// <summary>show_coordinator: без флагов — кто сейчас помечен, словами (один · никто · несколько).</summary>
    private static int ShowCoordinator(BodyOutput io, CardsConn conn)
    {
        SetRuleBody.Coordinator lookup;
        try
        {
            lookup = SetRuleBody.FindCoordinator(conn.Db);
        }
        catch (Exception e) when (e is InvalidOperationException or SqliteUnsupportedTypeException)
        {
            // у скрипта показ ловит любое исключение поиска и называет класс: здесь это всегда метод строки
            // у значения не-текста (AttributeError)
            io.Print("⛔ не удалось определить координатора: AttributeError");
            return 2;
        }
        if (!string.IsNullOrEmpty(lookup.Error))
        {
            io.Print($"⛔ {CoordinatorStateWords(lookup)}. Пометку показать нечем.");
            return 2;
        }
        io.Print(Rule);
        if (lookup.Name is not null)
        {
            var reason = conn.One("SELECT lifecycle_reason FROM roles WHERE role = ?", lookup.Name)
                         ?? throw Trace($"роли {lookup.Name} нет под этим именем: у скрипта здесь TypeError");
            io.Print($"Координатор контура — {lookup.Name}");
            io.Print($"   пометка в таблице ролей: «{ShowValue(reason[0])}»");
        }
        else if (lookup.Found.Count == 0)
        {
            io.Print("Координатор контура НЕ НАЗНАЧЕН: " + CoordinatorStateWords(lookup) + ".");
            io.Print("   Пока так, чужое право не отзывает никто — только роль-владелец записи.");
        }
        else
        {
            io.Print("Координатор контура НЕ ОПРЕДЕЛЁН: " + CoordinatorStateWords(lookup) + ".");
            io.Print("   Пока так, чужое право не отзывает никто — только роль-владелец записи.");
        }
        io.Print(Rule);
        io.Print("Назначить или перенести пометку (только по слову владельца): подкоманда "
                 + "coordinator с флагами --set · --actor · --word, подробности — coordinator --help.");
        return 0;
    }

    /// <summary>
    /// Показать пометку координатора или поставить её роли — одной транзакцией. Решение владельца В3 а′ (чат COORD
    /// 2026-10-05 10:53 UTC): координатор — пометка в таблице ролей, плюс одна команда, ставящая пометку.
    /// </summary>
    private static int Coordinator(BodyOutput io, Args a)
    {
        using var conn = Connect(io, a.Db, writes: a.Apply);
        if (a.SetRole is null)
        {
            if (!string.IsNullOrEmpty(a.Actor) || !string.IsNullOrEmpty(a.Word) || a.Apply)
                throw CardsCommon.Die(io, "⛔ --actor, --word и --apply имеют смысл только вместе с --set РОЛЬ. "
                                          + "Показать пометку — вызов без флагов.");
            return ShowCoordinator(io, conn);
        }

        var role = PyText.Upper(PyText.Strip(a.SetRole));
        var actor = PyText.Strip(a.Actor ?? "");
        var word = PyText.Strip(a.Word ?? "");
        if (actor.Length == 0 || word.Length == 0)
            throw CardsCommon.Die(io, "⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: нужны оба — --actor (чья рука назначает) и --word "
                                      + "(слово владельца ДОСЛОВНО, с часом UTC и чатом). Назначение без источника — "
                                      + "слух; задним числом по памяти его не восстанавливают.");
        if (PyText.Lower(actor) != "owner")
            actor = PyText.Upper(actor);

        // читаем и строим план (без записи — он нужен и пробному прогону, и записи)
        string? problem;
        Plan? plan;
        try
        {
            (problem, plan) = PlanCoordinator(conn, role);
        }
        catch (SqliteException e)
        {
            throw CardsCommon.Die(io, "⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: таблицу ролей прочитать не удалось "
                                      + $"({SetRuleBody.PyErrorClass(e.Code)}: {e.Message}).");
        }
        if (problem is not null)
            throw CardsCommon.Die(io, $"⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: {problem} Ничего не изменено.");
        if (plan!.Already)
        {
            io.Print($"⚠️ {role} УЖЕ единственный координатор контура — НИЧЕГО НЕ ИЗМЕНЕНО.");
            io.Print("   Следа в журнал не пишу: запись о перемене, которой не было, лжёт громче "
                     + "отсутствия записи.");
            return 1;
        }
        var hour = Now(conn);
        var (newReason, formerReason) = CoordinatorTexts(plan, hour, actor);

        if (!a.Apply)
        {
            io.Print("КООРДИНАТОР КОНТУРА — ПРОБНЫЙ ПРОГОН: ничего не записано");
            io.Print($"   сейчас: {CoordinatorStateWords(plan.Lookup)}");
            io.Print($"   станет: координатор — {role}");
            io.Print($"   {role}: «{OrEmpty(plan.OldReason)}» → «{newReason}»");
            foreach (var (name, reason) in plan.Others)
                io.Print($"   {name}: «{ShowValue(reason)}» → «{formerReason}»  (пометка снята)");
            io.Print($"   слово владельца (со слов {actor}): «{word}»");
            io.Print($"   {CoordinatorDisclaimer}");
            io.Print("   👉 Записать: тот же вызов с флагом --apply.");
            return 0;
        }
        return ApplyCoordinator(io, conn, role, actor, word);
    }

    /// <summary>
    /// ЗАПИСЬ пометки: одна транзакция под замком записи с самого начала (BEGIN IMMEDIATE руками, как у скрипта при
    /// isolation_level=None). Состояние перечитывается под замком; после записи поиск обязан вернуть именно эту роль,
    /// иначе всё откатывается. Любой отказ базы — откат и отказ словами с классом исключения модуля sqlite3.
    /// </summary>
    private static int ApplyCoordinator(BodyOutput io, CardsConn conn, string role, string actor, string word)
    {
        var db = conn.Db;
        Plan plan;
        string newReason, formerReason;
        try
        {
            db.Exec("BEGIN IMMEDIATE");
            // состояние перечитываем ПОД замком: пока шёл пробный разбор, база могла уйти вперёд
            var (problem, fresh) = PlanCoordinator(conn, role);
            if (problem is not null)
                throw Abort(io, db, $"⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: {problem} Ничего не изменено.");
            if (fresh!.Already)
                throw Abort(io, db, $"⚠️ {role} УЖЕ единственный координатор контура — НИЧЕГО НЕ ИЗМЕНЕНО.");
            plan = fresh;
            var hour = Now(conn);
            (newReason, formerReason) = CoordinatorTexts(plan, hour, actor);
            db.Query("UPDATE roles SET lifecycle_reason = ? WHERE role = ?", newReason, role);
            foreach (var (name, _) in plan.Others)
                db.Query("UPDATE roles SET lifecycle_reason = ? WHERE role = ?", formerReason, name);
            var was = string.Join("\n", new[] { $"{role}: {OrEmpty(plan.OldReason)}" }
                .Concat(plan.Others.Select(o => $"{o.Name}: {ShowValue(o.Reason)}")));
            var became = string.Join("\n", new[] { $"{role}: {newReason}" }
                .Concat(plan.Others.Select(o => $"{o.Name}: {formerReason}")));
            var found = plan.Lookup.Found.Count > 0 ? string.Join(", ", plan.Lookup.Found) : "никто";
            var diff = $"координатор контура: {found} → {role}\n"
                       + $"час: {hour} UTC\nназначил: {actor}\n"
                       + "слово владельца (как его назвал назначивший; пометка о сверке с записью чата — "
                       + $"в самом слове): {word}\n\n--- БЫЛО ---\n{was}\n\n--- СТАЛО ---\n{became}";
            WriteCoordinatorAudit(db, actor, role, diff);
            // ⚖️ ПРОВЕРКА ПОСЛЕ ЗАПИСИ, ещё внутри транзакции: поиск обязан вернуть именно эту роль. Без неё запись,
            // после которой координатором оказался бы кто-то другой или никто, ушла бы в базу молча.
            var after = SetRuleBody.FindCoordinator(db);
            if (after.Name != role)
                throw Abort(io, db, $"⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: после записи поиск координатора назвал не "
                                    + $"{role}: {CoordinatorStateWords(after)}. Всё записанное откатано, "
                                    + "база не изменена.");
            db.Exec("COMMIT");
        }
        catch (SqliteException e)
        {
            throw Abort(io, db, $"⛔ ПОМЕТКА НЕ ПОСТАВЛЕНА: сбой записи ({SetRuleBody.PyErrorClass(e.Code)}: {e.Message}). "
                                + "Всё записанное откатано, база не изменена.");
        }
        io.Print($"✅ КООРДИНАТОР КОНТУРА теперь — {role}");
        io.Print($"   {role}: причина «{newReason}»");
        foreach (var (name, _) in plan.Others)
            io.Print($"   {name}: пометка снята, причина «{formerReason}»");
        io.Print("   ⚖️ проверка после записи: поиск координатора вернул именно эту роль");
        io.Print($"   след записан в журнал изменений (audit_log): назначил {actor}");
        io.Print($"   {CoordinatorDisclaimer}");
        return 0;
    }

    /// <summary>abort у скрипта: ROLLBACK (его собственный отказ глушится), затем отказ словами и код 1. Соединение
    /// закрывает using вызывающего.</summary>
    private static CardsExit Abort(BodyOutput io, SqliteDb db, string message)
    {
        try
        {
            db.Exec("ROLLBACK");
        }
        catch (SqliteException)
        {
        }
        return CardsCommon.Die(io, message);
    }

    /// <summary>След назначения — в журнал изменений, ТЕМ ЖЕ видом записи, что у set-rule.</summary>
    private static void WriteCoordinatorAudit(SqliteDb db, string actor, string role, string diff) =>
        db.Query("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?,?,?,?)", actor, "set_coordinator", role, diff);

    // ───────────── amend ─────────────

    /// <summary>
    /// Исправить ФАКТИЧЕСКУЮ ОШИБКУ в записи права, не трогая его действия (слово владельца 2026-08-30 23:25 UTC).
    /// ⛔ Правятся ТОЛЬКО поля-свидетельства (когда сказано · где сказано · причина отзыва · примечание). Поля действия —
    /// кому, что, стоячее или разовое, кто разрешил, потрачено, отозвано — не трогаются ничем: их правка была бы подменой
    /// права. Обход «отозвать и выдать заново» записал бы в историю прерывание, которого не было.
    /// </summary>
    private static int Amend(BodyOutput io, Args a)
    {
        if (string.IsNullOrEmpty(a.Why))
            throw CardsCommon.Die(io, "⛔ правка без причины — это подмена. Нужен --why: читающий обязан узнать, "
                                      + "ЧЕМ старое значение опровергнуто, иначе новое ничем не лучше старого.");
        if (string.IsNullOrEmpty(a.By))
            throw CardsCommon.Die(io, "⛔ нужен --by: кто правит. Правка без руки неотличима от того, что запись "
                                      + "всегда была такой.");
        if (a.GrantedAt is null && a.SourceRef is null && a.NoteAppend is null && a.RevokedWhy is null)
            throw CardsCommon.Die(io, "⛔ нечего исправлять: назови --granted-at и/или --source-ref "
                                      + "и/или --revoked-why и/или --note-append.");
        using var conn = Connect(io, a.Db, writes: true);
        var id = a.Id!.Value;
        var row = conn.One("SELECT id, role, right_key, granted_at, source_ref, note, "
                           + "revoked_at, spent_at, revoked_why FROM role_rights WHERE id=?", ToDbInt(id));
        // ⛔ отсутствие записи — ОТКАЗ, а не тихий успех: «поправил» при нулевой правке читается как сделанная работа
        if (row is null) throw CardsCommon.Die(io, $"⛔ права #{Number(id)} нет. Ничего не изменено.");
        var role = ShowValue(row[1]);
        var key = ShowValue(row[2]);
        object? oldWhen = row[3], oldSrc = row[4], revoked = row[6], spent = row[7], oldRwhy = row[8];
        // ⛔ ВСТРЕЧНЫЙ СЛУЧАЙ: правка причины отзыва у ЖИВОГО права записала бы причину отзыва, которого не было
        if (a.RevokedWhy is not null && !Truthy(revoked))
            throw CardsCommon.Die(io, $"⛔ запись #{Number(id)} ({role} · {key}) НЕ ОТОЗВАНА: причины отзыва у неё "
                                      + "нет и быть не должно. Ничего не изменено.");
        var changes = new List<(string Field, object? Old, string New)>();
        if (a.GrantedAt is not null && !SameText(oldWhen, a.GrantedAt))
            changes.Add(("granted_at", oldWhen, a.GrantedAt));
        if (a.SourceRef is not null && !SameText(oldSrc, a.SourceRef))
            changes.Add(("source_ref", oldSrc, a.SourceRef));
        // ⚖️ revoked_why — ПОЯСНЕНИЕ, чем отзыв обоснован, то есть свидетельство (карточка #503); действие несёт revoked_at
        if (a.RevokedWhy is not null && !SameText(oldRwhy, a.RevokedWhy))
            changes.Add(("revoked_why", oldRwhy, a.RevokedWhy));
        if (changes.Count == 0 && a.NoteAppend is null)
        {
            // ⚖️ ВСТРЕЧНЫЙ СЛУЧАЙ: новое значение равно старому. Молчать нельзя — роль решит, что правка прошла;
            // писать след нельзя — следа о несделанном не бывает
            io.Print($"⚠️ запись #{Number(id)} ({role} · {key}) уже несёт эти значения — НИЧЕГО НЕ ИЗМЕНЕНО.");
            io.Print("   Следа не пишу: запись о правке, которой не было, лжёт громче отсутствия правки.");
            return 1;
        }
        var stamp = Now(conn);
        var trail = changes.Count > 0
            ? string.Join("; ", changes.Select(c => $"{c.Field}: «{ShowValue(c.Old)}» → «{c.New}»"))
            : "примечание дополнено";
        var mark = $"⚰️ ИСПРАВЛЕНО {stamp} UTC ({PyText.Upper(a.By)}): {trail}. Почему: {a.Why}";
        if (!string.IsNullOrEmpty(a.NoteAppend))
            mark += $" | {a.NoteAppend}";
        var sets = new List<string>();
        var par = new List<object?>();
        foreach (var (field, _, value) in changes)
        {
            sets.Add($"{field} = ?");
            par.Add(value);
        }
        sets.Add("note = COALESCE(note || ' | ', '') || ?");
        par.Add(mark);
        par.Add(ToDbInt(id));
        conn.Execute($"UPDATE role_rights SET {string.Join(", ", sets)} WHERE id=?", par.ToArray());
        conn.Commit();
        var after = conn.One("SELECT granted_at, source_ref, revoked_at, spent_at "
                             + "FROM role_rights WHERE id=?", ToDbInt(id));
        io.Print($"✅ запись #{Number(id)} ({role} · {key}) ИСПРАВЛЕНА — правка СВИДЕТЕЛЬСТВА, "
                 + "не действия права.");
        foreach (var (field, old, value) in changes)
            io.Print($"   {field}: «{ShowValue(old)}» → «{value}»");
        io.Print(PyText.Length(mark) > 96
            ? $"   след записан в примечание: {PyText.Head(mark, 96)}…"
            : $"   след записан в примечание: {mark}");
        if (after is null) throw Trace($"записи #{Number(id)} после правки нет: у скрипта здесь TypeError");
        // ⚖️ доказательство ГРАНИЦЫ печатается САМО, а не обещается словами: действие права не сдвинулось ни в одну сторону
        io.Print($"   ⚖️ действие НЕ тронуто: отозвано={OrDash(after[2])} · потрачено={OrDash(after[3])} "
                 + $"(было: отозвано={OrDash(revoked)} · потрачено={OrDash(spent)})");
        return 0;
    }

    // ───────────── list ─────────────

    // Столбцы показа — В ПОРЯДКЕ запроса скрипта. revoked_why у скрипта добавлено В КОНЕЦ намеренно: строки разбираются
    // и по номеру столбца (7 потрачено · 8 отозвано), и вставка в середину сдвинула бы счёт живых прав молча.
    private static readonly string[] ListColumns =
        ["id", "role", "right_key", "scope", "kind", "authorized_by", "granted_at", "spent_at", "revoked_at", "revoked_why"];

    /// <summary>
    /// Строки показа, читая и BLOB: у скрипта fetchall() забирает все строки ДО печати, а значение BLOB падает только при
    /// форматировании своей строки — значит строки перед ней уже напечатаны. Чтобы напечатанное до сбоя совпало, тип
    /// каждого поля берётся у базы (typeof), а BLOB приходит шестнадцатеричным текстом и возвращается байтами.
    /// </summary>
    private static List<object?[]> ListRows(CardsConn conn, string source, string? role)
    {
        var select = string.Join(", ", ListColumns.Select(c => $"typeof({c}), CASE typeof({c}) WHEN 'blob' THEN hex({c}) ELSE {c} END"));
        var sql = $"SELECT {select} FROM {source}";
        var parameters = Array.Empty<object?>();
        if (role is not null)
        {
            // ⚠️ ОБЩИЕ права (role='ALL') КАСАЮТСЯ спросившего: фильтр «только своё имя» отвечал бы «тебе ничего не
            // разрешено» при живом стоячем разрешении на ВСЕХ
            sql += " WHERE role IN (?, 'ALL')";
            parameters = [role];
        }
        // ⛔ параметры ОБЯЗАНЫ уехать в запрос вместе с его текстом: до 2026-08-09 они собирались и терялись,
        // и любой вызов с --role падал
        var raw = conn.Db.Query(sql + " ORDER BY role, right_key", parameters);
        var result = new List<object?[]>(raw.Count);
        foreach (var r in raw)
        {
            var values = new object?[ListColumns.Length];
            for (var i = 0; i < ListColumns.Length; i++)
                values[i] = r[2 * i] is "blob" ? Convert.FromHexString((string)r[2 * i + 1]!) : r[2 * i + 1];
            result.Add(values);
        }
        return result;
    }

    private static int List(BodyOutput io, Args a)
    {
        List<object?[]> rows;
        object? total;
        string? askedRole = !string.IsNullOrEmpty(a.Role) ? PyText.Upper(a.Role) : null;
        using (var conn = Connect(io, a.Db, writes: false))
        {
            rows = ListRows(conn, a.All ? "role_rights" : "role_rights_live", askedRole);
            total = conn.One("SELECT COUNT(*) FROM role_rights")![0];
        }
        // граница НАБОРА называется всегда: «прав нет» без указания, чьих, читается как «свод пуст»
        var whose = askedRole is not null ? $" РОЛИ {askedRole} + ОБЩИЕ (ALL)" : " — ВСЕ РОЛИ";
        io.Print(Rule);
        io.Print("ПРАВА" + whose + (a.All ? " · ВСЕ, включая потраченные и отозванные" : " · ЖИВЫЕ"));
        io.Print(Rule);
        if (rows.Count == 0)
        {
            if (askedRole is not null && Truthy(total))
            {
                io.Print($"⚠️ У РОЛИ {askedRole} НЕТ НИ ОДНОГО {(a.All ? "" : "ЖИВОГО ")}ПРАВА "
                         + "— и общих (ALL) тоже нет.");
                io.Print($"   Это ответ про ЕЁ набор, а НЕ про свод: всего записей в таблице {ShowValue(total)},");
                io.Print("   у других ролей права есть. Весь свод — тем же вызовом без --role.");
            }
            else
            {
                io.Print("⚠️ ПУСТО. Это НЕ «прав нет» — это «поля ещё никто не заполнял»:");
                io.Print($"   всего записей в таблице {ShowValue(total)}. Права по-прежнему живут прозой в памяти");
                io.Print("   ролей, и запрос «что мне разрешено» отвечает молчанием, а не «ничего».");
            }
            return 0;
        }
        foreach (var r in rows)
        {
            object? id = r[0], role = r[1], key = r[2], scope = r[3], kind = r[4], who = r[5], when = r[6],
                spent = r[7], revoked = r[8], rwhy = r[9];
            var mark = SameText(kind, "standing") ? "🔒СТОЯЧЕЕ" : "1️⃣РАЗОВОЕ";
            var state = "";
            if (Truthy(revoked))
                state = $"  ⛔ отозвано {Head16(revoked, "отозвано")}";
            else if (Truthy(spent))
                state = $"  ✔ потрачено {Head16(spent, "потрачено")}";
            var common = SameText(role, "ALL") ? "🌐" : " ";
            // части строки — в порядке f-строки скрипта: первый негодный кусок роняет строку целиком, до печати
            var line = new StringBuilder(common).Append('#').Append(LeftWidth(id, 3)).Append(' ')
                .Append(SetRuleBody.Width(role, 8)).Append(' ')
                .Append(SetRuleBody.Width(key, 24)).Append(' ')
                .Append(mark).Append("  ")
                .Append(SetRuleBody.Width(who, 6)).Append(' ')
                .Append(Head16(when, "когда"));
            if (Truthy(scope))
                line.Append("  · ").Append(scope as string ?? throw Trace("область не текст: у скрипта здесь TypeError при сложении"));
            else
                line.Append("  · ОБЛАСТЬ НЕ НАЗВАНА");
            io.Print(line.Append(state).ToString());
            if (Truthy(revoked) && Truthy(rwhy) && ReasonNamed(rwhy))
            {
                // ⚖️ ПРИЧИНУ ОТЗЫВА роль обязана прочесть ПРЕЖДЕ, чем решить, что права нет. Печатается ЦЕЛИКОМ:
                // обрезка скрыла бы от роли, что она чего-то не увидела
                io.Print($"      причина отзыва: {ShowValue(rwhy)}");
            }
            else if (Truthy(revoked))
            {
                // ⚖️ ВСТРЕЧНОЕ (карточка #747 ③): у отозванной записи причина может быть пуста (старые данные).
                // Молчание читается как «причины не было»; слова — как «её не записали». Причину не выдумываем
                io.Print("      причина отзыва: причина не названа");
            }
        }
        var liveCount = rows.Count(r => !Truthy(r[7]) && !Truthy(r[8]));
        io.Print();
        if (askedRole is not null)
        {
            // ⚠️ «живых N · своих M» врало бы, когда M считается по ВСЕМ показанным строкам, а N — только по живым.
            // Каждое число называет свой набор явно
            var own = rows.Count(r => !SameText(r[1], "ALL"));
            io.Print($"показано {rows.Count} записей (живых {liveCount}) · своих {own}, общих {rows.Count - own}"
                     + $" · в таблице всего {ShowValue(total)} записей ПО ВСЕМ РОЛЯМ");
            io.Print($"🌐 — право выдано на ВСЕХ (role=ALL): касается {askedRole}, "
                     + "хотя её имени в записи нет");
        }
        else
        {
            io.Print($"живых {liveCount} из {ShowValue(total)} записей всего");
        }
        return 0;
    }

    /// <summary>«rwhy.strip()» непусто: текст — по пробелам Python, bytes — по пробелам ASCII; иному у Python strip нет.</summary>
    private static bool ReasonNamed(object? rwhy) => rwhy switch
    {
        string s => PyText.Strip(s).Length > 0,
        byte[] bytes => StripAscii(bytes).Length > 0,
        _ => throw Trace("причина отзыва не текст: у скрипта здесь AttributeError"),
    };
}
