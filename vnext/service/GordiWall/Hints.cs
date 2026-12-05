using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace GordiWall;

/// <summary>
/// Перенос scripts/mezo_hints.py: общее пояснение печатается роли целиком один раз, дальше — строкой-ссылкой.
/// Отметка показа живёт в таблице hint_seen (role, hint_key, content_hash, shown_at). Любая беда с базой —
/// откат в сторону полного текста, не в сторону молчания.
/// </summary>
internal static class Hints
{
    /// <summary>
    /// подсказка(conn, role, key, text, ttl_hours=24, full=False, db_path=None): напечатать пояснение в поток вывода.
    /// Первый показ паре (роль, ключ), сменившийся текст, отметка старше ttlHours, full, пустая роль, нет ни conn,
    /// ни dbPath либо отказ базы — ПОЛНЫЙ текст (возврат true); свежая отметка с тем же текстом — одна строка-ссылка
    /// (возврат false). Отметка пишется через conn и сохраняется его Commit() — вместе со всем, что на нём не сохранено
    /// (в холостом прогоне не сохраняется ничего). dbPath — путь базы для отдельного короткого соединения, когда conn
    /// не дан или запись через него не удалась.
    /// </summary>
    public static bool Show(BodyOutput io, CardsConn? conn, string? role, string key, string text,
        double ttlHours = 24, bool full = false, string? dbPath = null)
    {
        if (full || string.IsNullOrEmpty(role) || (conn is null && dbPath is null))
        {
            io.Print(text);
            return true;
        }

        CardsConn? own = null;
        var printed = false;
        try
        {
            CardsConn working;
            if (conn is null)
            {
                // sqlite3.connect(путь): обычное соединение, оно и читает отметку, и пишет её
                own = new CardsConn(SqliteDb.CreateNew(dbPath!), null, dry: false);
                working = own;
            }
            else
            {
                working = conn;
            }

            var row = working.One("SELECT content_hash, shown_at FROM hint_seen WHERE role = ? AND hint_key = ?", role, key);

            var fresh = false;
            if (row is not null)
            {
                var currentHash = Sha1Hex(text);
                var notExpired = false;
                // негодная метка часа в базе считается просроченной
                if (row[1] is string shownAt && PyIso.TryParse(shownAt, out var hour))
                {
                    // час со смещением у Python нельзя вычесть из часа без смещения — там отказ и полный текст без отметки
                    if (hour.Aware) throw new InvalidOperationException("метка часа в hint_seen несёт смещение");
                    var seen = new DateTime(hour.Year, hour.Month, hour.Day, hour.Hour, hour.Minute, hour.Second, DateTimeKind.Utc)
                        .AddTicks(hour.Microsecond * 10L);
                    notExpired = DateTime.UtcNow - seen <= TimeSpan.FromTicks((long)Math.Round(ttlHours * 3600e7));
                }
                fresh = row[0] is string storedHash && string.Equals(storedHash, currentHash, StringComparison.Ordinal) && notExpired;
            }

            if (fresh)
            {
                io.Print($"ℹ️ подсказка «{key}» показана {WhenForHuman((string)row![1]!)}; " + "полный текст — добавь --full");
                return false;
            }

            // Записи нет, текст сменился либо отметка старше срока — показ целиком. Показ и запись отметки — разные
            // действия: текст печатается здесь, один раз; неудача записи ниже меняет только память базы о показе.
            io.Print(text);
            printed = true;

            var mark = new object?[] { role, key, Sha1Hex(text), NowIso() };
            const string insert = "INSERT OR REPLACE INTO hint_seen (role, hint_key, content_hash, shown_at) VALUES (?, ?, ?, ?)";
            // Откатываем только транзакцию, которую открыла сама неудачная попытка: чужую недописанную правку не трогаем
            var hadTransaction = working.InTransaction;
            try
            {
                working.Execute(insert, mark);
                working.Commit();
            }
            catch (Exception)
            {
                if (!hadTransaction && working.InTransaction)
                {
                    try { working.Rollback(); } catch (Exception) { }
                }
                if (dbPath is not null && !ReferenceEquals(working, own))
                {
                    // отдельное короткое соединение на запись — только когда рабочее соединение чужое
                    try
                    {
                        using var separate = new CardsConn(SqliteDb.CreateNew(dbPath), null, dry: false);
                        separate.Execute(insert, mark);
                        separate.Commit();
                    }
                    catch (Exception)
                    {
                        // текст уже показан полностью; отметка не сохранится, и в следующий раз показ будет снова целиком
                    }
                }
            }
            return true;
        }
        catch (Exception) when (!printed)
        {
            // беда случилась ДО печати текста (нет таблицы, база не открылась или занята) — печатаем целиком
            io.Print(text);
            return true;
        }
        finally
        {
            own?.Dispose();
        }
    }

    /// <summary>
    /// кто_читает(actor, role): кому засчитывается показ — явная рука (--actor) → переменная среды MEZO_ROLE →
    /// владелец предмета (--role) → пустая строка; края обрезаны, регистр верхний. Значение переменной среды
    /// присылает тонкий клиент (поле запроса «env_role»).
    /// </summary>
    public static string Reader(string? actor, string? role, string? envRole)
    {
        var name = !string.IsNullOrEmpty(actor) ? actor : !string.IsNullOrEmpty(envRole) ? envRole : role ?? "";
        return PyText.Upper(PyText.Strip(name));
    }

    /// <summary>отказ(text): печатается целиком всегда, в поток ошибок.</summary>
    public static void Refusal(BodyOutput io, string text) => io.PrintErr(text);

    /// <summary>итог(text): печатается целиком всегда, в поток вывода.</summary>
    public static void Result(BodyOutput io, string text) => io.Print(text);

    /// <summary>забыть(conn, role, key): удалить отметки роли — одну по ключу или все (key=null); число удалённых строк.</summary>
    public static long Forget(CardsConn conn, string role, string? key = null)
    {
        if (key is null) conn.Execute("DELETE FROM hint_seen WHERE role = ?", role);
        else conn.Execute("DELETE FROM hint_seen WHERE role = ? AND hint_key = ?", role, key);
        var removed = conn.RowCount;
        conn.Commit();
        return removed;
    }

    // hashlib.sha1(text.encode("utf-8")).hexdigest()
    private static string Sha1Hex(string text) =>
        Convert.ToHexStringLower(SHA1.HashData(SqliteNative.StrictUtf8.GetBytes(text)));

    // Текущий час UTC без смещения и долей секунды: «ГГГГ-ММ-ДДTЧЧ:ММ:СС» — вид поля hint_seen.shown_at
    private static string NowIso() => DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss", CultureInfo.InvariantCulture);

    // shown_at → «2026-09-07 01:17 UTC» для строки-ссылки; не разобралось — как есть
    private static string WhenForHuman(string iso) =>
        PyIso.TryParse(iso, out var h)
            ? $"{h.Year:0000}-{h.Month:00}-{h.Day:00} {h.Hour:00}:{h.Minute:00} UTC"
            : $"{iso} UTC";
}
