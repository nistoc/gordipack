using System.Globalization;
using System.Runtime.InteropServices;

namespace GordiWall;

/// <summary>
/// datetime.fromisoformat у Python 3.11+ — разбор метки времени по тем же шагам, что у исходника на C: работа идёт
/// по байтам UTF-8 с нулевым концом, поэтому и причуды те же (любой один знак между датой и временем, недели ISO,
/// «24:00» как полночь следующих суток, запятая вместо точки в долях секунды).
/// </summary>
internal static class PyIso
{
    /// <summary>Разобранная метка: поля даты и времени и признак «со смещением» (aware) — у Python такой час нельзя
    /// вычесть из часа без смещения.</summary>
    internal readonly record struct Stamp(int Year, int Month, int Day, int Hour, int Minute, int Second, int Microsecond, bool Aware);

    /// <summary>Разобрать строку; false — там, где Python поднимает ValueError.</summary>
    public static bool TryParse(string text, out Stamp stamp)
    {
        stamp = default;
        byte[] raw;
        try
        {
            raw = SqliteNative.StrictUtf8.GetBytes(text);
        }
        catch (System.Text.EncoderFallbackException)
        {
            return false;
        }
        var len = raw.Length;
        if (len < 7) return false;
        // нулевой конец, как у строки C: на нём держатся проверки «дошли до конца»
        var s = new byte[len + 2];
        raw.CopyTo(s, 0);

        var separator = FindSeparator(s, len);
        if (separator < 0) return false;
        int year = 0, month = 0, day = 0, hour = 0, minute = 0, second = 0, micro = 0;
        if (ParseDate(s, separator, ref year, ref month, ref day) != 0) return false;

        var rv = 0;
        long tzOffsetMicro = 0;
        if (len > separator)
        {
            // знак-разделитель может занимать несколько байтов UTF-8
            var p = separator;
            if ((s[p] & 0x80) == 0) p += 1;
            else
                p += (s[p] & 0xf0) switch { 0xe0 => 3, 0xf0 => 4, _ => 2 };
            if (p > len) return false;
            rv = ParseTime(s, p, len, ref hour, ref minute, ref second, ref micro, ref tzOffsetMicro);
        }
        if (rv < 0) return false;
        // смещение обязано быть строго меньше суток в обе стороны
        if (rv == 1 && Math.Abs(tzOffsetMicro) >= 86_400_000_000L) return false;

        if (hour == 24 && month is >= 1 and <= 12 && year is >= 1 and <= 9999)
        {
            var inMonth = DateTime.DaysInMonth(year, month);
            if (day <= inMonth)
            {
                if (minute != 0 || second != 0 || micro != 0) return false;
                hour = 0;
                day += 1;
                if (day > inMonth)
                {
                    day = 1;
                    month += 1;
                    if (month > 12)
                    {
                        month = 1;
                        year += 1;
                    }
                }
            }
        }
        if (year is < 1 or > 9999 || month is < 1 or > 12 || day < 1 || day > DateTime.DaysInMonth(year, month)) return false;
        if (hour is < 0 or > 23 || minute is < 0 or > 59 || second is < 0 or > 59 || micro is < 0 or > 999_999) return false;
        stamp = new Stamp(year, month, day, hour, minute, second, micro, rv == 1);
        return true;
    }

    private static bool IsDigit(byte c) => c is >= (byte)'0' and <= (byte)'9';

    // Где кончается дата: по знакам 4 и 5 различаются все допустимые её виды
    private static int FindSeparator(byte[] s, int len)
    {
        if (len == 7) return 7;
        if (s[4] == '-')
        {
            if (s[5] == 'W')
            {
                if (len < 8) return -1;
                if (len > 8 && s[8] == '-')
                {
                    if (len == 9) return -1;
                    if (len > 10 && IsDigit(s[10])) return 8;
                    return 10;
                }
                return 8;
            }
            return 10;
        }
        if (s[4] == 'W')
        {
            var idx = 7;
            for (; idx < len; ++idx)
                if (!IsDigit(s[idx])) break;
            if (idx < 9) return idx;
            return idx % 2 == 0 ? 7 : 8;
        }
        return 8;
    }

    // Ровно count цифр с позиции p; -1 — не цифра. Значение накапливается в value (на входе 0).
    private static int ParseDigits(byte[] s, int p, int count, ref int value)
    {
        for (var i = 0; i < count; i++)
        {
            if (p >= s.Length) return -1;
            var digit = s[p++] - '0';
            if (digit is < 0 or > 9) return -1;
            value = value * 10 + digit;
        }
        return p;
    }

