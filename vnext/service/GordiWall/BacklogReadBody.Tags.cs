using System.Globalization;
using System.Numerics;
using System.Text;
using PyList = System.Collections.Generic.List<object?>;

namespace GordiWall;

/// <summary>
/// Тело «backlog-read», поле tags карточки. Скрипт читает его как json.loads(tags or "[]") и печатает то, что получил:
/// в списке — str() каждого элемента, в показе карточки — ", ".join(...). Поле может быть испорчено прямой записью
/// в базу, поэтому здесь повторены правила самого Python: что json.loads принимает (в том числе NaN, Infinity,
/// -Infinity и числа любой длины), какого вида значение выходит и как Python его записывает (repr дробного числа,
/// строки, списка и словаря). Значения: string, BigInteger (int), double (float), bool, null (None), PyList, PyDict.
/// </summary>
internal static partial class BacklogReadBody
{
    /// <summary>Один элемент того, что скрипт обходит в поле tags: его запись и имя вида Python, если это не строка.</summary>
    private readonly record struct TagItem(string Text, string? OtherType);

    /// <summary>Текст поля не разбирается как JSON (у Python — json.decoder.JSONDecodeError).</summary>
    internal sealed class JsonTextError : Exception;

    /// <summary>Словарь Python из JSON: ключи в порядке первого появления, значение — от последнего повтора ключа.</summary>
    internal sealed class PyDict
    {
        public readonly List<string> Keys = new();
        public readonly Dictionary<string, object?> Values = new(StringComparer.Ordinal);

        public void Set(string key, object? value)
        {
            if (!Values.ContainsKey(key)) Keys.Add(key);
            Values[key] = value;
        }
    }

    /// <summary>
    /// json.loads(tags or "[]") и обход результата: список — его элементы; словарь — его ключи; строка — её знаки.
    /// Число, булево и null обходу не поддаются (у Python TypeError) — возвращается null и имя вида в <paramref name="scalarType"/>.
    /// Текст, который не разбирается как JSON, — падение скрипта (json.decoder.JSONDecodeError).
    /// </summary>
    private static List<TagItem>? TagItems(object? tags, out string scalarType)
    {
        scalarType = "";
        var text = PyText.Truthy(tags) ? PyText.Show(tags) : "[]";
        object? root;
        try
        {
            root = PyJsonReader.Loads(text);
        }
        catch (JsonTextError)
        {
            // Текст сообщения у Python свой (место и ожидание разборщика) — он здесь не повторяется, повторяется класс
            throw new PyFailure("json.decoder.JSONDecodeError: поле tags карточки не разбирается как JSON");
        }
        var items = new List<TagItem>();
        switch (root)
        {
            case PyList list:
                foreach (var el in list) items.Add(new TagItem(PyStr(el), el is string ? null : PyTypeName(el)));
                return items;
            case PyDict dict:
                foreach (var key in dict.Keys) items.Add(new TagItem(key, null));
                return items;
            case string s:
                for (var i = 0; i < s.Length;)
                {
                    PyText.CodePointAt(s, i, out var width);
                    items.Add(new TagItem(s.Substring(i, width), null));
                    i += width;
                }
                return items;
            default:
                scalarType = PyTypeName(root);
                return null;
        }
    }

    // ───────────── разбор: json.loads ─────────────

    /// <summary>
    /// Разбор текста JSON по правилам json.loads Python: пробелы — только пробел, табуляция, перевод строки и возврат каретки;
    /// сверх стандарта принимаются NaN, Infinity и -Infinity; число с дробной частью или порядком — float, иначе int любой длины;
    /// в строке запрещены управляющие знаки, одиночная половина суррогатной пары в \u допустима; хвост после значения — ошибка.
    /// Тем же разбором тело feed-read судит теги записки (FeedReadBody.HasTag), а тело feed-write печатает теги отбора
    /// --to-me (FeedWriteBody.TagsText): поэтому разборщик, его ошибка и словарь — internal, а не private.
    /// </summary>
    internal sealed class PyJsonReader(string s)
    {
        // Глубже Python сам падает RecursionError на глубине, зависящей от машины; здесь предел — защита стека службы
        private const int MaxDepth = 400;
        private int _i;
        private int _depth;

