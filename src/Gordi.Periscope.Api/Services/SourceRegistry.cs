using Gordi.Periscope.Api.Configuration;
using Gordi.Periscope.Api.Data;
using Gordi.Periscope.Api.Model;
using Microsoft.Extensions.Options;

namespace Gordi.Periscope.Api.Services;

/// <summary>
/// Какие базы видны и какая сейчас активна.
///
/// ⛔ ГРАНИЦА, ВЫБРАННАЯ НАМЕРЕННО: переключиться можно ТОЛЬКО на файл, найденный
///    под корнем обхода, заданным при запуске. Произвольный путь с фронтенда
///    не принимается — иначе локальный просмотрщик превращается в «прочитай любой
///    файл на этой машине по HTTP», и это уже не просмотрщик базы.
///    Корень задаёт человек аргументом запуска; интерфейс только выбирает из найденного.
/// </summary>
public sealed class SourceRegistry
{
    private static readonly string[] Patterns = ["*.db", "*.sqlite", "*.sqlite3"];
    private static readonly string MovedFolder = Path.Combine("wall", "base");

    private readonly PeriscopeOptions _options;
    private readonly ILogger<SourceRegistry> _log;
    private readonly Lock _gate = new();
    private string? _activePath;

    public SourceRegistry(IOptions<PeriscopeOptions> options, ILogger<SourceRegistry> log)
    {
        _options = options.Value;
        _log = log;

        if (!string.IsNullOrWhiteSpace(_options.Db))
        {
            var full = Path.GetFullPath(_options.Db);
            if (File.Exists(full)) _activePath = full;
            else _log.LogWarning("Файл базы не найден: {Path}", full);
        }
        else if (ScanRoot is { } root)
        {
            _activePath = Discover().FirstOrDefault()?.Path;
            if (_activePath is null) _log.LogWarning("В каталоге {Root} баз не найдено", root);
        }
        else
        {
            _log.LogWarning(
                "Источник не задан. Укажи --db <файл.db> или --dir <каталог> (либо GORDI_DB / GORDI_DIR).");
        }
    }

    /// <summary>Корень обхода: явный --dir, иначе каталог указанного файла базы.</summary>
    public string? ScanRoot
    {
        get
        {
            if (!string.IsNullOrWhiteSpace(_options.Directory))
            {
                var d = Path.GetFullPath(_options.Directory);
                return Directory.Exists(d) ? d : null;
            }

            var active = ActivePath;
            return active is null ? null : Path.GetDirectoryName(active);
        }
    }

    public string? ActivePath
    {
        get { lock (_gate) return _activePath; }
    }

    public IReadOnlyList<SourceInfo> Discover()
    {
        var root = ScanRoot;
        var active = ActivePath;
        var result = new List<SourceInfo>();

        if (root is not null && Directory.Exists(root))
        {
            var opts = new EnumerationOptions
            {
                RecurseSubdirectories = _options.ScanDepth > 0,
                MaxRecursionDepth = Math.Max(0, _options.ScanDepth),
                IgnoreInaccessible = true,
                AttributesToSkip = FileAttributes.System
            };

            foreach (var pattern in Patterns)
            {
                foreach (var path in Directory.EnumerateFiles(root, pattern, opts))
                {
                    // Сам файл за указателем вторым источником не показывается: его открывают по прежнему адресу
                    if (Path.GetDirectoryName(path)!.EndsWith(MovedFolder, StringComparison.OrdinalIgnoreCase)) continue;
                    try
                    {
                        var fi = new FileInfo(path);
                        var real = new FileInfo(ReadOnlyDb.RealFile(fi.FullName));
                        result.Add(new SourceInfo(fi.FullName, fi.Name, real.Length,
                            new DateTimeOffset(real.LastWriteTimeUtc, TimeSpan.Zero),
                            string.Equals(fi.FullName, active, StringComparison.OrdinalIgnoreCase)));
                    }
                    catch (IOException)
                    {
                        // Файл исчез между перечислением и чтением — не повод падать.
                    }
                }
            }
        }

        // Активная база показывается всегда, даже если лежит вне корня обхода
        // (её указали явным --db). Иначе интерфейс показывал бы список, в котором
        // нет того, что сейчас открыто, — само по себе вводит в заблуждение.
        if (active is not null && !result.Any(x => string.Equals(x.Path, active, StringComparison.OrdinalIgnoreCase)))
        {
            var fi = new FileInfo(active);
            var real = new FileInfo(ReadOnlyDb.RealFile(active));
            if (fi.Exists)
                result.Insert(0, new SourceInfo(fi.FullName, fi.Name, real.Length,
                    new DateTimeOffset(real.LastWriteTimeUtc, TimeSpan.Zero), true));
        }

        return result
            .DistinctBy(x => x.Path, StringComparer.OrdinalIgnoreCase)
            .OrderByDescending(x => x.IsActive)
            .ThenBy(x => x.Name, StringComparer.OrdinalIgnoreCase)
            .ToArray();
    }

    public bool TrySelect(string path, out string? error)
    {
        error = null;
        string full;
        try { full = Path.GetFullPath(path); }
        catch (Exception ex) { error = "путь не разобран: " + ex.Message; return false; }

        var candidates = Discover();
        if (!candidates.Any(x => string.Equals(x.Path, full, StringComparison.OrdinalIgnoreCase)))
        {
            error = "этот путь не входит в список найденных источников — " +
                    "переключение возможно только на базы под корнем обхода, заданным при запуске";
            return false;
        }

        lock (_gate) _activePath = full;
        _log.LogInformation("Активная база переключена на {Path}", full);
        return true;
    }

    /// <summary>
    /// Открыть активную базу на чтение через службу. Бросает, если источник не задан или службы нет (WallException).
    /// </summary>
    public WallConnection OpenActive(CancellationToken cancel = default)
    {
        var path = ActivePath
                   ?? throw new InvalidOperationException("Источник не задан: нет активной базы.");
        return ReadOnlyDb.Open(path, _options.Wall, cancel);
    }

    public string Fingerprint()
    {
        var path = ActivePath;
        return path is null ? "" : ReadOnlyDb.Fingerprint(path);
    }
}
