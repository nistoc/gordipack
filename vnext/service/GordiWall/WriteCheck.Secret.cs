using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Пароль или ключ доступа в тексте. Записи читают все роли, они едут в копию базы и в выгрузки: вынутый потом пароль
/// уже разошёлся. Ловится узнаваемый вид, а не слово «пароль» в прозе. Заглушка вместо значения — не пароль: на записях
/// живого контура образец без этого правила запрещал бы каждое сохранение раздела, где есть учебный пример.
/// Само значение не печатается: вывод команды тоже остаётся в записи разговора.
/// </summary>
internal sealed class SecretCheck : IWriteCheck
{
    // Предел на один образец: застрявший разбор — «проверка не выполнилась», а не застрявшая запись
    private static readonly TimeSpan Limit = TimeSpan.FromSeconds(2);

    /// <summary>Виды, у которых значение (первая группа) судится отдельно. Слово слева не отсекается: POSTGRES_PASSWORD.</summary>
    private static readonly (string Kind, Regex Form)[] Valued =
    [
        ("пароль после password= или pwd=",
         Form(@"(?i)(?:password|pwd)[^\S\r\n]*=(?!=)[^\S\r\n]*[""'`]?([^\s;""'`,)]+)")),
        ("пароль в адресе", Form(@"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]{1,60}:([^\s/@]+)@")),
    ];

    /// <summary>Виды, узнаваемые сами по себе.</summary>
    private static readonly (string Kind, Regex Form)[] Whole =
    [
        ("закрытый ключ", Form(@"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----")),
        ("ключ GitHub", Form(@"\bgh[pousr]_[A-Za-z0-9]{30,}")),
        ("ключ GitHub", Form(@"\bgithub_pat_[A-Za-z0-9_]{30,}")),
        ("ключ GitLab", Form(@"\bglpat-[A-Za-z0-9_\-]{20,}")),
        ("ключ вида sk-", Form(@"\bsk-(?:ant-)?[A-Za-z0-9_\-]{24,}")),
        ("ключ AWS", Form(@"\bAKIA[0-9A-Z]{16}\b")),
        ("ключ Google", Form(@"\bAIza[0-9A-Za-z_\-]{35}")),
        ("токен JWT", Form(@"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ];

    // Короче шести знаков — «*», «=», «…» и прочие обрывки; пароли контура — печатные знаки ASCII
    private static readonly Regex Real = Form(@"\A[!-~]{6,}\z");
    // Последние две строки образца — имя из кода вместо значения: args.password, db_password, getpass(), os.environ[
    private static readonly Regex Placeholder = Form(
        @"\A(?:__\w+__|\$.*|%\w+%|[<{\[(*\\].*|.*(?:\*\*\*|\.\.\.|…).*|(?i:changeme|password|secret|пароль)"
        + @"|[A-Za-z_][\w.]*[._](?i:password|passwd|pwd)"
        + @"|[A-Za-z_][\w.]*(?:\[|\(|\(\).*))\z");

    public string Key => "secret";

    private static Regex Form(string pattern) => new(pattern, RegexOptions.CultureInvariant, Limit);

    public string? Refuse(CardsConn conn, WriteItem item)
    {
        var places = item.Texts.SelectMany(text => Find(text.Value).Select(f => $"{f.Kind} — {text.Field}, строка {f.Line}"))
            .Distinct().ToList();
        if (places.Count == 0) return null;
        return "в тексте пароль или ключ доступа (само значение здесь не печатается):\n"
               + string.Concat(places.Select(place => $"      · {place}\n"))
               + "   👉 убери значение, назови место, где оно лежит, и повтори команду\n"
               + "   👉 это пример или имя — напиши __ИМЯ__, <…> или $ИМЯ";
    }

    private static IEnumerable<(string Kind, int Line)> Find(string text)
    {
        foreach (var (kind, form) in Valued)
            foreach (Match m in form.Matches(text))
                if (Real.IsMatch(m.Groups[1].Value) && !Placeholder.IsMatch(m.Groups[1].Value))
                    yield return (kind, LineOf(text, m.Index));
        foreach (var (kind, form) in Whole)
            foreach (Match m in form.Matches(text))
                yield return (kind, LineOf(text, m.Index));
    }

    private static int LineOf(string text, int index) => text.AsSpan(0, index).Count('\n') + 1;
}