        public static object? Loads(string text)
        {
            if (text.Length > 0 && text[0] == '﻿') throw new JsonTextError();
            var reader = new PyJsonReader(text);
            reader.SkipWhitespace();
            var value = reader.ReadValue();
            reader.SkipWhitespace();
            if (reader._i != text.Length) throw new JsonTextError();
            return value;
        }

        private void SkipWhitespace()
        {
            while (_i < s.Length && s[_i] is ' ' or '\t' or '\n' or '\r') _i++;
        }

        private static bool IsDigit(char c) => c is >= '0' and <= '9';

        private bool At(string word) => string.CompareOrdinal(s, _i, word, 0, word.Length) == 0;

        private object? ReadValue()
        {
            if (_i >= s.Length) throw new JsonTextError();
            switch (s[_i])
            {
                case '"':
                    _i++;
                    return ReadString();
                case '{':
                    return ReadObject();
                case '[':
                    return ReadArray();
                case 'n' when At("null"):
                    _i += 4;
                    return null;
                case 't' when At("true"):
                    _i += 4;
                    return true;
                case 'f' when At("false"):
                    _i += 5;
                    return false;
                case 'N' when At("NaN"):
                    _i += 3;
                    return double.NaN;
                case 'I' when At("Infinity"):
                    _i += 8;
                    return double.PositiveInfinity;
                case '-' when At("-Infinity"):
                    _i += 9;
                    return double.NegativeInfinity;
                default:
                    return ReadNumber();
            }
        }

        /// <summary>Число: -?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]+)? — дробная часть и порядок берутся, только если за ними есть цифра.</summary>
        private object ReadNumber()
        {
            var start = _i;
            if (_i < s.Length && s[_i] == '-') _i++;
            if (_i >= s.Length) throw new JsonTextError();
            if (s[_i] == '0') _i++;
            else if (s[_i] is >= '1' and <= '9')
                while (_i < s.Length && IsDigit(s[_i])) _i++;
            else throw new JsonTextError();

            var isFloat = false;
            if (_i + 1 < s.Length && s[_i] == '.' && IsDigit(s[_i + 1]))
            {
                isFloat = true;
                _i += 2;
                while (_i < s.Length && IsDigit(s[_i])) _i++;
            }
            if (_i < s.Length && s[_i] is 'e' or 'E')
            {
                var j = _i + 1;
                if (j < s.Length && s[j] is '+' or '-') j++;
                if (j < s.Length && IsDigit(s[j]))
                {
                    isFloat = true;
                    while (j < s.Length && IsDigit(s[j])) j++;
                    _i = j;
                }
            }
            var text = s.Substring(start, _i - start);
            // float(...) Python: ближайшее представимое, сверх предела — бесконечность, а не ошибка
            if (isFloat) return double.Parse(text, NumberStyles.Float, CultureInfo.InvariantCulture);
            return BigInteger.Parse(text, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        }