    private static int ParseDate(byte[] s, int len, ref int year, ref int month, ref int day)
    {
        var p = ParseDigits(s, 0, 4, ref year);
        if (p < 0) return -1;
        var usesSeparator = s[p] == '-';
        if (usesSeparator) p++;
        if (s[p] == 'W')
        {
            p++;
            int week = 0, weekDay = 0;
            p = ParseDigits(s, p, 2, ref week);
            if (p < 0) return -3;
            if (p < len)
            {
                if (usesSeparator && s[p++] != '-') return -2;
                p = ParseDigits(s, p, 1, ref weekDay);
                if (p < 0) return -4;
            }
            else
            {
                weekDay = 1;
            }
            return IsoToYmd(year, week, weekDay, ref year, ref month, ref day);
        }
        p = ParseDigits(s, p, 2, ref month);
        if (p < 0) return -1;
        if (usesSeparator && s[p++] != '-') return -2;
        p = ParseDigits(s, p, 2, ref day);
        return p < 0 ? -1 : 0;
    }

    // Год, неделя и день недели ISO → год, месяц, день
    private static int IsoToYmd(int isoYear, int isoWeek, int isoDay, ref int year, ref int month, ref int day)
    {
        if (isoYear is < 1 or > 9999) return -4;
        if (isoWeek is <= 0 or >= 53)
        {
            if (isoWeek != 53 || ISOWeek.GetWeeksInYear(isoYear) != 53) return -2;
        }
        if (isoDay is <= 0 or >= 8) return -3;
        // понедельник первой недели ISO: неделя с 4 января
        var jan4 = new DateTime(isoYear, 1, 4);
        var mondayOffset = ((int)jan4.DayOfWeek + 6) % 7;
        var ordinal = jan4.Ticks / TimeSpan.TicksPerDay - mondayOffset + (isoWeek - 1) * 7L + isoDay - 1;
        // вне лет 1…9999 у Python день переводится в год 0 или 10000, и дальше дата не проходит проверку
        if (ordinal < 0 || ordinal > DateTime.MaxValue.Ticks / TimeSpan.TicksPerDay) return -5;
        var date = new DateTime(ordinal * TimeSpan.TicksPerDay);
        (year, month, day) = (date.Year, date.Month, date.Day);
        return 0;
    }

    private static int ParseTime(byte[] s, int start, int len, ref int hour, ref int minute, ref int second, ref int micro, ref long tzOffsetMicro)
    {
        var end = len;
        var tzPos = start;
        do
        {
            if (s[tzPos] is (byte)'Z' or (byte)'+' or (byte)'-') break;
        } while (++tzPos < end);

        var rv = ParseHhMmSsFf(s, start, tzPos, ref hour, ref minute, ref second, ref micro);
        if (rv < 0) return rv;
        if (tzPos == end) return rv == 1 ? -5 : 0;
        if (tzPos > end) return -5;

        if (s[tzPos] == 'Z')
        {
            tzOffsetMicro = 0;
            return s[tzPos + 1] != 0 ? -5 : 1;
        }

        var sign = s[tzPos] == '-' ? -1 : 1;
        tzPos++;
        int tzHour = 0, tzMinute = 0, tzSecond = 0, tzMicro = 0;
        rv = ParseHhMmSsFf(s, tzPos, end, ref tzHour, ref tzMinute, ref tzSecond, ref tzMicro);
        tzOffsetMicro = sign * ((tzHour * 3600L + tzMinute * 60L + tzSecond) * 1_000_000L + tzMicro);
        return rv != 0 ? -5 : 1;
    }

    private static readonly int[] MicroCorrection = [100000, 10000, 1000, 100, 10];

    // ЧЧ[:ММ[:СС[.доли]]] либо слитно; 0 — разобрано до конца, 1 — за разобранным что-то осталось, меньше нуля — отказ
    private static int ParseHhMmSsFf(byte[] s, int start, int end, ref int hour, ref int minute, ref int second, ref int micro)
    {
        hour = minute = second = micro = 0;
        var p = start;
        var hasSeparator = true;
        for (var i = 0; i < 3; i++)
        {
            var value = 0;
            p = ParseDigits(s, p, 2, ref value);
            if (p < 0) return -3;
            if (i == 0) hour = value;
            else if (i == 1) minute = value;
            else second = value;

            var c = s[p++];
            if (i == 0) hasSeparator = c == ':';
            if (p >= end) return c != 0 ? 1 : 0;
            if (hasSeparator && c == ':')
            {
                // двоеточие после секунд — не разделитель долей
                if (i == 2) return -4;
                continue;
            }
            if (c is (byte)'.' or (byte)',')
            {
                // доли бывают только у секунд, не у часов и минут
                if (i < 2) return -3;
                break;
            }
            if (!hasSeparator) --p;
            else return -4;
        }

        var remains = end - p;
        var toParse = remains >= 6 ? 6 : remains;
        if (toParse <= 0) return -3;
        p = ParseDigits(s, p, toParse, ref micro);
        if (p < 0) return -3;
        if (toParse < 6) micro *= MicroCorrection[toParse - 1];
        while (IsDigit(s[p])) ++p;
        return s[p] != 0 ? 1 : 0;
    }
}

