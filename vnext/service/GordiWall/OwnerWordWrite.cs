using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Тело «owner-word», пишущие команды add и source: перенос с Python (vnext/prototype/owner-word.py, cmd_add и cmd_source).
/// Порядок печати, тексты, коды выхода, строки таблицы и вызовы искателя — как у прежнего скрипта.
/// Там, где скрипт падал трассировкой Python, тело отвечает отказом словами и кодом 70 (исключение уходит в Bodies.Run).
/// </summary>
internal static partial class OwnerWordBody
{
    /// <summary>sys.exit(код) после печати: прерывает команду, не трогая остальной вывод.</summary>
    private sealed class ScriptExit(int code) : Exception
    {
        public int Code { get; } = code;
    }

    private sealed record AddArgs(string Finder, string Python, string SaidAt, string Chat, string? Text, string? TextFile,
        string HeardBy, string? SourceFile, BigInteger? SourceLine, string? Note);

    private sealed record SourceArgs(string Finder, string Python, List<BigInteger> Ids, bool Apply);

    // Знак отказа искателя, по которому unverified_reason находит код
    private const string NotConfirmedLiteral = "НЕ ПОДТВЕРЖДЕНА (код ";

    // ───────────── разбор запроса ─────────────

    private static AddArgs ParseAdd(JsonElement request) => new(
        RequireString(request, "finder"), RequireString(request, "python"),
        RequireString(request, "said_at"), RequireString(request, "chat"),
        NullableString(request, "text"), NullableString(request, "text_file"),
        RequireString(request, "heard_by"), NullableString(request, "source_file"),
        NullableInteger(request, "source_line"), NullableString(request, "note"));