        /// <summary>Строка после открывающей кавычки. Пара 😀 остаётся парой (в UTF-16 это и есть один знак Python).</summary>
        private string ReadString()
        {
            var sb = new StringBuilder();
            while (true)
            {
                if (_i >= s.Length) throw new JsonTextError();
                var c = s[_i++];
                if (c == '"') return sb.ToString();
                if (c < ' ') throw new JsonTextError();
                if (c != '\\')
                {
                    sb.Append(c);
                    continue;
                }
                if (_i >= s.Length) throw new JsonTextError();
                var escape = s[_i++];
                switch (escape)
                {
                    case '"': sb.Append('"'); break;
                    case '\\': sb.Append('\\'); break;
                    case '/': sb.Append('/'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'n': sb.Append('\n'); break;
                    case 'r': sb.Append('\r'); break;
                    case 't': sb.Append('\t'); break;
                    case 'u': sb.Append((char)ReadHex4()); break;
                    default: throw new JsonTextError();
                }
            }
        }

        private int ReadHex4()
        {
            if (_i + 4 > s.Length) throw new JsonTextError();
            var value = 0;
            for (var k = 0; k < 4; k++)
            {
                var c = s[_i++];
                var digit = c switch
                {
                    >= '0' and <= '9' => c - '0',
                    >= 'a' and <= 'f' => c - 'a' + 10,
                    >= 'A' and <= 'F' => c - 'A' + 10,
                    _ => throw new JsonTextError(),
                };
                value = value * 16 + digit;
            }
            return value;
        }

        private void Enter()
        {
            if (++_depth > MaxDepth)
                throw new NotSupportedException($"поле tags карточки вложено глубже {MaxDepth} уровней: такой разбор здесь не повторяется");
        }

        private PyList ReadArray()
        {
            Enter();
            _i++;
            var list = new PyList();
            SkipWhitespace();
            if (_i < s.Length && s[_i] == ']')
            {
                _i++;
                _depth--;
                return list;
            }
            while (true)
            {
                list.Add(ReadValue());
                SkipWhitespace();
                if (_i >= s.Length) throw new JsonTextError();
                var c = s[_i++];
                if (c == ']') break;
                if (c != ',') throw new JsonTextError();
                // Запятая перед закрывающей скобкой — ошибка: следующий ReadValue не примет «]»
                SkipWhitespace();
            }
            _depth--;
            return list;
        }

        private PyDict ReadObject()
        {
            Enter();
            _i++;
            var dict = new PyDict();
            SkipWhitespace();
            if (_i < s.Length && s[_i] == '}')
            {
                _i++;
                _depth--;
                return dict;
            }
            while (true)
            {
                // Ключ — только строка в двойных кавычках
                if (_i >= s.Length || s[_i] != '"') throw new JsonTextError();
                _i++;
                var key = ReadString();
                SkipWhitespace();
                if (_i >= s.Length || s[_i] != ':') throw new JsonTextError();
                _i++;
                SkipWhitespace();
                dict.Set(key, ReadValue());
                SkipWhitespace();
                if (_i >= s.Length) throw new JsonTextError();
                var c = s[_i++];
                if (c == '}') break;
                if (c != ',') throw new JsonTextError();
                SkipWhitespace();
            }
            _depth--;
            return dict;
        }
    }

    // ───────────── запись: str() и repr() Python ─────────────

    /// <summary>Имя вида значения у Python — для текста TypeError. Internal: тем же видом тело feed-write судит теги
    /// записки в отборе --to-me (FeedWriteBody.ReadToMe.cs).</summary>
    internal static string PyTypeName(object? value) => value switch
    {
        null => "NoneType",
        string => "str",
        bool => "bool",
        BigInteger => "int",
        double => "float",
        PyDict => "dict",
        _ => "list",
    };

    /// <summary>str() Python: строка — как есть, остальное — repr. Internal — для того же тела feed-write.</summary>
    internal static string PyStr(object? value)
    {
        if (value is string s) return s;
        var sb = new StringBuilder();
        AppendRepr(sb, value);
        return sb.ToString();
    }

    private static void AppendRepr(StringBuilder sb, object? value)
    {
        switch (value)
        {
            case null:
                sb.Append("None");
                break;
            case bool b:
                sb.Append(b ? "True" : "False");
                break;
            case BigInteger n:
                sb.Append(n.ToString(CultureInfo.InvariantCulture));
                break;
            case double d:
                sb.Append(FloatRepr(d));
                break;
            case string s:
                AppendStringRepr(sb, s);
                break;
            case PyDict dict:
                sb.Append('{');
                for (var i = 0; i < dict.Keys.Count; i++)
                {
                    if (i > 0) sb.Append(", ");
                    AppendStringRepr(sb, dict.Keys[i]);
                    sb.Append(": ");
                    AppendRepr(sb, dict.Values[dict.Keys[i]]);
                }
                sb.Append('}');
                break;
            case PyList list:
                sb.Append('[');
                for (var i = 0; i < list.Count; i++)
                {
                    if (i > 0) sb.Append(", ");
                    AppendRepr(sb, list[i]);
                }
                sb.Append(']');
                break;
            default:
                throw new NotSupportedException($"значение вида {value.GetType().Name} в поле tags: его запись у Python здесь не повторяется");
        }
    }

