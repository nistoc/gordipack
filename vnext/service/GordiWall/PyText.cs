using System.Globalization;
using System.Numerics;
using System.Text;

namespace GordiWall;

/// <summary>
/// Правила текста Python, на которых прежние скрипты строили вывод. Вынесены отдельно, чтобы тело
/// не гадало, а звало одно место: расхождение в любой из этих мелочей видно в выводе сразу.
/// Множества пробельных знаков, цифр и таблицы регистра сняты с самого Python (см. tools/gen-text-tables.py).
/// </summary>
internal static class PyText
{
    /// <summary>Как f-строка печатает значение поля: NULL — «None», число — десятичное, текст — как есть.</summary>
    public static string Show(object? value) => value switch
    {
        null => "None",
        long l => l.ToString(CultureInfo.InvariantCulture),
        BigInteger b => b.ToString(CultureInfo.InvariantCulture),
        string s => s,
        _ => throw new InvalidOperationException($"значение типа {value.GetType().Name} не печатается"),
    };

    /// <summary>Истинность по Python: None, пустая строка и 0 — ложь.</summary>
    public static bool Truthy(object? value) => value switch
    {
        null => false,
        long l => l != 0,
        string s => s.Length != 0,
        _ => true,
    };

    /// <summary>Знак Unicode с позиции i: пара суррогатов — один знак; одиночная половина — сама по себе.</summary>
    public static int CodePointAt(string s, int i, out int width)
    {
        var c = s[i];
        if (char.IsHighSurrogate(c) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1]))
        {
            width = 2;
            return char.ConvertToUtf32(c, s[i + 1]);
        }
        width = 1;
        return c;
    }

    /// <summary>Число знаков Unicode (len() у Python), а не единиц UTF-16.</summary>
    public static int Length(string s)
    {
        var count = 0;
        for (var i = 0; i < s.Length; i++)
        {
            if (char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1])) i++;
            count++;
        }
        return count;
    }

    /// <summary>Первые n знаков Unicode (срез [:n] у Python).</summary>
    public static string Head(string s, int n)
    {
        var count = 0;
        var i = 0;
        while (i < s.Length && count < n)
        {
            i += char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1]) ? 2 : 1;
            count++;
        }
        return s[..i];
    }

    private static bool IsLineBreak(char c) =>
        c is '\n' or '\r' or '\v' or '\f' or '\u001c' or '\u001d' or '\u001e' or '\u0085' or '\u2028' or '\u2029';

    /// <summary>str.splitlines() без сохранения концов строк. Пустой текст — пустой список; «\r\n» — один разрыв.</summary>
    public static List<string> SplitLines(string s)
    {
        var lines = new List<string>();
        var start = 0;
        var i = 0;
        while (i < s.Length)
        {
            if (!IsLineBreak(s[i])) { i++; continue; }
            lines.Add(s[start..i]);
            i += s[i] == '\r' && i + 1 < s.Length && s[i + 1] == '\n' ? 2 : 1;
            start = i;
        }
        if (start < s.Length) lines.Add(s[start..]);
        return lines;
    }

    // ───────────── пробельные знаки: str.isspace(), \s у re, strip() и split() без аргумента ─────────────

    /// <summary>str.isspace() для одного знака Unicode (по таблице, снятой с Python).</summary>
    public static bool IsSpace(int cp)
    {
        // Быстрый путь: все знаки до U+007F — перечень из девяти знаков и пробел
        if (cp < 0x80) return cp == 0x20 || (cp >= 0x09 && cp <= 0x0D) || (cp >= 0x1C && cp <= 0x1F);
        var ranges = TextTables.SpaceRanges;
        for (var i = 0; i < ranges.Length; i += 2)
            if (cp >= ranges[i] && cp <= ranges[i + 1]) return true;
        return false;
    }

    /// <summary>str.strip() без аргумента: срез пробельных знаков с обоих концов.</summary>
    public static string Strip(string s)
    {
        var start = 0;
        var end = s.Length;
        // все пробельные знаки лежат в основной плоскости, поэтому единицы UTF-16 годятся
        while (start < end && IsSpace(s[start])) start++;
        while (end > start && IsSpace(s[end - 1])) end--;
        return s[start..end];
    }

    /// <summary>str.rstrip(знак): срез одного заданного знака с правого конца.</summary>
    public static string RStripChar(string s, char c)
    {
        var end = s.Length;
        while (end > 0 && s[end - 1] == c) end--;
        return s[..end];
    }

    /// <summary>str.lstrip() без аргумента: срез пробельных знаков слева.</summary>
    public static string LStrip(string s)
    {
        var start = 0;
        // все пробельные знаки лежат в основной плоскости, поэтому единицы UTF-16 годятся
        while (start < s.Length && IsSpace(s[start])) start++;
        return s[start..];
    }

    /// <summary>str.lstrip(набор): срез слева любых знаков набора. Набор — знаки основной плоскости (так у всех вызовов).</summary>
    public static string LStripChars(string s, string chars)
    {
        var start = 0;
        while (start < s.Length && chars.Contains(s[start])) start++;
        return s[start..];
    }

    /// <summary>str.split() без аргумента: слова между пробельными знаками, пустых нет.</summary>
    public static List<string> SplitWhitespace(string s)
    {
        var words = new List<string>();
        var i = 0;
        while (i < s.Length)
        {
            while (i < s.Length && IsSpace(s[i])) i++;
            var start = i;
            while (i < s.Length && !IsSpace(s[i])) i++;
            if (i > start) words.Add(s[start..i]);
        }
        return words;
    }

    /// <summary>' '.join(s.split()): слова через одиночный пробел.</summary>
    public static string JoinWords(string s) => string.Join(' ', SplitWhitespace(s));

    // ───────────── десятичные цифры: \d у re и int() ─────────────

    /// <summary>Десятичная цифра Unicode (как str.isdecimal): значение 0..9 или -1.</summary>
    public static int DecimalValue(int cp)
    {
        if (cp < 0x80) return cp >= '0' && cp <= '9' ? cp - '0' : -1;
        var starts = TextTables.DigitStarts;
        var index = Array.BinarySearch(starts, cp);
        if (index < 0) index = ~index - 1;
        if (index < 0) return -1;
        var offset = cp - starts[index];
        return offset < 10 ? offset : -1;
    }

    /// <summary>
    /// int(строка цифр) у Python: любые десятичные цифры Unicode. Больше 4300 знаков Python отказывает (ValueError),
    /// у тела это отказ кодом 70. Результат — большое целое: Python-целое не ограничено 64 битами.
    /// </summary>
    public static BigInteger ParseDecimal(string digits)
    {
        // Python считает ЦИФРЫ (знаки Unicode), а не единицы UTF-16; ведущие нули тоже в счёте
        if (Length(digits) > 4300) throw new InvalidOperationException("число длиннее 4300 знаков: int() у Python здесь отказывает");
        BigInteger value = 0;
        for (var i = 0; i < digits.Length;)
        {
            var cp = CodePointAt(digits, i, out var width);
            var digit = DecimalValue(cp);
            if (digit < 0) throw new InvalidOperationException("в числе не десятичная цифра");
            value = value * 10 + digit;
            i += width;
        }
        return value;
    }

    // ───────────── регистр: str.lower() и str.upper() по полным таблицам ─────────────

    private const int CapitalSigma = 0x3A3;

    /// <summary>
    /// str.lower(): полная таблица плюс правило конечной сигмы. Прописная Σ (U+03A3) даёт «ς», если перед ней
    /// (мимо знаков Case_Ignorable) стоит знак Cased, а после неё (мимо Case_Ignorable) знака Cased нет; иначе «σ».
    /// Множества сняты с Python пробами по каждому знаку (tools/gen-text-tables.py); знаки вне основной плоскости идут по кодовым точкам.
    /// </summary>
    public static string Lower(string s)
    {
        var sb = new StringBuilder(s.Length);
        for (var i = 0; i < s.Length;)
        {
            var cp = CodePointAt(s, i, out var width);
            if (cp == CapitalSigma)
                sb.Append(IsFinalSigma(s, i, width) ? 'ς' : 'σ');
            else if (cp < 0x80)
                sb.Append(cp >= 'A' && cp <= 'Z' ? (char)(cp + 32) : (char)cp);
            else
            {
                var index = Array.BinarySearch(TextTables.LowerKeys, cp);
                if (index >= 0) sb.Append(TextTables.LowerValues[index]);
                else sb.Append(s, i, width);
            }
            i += width;
        }
        return sb.ToString();
    }

    private static bool InRanges(int[] ranges, int cp)
    {
        // пары (первый, последний) по возрастанию: ищем последнюю пару, чей первый знак не больше cp
        var lo = 0;
        var hi = ranges.Length / 2 - 1;
        while (lo <= hi)
        {
            var mid = (lo + hi) / 2;
            if (cp < ranges[mid * 2]) hi = mid - 1;
            else if (cp > ranges[mid * 2 + 1]) lo = mid + 1;
            else return true;
        }
        return false;
    }

    private static bool IsFinalSigma(string s, int at, int width)
    {
        // назад мимо Case_Ignorable до первого знака: он должен быть Cased
        var j = at;
        var cased = false;
        while (j > 0)
        {
            var start = j - 1;
            if (char.IsLowSurrogate(s[start]) && start > 0 && char.IsHighSurrogate(s[start - 1])) start--;
            var cp = CodePointAt(s, start, out _);
            j = start;
            if (InRanges(TextTables.CaseIgnorableRanges, cp)) continue;
            cased = InRanges(TextTables.CasedRanges, cp);
            break;
        }
        if (!cased) return false;
        // вперёд мимо Case_Ignorable: следующий знак не должен быть Cased
        for (var k = at + width; k < s.Length;)
        {
            var cp = CodePointAt(s, k, out var w);
            k += w;
            if (InRanges(TextTables.CaseIgnorableRanges, cp)) continue;
            return !InRanges(TextTables.CasedRanges, cp);
        }
        return true;
    }

    /// <summary>str.upper(): контекста у верхнего регистра нет, берётся полная таблица (с многознаковыми результатами).</summary>
    public static string Upper(string s) => MapCase(s, TextTables.UpperKeys, TextTables.UpperValues, 'a', 'z', -32);

    private static string MapCase(string s, int[] keys, string[] values, char asciiFrom, char asciiTo, int asciiShift)
    {
        var sb = new StringBuilder(s.Length);
        for (var i = 0; i < s.Length;)
        {
            var cp = CodePointAt(s, i, out var width);
            if (cp < 0x80)
                sb.Append(cp >= asciiFrom && cp <= asciiTo ? (char)(cp + asciiShift) : (char)cp);
            else
            {
                var index = Array.BinarySearch(keys, cp);
                if (index >= 0) sb.Append(values[index]);
                else sb.Append(s, i, width);
            }
            i += width;
        }
        return sb.ToString();
    }

    // ───────────── порядок: sorted() у Python сравнивает строки по знакам Unicode ─────────────

    /// <summary>Сравнение строк по кодовым точкам, как у Python: не по единицам UTF-16 и не по правилам языка.</summary>
    public static int CompareCodePoints(string a, string b)
    {
        var i = 0;
        var j = 0;
        while (i < a.Length && j < b.Length)
        {
            var x = CodePointAt(a, i, out var wa);
            var y = CodePointAt(b, j, out var wb);
            if (x != y) return x < y ? -1 : 1;
            i += wa;
            j += wb;
        }
        if (i < a.Length) return 1;
        return j < b.Length ? -1 : 0;
    }

    /// <summary>Порядок по кодовым точкам — для <c>OrderBy</c> (он устойчив: порядок равных сохраняется, как у sorted()).</summary>
    public static readonly IComparer<string> CodePointOrder = Comparer<string>.Create(CompareCodePoints);

    /// <summary>sorted(строки): по кодовым точкам, устойчиво.</summary>
    public static List<string> Sorted(IEnumerable<string> items) => items.OrderBy(x => x, CodePointOrder).ToList();

    // ───────────── печать значений: repr() строки и списка строк, json.dumps списка строк ─────────────

    /// <summary>
    /// str.isprintable() для одного знака Unicode — по таблице, снятой с самого Python (tools/gen-text-tables.py), а не по
    /// разрядам Юникода .NET: версии Юникода у Python и у .NET расходятся. Версия Python таблицы — TextTables.PythonVersion.
    /// </summary>
    public static bool IsPrintable(int cp) => InRanges(TextTables.PrintableRanges, cp);

    /// <summary>
    /// repr(строка) у Python: одинарные кавычки, а двойные — когда в строке есть одинарная и нет двойной; обратная косая и
    /// выбранная кавычка — с косой; \t, \n, \r — буквами; прочие знаки до U+0020 и U+007F — \xNN; знак вне ASCII как есть,
    /// если он печатаемый (<see cref="IsPrintable"/>), иначе \xNN, \uNNNN или \UNNNNNNNN (строчные шестнадцатеричные цифры).
    /// Пара суррогатов — один знак; одиночная половина пары непечатаемая и выходит как \uNNNN.
    /// </summary>
    public static string Repr(string s)
    {
        var sb = new StringBuilder(s.Length + 2);
        AppendRepr(sb, s);
        return sb.ToString();
    }

    /// <summary>repr(список строк) — так print() печатает список: «['ALL', 'CTA']», элементы через запятую с пробелом.</summary>
    public static string ReprList(IReadOnlyList<string> items)
    {
        var sb = new StringBuilder("[");
        for (var n = 0; n < items.Count; n++)
        {
            if (n > 0) sb.Append(", ");
            AppendRepr(sb, items[n]);
        }
        return sb.Append(']').ToString();
    }

    private static void AppendRepr(StringBuilder sb, string s)
    {
        var quote = s.Contains('\'') && !s.Contains('"') ? '"' : '\'';
        sb.Append(quote);
        for (var i = 0; i < s.Length;)
        {
            var cp = CodePointAt(s, i, out var width);
            if (cp == quote || cp == '\\') sb.Append('\\').Append((char)cp);
            else if (cp == '\t') sb.Append("\\t");
            else if (cp == '\n') sb.Append("\\n");
            else if (cp == '\r') sb.Append("\\r");
            else if (cp < 0x20 || cp == 0x7F) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp < 0x7F || IsPrintable(cp)) sb.Append(s, i, width);
            else if (cp <= 0xFF) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp <= 0xFFFF) sb.Append("\\u").Append(cp.ToString("x4", CultureInfo.InvariantCulture));
            else sb.Append("\\U").Append(cp.ToString("x8", CultureInfo.InvariantCulture));
            i += width;
        }
        sb.Append(quote);
    }

    /// <summary>
    /// json.dumps(список строк, ensure_ascii=False): «["a", "b"]», элементы через запятую с пробелом. С косой — кавычка и
    /// обратная косая; \n, \r, \t, \b, \f — буквами; прочие знаки до U+0020 — \u00NN (строчные цифры). U+007F и всё вне ASCII —
    /// как есть.
    /// </summary>
    public static string JsonDumpsList(IReadOnlyList<string> items)
    {
        var sb = new StringBuilder("[");
        for (var n = 0; n < items.Count; n++)
        {
            if (n > 0) sb.Append(", ");
            sb.Append('"');
            foreach (var c in items[n])
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    case '\b': sb.Append("\\b"); break;
                    case '\f': sb.Append("\\f"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            sb.Append('"');
        }
        return sb.Append(']').ToString();
    }

    // ───────────── форматирование полей f-строки: {x:6}, {x:.1f}, ", ".join ─────────────

    /// <summary>
    /// f"{x:N}" у Python: строка — влево, добивка пробелами до N знаков Unicode; целое — вправо; None —
    /// TypeError (у None нет формата с шириной).
    /// </summary>
    public static string FormatWidth(object? value, int width) => value switch
    {
        string s => s + new string(' ', Math.Max(0, width - Length(s))),
        long or BigInteger => Show(value).PadLeft(width),
        null => throw new PyError("TypeError", "unsupported format string passed to NoneType.__format__"),
        _ => throw new InvalidOperationException($"значение типа {value.GetType().Name} не форматируется"),
    };

    /// <summary>
    /// f"{x:.Nf}" у Python: десятичная запись с N знаками после точки, округлённая к ближайшему, при равенстве — к чётному,
    /// по ТОЧНОМУ двоичному значению числа (30.5 → «30», 2.5 → «2», 0.125 с N=2 → «0.12»). Знак — по знаковому разряду,
    /// как у Python: −0.0 и −0.4 при N=0 дают «-0». Бесконечности и «не число» — inf, -inf, nan.
    /// </summary>
    public static string FormatFixed(double value, int decimals)
    {
        if (double.IsNaN(value)) return "nan";
        if (double.IsPositiveInfinity(value)) return "inf";
        if (double.IsNegativeInfinity(value)) return "-inf";
        // value = mantissa · 2^exponent точно; mantissa — целое до 53 разрядов
        var bits = BitConverter.DoubleToInt64Bits(value);
        var exponentBits = (int)((bits >> 52) & 0x7FF);
        var fraction = bits & 0xFFFFFFFFFFFFFL;
        BigInteger mantissa = exponentBits == 0 ? fraction : fraction | (1L << 52);
        var exponent = exponentBits == 0 ? -1074 : exponentBits - 1075;
        var scaled = mantissa * BigInteger.Pow(10, decimals);
        BigInteger rounded;
        if (exponent >= 0)
        {
            rounded = scaled << exponent;
        }
        else
        {
            var divisor = BigInteger.One << -exponent;
            rounded = BigInteger.DivRem(scaled, divisor, out var remainder);
            var twice = remainder * 2;
            if (twice > divisor || (twice == divisor && !rounded.IsEven)) rounded += 1;
        }
        var digits = rounded.ToString(CultureInfo.InvariantCulture);
        if (decimals > 0)
        {
            digits = digits.PadLeft(decimals + 1, '0');
            digits = digits[..^decimals] + "." + digits[^decimals..];
        }
        return (double.IsNegative(value) ? "-" : "") + digits;
    }

    /// <summary>
    /// разделитель.join(значения) у Python: элемент не строка — TypeError с его номером и видом, как у Python
    /// («sequence item 0: expected str instance, NoneType found»).
    /// </summary>
    public static string JoinStr(string separator, IEnumerable<object?> items)
    {
        var parts = new List<string>();
        foreach (var item in items)
        {
            if (item is not string s)
                throw new PyError("TypeError", $"sequence item {parts.Count}: expected str instance, {TypeName(item)} found");
            parts.Add(s);
        }
        return string.Join(separator, parts);
    }

    /// <summary>Имя вида значения поля у Python (поле базы — long, string или null) — для текста ошибок.</summary>
    public static string TypeName(object? value) => value switch
    {
        null => "NoneType",
        long or BigInteger => "int",
        string => "str",
        bool => "bool",
        double => "float",
        _ => value.GetType().Name,
    };
}

