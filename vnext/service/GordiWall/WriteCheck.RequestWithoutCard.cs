using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Просьба о работе без карточки: адресат назван, в тексте просят сделать, а номера карточки нет ни ключом --task, ни в
/// тексте. Только подсказка: на записках живого контура признак видит примерно две просьбы из пяти и ошибается один раз
/// из семи, поэтому отказывать по нему нельзя.
/// </summary>
internal sealed class RequestWithoutCardCheck : IWriteCheck
{
    private static readonly TimeSpan Limit = TimeSpan.FromSeconds(2);

    /// <summary>Чужие слова в записке — блок кода, «цитата», `команда` — не просьба пишущего.</summary>
    private static readonly Regex Quoted = Form(@"(?s)```.*?```|«[^»]{0,400}»|`[^`\n]*`");

    private static readonly Regex Ask = Form(
        @"(?i)(?<![а-яё])(?<!не )(?:прошу|просьба|нужно от тебя|от тебя нужно|тебе (?:надо|нужно))(?![а-яё])"
        + @"(?!\s*(?:снята|владельц|прежняя|:?\s*ничего))(?!\s+(?:из|о при[её]мке|назвать)\s)");

    /// <summary>Конец текста перед словом просьбы: «ничего не прошу», «не   прошу».</summary>
    private static readonly Regex Denied = Form(@"(?i)не\s*\z");

    /// <summary>Повелительные слова работы — только в первой строке: дальше ими пересказывают сделанное.</summary>
    private static readonly Regex Order = Form(
        @"(?i)(?<![а-яё])(?<!не )(?:почини|исправь|добавь|внеси|сними|прогони|обнови|поправь|проверь|поставь|перемерь"
        + @"|замени|допиши)(?:те)?(?![а-яё])");

    private static readonly Regex CardNumber = Form(
        @"(?i)(?:карточ\w*|backlog|задач\w*|пункт\w*)[\s.«№]*#?\d{2,}|issue\s*#?\d+|pull request\s*#?\d+|PR\s*#\d+");

    public string Key => "request-card";

    private static Regex Form(string pattern) => new(pattern, RegexOptions.CultureInvariant, Limit);

    public IReadOnlyList<string> After(CardsConn conn, WriteItem item, long number)
    {
        if ((item.Card is not null && !WriteChecks.BiteBroken("task-ignored")) || (item.Texts.Any(t => CardNumber.IsMatch(t.Value)) && !WriteChecks.BiteBroken("number-ignored")) || !item.Texts.Any(t => Asks(t.Value)))
            return [];
        var hand = PyText.Upper(item.Hand);
        // Владелец и прочие адресаты без строки в реестре карточек не ведут
        var role = item.To.FirstOrDefault(r => WriteChecks.BiteBroken("any-addressee") || (r != hand && conn.One("SELECT 1 FROM roles WHERE role = ?", r) is not null));
        if (role is null) return [];
        return
        [
            $"💡 похоже на просьбу о работе, а номера карточки нет: в очередь {role} она не попадёт",
            $"   👉 backlog.py add --role {role} --actor {hand} --title \"<что сделать>\" --body \"записка #{number}\" "
            + "--done-when \"<чем проверим>\"",
        ];
    }

    private static bool Asks(string text)
    {
        var own = (WriteChecks.BiteBroken("quote-kept") ? text : Quoted.Replace(text, ""));
        if (Ask.Match(own) is { Success: true } m && (WriteChecks.BiteBroken("denial-ignored") || !Denied.IsMatch(own[Math.Max(0, m.Index - 8)..m.Index]))) return true;
        return Order.IsMatch(WriteChecks.BiteBroken("order-anywhere") ? own : own.Split('\n').FirstOrDefault(line => PyText.Strip(line).Length > 0) ?? "");
    }
}
