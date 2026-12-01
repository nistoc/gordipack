using System.Text;

namespace GordiWall;

/// <summary>
/// Свёртка регистра (имя CaseFold, потому что имя Fold в сборке уже занято классом отпечатков) так, как её делает str.casefold() Python: полная, по таблице <see cref="FoldTable"/>,
/// которую порождает tools/gen-fold-table.py. ToLowerInvariant не годится: он не знает «ß» → «ss» и прочих
/// многознаковых свёрток, и поиск расходился бы с прежним скриптом.
/// </summary>
internal static class CaseFold
{
    /// <summary>Имя функции свёртки в базе — одной строкой, чтобы запрос и регистрация не разошлись.</summary>
    public const string SqlName = "fold";

    public static string Apply(string text)
    {
        var sb = new StringBuilder(text.Length);
        for (var i = 0; i < text.Length; i++)
        {
            var c = text[i];
            int cp = c;
            var width = 1;
            // суррогатная пара — один знак Unicode; одиночная половина остаётся как есть
            if (char.IsHighSurrogate(c) && i + 1 < text.Length && char.IsLowSurrogate(text[i + 1]))
            {
                cp = char.ConvertToUtf32(c, text[i + 1]);
                width = 2;
            }
            // Быстрый путь: латиница в нижнем регистре и знаки ниже «A» таблицей не меняются
            var index = cp < 0x41 || (cp >= 0x61 && cp <= 0x7A) ? -1 : Array.BinarySearch(FoldTable.Keys, cp);
            if (index >= 0) sb.Append(FoldTable.Values[index]);
            else sb.Append(text, i, width);
            i += width - 1;
        }
        return sb.ToString();
    }
}
