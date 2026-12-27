using System.Diagnostics;

namespace Gordi.Periscope.Api.Data;

/// <summary>
/// ЕДИНСТВЕННОЕ место, где открывается база: здесь находят службу контура и просят её открыть файл на чтение.
///
/// ⛔ ГРАНИЦА СЕРВИСА: он НЕ ПИШЕТ в координационную базу — ни строки, ни DDL. Держат её три независимых замка:
///      1) открыть файл базы Перископу нечем — библиотеки SQLite в проекте нет;
///      2) служба открывает базу только на чтение (режим read);
///      3) весь SQL живёт в MezosyncReader и состоит из SELECT/PRAGMA — параметризованных.
/// </summary>
public static class ReadOnlyDb
{
    private const int SqliteReadOnly = 8;        // SQLITE_READONLY: «attempt to write a readonly database»

    private static readonly string ExeName = OperatingSystem.IsWindows() ? "gordi-wall.exe" : "gordi-wall";

    /// <summary>Открыть базу через службу. wall — файл службы, названный при запуске (--wall); пусто — служба контура базы.</summary>
    public static WallConnection Open(string path, string? wall, CancellationToken cancel = default) =>
        WallConnection.Open(FindService(path, wall), path, cancel);

    /// <summary>
    /// Файл службы. Без --wall — от каталога базы вверх, первый current.txt: в нём имя папки сборки, лежащей рядом (его
    /// пишет установка, scripts/mezo_wall.py). Найденный, но негодный current.txt — отказ, а не повод искать выше: половина
    /// установки иначе осталась бы незамеченной. Ищется при каждом открытии: обновление контура меняет папку сборки.
    /// </summary>
    private static string FindService(string dbPath, string? wall)
    {
        if (!string.IsNullOrWhiteSpace(wall))
            return File.Exists(wall)
                ? Path.GetFullPath(wall)
                : throw new WallException($"ключ --wall называет файл службы {wall}, а такого файла нет");

        var home = Path.GetDirectoryName(dbPath);
        for (var folder = home; folder is not null; folder = Path.GetDirectoryName(folder))
        {
            foreach (var builds in new[] { Path.Combine(folder, "wall"), Path.Combine(folder, ".mezosync", "wall") })
            {
                var current = Path.Combine(builds, "current.txt");
                if (!File.Exists(current)) continue;
                var exe = Path.Combine(builds, File.ReadAllText(current).Trim(), ExeName);
                return File.Exists(exe)
                    ? exe
                    : throw new WallException($"{current} называет сборку службы, а файла {exe} нет. Поставь службу заново: update-tools.py --apply");
            }
        }

        throw new WallException(
            $"служба чтения не найдена: от каталога {home} вверх нет ни wall/current.txt, ни .mezosync/wall/current.txt. " +
            "Базу открывает только служба контура: поставь её обновлением контура (update-tools.py --apply) " +
            $"или назови файл службы при запуске — --wall <путь к {ExeName}>.");
    }

    /// <summary>
    /// ЗАМЕР «только чтение» по живому соединению, а не пересказ настройки: поле, которое отвечает true всегда, не
    /// говорит ничего. Два показания, по замку на каждое:
    ///   · библиотеки SQLite среди загруженных в процесс нет — базу мимо службы никто здесь не открыл;
    ///   · попытка записи внутри незакрытой транзакции получила отказ «база только для чтения». Прошла — служба пускает
    ///     запись; тогда правку отменяет закрытие соединения, в файл она не попадает.
    /// Любой другой отказ — не показание, а несостоявшийся замер: он уходит вызывающему.
    ///
    /// Чем именно отказано, замер не различает: служба и открывает файл только на чтение, и ставит PRAGMA query_only перед
    /// каждым вопросом; для ответа «true» хватает одного из двух.
    /// Почему не BEGIN IMMEDIATE: на соединении, открытом только на чтение, SQLite его пропускает.
    /// </summary>
    public static bool ProveReadOnly(WallConnection c)
    {
        using var process = Process.GetCurrentProcess();
        if (process.Modules.Cast<ProcessModule>().Any(m => m.ModuleName.Contains("sqlite", StringComparison.OrdinalIgnoreCase)))
            return false;

        using var attempt = c.CreateCommand();
        attempt.CommandText = "BEGIN";
        attempt.ExecuteScalar();
        attempt.CommandText = "PRAGMA user_version = 0";
        try
        {
            attempt.ExecuteScalar();
            return false;
        }
        catch (WallException e) when (e.Code == SqliteReadOnly)
        {
            return true;
        }
    }

    /// <summary>
    /// Где лежит сам файл базы. Контур включил отказ чтения мимо службы — по адресу базы стоит указатель, а база в wall/base
    /// рядом: размер и время правки берутся у неё, иначе Перископ не заметил бы ни одной записи. Открывает базу служба, ей
    /// называют прежний адрес.
    /// </summary>
    public static string RealFile(string path)
    {
        var moved = Path.Combine(Path.GetDirectoryName(path) ?? "", "wall", "base", Path.GetFileName(path));
        return File.Exists(moved) ? moved : path;
    }

    /// <summary>
    /// Отпечаток файла базы: длина и время правки самого файла И его журнала WAL.
    /// Нужен, чтобы (а) не перечитывать неизменившуюся базу, (б) честно показывать
    /// в интерфейсе «источник менялся в такое-то время».
    ///
    /// ⚠️ ЧЕГО ЭТОТ ОТПЕЧАТОК НЕ УМЕЕТ — сказано здесь, а не выяснится потом:
    ///    в режиме WAL запись сначала уходит в файл -wal, и mtime самой .db может
    ///    не двигаться минутами. Поэтому в отпечаток входит и -wal. Но время правки
    ///    файла в принципе ненадёжно (его сбрасывает копирование), поэтому отпечаток —
    ///    признак «скорее всего изменилось», а НЕ доказательство. Он только экономит
    ///    перечитывание; правильность данных на нём не держится.
    /// </summary>
    public static string Fingerprint(string path)
    {
        path = RealFile(path);
        static string Part(string p)
        {
            var fi = new FileInfo(p);
            return fi.Exists ? $"{fi.Length}:{fi.LastWriteTimeUtc.Ticks}" : "-";
        }

        return $"{Part(path)}|{Part(path + "-wal")}|{Part(path + "-shm")}";
    }
}
