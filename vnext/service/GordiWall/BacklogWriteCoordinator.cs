using System.Text;

namespace GordiWall;

/// <summary>
/// Кто в контуре назван координатором — из данных: перенос mezo_paths.find_coordinator для уже открытого соединения.
/// Отбор: живые роли с непустой причиной, в которой есть слово «координатор» без учёта регистра (свёртка как str.casefold()).
/// Имя возвращается, только когда названа ровно одна роль; сбой чтения таблицы ролей — тоже «не названа».
/// То же правило отбора уже несёт тело set-rule (закрытой функцией); этот файл — кандидат в общий кусок при сведении.
/// </summary>
internal static class BacklogWriteCoordinator
{
    /// <summary>find_coordinator(conn).name: имя в верхнем регистре или null.</summary>
    public static string? Find(SqliteDb conn)
    {
        List<SqliteRow> rows;
        try
        {
            rows = conn.Query("SELECT role, lifecycle_reason FROM roles WHERE lifecycle='alive' AND lifecycle_reason IS NOT NULL");
        }
        catch (SqliteException)
        {
            return null;
        }
        catch (DecoderFallbackException)
        {
            return null;
        }
        var names = new List<string>();
        foreach (var row in rows)
        {
            var reason = row[1];
            if (!PyText.Truthy(reason)) continue;
            if (reason is not string text) throw new InvalidOperationException("причина роли не текст: у скрипта здесь AttributeError");
            if (!CaseFold.Apply(text).Contains("координатор", StringComparison.Ordinal)) continue;
            if (row[0] is not string role) throw new InvalidOperationException("имя роли не текст: у скрипта здесь AttributeError");
            names.Add(PyText.Upper(role));
        }
        var found = PyText.Sorted(names);
        return found.Count == 1 ? found[0] : null;
    }
}
