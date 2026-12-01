using System.Numerics;

namespace GordiWall;

/// <summary>Адрес источника слова: полный путь записи разговора и номер строки в ней (целое Python — без предела 64 бит).</summary>
internal sealed record SourceAddress(string Path, BigInteger Line);

/// <summary>
/// Находка искателя: час «… UTC», префикс записи разговора (строчные буквы) и строка исхода.
/// Адрес источника — отдельным полем: у скрипта он тоже не входит в тройку, по которой сличаются находки.
/// </summary>
internal sealed class Finding(string stamp, string prefix, string outcome)
{
    public string Stamp { get; } = stamp;
    public string Prefix { get; } = prefix;
    public string Outcome { get; } = outcome;
    public SourceAddress? Src { get; set; }
}

/// <summary>
/// Разбор вывода искателя и строк чата. Вместо регулярных выражений скрипта — ручные разборщики: у регулярок .NET
/// другое множество пробельных знаков, цифры вне основной плоскости им недоступны (классы работают по единицам UTF-16),
/// а скрипт принимает любые десятичные цифры Unicode. Каждый разборщик называет регулярку скрипта, которую заменяет.
/// </summary>
internal static class FinderText
{
    // Знаки, которыми искатель называет происхождение найденного текста
    private static readonly string[] OutcomeMarks = ["📝", "🔘", "✍", "⚪"];

    private const char Ellipsis = '\u2026';

    // ───────────── мелкие помощники по единицам UTF-16 ─────────────

    private static bool IsSpaceAt(string s, int i) => PyText.IsSpace(s[i]);

    private static int SkipSpaces(string s, int i)
    {
        while (i < s.Length && IsSpaceAt(s, i)) i++;
        return i;
    }

    private static bool StartsAt(string s, int i, string literal) =>
        i >= 0 && i + literal.Length <= s.Length && string.CompareOrdinal(s, i, literal, 0, literal.Length) == 0;

    private static bool RestIsSpaces(string s, int from)
    {
        for (var i = from; i < s.Length; i++)
            if (!IsSpaceAt(s, i)) return false;
        return true;
    }

