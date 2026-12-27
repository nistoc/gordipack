using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Признак снятия правила: перенос с Python (scripts/rule_status.py). Один признак на контур:
/// по ТЕКСТУ правила (шапка снятия) и по ПОЛЮ статуса. Все три места, где скрипт спрашивает про поле
/// (revoked_of, две собственные копии в set-rule.py), здесь — одна функция <see cref="IsRevokedStatus"/>.
/// Ни одно выражение Python не заменено на Regex или Trim .NET: множества знаков у них другие,
/// разбор идёт вручную по кодовым точкам, а «буква слова» берётся из таблицы, снятой с самого Python.
/// </summary>
internal static class RuleStatus
{
    // ОТОЗВАН, ОТМЕН, НО и буквы выбора — кодовыми точками: ни подмены латиницей, ни зависимости от кодировки исходника
    private static readonly int[] RevokedStem = [0x41E, 0x422, 0x41E, 0x417, 0x412, 0x410, 0x41D];
    private static readonly int[] CancelledStem = [0x41E, 0x422, 0x41C, 0x415, 0x41D];
    private static readonly int[] CancelledTail = [0x41D, 0x41E];
    private const int LetterO = 0x41E, LetterA = 0x410, LetterE = 0x415, LetterYo = 0x401, NoEntrySign = 0x26D4;

    /// <summary>
    /// Действует ли правило — готовым выражением для именованных запросов (ReadQueries.Rules.cs), строка правила в них названа x.
    /// 1 — действует, 0 — снято (revoked) или заменено другим (superseded), NULL — поля состояния в базе нет, судит текст правила.
    /// </summary>
    public const string InForceSql = "(SELECT (SELECT status = 'active' FROM rules WHERE rule_key = x.rule_key) FROM (SELECT NULL AS status))";

    /// <summary>'status' in {r[1] for r in conn.execute("PRAGMA table_info(rules)")}: спрашивается у базы.</summary>
    public static bool HasStatusField(SqliteDb conn)
    {
        foreach (var row in conn.Query("PRAGMA table_info(rules)"))
            if (row[1] is string name && string.Equals(name, "status", StringComparison.Ordinal)) return true;
        return false;
    }