/// <summary>
/// Исключение Python, повторённое телом там, где прежний скрипт падал или ловил ошибку: вид (TypeError, AttributeError…)
/// и текст отдельно. Message — «вид: текст», как последняя строка трассировки; Text — str(e), как его печатает
/// ветка `except Exception as e` у скрипта.
/// </summary>
internal sealed class PyError(string kind, string text) : InvalidOperationException($"{kind}: {text}")
{
    /// <summary>str(e) у Python — текст без вида.</summary>
    public string Text { get; } = text;
}

/// <summary>
/// Вывод тела: каждая строка сразу уходит байтами UTF-8 без BOM в свой поток процесса и сбрасывается —
/// искатель работает долго, и человек видит строки по мере появления, а не в конце.
/// Конец строки только «\n»: Console.WriteLine подставил бы системный и разошёлся бы со сверкой по байтам.
/// </summary>
internal sealed class BodyOutput
{
    private static readonly UTF8Encoding Utf8 = new(false);
    private Stream? _stdout;
    private Stream? _stderr;

    public void Print(string line = "") => Write(ref _stdout, Console.OpenStandardOutput, line);

    public void PrintErr(string line) => Write(ref _stderr, Console.OpenStandardError, line);

    private static void Write(ref Stream? stream, Func<Stream> open, string line)
    {
        stream ??= open();
        var bytes = Utf8.GetBytes(line + "\n");
        stream.Write(bytes, 0, bytes.Length);
        stream.Flush();
    }

    /// <summary>Строки уже сброшены при печати; метод остаётся для вызывающего кода и досбрасывает потоки.</summary>
    public void Flush()
    {
        _stdout?.Flush();
        _stderr?.Flush();
    }
}