/// <summary>
/// Перенос scripts/local_time.py — единственного места показа местного времени рядом с UTC.
/// Зона — системная зона машины запуска, смещение считается НА ДАТУ записи (лето и зима — сами).
/// </summary>
internal static class LocalTime
{
    // Поля struct tm библиотеки C: секунды, минуты, часы, день месяца, месяц с нуля, год от 1900, день недели, день года, признак лета
    [StructLayout(LayoutKind.Sequential)]
    private struct Tm
    {
        public int Sec, Min, Hour, MDay, Mon, Year, WDay, YDay, IsDst;
    }

    // Та же функция, которой местное время на Windows получает сам Python (localtime_s библиотеки C): те же правила
    // перехода на летнее время, та же зона из среды и тот же отказ для часов до 1970 года и после 3000-го.
    [DllImport("ucrtbase", CallingConvention = CallingConvention.Cdecl)]
    private static extern int _localtime64_s(out Tm tm, in long time);

    /// <summary>
    /// utc_to_local(s): 'ГГГГ-ММ-ДД ЧЧ:ММ[:СС[.доли]]' (UTC из базы) → «&lt;как было&gt; UTC (&lt;ЧЧ:ММ&gt; местное)»;
    /// если местные сутки другие — «(&lt;ДД.ММ ЧЧ:ММ&gt; местное)». Пустое (NULL, пустая строка, 0) — «—».
    /// Метка, которую не разобрать или не перевести, остаётся «&lt;как было&gt; UTC» без скобок.
    /// Значение — как пришло из базы: текст, целое или null.
    /// </summary>
    public static string UtcToLocal(object? s)
    {
        if (!PyText.Truthy(s)) return "—";
        var txt = PyText.Strip(PyText.Show(s));
        if (!PyIso.TryParse(txt, out var dt)) return $"{txt} UTC";
        // dt.replace(tzinfo=utc): поля читаются как UTC, каким бы ни было смещение в самой строке
        var utc = new DateTime(dt.Year, dt.Month, dt.Day, dt.Hour, dt.Minute, dt.Second, DateTimeKind.Utc);
        if (!TryLocal(utc, out var loc)) return $"{txt} UTC";
        if (loc.Year != dt.Year || loc.Month != dt.Month || loc.Day != dt.Day)
            return $"{txt} UTC ({loc.Day:00}.{loc.Month:00} {loc.Hour:00}:{loc.Minute:00} местное)";
        return $"{txt} UTC ({loc.Hour:00}:{loc.Minute:00} местное)";
    }

    // Местные год, месяц, день, час и минута для часа UTC; false — там, где у Python OSError или OverflowError.
    // Источник зоны — единственное выражение во всей службе (ниже): на Windows — библиотека C, как у самого Python,
    // иначе — системная зона среды. Других мест, где служба узнаёт зону машины, нет и заводить их нельзя: два источника
    // зоны однажды разошлись бы молча.
    private static bool TryLocal(DateTime utc, out (int Year, int Month, int Day, int Hour, int Minute) loc) =>
        OperatingSystem.IsWindows() ? CrtLocal(utc, out loc) : ZoneInfoLocal(utc, out loc);

    // localtime_s библиотеки C — тот же путь, что у Python на Windows
    private static bool CrtLocal(DateTime utc, out (int Year, int Month, int Day, int Hour, int Minute) loc)
    {
        loc = default;
        var seconds = (utc.Ticks - DateTime.UnixEpoch.Ticks) / TimeSpan.TicksPerSecond;
        if (_localtime64_s(out var tm, in seconds) != 0) return false;
        loc = (tm.Year + 1900, tm.Mon + 1, tm.MDay, tm.Hour, tm.Min);
        return loc.Year is >= 1 and <= 9999;
    }

    // Системная зона среды — вне Windows
    private static bool ZoneInfoLocal(DateTime utc, out (int Year, int Month, int Day, int Hour, int Minute) loc)
    {
        loc = default;
        try
        {
            var local = TimeZoneInfo.ConvertTimeFromUtc(utc, TimeZoneInfo.Local);
            loc = (local.Year, local.Month, local.Day, local.Hour, local.Minute);
            return true;
        }
        catch (ArgumentException)
        {
            return false;
        }
    }
}
