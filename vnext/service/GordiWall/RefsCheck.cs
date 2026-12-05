using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Text;

namespace GordiWall;

/// <summary>
/// Предупреждение о неразрешимых ссылках «#N» — перенос обёртки warn_dangling из scripts/backlog.py и нужного из
/// scripts/refs_check.py. Сама проверка остаётся скриптом Python (check-dangling-refs.py) и зовётся подпроцессом:
/// текст уходит ей временным файлом, её вывод печатается в поток ошибок как есть, имя временного файла в нём
/// заменяется меткой. Запись эта функция не блокирует никогда: ни находки, ни отсутствие проверки, ни её падение.
/// </summary>
internal static class RefsCheck
{
    /// <summary>Предел времени подпроцесса проверки, секунд (timeout=20 у скрипта).</summary>
    public const int TimeoutSeconds = 20;

    private const string NamePool = "abcdefghijklmnopqrstuvwxyz0123456789_";

    /// <summary>
    /// warn_dangling(text, label, role=…, full=…, db=…) из backlog.py. python и checker присылает тонкий клиент
    /// (поля запроса «python» = sys.executable и «refs_checker» = str(refs_check.CHECKER); checker=null — модуль
    /// refs_check у клиента не подключился). Роль названа и проверка на месте — вызов с --role (и --db, --full),
    /// иначе — прежний вызов без роли. Пустой текст — ничего. Возврата нет, исключений о проверке наружу нет.
    /// </summary>
    public static void WarnDangling(BodyOutput io, string? text, string label, string? role, bool full, string? db,
        string? checker, string python)
    {
        if (checker is null)
        {
            // у клиента не подключился сам модуль refs_check: его замена печатала это при любом тексте
            io.PrintErr("⚠️ проверка ссылок НЕ ВЫПОЛНЕНА: модуль refs_check недоступен");
            return;
        }
        var checkerExists = File.Exists(checker) || Directory.Exists(checker);
        var withRole = !string.IsNullOrEmpty(role) && checkerExists;
        if (PyText.Strip(text ?? "").Length == 0) return;
        if (!checkerExists)
        {
            // третий исход, который нельзя сливать ни с «чисто», ни с «находки»: проверки не было
            io.PrintErr($"⚠️ проверка ссылок НЕ ВЫПОЛНЕНА: не найден {checker}");
            return;
        }

        string? tmp = null;
        try
        {
            tmp = WriteTempFile(text!);
            var args = new List<string> { checker, "--file", tmp, "--quiet" };
            if (withRole)
            {
                args.Add("--role");
                args.Add(role!);
                if (!string.IsNullOrEmpty(db))
                {
                    args.Add("--db");
                    args.Add(db);
                }
                if (full) args.Add("--full");
            }
            var (stdout, stderr) = RunChecker(io, python, args);
            var output = PyText.Strip((stdout ?? "") + (stderr ?? ""));
            if (output.Length > 0)
            {
                // вывод проверки печатается как есть; имя временного файла читателю ничего не говорит — заменяем меткой
                if (label.Length > 0) output = output.Replace(Path.GetFileName(tmp), label, StringComparison.Ordinal);
                io.PrintErr(output);
            }
        }
        catch (CheckFailure e)
        {
            io.PrintErr($"⚠️ проверка ссылок НЕ ВЫПОЛНЕНА ({e.Kind}: {e.Message})");
        }
        finally
        {
            if (tmp is not null)
            {
                try { File.Delete(tmp); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            }
        }
    }

    /// <summary>Отказ вида OSError или subprocess.SubprocessError у скрипта: имя вида Python и его текст.</summary>
    private sealed class CheckFailure(string kind, string message) : Exception(message)
    {
        public string Kind { get; } = kind;
    }

    /// <summary>
    /// tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False): файл «tmp» + 8 случайных знаков
    /// + «.md» в каталоге временных файлов по правилам Python; текстовый режим — на Windows «\n» пишется как «\r\n».
    /// </summary>
    private static string WriteTempFile(string text)
    {
        var bytes = SqliteNative.StrictUtf8.GetBytes(OperatingSystem.IsWindows() ? text.Replace("\n", "\r\n") : text);
        Exception? last = null;
        foreach (var dir in TempDirCandidates())
        {
            for (var attempt = 0; attempt < 100; attempt++)
            {
                var name = new StringBuilder("tmp");
                for (var i = 0; i < 8; i++) name.Append(NamePool[Random.Shared.Next(NamePool.Length)]);
                var path = JoinPath(dir, name + ".md");
                try
                {
                    using var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
                    file.Write(bytes, 0, bytes.Length);
                    return path;
                }
                catch (IOException e) when (File.Exists(path))
                {
                    last = e;   // имя занято — пробуем другое
                }
                catch (Exception e) when (e is IOException or UnauthorizedAccessException or NotSupportedException or ArgumentException)
                {
                    last = e;   // каталог не годится — следующий по списку
                    break;
                }
            }
        }
        throw new CheckFailure("FileNotFoundError", "[Errno 2] No usable temporary directory found" + (last is null ? "" : $" ({OneLine(last.Message)})"));
    }

    // os.path.join(каталог, имя)
    private static string JoinPath(string dir, string name)
    {
        if (dir.Length == 0) return name;
        var last = dir[^1];
        var hasSeparator = last == '/' || (OperatingSystem.IsWindows() && last is '\\' or ':');
        return hasSeparator ? dir + name : dir + (OperatingSystem.IsWindows() ? "\\" : "/") + name;
    }

    /// <summary>
    /// Каталоги временных файлов в порядке tempfile.gettempdir(): переменные среды TMPDIR, TEMP, TMP, затем известные
    /// места системы, затем текущий каталог. Путь приводится к абсолютному, как у os.path.abspath.
    /// </summary>
    private static IEnumerable<string> TempDirCandidates()
    {
        var list = new List<string>();
        foreach (var name in new[] { "TMPDIR", "TEMP", "TMP" })
        {
            var value = Environment.GetEnvironmentVariable(name);
            if (!string.IsNullOrEmpty(value)) list.Add(value);
        }
        if (OperatingSystem.IsWindows())
        {
            var home = Environment.GetEnvironmentVariable("USERPROFILE");
            if (!string.IsNullOrEmpty(home)) list.Add(home + @"\AppData\Local\Temp");
            var root = Environment.GetEnvironmentVariable("SYSTEMROOT");
            if (!string.IsNullOrEmpty(root)) list.Add(root + @"\Temp");
            list.AddRange([@"c:\temp", @"c:\tmp", @"\temp", @"\tmp"]);
        }
        else
        {
            list.AddRange(["/tmp", "/var/tmp", "/usr/tmp"]);
        }
        list.Add(Directory.GetCurrentDirectory());
        foreach (var dir in list)
        {
            string full;
            try
            {
                full = AbsPath(dir);
            }
            catch (Exception e) when (e is ArgumentException or NotSupportedException or PathTooLongException)
            {
                continue;
            }
            yield return full;
        }
    }

    /// <summary>
    /// os.path.abspath: путь с диском и корнем только приводится к обычному виду (разделители, «.», «..», без разделителя
    /// в конце) — короткие имена Windows вида «N1F27~1.TEM» остаются как есть, а Path.GetFullPath их разворачивает,
    /// и путь временного файла разошёлся бы с тем, что видит скрипт. Прочие пути достраиваются от текущего каталога.
    /// </summary>
    private static string AbsPath(string dir)
    {
        if (OperatingSystem.IsWindows())
        {
            var (drive, root, _) = PyPath.SplitRootNt(dir);
            return drive.Length > 0 && root.Length > 0
                ? PyPath.NormPathNt(dir)
                : Path.TrimEndingDirectorySeparator(Path.GetFullPath(dir));
        }
        return PyPath.NormPathPosix(dir.StartsWith('/') ? dir : Directory.GetCurrentDirectory() + "/" + dir);
    }

    /// <summary>
    /// subprocess.run([python, проверка, …], capture_output=True, text=True, encoding="utf-8", timeout=20): аргументы
    /// списком, среда и текущий каталог унаследованы, оба потока читаются одновременно, универсальные переводы строк.
    /// Поток, не читающийся как UTF-8, у Python становится пустым целиком (а трассировку печатает его поток чтения):
    /// здесь на этом месте одна строка в поток ошибок. Не уложилась в срок — процесс снимается, отказ TimeoutExpired.
    /// </summary>
    private static (string? Stdout, string? Stderr) RunChecker(BodyOutput io, string python, List<string> args)
    {
        var start = new ProcessStartInfo
        {
            FileName = python,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
        };
        foreach (var arg in args)
        {
            if (arg.Contains('\0')) throw new CheckFailure("ValueError", "embedded null character");
            start.ArgumentList.Add(arg);
        }
        if (python.Contains('\0')) throw new CheckFailure("ValueError", "embedded null character");

        Process process;
        try
        {
            process = Process.Start(start) ?? throw new CheckFailure("OSError", "процесс проверки не запустился");
        }
        catch (Win32Exception e)
        {
            throw OsError(e);
        }
        using (process)
        {
            var outTask = Task.Run(() => ReadAll(process.StandardOutput.BaseStream));
            var errTask = Task.Run(() => ReadAll(process.StandardError.BaseStream));
            var watch = Stopwatch.StartNew();
            var limit = TimeSpan.FromSeconds(TimeoutSeconds);
            // срок общий: конец обоих потоков и выход процесса обязаны уложиться в него вместе
            var inTime = Task.WaitAll([outTask, errTask], limit) && process.WaitForExit(Remaining(limit, watch));
            if (!inTime)
            {
                try { process.Kill(); } catch (InvalidOperationException) { } catch (Win32Exception) { }
                // после снятия процесса потоки закрываются; прочитанное скрипту было не нужно — только дождаться
                Task.WaitAll([outTask.ContinueWith(_ => { }), errTask.ContinueWith(_ => { })], TimeSpan.FromSeconds(5));
                var command = "[" + string.Join(", ", new[] { python }.Concat(args).Select(PyRepr)) + "]";
                throw new CheckFailure("TimeoutExpired", $"Command '{command}' timed out after {TimeoutSeconds} seconds");
            }
            var stdout = Decode(outTask.GetAwaiter().GetResult());
            var stderr = Decode(errTask.GetAwaiter().GetResult());
            if (stdout is null) io.PrintErr("проверка ссылок: её вывод не читается как UTF-8 (поток вывода)");
            if (stderr is null) io.PrintErr("проверка ссылок: её вывод не читается как UTF-8 (поток ошибок)");
            return (stdout, stderr);
        }
    }

    private static TimeSpan Remaining(TimeSpan limit, Stopwatch watch)
    {
        var left = limit - watch.Elapsed;
        return left > TimeSpan.Zero ? left : TimeSpan.Zero;
    }

    // Отказ запуска процесса в виде, каким его печатает Python: имя вида и «[WinError N] текст» либо «[Errno N] текст»
    private static CheckFailure OsError(Win32Exception e)
    {
        // текст самой системы по коду отказа: у исключения запуска процесса он обёрнут словами платформы .NET
        var message = new Win32Exception(e.NativeErrorCode).Message.TrimEnd('.', ' ', '\r', '\n', '\t');
        if (OperatingSystem.IsWindows())
        {
            var kind = e.NativeErrorCode switch
            {
                2 or 3 => "FileNotFoundError",
                5 => "PermissionError",
                _ => "OSError",
            };
            return new CheckFailure(kind, $"[WinError {e.NativeErrorCode}] {message}");
        }
        var posixKind = e.NativeErrorCode switch
        {
            2 => "FileNotFoundError",
            13 => "PermissionError",
            _ => "OSError",
        };
        return new CheckFailure(posixKind, $"[Errno {e.NativeErrorCode}] {message}");
    }

    // Строгий UTF-8 с универсальными переводами строк; нечитаемое — null целиком
    private static string? Decode(byte[] bytes)
    {
        try
        {
            return SqliteNative.StrictUtf8.GetString(bytes).Replace("\r\n", "\n").Replace('\r', '\n');
        }
        catch (DecoderFallbackException)
        {
            return null;
        }
    }

    private static byte[] ReadAll(Stream stream)
    {
        using var memory = new MemoryStream();
        stream.CopyTo(memory);
        return memory.ToArray();
    }

    private static string OneLine(string text) => text.Replace("\r", " ").Replace("\n", " ");

    /// <summary>repr(строка) у Python: одинарные кавычки (двойные, если внутри есть одинарная и нет двойной), обратная
    /// косая удвоена, управляющие знаки — в виде \n, \r, \t, \xNN.</summary>
    private static string PyRepr(string s)
    {
        var quote = s.Contains('\'') && !s.Contains('"') ? '"' : '\'';
        var sb = new StringBuilder().Append(quote);
        foreach (var c in s)
        {
            if (c == quote || c == '\\') sb.Append('\\').Append(c);
            else if (c == '\n') sb.Append("\\n");
            else if (c == '\r') sb.Append("\\r");
            else if (c == '\t') sb.Append("\\t");
            else if (c < ' ' || c == '\u007f') sb.Append("\\x").Append(((int)c).ToString("x2", CultureInfo.InvariantCulture));
            else sb.Append(c);
        }
        return sb.Append(quote).ToString();
    }
}