    /// <summary>
    /// repr() дробного числа Python: кратчайшая запись, из которой число восстанавливается точно. Показатель (вид «1e+16»,
    /// «1e-05») — когда десятичная точка стоит левее четвёртого нуля после запятой или правее шестнадцатой цифры; иначе обычная
    /// запись, у целого значения — с хвостом «.0». Бесконечности и «не число» — inf, -inf, nan.
    /// </summary>
    private static string FloatRepr(double d)
    {
        if (double.IsNaN(d)) return "nan";
        if (double.IsPositiveInfinity(d)) return "inf";
        if (double.IsNegativeInfinity(d)) return "-inf";
        var sign = double.IsNegative(d) ? "-" : "";
        // Кратчайшие цифры даёт среда; её собственный вид (порог показателя, буква E) разбирается на цифры и место точки
        var shortest = Math.Abs(d).ToString("R", CultureInfo.InvariantCulture);
        var e = shortest.IndexOf('E');
        var mantissa = e < 0 ? shortest : shortest[..e];
        var exponent = e < 0 ? 0 : int.Parse(shortest[(e + 1)..], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        var dot = mantissa.IndexOf('.');
        var digits = dot < 0 ? mantissa : mantissa.Remove(dot, 1);
        // point — сколько цифр стоит левее десятичной точки (отрицательное — нули сразу после неё)
        var point = (dot < 0 ? mantissa.Length : dot) + exponent;
        var leading = 0;
        while (leading < digits.Length && digits[leading] == '0') leading++;
        digits = digits[leading..].TrimEnd('0');
        point -= leading;
        if (digits.Length == 0) return sign + "0.0";

        if (point <= -4 || point > 16)
        {
            var power = point - 1;
            var head = digits.Length == 1 ? digits : digits[..1] + "." + digits[1..];
            return $"{sign}{head}e{(power < 0 ? "-" : "+")}{Math.Abs(power).ToString("00", CultureInfo.InvariantCulture)}";
        }
        if (point <= 0) return sign + "0." + new string('0', -point) + digits;
        if (point >= digits.Length) return sign + digits + new string('0', point - digits.Length) + ".0";
        return sign + digits[..point] + "." + digits[point..];
    }

    /// <summary>
    /// repr() строки Python: одинарные кавычки, а двойные — когда в строке есть одинарная и нет двойной; обратная черта и
    /// выбранная кавычка — с чертой; \t, \n, \r — буквами; прочие управляющие и непечатаемые знаки — \xNN, \uNNNN, \UNNNNNNNN.
    /// Непечатаемое у Python — разряды «прочее» и «разделители» Юникода, кроме обычного пробела.
    /// </summary>
    private static void AppendStringRepr(StringBuilder sb, string s)
    {
        var quote = s.Contains('\'') && !s.Contains('"') ? '"' : '\'';
        sb.Append(quote);
        for (var i = 0; i < s.Length;)
        {
            int cp;
            var width = 1;
            if (char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1]))
            {
                cp = char.ConvertToUtf32(s[i], s[i + 1]);
                width = 2;
            }
            else
            {
                cp = s[i];
            }

            if (cp == quote || cp == '\\') sb.Append('\\').Append((char)cp);
            else if (cp == '\t') sb.Append("\\t");
            else if (cp == '\n') sb.Append("\\n");
            else if (cp == '\r') sb.Append("\\r");
            else if (cp < ' ' || cp == 0x7F) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp < 0x7F || IsPrintable(cp)) sb.Append(s, i, width);
            else if (cp <= 0xFF) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp <= 0xFFFF) sb.Append("\\u").Append(cp.ToString("x4", CultureInfo.InvariantCulture));
            else sb.Append("\\U").Append(cp.ToString("x8", CultureInfo.InvariantCulture));
            i += width;
        }
        sb.Append(quote);
    }

    private static bool IsPrintable(int cp) => CharUnicodeInfo.GetUnicodeCategory(cp) is not
        (UnicodeCategory.Control or UnicodeCategory.Format or UnicodeCategory.Surrogate or UnicodeCategory.PrivateUse
        or UnicodeCategory.OtherNotAssigned or UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator
        or UnicodeCategory.SpaceSeparator);
}
