using System.Runtime.InteropServices;

namespace GordiWall;

/// <summary>
/// Правила путей Python: os.path.normpath, os.path.normcase и os.path.basename так, как их считает модуль
/// своей системы — ntpath на Windows, posixpath на остальных. Файловой системы не касается: только текст.
/// Оба набора правил лежат здесь целиком; выбор по системе делает <see cref="Same"/> и <see cref="BaseName"/>.
/// Python на Windows считает диск и корень в единицах UTF-16 (C-реализация ntpath), поэтому ветка Windows здесь тоже
/// работает по единицам UTF-16, а не по знакам Unicode.
/// </summary>
internal static class PyPath
{
    private const char Sep = '\\';

    // ───────────── выбор по системе ─────────────

    /// <summary>same_path у скрипта: os.path.normcase(os.path.normpath(x)) двух путей равны.</summary>
    public static bool Same(string x, string y) =>
        OperatingSystem.IsWindows()
            ? string.Equals(NormCaseNt(NormPathNt(x)), NormCaseNt(NormPathNt(y)), StringComparison.Ordinal)
            : string.Equals(NormPathPosix(x), NormPathPosix(y), StringComparison.Ordinal);

    /// <summary>os.path.basename по правилам своей системы.</summary>
    public static string BaseName(string p) => OperatingSystem.IsWindows() ? BaseNameNt(p) : BaseNamePosix(p);

    // ───────────── ntpath ─────────────

    private static bool IsSep(char c) => c == '\\' || c == '/';

    /// <summary>ntpath.splitroot: (диск, корень, остаток). Диск бывает «C:», «\\сервер\ресурс» и «\\?\…».</summary>
    internal static (string Drive, string Root, string Tail) SplitRootNt(string p)
    {
        var normp = p.Replace('/', Sep);
        char At(int i) => i < normp.Length ? normp[i] : '\0';
        if (At(0) == Sep)
        {
            if (At(1) == Sep)
            {
                // приставка «\\?\UNC\» сравнивается без учёта регистра букв по первым восьми единицам
                var start = normp.Length >= 8 && string.Equals(normp[..8], "\\\\?\\UNC\\", StringComparison.OrdinalIgnoreCase) ? 8 : 2;
                var index = start <= normp.Length ? normp.IndexOf(Sep, start) : -1;
                if (index < 0) return (p, "", "");
                var index2 = index + 1 <= normp.Length ? normp.IndexOf(Sep, index + 1) : -1;
                if (index2 < 0) return (p, "", "");
                return (p[..index2], p[index2..(index2 + 1)], p[(index2 + 1)..]);
            }
            return ("", p[..1], p[1..]);
        }
        if (At(1) == ':')
        {
            if (At(2) == Sep) return (p[..2], p[2..3], p[3..]);
            return (p[..2], "", p[2..]);
        }
        return ("", "", p);
    }

    /// <summary>ntpath.normpath: слитые разделители, «.» и «..» убраны чисто по тексту.</summary>
    public static string NormPathNt(string path)
    {
        var (drive, root, tail) = SplitRootNt(path.Replace('/', Sep));
        var prefix = drive + root;
        var comps = new List<string>(tail.Split(Sep));
        var i = 0;
        while (i < comps.Count)
        {
            if (comps[i].Length == 0 || comps[i] == ".") comps.RemoveAt(i);
            else if (comps[i] == "..")
            {
                if (i > 0 && comps[i - 1] != "..")
                {
                    comps.RemoveRange(i - 1, 2);
                    i--;
                }
                else if (i == 0 && root.Length > 0) comps.RemoveAt(i);
                else i++;
            }
            else i++;
        }
        if (prefix.Length == 0 && comps.Count == 0) comps.Add(".");
        return prefix + string.Join(Sep, comps);
    }

    /// <summary>ntpath.basename: хвост после последней черты (обеих) за корнем.</summary>
    public static string BaseNameNt(string p)
    {
        var (_, _, tail) = SplitRootNt(p);
        var i = tail.Length;
        while (i > 0 && !IsSep(tail[i - 1])) i--;
        return tail[i..];
    }

    /// <summary>
    /// ntpath.normcase на Windows: «/» → «\» и строчные буквы средствами системы (LCMapStringEx, инвариантный язык) —
    /// ровно так считает Python на Windows. На других системах (только для испытаний) — str.lower().
    /// </summary>
    public static string NormCaseNt(string s)
    {
        if (s.Length == 0) return s;
        var slashed = s.Replace('/', Sep);
        if (!OperatingSystem.IsWindows()) return PyText.Lower(slashed);
        var buffer = new char[slashed.Length];
        var written = LCMapStringEx("", LcmapLowercase, slashed, slashed.Length, buffer, buffer.Length, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero);
        if (written <= 0) throw new InvalidOperationException("LCMapStringEx отказал при приведении пути к строчным буквам");
        return new string(buffer, 0, written);
    }

    private const uint LcmapLowercase = 0x00000100;

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, EntryPoint = "LCMapStringEx", SetLastError = true)]
    private static extern int LCMapStringEx(string localeName, uint mapFlags, string source, int sourceLength,
        [Out] char[] destination, int destinationLength, IntPtr versionInfo, IntPtr reserved, IntPtr sortHandle);

    // ───────────── posixpath ─────────────

    /// <summary>posixpath.normpath: две начальные черты сохраняются, одна или три и больше — одна; «.» и «..» убраны по тексту.</summary>
    public static string NormPathPosix(string path)
    {
        if (path.Length == 0) return ".";
        string initial;
        string rest;
        if (path[0] != '/') { initial = ""; rest = path; }
        else if (path.Length < 2 || path[1] != '/' || (path.Length > 2 && path[2] == '/')) { initial = "/"; rest = path[1..]; }
        else { initial = "//"; rest = path[2..]; }
        var comps = new List<string>();
        foreach (var comp in rest.Split('/'))
        {
            if (comp.Length == 0 || comp == ".") continue;
            if (comp != ".." || (initial.Length == 0 && comps.Count == 0) || (comps.Count > 0 && comps[^1] == ".."))
                comps.Add(comp);
            else if (comps.Count > 0)
                comps.RemoveAt(comps.Count - 1);
        }
        var joined = initial + string.Join('/', comps);
        return joined.Length == 0 ? "." : joined;
    }

    /// <summary>posixpath.basename: всё после последней «/».</summary>
    public static string BaseNamePosix(string p) => p[(p.LastIndexOf('/') + 1)..];
}
