using System.Globalization;
using System.Text;

namespace GordiWall;

/// <summary>
/// Правила текста Python, на которых прежние скрипты строили вывод. Вынесены отдельно, чтобы тело
/// не гадало, а звало одно место: расхождение в любой из этих мелочей видно в выводе сразу.
/// </summary>
internal static class PyText
{
    /// <summary>Как f-строка печатает значение поля: NULL — «None», число — десятичное, текст — как есть.</summary>
    public static string Show(object? value) => value switch
    {
        null => "None",
        long l => l.ToString(CultureInfo.InvariantCulture),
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
}

/// <summary>
/// Вывод тела: два буфера в памяти, а в конце — байты UTF-8 без BOM прямо в потоки процесса.
/// Конец строки только «\n»: Console.WriteLine подставил бы системный и разошёлся бы со сверкой по байтам.
/// </summary>
internal sealed class BodyOutput
{
    public StringBuilder Out { get; } = new();
    public StringBuilder Err { get; } = new();

    public void Print(string line = "") => Out.Append(line).Append('\n');
    public void PrintErr(string line) => Err.Append(line).Append('\n');

    public void Flush()
    {
        var utf8 = new UTF8Encoding(false);
        using (var stdout = Console.OpenStandardOutput())
        {
            var bytes = utf8.GetBytes(Out.ToString());
            stdout.Write(bytes, 0, bytes.Length);
            stdout.Flush();
        }
        using (var stderr = Console.OpenStandardError())
        {
            var bytes = utf8.GetBytes(Err.ToString());
            stderr.Write(bytes, 0, bytes.Length);
            stderr.Flush();
        }
    }
}
