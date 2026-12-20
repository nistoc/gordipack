using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «feed-read»: показ объявлений всем ролям, перенос с Python (scripts/read-broadcasts.py). Подкоманды:
/// broadcasts — объявления роли (вызов без --status и без --ack); broadcast-status — состояние подтверждений призывов
/// (--status). Подтверждение (--ack) — запись, его делает тело «feed-write», подкоманда broadcast-ack (FeedWriteBody.Ack.cs).
/// В тонком клиенте остались разбор ключей со справкой, имя роли верхним регистром, путь базы (вместе с ним — проверка
/// объявления о правке в mezo_paths.resolve_db) и путь самого клиента: он печатается в строке с командой подтверждения
/// так, как его печатал скрипт (Path(__file__).resolve().as_posix()). Запросы, отбор и каждая печатаемая строка — здесь,
/// теми же знаками и в том же порядке, что у скрипта.
/// Лента читается через вид messages_all (живая таблица, история и архив): объявление, унесённое переносом в архив,
/// видно и в показе, и в состоянии. Таблица подтверждений broadcast_acks заводится при первом обращении во всех режимах,
/// как у скрипта, — значит, и здесь, в читающем теле: база открывается на чтение и запись (SqliteDb.OpenExisting),
/// как у тела backlog-read, которое из читающей подкоманды list отмечает показ подсказки.
/// Там, где скрипт падал трассировкой Python, тело отвечает как все тела службы на внутренний сбой: одна строка
/// «тело feed-read: причина» в потоке ошибок и код 70; напечатанное до падения остаётся. Причина в известных местах
/// падения — последняя строка той трассировки (класс и текст ошибки Python).
/// </summary>
internal static class FeedReadBody
{
    private static readonly string[] Commands = ["broadcasts", "broadcast-status"];

    // Лента — через вид: живая таблица, история и архив (шаг схемы 20260905-messages-archive)
    private const string Feed = "messages_all";

    private const string InboxRows = "SELECT id, writer_role, timestamp, body_md, tags, priority FROM " + Feed + " "
                                     + "ORDER BY timestamp ASC, id ASC";

    private const string StatusRows = "SELECT id, writer_role, timestamp, tags FROM " + Feed + " "
                                      + "ORDER BY timestamp ASC, id ASC";

    /// <summary>
    /// ensure_acks_table прежнего скрипта — тем же текстом до знака: библиотека хранит текст создания таблицы в
    /// sqlite_master, и таблица, заведённая службой, обязана читаться там так же, как заведённая скриптом.
    /// </summary>
    internal const string AcksTable = "\n        CREATE TABLE IF NOT EXISTS broadcast_acks (\n"
                                      + "            message_id INTEGER NOT NULL,\n"
                                      + "            role       TEXT NOT NULL,\n"
                                      + "            acked_at   TEXT NOT NULL DEFAULT (datetime('now')),\n"
                                      + "            PRIMARY KEY (message_id, role)\n"
                                      + "        )\n    ";

    // Отсечение у скрипта: метка часа — до минут (s[:16], ширина строки, а не зона), текст записки — 220 знаков
    private const int StampWidth = 16;
    private const int BodyWidth = 220;

    // ───────────── запрос ─────────────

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

    // ───────────── исполнение ─────────────

