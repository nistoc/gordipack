namespace GordiWall;

/// <summary>
/// Срочность записки для режимов чтения без ключа: перенос scripts/urgency.py (обычное чтение ленты пока зовёт сам модуль
/// Python; две реализации обязаны совпадать). Срочность вычисляется, а не хранится:
///
///     показывать «срочно» = пометка срочная (high, critical)  И  моложе 12 часов  И  нет отклика
///
/// Не горит — с причиной для конкретной записки: «своя нота», «старше 12 ч (N ч)» или «(N сут)» после 48 часов,
/// «отвечено в #N». Отклик — более поздняя записка другого автора, которая ссылается на эту («#N» вне цитаты, то есть
/// не в строке, начинающейся с «>») и называет автора («@автор» без учёта регистра).
///
/// «Сейчас» берётся одной функцией Now() — единственным выражением текущего часа во всём новом коде тела; ручек для
/// часов и зоны нет. Возраст считается в микросекундах, как разность datetime у Python; метка с часовым поясом и
/// неразбираемая метка возраста не имеют (как TypeError и ValueError у Python): по возрасту такая записка не гаснет.
/// Округление «:.0f» — к ближайшему, при равенстве к чётному (60 ч → «2 сут», 30,5 ч → «30 ч»).
/// </summary>
internal static partial class FeedWriteBody
{
    private const int UrgencyWindowHours = 12;

    private const string RepliesTo =
        "SELECT id, body_md FROM messages WHERE id > ? AND body_md LIKE ? AND writer_role <> ? ORDER BY id";

    /// <summary>Текущий час UTC — единственное выражение «сейчас» в режимах чтения без ключа.</summary>
    private static DateTime Now() => DateTime.UtcNow;

    private static bool IsMarked(object? priority) => priority is "high" or "critical";

    /// <summary>urgency.annotate: состояние каждой строки отбора одним «сейчас» на вызов — до печати первой строки.</summary>
    private static Dictionary<long, (bool Burn, string? Why)> Annotate(CardsConn conn, List<NoteRow> rows, string reader)
    {
        // метки в базе — UTC без пояса, с точностью до микросекунды
        var nowMicro = Now().Ticks / 10;
        var states = new Dictionary<long, (bool Burn, string? Why)>();
        foreach (var row in rows)
            states[row.Id] = UrgencyState(conn, row, nowMicro, reader);
        return states;
    }

    /// <summary>urgency.urgency_state: (гореть, причина); причина заполнена, когда не горит.</summary>
    private static (bool Burn, string? Why) UrgencyState(CardsConn conn, NoteRow row, long nowMicro, string reader)
    {
        // пометки не было — гасить нечего
        if (!IsMarked(row.Priority)) return (false, null);

        if (PyText.Truthy(reader) && PyText.Truthy(row.Writer) && PyText.Upper(reader) == UpperOf(row.Writer))
            return (false, "своя нота");

        var age = AgeHours(row.Ts, nowMicro);
        if (age is { } hours && hours > UrgencyWindowHours)
            return (false, hours > 48
                ? $"старше {UrgencyWindowHours} ч ({PyText.FormatFixed(hours / 24, 0)} сут)"
                : $"старше {UrgencyWindowHours} ч ({PyText.FormatFixed(hours, 0)} ч)");

        var mention = "@" + PyText.Show(row.Writer);
        foreach (var reply in conn.Execute(RepliesTo, row.Id, $"%#{row.Id}%", row.Writer))
        {
            var text = reply[1] switch
            {
                string s => s,
                null => "",
                var other => throw new PyError("AttributeError",
                    $"'{PyText.TypeName(other)}' object has no attribute 'splitlines'"),
            };
            if (!RefsOutsideQuote(text).Contains(row.Id)) continue;
            if (PyText.Lower(text).Contains(PyText.Lower(mention), StringComparison.Ordinal))
                return (false, $"отвечено в #{PyText.Show(reply[0])}");
        }
        return (true, null);
    }

    /// <summary>
    /// urgency._age_hours: часы от метки до «сейчас»; метка не строка, не разбирается или с часовым поясом — null.
    /// total_seconds()/3600 у Python: микросекунды делятся на миллион как целые (точно до 2^53 микросекунд, то есть
    /// для меток моложе примерно 285 лет), затем на 3600.
    /// </summary>
    private static double? AgeHours(object? ts, long nowMicro)
    {
        if (ts is not string text || !PyIso.TryParse(text, out var stamp) || stamp.Aware) return null;
        var stampMicro = new DateTime(stamp.Year, stamp.Month, stamp.Day, stamp.Hour, stamp.Minute, stamp.Second).Ticks / 10
                         + stamp.Microsecond;
        return (double)(nowMicro - stampMicro) / 1e6 / 3600;
    }

    /// <summary>
    /// urgency._refs_outside_quote: числа из «#N» (3–5 десятичных цифр, жадно) в строках, которые после пробелов слева
    /// не начинаются с «>». Цифры — любые десятичные Unicode, как \d у re.
    /// </summary>
    private static HashSet<long> RefsOutsideQuote(string body)
    {
        var refs = new HashSet<long>();
        foreach (var line in PyText.SplitLines(body))
        {
            if (PyText.LStrip(line).StartsWith('>')) continue;
            var i = 0;
            while (i < line.Length)
            {
                if (line[i] != '#')
                {
                    i++;
                    continue;
                }
                var j = i + 1;
                var count = 0;
                long value = 0;
                while (j < line.Length && count < 5)
                {
                    var digit = PyText.DecimalValue(PyText.CodePointAt(line, j, out var width));
                    if (digit < 0) break;
                    value = value * 10 + digit;
                    j += width;
                    count++;
                }
                if (count >= 3)
                {
                    refs.Add(value);
                    i = j;
                }
                else
                {
                    i++;
                }
            }
        }
        return refs;
    }

    /// <summary>urgency.mark_for: значок строки указателя — горит, погашено или пометки не было.</summary>
    private static string MarkFor((bool Burn, string? Why) state, object? priority)
    {
        if (state.Burn) return priority is "critical" ? "🔴crit" : "⚠️high";
        return IsMarked(priority) ? "  ·   " : "      ";
    }
}