    private static SourceArgs ParseSource(JsonElement request)
    {
        var finder = RequireString(request, "finder");
        var python = RequireString(request, "python");
        if (!request.TryGetProperty("ids", out var ids) || ids.ValueKind != JsonValueKind.Array)
            throw new BodyRequestException("в запросе нужен ключ «ids» (массив целых чисел)");
        var list = new List<BigInteger>();
        foreach (var item in ids.EnumerateArray())
        {
            if (!TryJsonInteger(item, out var n))
                throw new BodyRequestException("в запросе ключ «ids» должен состоять из целых чисел");
            list.Add(n);
        }
        if (!request.TryGetProperty("apply", out var apply) || apply.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
            throw new BodyRequestException("в запросе нужен ключ «apply» (true или false)");
        return new SourceArgs(finder, python, list, apply.ValueKind == JsonValueKind.True);
    }

    private static string? NullableString(JsonElement request, string key)
    {
        if (!request.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.String or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (строка или null)");
        return v.ValueKind == JsonValueKind.Null ? null : v.GetString();
    }

    private static BigInteger? NullableInteger(JsonElement request, string key)
    {
        if (!request.TryGetProperty(key, out var v) || v.ValueKind is not (JsonValueKind.Number or JsonValueKind.Null))
            throw new BodyRequestException($"в запросе нужен ключ «{key}» (целое число или null)");
        if (v.ValueKind == JsonValueKind.Null) return null;
        return TryJsonInteger(v, out var n) ? n : throw new BodyRequestException($"в запросе ключ «{key}» должен быть целым числом");
    }

    // ───────────── мелочи скрипта ─────────────

    /// <summary>now_utc(): «ГГГГ-ММ-ДД ЧЧ:ММ:СС UTC», время UTC, взятое запросом к системе.</summary>
    private static string NowUtc() =>
        DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture) + " UTC";

    private static string Num(long n) => n.ToString(CultureInfo.InvariantCulture);

    /// <summary>open(путь, encoding='utf-8').read(): строгий UTF-8, метка порядка байтов остаётся знаком, «\r\n» и «\r» → «\n».</summary>
    private static string ReadTextFile(string path)
    {
        var text = SqliteNative.StrictUtf8.GetString(File.ReadAllBytes(path));
        return text.Replace("\r\n", "\n").Replace('\r', '\n');
    }

    private static string Stringify(object? value) =>
        value as string ?? throw new InvalidOperationException("в поле базы не текст: у скрипта здесь упала бы трассировка");

    // sqlite3.IntegrityError у Python — основной код ошибки 19 (SQLITE_CONSTRAINT) со всеми расширенными
    private static bool IsIntegrityError(SqliteException e) => (e.Code & 0xFF) == 19;

    // ───────────── чат и роли ─────────────

    private sealed record ChatResolution(HashSet<string> Prefixes, string? How, string? Refusal);

    /// <summary>chat_prefixes: префиксы записей разговоров (8 знаков) у чата из --chat.</summary>
    private static ChatResolution ChatPrefixes(SqliteDb conn, string? chat)
    {
        var name = PyText.Strip(chat ?? "");
        var role = PyText.Upper(name);
        var found = new HashSet<string>(StringComparer.Ordinal);
        var problems = new List<string>();
        foreach (var table in new[] { "role_sessions", "role_sessions_history" })
        {
            try
            {
                foreach (var row in conn.Query($"SELECT transcript_id FROM {table} WHERE role=?", role))
                {
                    var tid = row[0];
                    if (!PyText.Truthy(tid)) continue;
                    if (tid is not string text)
                        throw new InvalidOperationException("transcript_id не текст: у скрипта здесь TypeError");
                    found.Add(PyText.Lower(PyText.Head(text, 8)));
                }
            }
            catch (SqliteException e)
            {
                problems.Add($"{table}: {e.Message}");
            }
        }
        if (found.Count > 0)
            return new ChatResolution(found, $"чаты роли {role} по role_sessions · role_sessions_history", null);
        var bare = PyText.Strip(PyText.RStripChar(name, '…'));
        var bareLower = PyText.Lower(bare);
        if (FinderText.IsPrefix(bareLower))
            return new ChatResolution([bareLower], "префикс записи разговора, названный в --chat", null);
        if (FinderText.TryChatArg(name, out var project, out var prefix) && FinderText.IsPrefix(PyText.Lower(prefix)))
            return new ChatResolution([PyText.Lower(prefix)],
                $"префикс записи разговора из формы «проект / префикс» (проект {project})", null);
        var why = $"чат «{name}» базе неизвестен: нет ни роли с записями разговоров в role_sessions и "
                  + "role_sessions_history, ни префикса записи (8 знаков, как в строке «чат:» искателя, — "
                  + "сам префикс или вся строка «проект / префикс»)";
        if (problems.Count > 0) why += " · " + string.Join(" · ", problems);
        return new ChatResolution([], null, why);
    }

    /// <summary>chat_owners: {префикс записи: роль} — чтобы назвать ЧУЖОЙ чат именем роли, а не восемью знаками.</summary>
    private static Dictionary<string, object?> ChatOwners(SqliteDb conn)
    {
        var owners = new Dictionary<string, object?>(StringComparer.Ordinal);
        foreach (var table in new[] { "role_sessions_history", "role_sessions" })
        {
            try
            {
                foreach (var row in conn.Query($"SELECT role, transcript_id FROM {table}"))
                {
                    var tid = row[1];
                    if (!PyText.Truthy(tid)) continue;
                    if (tid is not string text)
                        throw new InvalidOperationException("transcript_id не текст: у скрипта здесь TypeError");
                    owners[PyText.Lower(PyText.Head(text, 8))] = row[0];
                }
            }
            catch (SqliteException)
            {
                // таблицы нет — у скрипта это sqlite3.OperationalError, и он молча идёт дальше
            }
        }
        return owners;
    }

    /// <summary>of_chat: те из непрочитанных файлов, что принадлежат названному чату (префикс имени файла).</summary>
    private static List<string> OfChat(List<(string Path, string Why)> unread, HashSet<string> prefixes) =>
        unread.Where(u => prefixes.Contains(PyText.Lower(PyText.Head(PyPath.BaseName(u.Path), 8)))).Select(u => u.Path).ToList();

    // ───────────── искатель ─────────────

    /// <summary>
    /// subprocess.run([python, искатель, '--слово', кусок, '--за', день], capture_output=True, text=True, encoding='utf-8',
    /// errors='replace'): аргументы списком, среда и каталог унаследованы, оба потока читаются одновременно,
    /// вывод — UTF-8 с заменой испорченных байтов и с универсальными переводами строк.
    /// </summary>
    private static (string Stdout, long Code) RunFinder(string python, string finder, string probe, string day)
    {
        foreach (var arg in new[] { python, finder, probe, day })
            if (arg.Contains('\0'))
                throw new InvalidOperationException("в аргументе запуска искателя есть нулевой знак: у скрипта здесь ValueError");
        var start = new ProcessStartInfo
        {
            FileName = python,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
        };
        start.ArgumentList.Add(finder);
        start.ArgumentList.Add("--слово");
        start.ArgumentList.Add(probe);
        start.ArgumentList.Add("--за");
        start.ArgumentList.Add(day);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("искатель не запустился");
        var outTask = Task.Run(() => ReadAll(process.StandardOutput.BaseStream));
        var errTask = Task.Run(() => ReadAll(process.StandardError.BaseStream));
        process.WaitForExit();
        var bytes = outTask.GetAwaiter().GetResult();
        errTask.GetAwaiter().GetResult();
        // Python на Windows отдаёт код выхода как целое без знака
        long code = OperatingSystem.IsWindows() ? (uint)process.ExitCode : process.ExitCode;
        var stdout = new UTF8Encoding(false).GetString(bytes).Replace("\r\n", "\n").Replace('\r', '\n');
        return (stdout, code);
    }

    private static byte[] ReadAll(Stream stream)
    {
        using var memory = new MemoryStream();
        stream.CopyTo(memory);
        return memory.ToArray();
    }

    private sealed record Verification(bool Ok, string Report, List<string> Marks, List<List<Finding>> PerLine);

    /// <summary>verify_verbatim: сверка дословности прогоном искателя; прошло, только когда КАЖДАЯ непустая строка найдена с кодом 0.</summary>
    private static Verification VerifyVerbatim(string text, string saidAt, string finder, string python)
    {
        if (!File.Exists(finder))
            return new Verification(false, $"искатель не найден по пути {finder} — сверить дословность нечем", [], []);
        var day = PyText.Head(saidAt, 10);
        var lines = PyText.SplitLines(text).Select(PyText.Strip).Where(l => l.Length > 0).ToList();
        if (lines.Count == 0) return new Verification(false, "текст пуст — сверять нечего", [], []);

        var report = new List<string>();
        var marks = new List<string>();
        var perLine = new List<List<Finding>>();
        foreach (var line in lines)
        {
            var probe = PyText.Head(line, 200);
            var (stdout, code) = RunFinder(python, finder, probe, day);
            var mark = FinderText.OutcomeLine(stdout, code);
            marks.Add(mark);
            var here = FinderText.FindingsFrom(stdout);
            perLine.Add(here);
            foreach (var u in PyText.SplitLines(stdout))
            {
                if (!FinderText.TryUnreadLine(u, out var unreadPath, out var unreadWhy)) continue;
                var entry = $"   📂 не прочитан искателем: {unreadPath} — {unreadWhy}";
                if (!report.Contains(entry)) report.Add(entry);
            }
            var shown = PyText.Head(probe, 60);
            if (code == 0 && here.Count > 0)
                report.Add($"   · «{shown}…» → код 0 · находок {here.Count} в чатах "
                           + string.Join(", ", PyText.Sorted(here.Select(f => f.Prefix).Distinct(StringComparer.Ordinal))));
            else
                report.Add($"   · «{shown}…» → код {code} · {PyText.Head(mark, 120)}");
            if (code != 0)
            {
                report.Add($"   🔴 ЭТА СТРОКА НЕ ПОДТВЕРЖДЕНА (код {code}): "
                           + "0 — сказал владелец · 1 — не найдено · 2 — искать негде · "
                           + "3 — найдено, но происхождение машинное или неизвестное · "
                           + "4 — искал не везде: часть записей не прочитана");
                return new Verification(false, string.Join("\n", report), marks, perLine);
            }
        }
        return new Verification(true, string.Join("\n", report), marks, perLine);
    }

    /// <summary>Первое «НЕ ПОДТВЕРЖДЕНА (код N)» в отчёте — re.search(r'НЕ ПОДТВЕРЖДЕНА \(код (\d+)\)'); цифры — любые десятичные Unicode.</summary>
    private static string? SearchNotConfirmedCode(string report)
    {
        var from = 0;
        while (true)
        {
            var at = report.IndexOf(NotConfirmedLiteral, from, StringComparison.Ordinal);
            if (at < 0) return null;
            var p = at + NotConfirmedLiteral.Length;
            var digitsStart = p;
            while (p < report.Length && PyText.DecimalValue(PyText.CodePointAt(report, p, out var width)) >= 0) p += width;
            if (p > digitsStart && p < report.Length && report[p] == ')') return report[digitsStart..p];
            from = at + 1;
        }
    }

    /// <summary>unverified_reason: почему сверка дословности не прошла — по отчёту сверки, а не постоянным текстом.</summary>
    private static string UnverifiedReason(string report, string day)
    {
        var digits = SearchNotConfirmedCode(report);
        if (digits is null) return PyText.Strip(report);   // искатель не найден по пути · текст пуст: отчёт сверки и есть причина
        var code = PyText.ParseDecimal(digits);
        if (code == 1)
        {
            // код 1 бывает и без строки исхода: искатель упал с ошибкой Python или снят — записи до конца не прочитаны
            if (report.Contains("исход в выводе искателя не распознан, код 1)", StringComparison.Ordinal))
                return $"искатель кончился кодом 1 без строки исхода: упал или снят — записи разговоров "
                       + $"за {day} до конца не прочитаны, текст мог там быть";
            return $"текст не найден в записях разговоров за {day} "
                   + "(запись могла быть сжата или удалена) — искатель: код 1";
        }
        if (code == 2)
            return "искать негде: искатель отказался мерить, код 2 — нет каталога записей разговоров, "
                   + "дата не разобрана, место рабочего каталога искателя занято или искатель не принял ключи. "
                   + "Записи не потеряны: их не читали";
        if (code == 3)
            return "текст найден, но происхождение машинное или неизвестное — искатель: код 3; "
                   + "слово владельца с таким текстом не подтверждено";
        if (code == 4)
        {
            // чтение записи разговора не вернулось за предел: это не «текст не найден», текст мог лежать ровно там
            var names = FinderText.UnreadInReport(report).Select(u => PyPath.BaseName(u.Path)).ToList();
            var listed = names.Count > 0 ? string.Join(", ", names) : "имена не напечатаны";
            return $"запись разговора не прочитана: искатель за {day} не дочитал файлов {names.Count} "
                   + $"({listed}) — текст мог лежать там; повтори позже, "
                   + "зависание чтения перемежающееся (карточка #797) — искатель: код 4";
        }
        return $"искатель кончился кодом {code.ToString(CultureInfo.InvariantCulture)} — исход не разобран";
    }

    /// <summary>sources_of: адреса находок, с которыми сверен час, — по одной на строку текста, без повторов.</summary>
    private static List<SourceAddress> SourcesOf(List<List<Finding>> perLine, HashSet<string> prefixes, string saidAt)
    {
        var found = new List<SourceAddress>();
        foreach (var findings in perLine)
        {
            foreach (var f in findings)
            {
                if (!prefixes.Contains(f.Prefix) || !string.Equals(f.Stamp, saidAt, StringComparison.Ordinal)) continue;
                if (f.Src is not null && !found.Contains(f.Src)) found.Add(f.Src);
                break;
            }
        }
        return found;
    }

    /// <summary>Печать списка списков строк как repr у Python: [['…'], ['…', '…']]. Знак, требующий экранирования, — отказ.</summary>
    private static string ReprListOfLists(List<List<string>> lists)
    {
        var parts = new List<string>();
        foreach (var list in lists)
        {
            var items = new List<string>();
            foreach (var s in list)
            {
                for (var i = 0; i < s.Length;)
                {
                    var cp = PyText.CodePointAt(s, i, out var width);
                    var plain = PyText.DecimalValue(cp) >= 0 || cp is '-' or ':' or ' ' or 'U' or 'T' or 'C';
                    if (!plain)
                        throw new InvalidOperationException("в списке часов знак, требующий экранирования в repr: тело его не печатает");
                    i += width;
                }
                items.Add("'" + s + "'");
            }
            parts.Add("[" + string.Join(", ", items) + "]");
        }
        return "[" + string.Join(", ", parts) + "]";
    }

    // ───────────── add ─────────────

    private static SourceAddress SettleSource(BodyOutput io, List<SourceAddress> found, AddArgs a)
    {
        if (found.Count == 0)
        {
            io.Print();
            io.Print("⛔ ОТКАЗ: у находки нет адреса — под строкой «чат:» искатель не напечатал строку");
            io.Print("   «файл: <путь>:<строка>». Слово без адреса НЕ записывается (карточка #795): текст и час");
            io.Print("   найдены этой находкой, значит адрес у искателя есть, и его пропажа — поломка связи");
            io.Print($"   двух инструментов, а не нехватка данных. Искатель: {a.Finder}");
            io.Print("   👉 рядом должен лежать искатель не старше карточки #795. Слово НЕ записано.");
            throw new ScriptExit(2);
        }
        var first = found[0];
        if ((!string.IsNullOrEmpty(a.SourceFile) && !PyPath.Same(a.SourceFile, first.Path))
            || (a.SourceLine is not null && first.Line != a.SourceLine.Value))
        {
            io.Print();
            io.Print("⛔ ОТКАЗ: адрес, названный ключами, РАСХОДИТСЯ с находкой. Слово НЕ записано.");
            var namedLine = a.SourceLine is not null ? PyText.Show(a.SourceLine.Value) : "—";
            io.Print($"   назван ....... {(string.IsNullOrEmpty(a.SourceFile) ? "—" : a.SourceFile)}:{namedLine}");
            io.Print($"   найден ....... {first.Path}:{PyText.Show(first.Line)}");
            io.Print("   Подставленный адрес неотличим от измеренного — как и час. Верный вызов: без ключей");
            io.Print("   --source-file и --source-line, адрес инструмент берёт сам.");
            throw new ScriptExit(2);
        }
        if (found.Count > 1)
            io.Print($"📌 строки текста лежат в {found.Count} разных строках записей: "
                     + string.Join(" · ", found.Select(f => $"{f.Path}:{PyText.Show(f.Line)}")) + " — записываю адрес первой");
        io.Print($"📍 адрес источника — из той же находки: {first.Path}:{PyText.Show(first.Line)}");
        return first;
    }

    private static int Add(SqliteDb conn, BodyOutput io, AddArgs a)
    {
        var text = a.Text;
        if (!string.IsNullOrEmpty(a.TextFile))
            // Длинный текст — только файлом: тело читает его само, как open(путь, encoding='utf-8').read()
            text = ReadTextFile(a.TextFile);
        if (string.IsNullOrEmpty(text) || PyText.Strip(text).Length == 0)
            return Exit(io, "⛔ нужен дословный текст: --text «…» или --text-file <файл>");

        // Чат разбирается ДО сверки: чат, чьих записей база не знает, сверить не с чем
        var chat = ChatPrefixes(conn, a.Chat);
        if (chat.Refusal is not null)
        {
            io.Print($"⛔ ОТКАЗ: {chat.Refusal}. Слово НЕ записано.");
            io.Print("   Час сверяется среди находок НАЗВАННОГО чата; чат без записей сверить не с чем.");
            io.Print("   Назови роль, чей чат записан в role_sessions, или префикс записи разговора");
            io.Print("   из строки «чат:» вывода find-owner-word.py.");
            return 2;
        }
        var prefixes = chat.Prefixes;
        io.Print($"💬 чат {a.Chat}: записи разговоров {string.Join(", ", PyText.Sorted(prefixes))} ({chat.How})");

        io.Print("🔎 СВЕРКА ДОСЛОВНОСТИ — ищу этот текст в записях разговоров:");
        var verification = VerifyVerbatim(text, a.SaidAt, a.Finder, a.Python);
        io.Print(verification.Report);
        // Непрочитанное искателем: файл НАЗВАННОГО чата не прочитан — слово могло лежать там
        var unread = FinderText.UnreadInReport(verification.Report);
        var mineUnread = OfChat(unread, prefixes);

        void RefuseUnread()
        {
            io.Print();
            io.Print($"⛔ ОТКАЗ: запись разговора не прочитана — искатель не дочитал файл чата {a.Chat}, где");
            io.Print("   слово должно лежать (чтение не вернулось за предел или читающий процесс упал):");
            foreach (var p in mineUnread) io.Print($"      {p}");
            io.Print("   Слово НЕ записано: дословность не проверена, а не опровергнута. Повтори add позже —");
            io.Print("   зависание чтения перемежающееся (карточка #797).");
            throw new ScriptExit(2);
        }

        if (!verification.Ok)
        {
            if (mineUnread.Count > 0) RefuseUnread();
            io.Print();
            io.Print("⛔ ОТКАЗ: дословность НЕ подтверждена, слово НЕ записано.");
            io.Print("   Хранилище о дословности, а не о смысле: пересказ здесь не хранится.");
            io.Print("   Если запись разговора уже сжата — слово восстановлению не подлежит,");
            io.Print("   и это сказано в самой карточке #554. Бери ЖИВОЕ слово, не прошлое.");
            return 2;
        }
        io.Print("✅ сверка прошла: каждая строка найдена в записях с исходом «сказал владелец»");

        // ВТОРАЯ ПОЛОВИНА СВЕРКИ — ЧАС: искатель сверяет только день, а час несущее свойство слова
        var perLine = verification.PerLine;
        if (!verification.Marks.Any(m => FinderText.StampFrom(m) is not null))
        {
            io.Print();
            io.Print("⛔ ОТКАЗ: час события в выводе искателя не распознан — сверить said_at, чат и адрес");
            io.Print("   не с чем. Слово НЕ записано. Вывод искателя чужой формы: рядом лежит другой");
            io.Print("   искатель или поменялась форма его строки исхода — это расхождение двух");
            io.Print($"   инструментов, а не нехватка данных. Искатель: {a.Finder}");
            return 2;
        }
        if (!perLine.Any(l => l.Count > 0))
        {
            io.Print();
            io.Print("⛔ ОТКАЗ: чат находки в выводе искателя не распознан (строки «чат:» под строкой");
            io.Print("   исхода нет) — сверить час с названным чатом не с чем. Слово НЕ записано.");
            return 2;
        }

        var owners = ChatOwners(conn);
        string Named(string p) => owners.TryGetValue(p, out var owner) ? $"{PyText.Show(owner)} · {p}" : p;

        // час — только среди находок НАЗВАННОГО чата
        var mine = perLine
            .Select(fl => PyText.Sorted(fl.Where(f => prefixes.Contains(f.Prefix)).Select(f => f.Stamp).Distinct(StringComparer.Ordinal)))
            .ToList();
        var foreign = perLine.SelectMany(fl => fl).Where(f => !prefixes.Contains(f.Prefix))
            .Select(f => (f.Stamp, f.Prefix)).Distinct()
            .OrderBy(x => x, Comparer<(string Stamp, string Prefix)>.Create((x, y) =>
            {
                var c = PyText.CompareCodePoints(x.Stamp, y.Stamp);
                return c != 0 ? c : PyText.CompareCodePoints(x.Prefix, y.Prefix);
            })).ToList();

        void PrintForeign()
        {
            if (foreign.Count == 0) return;
            io.Print($"   в ЧУЖИХ чатах — для --chat {a.Chat} их час НЕ годится:");
            foreach (var (stamp, prefix) in foreign) io.Print($"      {stamp} · чат {Named(prefix)}");
        }

        var missing = mine.Select((m, i) => (m, i)).Where(x => x.m.Count == 0).Select(x => x.i + 1).ToList();
        if (missing.Count > 0 && mineUnread.Count > 0) RefuseUnread();
        if (missing.Count > 0)
        {
            io.Print();
            io.Print($"⛔ ОТКАЗ: в чате {a.Chat} этот текст НЕ найден (строк текста без находки в нём: "
                     + $"{missing.Count} из {mine.Count}). Слово НЕ записано.");
            PrintForeign();
            io.Print("   Чужой час под своим чатом не записывается: пара «час + чат» вышла бы ложной.");
            io.Print("   Если слово сказано в другом чате — назови в --chat ТОТ чат.");
            return 2;
        }
        var common = mine[0].Where(s => mine.Skip(1).All(other => other.Contains(s))).ToList();
        common = PyText.Sorted(common);
        if (!common.Contains(a.SaidAt))
        {
            io.Print();
            io.Print($"⛔ ОТКАЗ: час НЕ СОВПАЛ ни с одной находкой в чате {a.Chat}. Слово НЕ записано.");
            io.Print($"   роль назвала ... {a.SaidAt}");
            if (common.Count > 0)
            {
                io.Print($"   в чате {a.Chat} совпадений {common.Count}:");
                foreach (var s in common) io.Print($"      {s}");
            }
            else
                io.Print($"   в чате {a.Chat} нет часа, общего всем строкам текста: по строкам {ReprListOfLists(mine)}");
            PrintForeign();
            io.Print("   Текст дословен, но час — отдельное свойство, и угадывать его за роль");
            io.Print("   инструмент не станет: подставленный молча час неотличим от измеренного.");
            if (common.Count == 1)
                io.Print($"   Верный вызов: --said-at \"{common[0]}\"");
            else if (common.Count > 1)
            {
                io.Print("   👉 ВЫБОР ЗА РОЛЬЮ: в одном чате несколько совпадений — назови в --said-at");
                io.Print("      час того ответа, который записываешь.");
            }
            return 2;
        }
        if (common.Count > 1)
            io.Print($"📌 в чате {a.Chat} совпадений {common.Count}: {string.Join(", ", common)} — "
                     + "записываю час, названный в --said-at");
        io.Print($"✅ час сверен с записью разговора В НАЗВАННОМ ЧАТЕ {a.Chat} знак в знак: {a.SaidAt}");
        var checkedBy = $"час сверен в чате {a.Chat} (записи {string.Join(", ", PyText.Sorted(prefixes))})";

        // ИСХОД — ТОЙ НАХОДКИ, С КОТОРОЙ СВЕРЕН ЧАС
        var chosen = new List<string>();
        foreach (var fl in perLine)
        {
            foreach (var f in fl)
            {
                if (!prefixes.Contains(f.Prefix) || !string.Equals(f.Stamp, a.SaidAt, StringComparison.Ordinal)) continue;
                if (!chosen.Contains(f.Outcome)) chosen.Add(f.Outcome);
                break;
            }
        }
        var outcome = string.Join(" | ", chosen);
        io.Print($"🧾 исход находки, с которой сверен час: {outcome}");
        var source = SettleSource(io, SourcesOf(perLine, prefixes, a.SaidAt), a);
        if (unread.Count > 0)
        {
            io.Print($"⚠️ искатель прочитал не всё: не прочитано файлов {unread.Count} — слово найдено и час сверен");
            io.Print($"   в прочитанной записи чата {a.Chat}, на запись это не влияет; непрочитанное:");
            foreach (var (path, why) in unread)
                io.Print($"      {path}" + (mineUnread.Contains(path) ? "   ⟨файл названного чата⟩" : "") + $" — {why}");
            checkedBy += $"; не прочитано искателем файлов {unread.Count}";
        }

        long id;
        try
        {
            var linesChecked = PyText.SplitLines(text).Count(l => PyText.Strip(l).Length > 0);
            // порядок вычислений как у скрипта: сначала час в «чем сверено», потом час в поле noted_at
            var verifiedBy = $"find-owner-word.py, прогон {NowUtc()}, строк сверено {linesChecked}, все с кодом 0; "
                             + $"исход искателя: {outcome}; {checkedBy}";
            // Как у модуля sqlite3 Python: перед первым INSERT неявно открывается транзакция
            conn.Exec("BEGIN");
            conn.Query(
                "INSERT INTO owner_words (said_at, chat, text_verbatim, source_file, source_line,"
                + " verified_by, heard_by, noted_at, note) VALUES (?,?,?,?,?,?,?,?,?)",
                a.SaidAt, a.Chat, text, source.Path, ToDbInt(source.Line), verifiedBy, a.HeardBy, NowUtc(), a.Note);
            id = conn.LastInsertRowId();
            conn.Exec("COMMIT");
        }
        catch (SqliteException e) when (IsIntegrityError(e))
        {
            // Повтор — не беда и не порча: то же слово того же часа в том же чате уже лежит
            var rows = conn.Query("SELECT id FROM owner_words WHERE chat=? AND said_at=? AND text_verbatim=?",
                a.Chat, a.SaidAt, text);
            if (rows.Count > 0)
            {
                io.Print($"📌 это слово уже записано — слово #{PyText.Show(rows[0][0])}. Ничего не добавлено, дубля нет");
                return 0;
            }
            return Exit(io, $"⛔ база отказала: {e.Message}");
        }

        io.Print($"\n✅ ЗАПИСАНО: слово #{Num(id)}");
        io.Print($"   ссылаться на него так: «слово #{Num(id)}»");
        return 0;
    }

    // ───────────── source ─────────────

    private static int Source(SqliteDb conn, BodyOutput io, SourceArgs a)
    {
        List<SqliteRow> rows;
        if (a.Ids.Count > 0)
        {
            // номер шире 64 бит у скрипта — OverflowError при передаче базе, до первой печати
            var ids = a.Ids.Select(ToDbInt).ToList();
            var marks = string.Join(",", ids.Select(_ => "?"));
            rows = conn.Query($"SELECT * FROM owner_words WHERE id IN ({marks}) ORDER BY id", [.. ids.Cast<object?>()]);
            var present = rows.Select(r => (long)r["id"]!).ToHashSet();
            var absent = ids.Distinct().Where(x => !present.Contains(x)).Order().ToList();
            if (absent.Count > 0)
            {
                io.Print($"🔴 таких номеров нет: {string.Join(", ", absent.Select(x => $"слово #{Num(x)}"))}");
                return 1;
            }
        }
        else
            rows = conn.Query("SELECT * FROM owner_words WHERE coalesce(source_file,'')='' OR source_line IS NULL ORDER BY id");

        var mode = a.Apply ? "ЗАПИСЬ (--apply)" : "⟨ХОЛОСТОЙ ПРОГОН⟩ база не изменится; записать — тот же вызов с --apply";
        io.Print($"📍 АДРЕС ИСТОЧНИКА уже записанным словам · {mode}");
        io.Print($"   к разбору слов: {rows.Count} " + (a.Ids.Count > 0 ? "(названы номерами)" : "(у них нет файла или номера строки)"));
        var planned = new List<(long N, string Path, BigInteger Line)>();
        var left = new List<(long N, string Why)>();
        foreach (var row in rows)
        {
            var n = (long)row["id"]!;
            var saidAt = Stringify(row["said_at"]);
            if (PyText.Truthy(row["source_file"]) && PyText.Truthy(row["source_line"]))
            {
                io.Print($"   слово #{Num(n)}: адрес уже есть — {PyText.Show(row["source_file"])}:{PyText.Show(row["source_line"])}");
                continue;
            }
            var chat = ChatPrefixes(conn, Stringify(row["chat"]));
            if (chat.Refusal is not null)
            {
                left.Add((n, chat.Refusal));
                continue;
            }
            var prefixes = chat.Prefixes;
            var verification = VerifyVerbatim(Stringify(row["text_verbatim"]), saidAt, a.Finder, a.Python);
            if (!verification.Ok)
            {
                var unreadHere = FinderText.UnreadInReport(verification.Report);
                if (verification.Report.Contains("НЕ ПОДТВЕРЖДЕНА (код 4)", StringComparison.Ordinal)
                    && unreadHere.Count > 0 && OfChat(unreadHere, prefixes).Count == 0)
                {
                    // не дочитаны только ЧУЖИЕ файлы, а записи чата слова прочитаны целиком: «не прочитана» была бы ложной причиной
                    var names = string.Join(", ", unreadHere.Select(u => PyPath.BaseName(u.Path)));
                    left.Add((n, $"текст не найден в прочитанных записях чата {PyText.Show(row["chat"])} за "
                                 + $"{PyText.Head(saidAt, 10)}; не дочитаны только файлы чужих чатов ({names}) — "
                                 + "искатель: код 4"));
                    continue;
                }
                left.Add((n, UnverifiedReason(verification.Report, PyText.Head(saidAt, 10))));
                continue;
            }
            var found = SourcesOf(verification.PerLine, prefixes, saidAt);
            if (found.Count == 0)
            {
                var mineUnread = OfChat(FinderText.UnreadInReport(verification.Report), prefixes);
                if (mineUnread.Count > 0)
                {
                    // файл чата слова не прочитан — «нет находки» было бы ложной причиной
                    left.Add((n, $"запись разговора не прочитана: искатель не дочитал файл чата "
                                 + $"{PyText.Show(row["chat"])} ({string.Join(", ", mineUnread.Select(PyPath.BaseName))}) — "
                                 + "адрес мог лежать там; повтори позже (карточка #797)"));
                    continue;
                }
                left.Add((n, $"в чате {PyText.Show(row["chat"])} нет находки с часом {saidAt} и строкой «файл:»"));
                continue;
            }
            var (path, line) = (found[0].Path, found[0].Line);
            if (PyText.Truthy(row["source_file"]) && !PyPath.Same(Stringify(row["source_file"]), path))
            {
                left.Add((n, $"записанный файл {PyText.Show(row["source_file"])} РАСХОДИТСЯ с найденным "
                             + $"{path}:{PyText.Show(line)} — не перезаписываю"));
                continue;
            }
            var storedLine = row["source_line"];
            if (storedLine is not null && !(storedLine is long stored && stored == line))
            {
                left.Add((n, $"записанный номер строки {PyText.Show(storedLine)} РАСХОДИТСЯ с найденным "
                             + $"{path}:{PyText.Show(line)} — не перезаписываю"));
                continue;
            }
            planned.Add((n, path, line));
            io.Print($"   слово #{Num(n)} → {path}:{PyText.Show(line)}"
                     + (found.Count > 1 ? $"  (строк текста в разных строках записей: {found.Count}, взят адрес первой)" : ""));
        }

        long written = 0;
        if (a.Apply && planned.Count > 0)
        {
            var note = $"; адрес источника дописан owner-word.py source, прогон {NowUtc()}";
            // Как у модуля sqlite3 Python: перед первым UPDATE неявно открывается транзакция
            conn.Exec("BEGIN");
            foreach (var (n, path, line) in planned)
            {
                conn.Query("UPDATE owner_words SET source_file=?, source_line=?, verified_by=verified_by || ? WHERE id=? "
                           + "AND (coalesce(source_file,'')='' OR source_line IS NULL)", path, ToDbInt(line), note, n);
                written += conn.Changes();
            }
            conn.Exec("COMMIT");
        }
        foreach (var (n, why) in left) io.Print($"   🔴 слово #{Num(n)}: {why}");
        if (a.Apply)
        {
            io.Print($"ИТОГ: записано адресов {Num(written)} из {planned.Count} найденных · без адреса осталось {left.Count}");
            if (written != planned.Count)
            {
                io.Print("   ⚠️ записано меньше найденного: у части слов адрес появился между поиском");
                io.Print("      и записью (другая рука) — их строки не тронуты");
            }
        }
        else
            io.Print($"ИТОГ: будет записано адресов {planned.Count} · без адреса останется {left.Count}");
        return left.Count > 0 ? 1 : 0;
    }
}