    /// <summary>Знак, на который отвечает re.fullmatch(r'\w', знак) у Python (таблица снята пробой по каждому знаку).</summary>
    public static bool IsWordChar(int cp)
    {
        var ranges = TextTables.WordRanges;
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

    /// <summary>
    /// bool(TOMBSTONE.match(текст)), где TOMBSTONE = ^\s*(?:⛔\s*)?(ОТОЗВАН[ОА]?|ОТМЕН[ЕЁ]НО)\b: шапка снятия в начале текста.
    /// Разбор по кодовым точкам: \s — str.isspace(), \b — граница по множеству \w Python (слово заканчивается на «Н»/«О»/«А»,
    /// то есть на знаке слова: граница есть, когда дальше конец текста или не-знак слова). «[ОА]?» с возвратом: если после
    /// необязательной буквы границы нет, возврат к варианту без неё тоже не даёт границы (следом стоит буква), поэтому отказ.
    /// </summary>
    public static bool IsRevokedBody(string text)
    {
        var i = SkipSpaces(text, 0);
        if (i < text.Length && text[i] == NoEntrySign)
            i = SkipSpaces(text, i + 1);
        var p = i;
        if (Literal(text, ref p, RevokedStem))
        {
            if (p < text.Length)
            {
                var cp = PyText.CodePointAt(text, p, out var width);
                if (cp is LetterO or LetterA) return WordEndsAt(text, p + width);
            }
            return WordEndsAt(text, p);
        }
        p = i;
        if (Literal(text, ref p, CancelledStem) && p < text.Length)
        {
            var cp = PyText.CodePointAt(text, p, out var width);
            if (cp is LetterE or LetterYo)
            {
                p += width;
                return Literal(text, ref p, CancelledTail) && WordEndsAt(text, p);
            }
        }
        return false;
    }

    /// <summary>bool(TOMBSTONE.match(body or '')): ложное значение даёт пустой текст; число или другой не-текст у Python — TypeError.</summary>
    public static bool IsRevokedBodyValue(object? body)
    {
        if (!PyText.Truthy(body)) return false;
        return body is string text
            ? IsRevokedBody(text)
            : throw new InvalidOperationException("в поле текста правила не текст: у скрипта здесь TypeError");
    }

    /// <summary>
    /// Поле статуса: (status or '').strip().lower() in REVOKED_VALUES. Единственное место на все три вызова скрипта.
    /// Значение не текстом (число) у скрипта даёт AttributeError; superseded и NULL — «не снято».
    /// </summary>
    public static bool IsRevokedStatus(object? status)
    {
        if (!PyText.Truthy(status)) return false;
        if (status is not string text)
            throw new InvalidOperationException("в поле статуса не текст: у скрипта здесь AttributeError");
        var value = PyText.Lower(PyText.Strip(text));
        // revoked · cancelled · canceled · отозвано (кириллица — кодовыми точками)
        return value is "revoked" or "cancelled" or "canceled"
               || string.Equals(value, "отозвано", StringComparison.Ordinal);
    }

    /// <summary>revoked_of(body, status, has_field)[0]: поле сильнее текста; текст читается только когда поля в базе нет вовсе.</summary>
    public static bool RevokedOf(object? body, object? status, bool hasField) =>
        hasField ? IsRevokedStatus(status) : IsRevokedBodyValue(body);

    private static int SkipSpaces(string text, int i)
    {
        while (i < text.Length)
        {
            var cp = PyText.CodePointAt(text, i, out var width);
            if (!PyText.IsSpace(cp)) break;
            i += width;
        }
        return i;
    }

    private static bool Literal(string text, ref int index, int[] wanted)
    {
        var p = index;
        foreach (var want in wanted)
        {
            if (p >= text.Length) return false;
            var cp = PyText.CodePointAt(text, p, out var width);
            if (cp != want) return false;
            p += width;
        }
        index = p;
        return true;
    }

    // \b после знака слова: граница есть, когда дальше конец текста или знак, не входящий в \w
    private static bool WordEndsAt(string text, int p) =>
        p >= text.Length || !IsWordChar(PyText.CodePointAt(text, p, out _));

    /// <summary>
    /// Тело-проба «rule-status-probe»: запрос {"in": путь, "out": путь, "mode": "body" | "status"}.
    /// Вход — строгий UTF-8 как есть (без приведения переводов строк), записи разделены знаком U+E000 (n разделителей — n+1 запись).
    /// Выход — по одному знаку «1» или «0» на запись, без перевода строки в конце.
    /// «body»: шапка снятия для записи как для текста правила; «status»: ответ по полю статуса (запись — значение поля, текст).
    /// </summary>
    public static int ProbeBody(JsonElement request, BodyOutput io)
    {
        if (request.ValueKind != JsonValueKind.Object) throw new BodyRequestException("запрос должен быть объектом JSON");
        var input = RequireString(request, "in");
        var output = RequireString(request, "out");
        var mode = RequireString(request, "mode");
        if (mode is not ("body" or "status"))
            throw new BodyRequestException($"режим «{mode}» неизвестен; есть: body, status");
        var text = SqliteNative.StrictUtf8.GetString(File.ReadAllBytes(input));
        var result = new StringBuilder();
        foreach (var record in text.Split(''))
        {
            var answer = mode == "body" ? IsRevokedBody(record) : IsRevokedStatus(record);
            result.Append(answer ? '1' : '0');
        }
        File.WriteAllBytes(output, new UTF8Encoding(false).GetBytes(result.ToString()));
        return 0;
    }

    private static string RequireString(JsonElement request, string key)
    {
        if (!request.TryGetProperty(key, out var v) || v.ValueKind != JsonValueKind.String)
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка)");
        return v.GetString()!;
    }
}