    /// <summary>Исполнить тело. Возвращает код выхода; весь вывод — в <paramref name="io"/>.</summary>
    public static int Run(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var cmd = Req(request, "cmd");
        var db = Req(request, "db");

        // Разбор полей подкоманды идёт ДО базы: негодный запрос не должен успеть что-либо напечатать или завести
        Action<CardsConn> command;
        switch (cmd)
        {
            case "broadcasts":
            {
                var role = Opt(request, "role");
                var showAll = Flag(request, "all");
                var client = Req(request, "client");
                command = conn => Inbox(conn, io, role, showAll, client);
                break;
            }
            case "broadcast-status":
                command = conn => Status(conn, io);
                break;
            default:
                throw new BodyRequestException($"ключ «cmd»: подкоманда «{cmd}» не из перечня ({string.Join(", ", Commands)})");
        }

        try
        {
            using var conn = CardsCommon.Conn(io, db, dry: false, writes: false);
            EnsureAcksTable(conn);
            command(conn);
            return 0;
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
        // Остальное (ошибка библиотеки SQLite, текст не в UTF-8, поле не того вида) здесь НЕ ловится: внутренний сбой
        // печатает общий обработчик тел (Bodies.Run) — строка «тело feed-read: причина» и код 70.
    }

    /// <summary>
    /// ensure_acks_table: CREATE TABLE IF NOT EXISTS и фиксация. Запрос создания не открывает транзакцию (у модуля sqlite3
    /// так же), поэтому таблица остаётся в базе, даже если дальше тело упадёт. Зовут все три режима: показ и состояние
    /// отсюда, подтверждение — из FeedWriteBody.Ack.cs.
    /// </summary>
    internal static void EnsureAcksTable(CardsConn conn)
    {
        conn.Execute(AcksTable);
        conn.Commit();
    }

    // ───────────── теги записки ─────────────

    /// <summary>is_broadcast: тег ALL.</summary>
    internal static bool IsBroadcast(object? tags) => HasTag(tags, "ALL");

    /// <summary>is_cta: тег CTA.</summary>
    internal static bool IsCta(object? tags) => HasTag(tags, "CTA");

    /// <summary>is_ackable: предмет подтверждения — объявление (ALL) или призыв (CTA).</summary>
    internal static bool IsAckable(object? tags) => IsBroadcast(tags) || IsCta(tags);

    /// <summary>
    /// «tag in json.loads(tags or "[]")» с перехватом ValueError и TypeError у скрипта. Список — есть элемент-строка, равная
    /// тегу; словарь — есть такой ключ; строка — тег стоит в ней подстрокой; число, булево и null — нет (TypeError у «in»).
    /// Пустое поле (NULL, пустая строка, 0) — как «[]»; непустое число — нет (TypeError у json.loads); текст не JSON —
    /// нет (ValueError). Разбор — тот же, что у тела backlog-read (BacklogReadBody.PyJsonReader).
    /// </summary>
    private static bool HasTag(object? tags, string tag)
    {
        if (PyText.Truthy(tags) && tags is not string) return false;
        object? root;
        try
        {
            root = BacklogReadBody.PyJsonReader.Loads(PyText.Truthy(tags) ? (string)tags! : "[]");
        }
        catch (BacklogReadBody.JsonTextError)
        {
            return false;
        }
        catch (NotSupportedException)
        {
            // Python разбирает глубже (до своего предела рекурсии), а дальше падает RecursionError: так глубоко здесь
            // не повторяется — отказ, а не догадка
            throw new InvalidOperationException("поле tags записки вложено глубже 400 уровней: такой разбор здесь не повторяется");
        }
        return root switch
        {
            List<object?> list => list.Any(item => item is string text && text == tag),
            BacklogReadBody.PyDict dict => dict.Values.ContainsKey(tag),
            string s => s.Contains(tag, StringComparison.Ordinal),
            _ => false,
        };
    }

    // ───────────── поля строки ─────────────

    /// <summary>Имя вида значения у Python — для последней строки трассировки.</summary>
    private static string PyType(object? value) => value switch
    {
        null => "NoneType",
        long => "int",
        string => "str",
        _ => value.GetType().Name,
    };

    /// <summary>value.upper() у скрипта: не текст — AttributeError.</summary>
    private static string UpperOf(object? value) =>
        value is string s
            ? PyText.Upper(s)
            : throw new InvalidOperationException($"AttributeError: '{PyType(value)}' object has no attribute 'upper'");

    // Срез [:n] у скрипта: не текст — TypeError
    private static InvalidOperationException NotSubscriptable(object? value) =>
        new($"TypeError: '{PyType(value)}' object is not subscriptable");

    /// <summary>
    /// utc_to_local(ts) скрипта: пустое — «—»; иначе метка до минут (s[:16]) и «UTC (местное)» общим местом LocalTime.
    /// </summary>
    private static string Stamp(object? ts)
    {
        if (!PyText.Truthy(ts)) return LocalTime.UtcToLocal(ts);
        if (ts is not string text) throw NotSubscriptable(ts);
        return LocalTime.UtcToLocal(PyText.Head(text, StampWidth));
    }

    /// <summary>body[:220] скрипта — по знакам Юникода, а не по единицам UTF-16 и не по байтам.</summary>
    private static string BodyHead(object? body) =>
        body is string s ? PyText.Head(s, BodyWidth) : throw NotSubscriptable(body);

    // ───────────── broadcasts: объявления роли ─────────────

    /// <summary>
    /// _inbox: чужие объявления и призывы, ещё не подтверждённые ролью (с all — и подтверждённые, с пометкой «уже ACK»);
    /// при призывах — строка с командой подтверждения: путь клиента, роль и номера призывов.
    /// </summary>
    private static void Inbox(CardsConn conn, BodyOutput io, string? role, bool showAll, string client)
    {
        if (!PyText.Truthy(role)) throw CardsCommon.Die(io, "ERR: инбокс требует --role (или используй --status)");
        var me = role!;
        var rows = conn.Execute(InboxRows);
        var acked = new HashSet<object?>();
        foreach (var r in conn.Execute("SELECT message_id FROM broadcast_acks WHERE role = ?", me)) acked.Add(r[0]);

        var shown = new List<SqliteRow>();
        foreach (var r in rows)
        {
            if (!IsAckable(r[4])) continue;
            if (UpperOf(r[1]) == PyText.Upper(me)) continue;   // свои не показываем
            if (!showAll && acked.Contains(r[0])) continue;
            shown.Add(r);
        }

        if (shown.Count == 0)
        {
            io.Print($"📭 [{me}] Нет непрочитанных broadcast'ов.");
            return;
        }

        io.Print($"📣 [{me}] Broadcast'ов: {shown.Count}");
        io.Print();
        var ctaIds = new List<string>();
        foreach (var r in shown)
        {
            var cta = IsCta(r[4]);
            var mark = cta ? "🔔CTA" : "FYI";
            if (cta) ctaIds.Add(PyText.Show(r[0]));
            var seen = acked.Contains(r[0]) ? " (уже ACK)" : "";
            io.Print($"  #{PyText.Show(r[0])} [{PyText.Show(r[1])}] {Stamp(r[2])} {mark}{seen}");
            io.Print($"    {BodyHead(r[3])}");
            io.Print();
        }
        if (ctaIds.Count > 0)
            io.Print($"⚠️ Есть CTA — подтверди: python {client} --role {me} --ack {string.Join(' ', ctaIds)}");
    }

    // ───────────── broadcast-status: состояние подтверждений ─────────────

    /// <summary>
    /// _status: роли группы — из отметок прочитанного (read_cursors), без снятых (roles.lifecycle='closed'); на каждый
    /// призыв — кто подтвердил и кого ждём. Автор себя не подтверждает. Таблицы roles нет — круг как прежде, строкой-справкой.
    /// </summary>
    private static void Status(CardsConn conn, BodyOutput io)
    {
        var rolesAll = new HashSet<string>(StringComparer.Ordinal);
        foreach (var r in conn.Execute("SELECT reader_role FROM read_cursors")) rolesAll.Add(UpperOf(r[0]));
        var ctas = new List<SqliteRow>();
        foreach (var r in conn.Execute(StatusRows))
            if (IsCta(r[3])) ctas.Add(r);

        if (ctas.Count == 0)
        {
            io.Print("✅ Нет CTA-broadcast'ов.");
            return;
        }

        HashSet<string> roles;
        try
        {
            var closed = new HashSet<string>(StringComparer.Ordinal);
            foreach (var r in conn.Execute("SELECT role FROM roles WHERE lifecycle='closed'")) closed.Add(UpperOf(r[0]));
            roles = new HashSet<string>(rolesAll.Where(x => !closed.Contains(x)), StringComparer.Ordinal);
            var excluded = PyText.Sorted(rolesAll.Where(closed.Contains));
            if (excluded.Count > 0)
                io.Print($"исключены из круга ожидаемых (roles.lifecycle='closed'): {string.Join(", ", excluded)}");
        }
        catch (Exception e) when ((e is SqliteException se && CardsCommon.IsOperationalError(se)) || e is DecoderFallbackException)
        {
            // except sqlite3.OperationalError: нет таблицы или столбца, база занята, текст не в UTF-8 (у модуля sqlite3
            // это тоже OperationalError)
            roles = rolesAll;
            io.Print("ℹ️ таблицы roles нет — снятых ролей узнать неоткуда, круг как прежде");
        }

        foreach (var r in ctas)
        {
            var acked = new HashSet<string>(StringComparer.Ordinal);
            foreach (var a in conn.Execute("SELECT role FROM broadcast_acks WHERE message_id = ?", r[0])) acked.Add(UpperOf(a[0]));
            var expected = new HashSet<string>(roles, StringComparer.Ordinal);
            expected.Remove(UpperOf(r[1]));   // автор себя не подтверждает
            var pending = PyText.Sorted(expected.Where(x => !acked.Contains(x)));
            var status = pending.Count == 0 ? "✅ ВСЕ" : $"⏳ ждём: {string.Join(", ", pending)}";
            var ackedBy = string.Join(", ", PyText.Sorted(acked));
            io.Print($"📣 CTA #{PyText.Show(r[0])} [{PyText.Show(r[1])}] {Stamp(r[2])} — ACK: "
                     + $"{(ackedBy.Length > 0 ? ackedBy : "—")} · {status}");
        }
    }
}
