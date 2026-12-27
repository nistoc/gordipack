using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «bridge-groups»: перенос с Python (scripts/bridge-groups.py) — связь двух групп строкой таблицы cross_links в базе
/// источника (источник → цель), при --bidirectional ещё и строкой в базе цели (цель → источник). Порядок проверок,
/// запросов и печати — как у скрипта; тексты — дословно. Отказы — в поток вывода и кодом 2, как у скрипта.
/// Имя группы читается из таблицы meta своей базы; с --target-group имя соседа дано рукой, и его базу тело не открывает
/// вовсе — нужен только каталог его контейнера (родитель родителя пути цели).
/// Разбор командной строки делает тонкий клиент; он же присылает оба пути уже полными (Path.resolve() у скрипта считается
/// от текущего каталога процесса клиента) и каталог контейнера соседа, посчитанный тем же Python.
/// Там, где скрипт падал трассировкой Python (нет таблицы meta или cross_links, файл не база, путь — каталог, база занята
/// дольше пяти секунд), тело отвечает одной строкой причины в поток ошибок и кодом 70 (исключение уходит в Bodies.Run);
/// напечатанное и записанное до падения остаётся, как у скрипта.
/// </summary>
internal static class BridgeGroupsBody
{
    /// <summary>Чтение имени группы — запрос скрипта.</summary>
    private const string SelectGroupName = "SELECT value FROM meta WHERE key = 'group_name'";

    /// <summary>Запись связи — запрос скрипта (у него он многострочный; для базы текст запроса значения не имеет).</summary>
    private const string InsertLink =
        "INSERT OR REPLACE INTO cross_links (source_group, target_group, target_db_path, description) VALUES (?, ?, ?, ?)";

    // ───────────── запрос ─────────────

    private sealed record Args(
        string SourceDb, string TargetDb, string TargetContainer, string Description, bool Bidirectional, string TargetGroup);

    private static Args Parse(JsonElement r)
    {
        if (r.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        return new Args(Req(r, "source_db"), Req(r, "target_db"), Req(r, "target_container"), Req(r, "description"),
            Flag(r, "bidirectional"), Req(r, "target_group"));
    }

    private static string Req(JsonElement r, string key)
    {
        if (!r.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка)");
        return v.GetString()!;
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
        var a = Parse(request);

        if (!Exists(a.SourceDb))
        {
            io.Print($"❌ Не найдена source БД: {a.SourceDb}");
            return 2;
        }
        // Имя соседа рукой: его базу не открываем (её открытие запрещает правило о чужих контурах)
        object? targetName;
        if (a.TargetGroup.Length > 0)
        {
            if (a.Bidirectional)
            {
                io.Print("❌ --bidirectional с --target-group не сочетается: это запись в базу соседа");
                return 2;
            }
            if (!Directory.Exists(a.TargetContainer))
            {
                io.Print($"❌ Нет каталога контейнера соседа: {a.TargetContainer}");
                return 2;
            }
            targetName = a.TargetGroup;
        }
        else
        {
            if (!Exists(a.TargetDb))
            {
                io.Print($"❌ Не найдена target БД: {a.TargetDb}");
                return 2;
            }
            targetName = GroupName(a.TargetDb);
        }

        var sourceName = GroupName(a.SourceDb);

        // Связь источник → цель в базе источника
        Link(a.SourceDb, sourceName, targetName, a.TargetDb, a.Description);
        io.Print($"✅ {PyText.Show(sourceName)} → {PyText.Show(targetName)} (в {a.SourceDb})");

        if (a.Bidirectional)
        {
            Link(a.TargetDb, targetName, sourceName, a.SourceDb, a.Description);
            io.Print($"✅ {PyText.Show(targetName)} → {PyText.Show(sourceName)} (в {a.TargetDb})");
        }

        io.Print();
        io.Print($"🔗 Связь установлена: {PyText.Show(sourceName)} ↔ {PyText.Show(targetName)}");
        return 0;
    }

    /// <summary>Path.exists() у Python: есть файл или каталог с таким путём. База, уехавшая на новое место, тоже есть.</summary>
    private static bool Exists(string path) => File.Exists(path) || Directory.Exists(path) || SqliteDb.MovedAway(path);

    /// <summary>
    /// sqlite3.connect(путь) у Python: строка как есть, флаги чтения, записи и создания (создавать нечего — путь проверен),
    /// ожидание занятой базы — 5 секунд (SqliteDb ставит его при открытии, как timeout=5.0 у Python).
    /// </summary>
    private static SqliteDb Connect(string db) => SqliteDb.CreateNew(db);

    /// <summary>
    /// get_group_name у скрипта: первая строка ответа — её значение как есть (текст, целое или NULL; f-строка печатает NULL
    /// словом None), строки нет — «unknown». Значение REAL или BLOB слой Sqlite.cs не читает — отказ кодом 70, в строке отказа назван путь базы.
    /// </summary>
    private static object? GroupName(string db)
    {
        using var conn = Connect(db);
        try
        {
            var rows = conn.Query(SelectGroupName);
            return rows.Count > 0 ? rows[0][0] : "unknown";
        }
        catch (SqliteUnsupportedTypeException e)
        {
            // Имя группы не текст и не целое. Без пути базы из отказа не видно, чья ячейка испорчена — соседа или источника
            throw new InvalidOperationException($"{e.Message} — имя группы в базе {db}", e);
        }
    }

    /// <summary>
    /// Строка связи в базе <paramref name="db"/>: INSERT OR REPLACE (перед ним «BEGIN», как у модуля sqlite3), фиксация,
    /// закрытие. Падение до фиксации — откат закрытием соединения.
    /// </summary>
    private static void Link(string db, object? sourceGroup, object? targetGroup, string targetDbPath, string description)
    {
        using var conn = new CardsConn(Connect(db), null, dry: false);
        // Во всех соединениях, которыми тело пишет, — функция, по которой триггеры узнают запись службы
        conn.Db.RegisterWritesOnlyFunction();
        conn.Execute(InsertLink, sourceGroup, targetGroup, targetDbPath, description);
        conn.Commit();
    }
}