    private static bool IsPrefixChar(char c) =>
        (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '-';

    /// <summary>Читает n десятичных цифр Unicode с позиции pos; при успехе двигает pos.</summary>
    private static bool TryDigits(string s, ref int pos, int n)
    {
        var p = pos;
        for (var k = 0; k < n; k++)
        {
            if (p >= s.Length) return false;
            var cp = PyText.CodePointAt(s, p, out var width);
            if (PyText.DecimalValue(cp) < 0) return false;
            p += width;
        }
        pos = p;
        return true;
    }

    private static bool TryChar(string s, ref int pos, char c)
    {
        if (pos < s.Length && s[pos] == c)
        {
            pos++;
            return true;
        }
        return false;
    }

    // ───────────── STAMP: (\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})(?:\.\d+)?Z, поиск re.search ─────────────

    /// <summary>Час события в строке: «2026-11-14T16:09:31.578Z» → (дата, время) как написаны; нет такого — null.</summary>
    public static (string Date, string Time)? SearchStamp(string s)
    {
        for (var i = 0; i < s.Length;)
        {
            PyText.CodePointAt(s, i, out var width);
            var p = i;
            if (TryDigits(s, ref p, 4) && TryChar(s, ref p, '-') && TryDigits(s, ref p, 2) && TryChar(s, ref p, '-')
                && TryDigits(s, ref p, 2))
            {
                var dateEnd = p;
                if (TryChar(s, ref p, 'T'))
                {
                    var timeStart = p;
                    if (TryDigits(s, ref p, 2) && TryChar(s, ref p, ':') && TryDigits(s, ref p, 2) && TryChar(s, ref p, ':')
                        && TryDigits(s, ref p, 2))
                    {
                        var timeEnd = p;
                        var q = p;
                        // необязательная дробная часть: «.» и хотя бы одна цифра, дальше обязательно «Z»
                        if (q < s.Length && s[q] == '.')
                        {
                            q++;
                            var digitsStart = q;
                            while (q < s.Length && PyText.DecimalValue(PyText.CodePointAt(s, q, out var w)) >= 0) q += w;
                            if (q == digitsStart) q = -1;
                        }
                        if (q >= 0 && q < s.Length && s[q] == 'Z') return (s[i..dateEnd], s[timeStart..timeEnd]);
                    }
                }
            }
            i += width;
        }
        return null;
    }

    /// <summary>Час найденного события из строки исхода искателя, в нашей форме «… UTC»; нет часа — null.</summary>
    public static string? StampFrom(string? line)
    {
        if (line is null) return null;
        var m = SearchStamp(line);
        return m is null ? null : $"{m.Value.Date} {m.Value.Time} UTC";
    }

    // ───────────── CHAT_LINE: ^\s*чат: (.+?) / ([0-9A-Za-z-]{8})…\s*$ ─────────────

    /// <summary>Строка чата находки: «   чат: C--guts--atlas / 83ea29c6…». Возвращает восемь знаков префикса.</summary>
    public static bool TryChatLine(string line, out string prefix)
    {
        prefix = "";
        var start = SkipSpaces(line, 0);
        if (!StartsAt(line, start, "чат: ")) return false;
        start += "чат: ".Length;
        // проект — хотя бы один знак и без «\n»; берётся самый короткий, за которым остальное сходится
        for (var p = start + 1; p + 3 <= line.Length; p++)
        {
            if (line[p - 1] == '\n') break;
            if (!StartsAt(line, p, " / ")) continue;
            var q = p + 3;
            if (q + 9 > line.Length) continue;
            var ok = true;
            for (var k = 0; k < 8; k++)
                if (!IsPrefixChar(line[q + k])) { ok = false; break; }
            if (!ok || line[q + 8] != Ellipsis) continue;
            if (!RestIsSpaces(line, q + 9)) continue;
            prefix = line.Substring(q, 8);
            return true;
        }
        return false;
    }

    // ───────────── PREFIX: ^[0-9a-f]{8}$ ─────────────

    /// <summary>Префикс записи разговора: восемь знаков 0-9 и a-f. «$» без re.M совпадает и перед последним «\n» — как у Python.</summary>
    public static bool IsPrefix(string s)
    {
        var length = s.Length;
        if (length == 9 && s[8] == '\n') length = 8;
        if (length != 8) return false;
        for (var i = 0; i < 8; i++)
            if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f'))) return false;
        return true;
    }

    // ───────────── CHAT_ARG: ^(?P<project>.+?)\s*/\s*(?P<prefix>[0-9A-Za-z-]{8})…?$ ─────────────

    /// <summary>Строка «проект / префикс» из вывода искателя: роль копирует её в --chat как есть; «…» на конце необязательно.</summary>
    public static bool TryChatArg(string name, out string project, out string prefix)
    {
        project = prefix = "";
        for (var length = 1; length <= name.Length; length++)
        {
            if (name[length - 1] == '\n') break;   // «.» не берёт «\n»: проект дальше не растёт
            var q = SkipSpaces(name, length);
            if (q >= name.Length || name[q] != '/') continue;
            q = SkipSpaces(name, q + 1);
            if (q + 8 > name.Length) continue;
            var ok = true;
            for (var k = 0; k < 8; k++)
                if (!IsPrefixChar(name[q + k])) { ok = false; break; }
            if (!ok) continue;
            var end = q + 8;
            if (end < name.Length && name[end] == Ellipsis) end++;
            // «$»: конец строки или перед последним «\n»
            if (end == name.Length || (end == name.Length - 1 && name[end] == '\n'))
            {
                project = name[..length];
                prefix = name.Substring(q, 8);
                return true;
            }
        }
        return false;
    }

    // ───────────── FILE_LINE: ^\s*файл: (?P<path>.+):(?P<line>\d+)\s*$ ─────────────

    /// <summary>Адрес находки: «   файл: C:/…/c0812f28-….jsonl:412». Номер строки — любые десятичные цифры Unicode, как у int().</summary>
    public static bool TryFileLine(string line, out SourceAddress address)
    {
        address = null!;
        var start = SkipSpaces(line, 0);
        if (!StartsAt(line, start, "файл: ")) return false;
        start += "файл: ".Length;
        // «.+» жадный: берётся последний «:», за которым идут цифры и только пробельные знаки до конца
        var colon = line.LastIndexOf(':');
        if (colon <= start) return false;
        var p = colon + 1;
        var digitsStart = p;
        while (p < line.Length && PyText.DecimalValue(PyText.CodePointAt(line, p, out var w)) >= 0) p += w;
        if (p == digitsStart || !RestIsSpaces(line, p)) return false;
        if (line.IndexOf('\n', start, colon - start) >= 0) return false;
        address = new SourceAddress(line[start..colon], PyText.ParseDecimal(line[digitsStart..p]));
        return true;
    }

    // ───────────── UNREAD_LINE и UNREAD_IN_REPORT: ^\s*<метка> (?P<path>.+?) — (?P<why>.+?)\s*$ ─────────────

    private const string DashSeparator = " \u2014 ";

    private static bool TryPathWhy(string line, string literal, out string path, out string why)
    {
        path = why = "";
        var start = SkipSpaces(line, 0);
        if (!StartsAt(line, start, literal)) return false;
        start += literal.Length;
        for (var p = start + 1; p + DashSeparator.Length < line.Length; p++)
        {
            if (line[p - 1] == '\n') break;
            if (!StartsAt(line, p, DashSeparator)) continue;
            // за разделителем нужен хотя бы один знак; «почему» — самый короткий кусок, за которым одни пробельные знаки
            var restStart = p + DashSeparator.Length;
            var end = line.Length;
            while (end > restStart && IsSpaceAt(line, end - 1)) end--;
            if (end == restStart)
            {
                PyText.CodePointAt(line, restStart, out var width);
                end = restStart + width;
            }
            if (line.IndexOf('\n', restStart, end - restStart) >= 0) return false;
            path = line[start..p];
            why = line[restStart..end];
            return true;
        }
        return false;
    }

    /// <summary>Строка искателя «   не прочитан: C:/…/c0812f28-….jsonl — причина».</summary>
    public static bool TryUnreadLine(string line, out string path, out string why) =>
        TryPathWhy(line, "не прочитан: ", out path, out why);

    /// <summary>Непрочитанные искателем файлы из отчёта сверки: [(полный путь, причина)] без повторов, в порядке появления.</summary>
    public static List<(string Path, string Why)> UnreadInReport(string? report)
    {
        var found = new List<(string Path, string Why)>();
        // re.M: «^» — после «\n», и строки делятся только по «\n»
        foreach (var line in (report ?? "").Split('\n'))
        {
            if (!TryPathWhy(line, "📂 не прочитан искателем: ", out var path, out var why)) continue;
            if (!found.Contains((path, why))) found.Add((path, why));
        }
        return found;
    }

    // ───────────── выводы искателя целиком ─────────────

    /// <summary>
    /// ВСЕ находки искателя. Адрес — из строки «файл:», стоящей СРАЗУ под строкой «чат:»; в другом месте вывода не берётся.
    /// Находка без строки чата сюда не попадает: сверять её с названным чатом не с чем.
    /// </summary>
    public static List<Finding> FindingsFrom(string stdout)
    {
        var found = new List<Finding>();
        (string Stamp, string Outcome)? pending = null;
        var afterChat = false;
        foreach (var line in PyText.SplitLines(stdout))
        {
            var s = PyText.Strip(line);
            if (afterChat)
            {
                afterChat = false;
                if (TryFileLine(line, out var address))
                {
                    found[^1].Src = address;
                    continue;
                }
            }
            if (OutcomeMarks.Any(m => s.StartsWith(m, StringComparison.Ordinal)) && SearchStamp(s) is not null)
            {
                pending = (StampFrom(s)!, PyText.JoinWords(s));
                continue;
            }
            if (TryChatLine(line, out var prefix) && pending is not null)
            {
                found.Add(new Finding(pending.Value.Stamp, PyText.Lower(prefix), pending.Value.Outcome));
                pending = null;
                afterChat = true;
            }
        }
        return found;
    }

    /// <summary>Строка исхода из вывода искателя — по ЗНАКУ исхода, а не по положению в выводе.</summary>
    public static string OutcomeLine(string stdout, long code)
    {
        // у «искал не везде» знака исхода нет нарочно: это не исход о слове, а отказ судить
        if (code == 4) return "⛔ искал не везде: часть записей разговоров не прочитана (код 4)";
        foreach (var line in PyText.SplitLines(stdout))
            if (OutcomeMarks.Any(m => line.Contains(m, StringComparison.Ordinal))) return PyText.JoinWords(line);
        return $"(исход в выводе искателя не распознан, код {code})";
    }
}
