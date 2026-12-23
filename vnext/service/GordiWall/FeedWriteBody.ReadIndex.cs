namespace GordiWall;

/// <summary>
/// Подкоманда read-index тела «feed-write»: указатель заголовками (вызов с --index, в том числе вместе с --to-me, и вторая
/// половина обзора --wake) и проход заголовками с основанием (--pass-by-index --basis) — перенос ветки «if args.index»
/// scripts/read-messages.py.
///
/// Указатель отметку прочитанного не двигает и ключа не выдаёт: прочитать заголовки — не то же самое, что прочитать ленту.
/// Охват считается тем же условием, что и отбор, но без предела; срочность — по показанным (FeedWriteBody.Urgency.cs).
///
/// Проход заголовками — одна транзакция BEGIN IMMEDIATE, взятая ДО чтения отметки: чтение отметки; «уже дальше» — ничего
/// не пишется; счёт личных обращений; записки, прочитанные телами отбором --to-me (отрезки 'read' по одной записке);
/// объявленные отрезки 'declared', разрезанные вокруг них; сдвиг отметки; фиксация. Это единственное усиление против
/// прежнего скрипта, где отметка читалась и писалась без замка: проход и возврат отметки новым чатом больше не могут
/// разминуться. Замок не получен за пять секунд — сбой с кодом 70, ничего не записано.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string PersonalShown =
        "SELECT COUNT(*) FROM message_addressee WHERE role = ? AND kind = 'to' AND message_id IN ({0})";

    private const string PersonalInPass =
        "SELECT COUNT(*) FROM message_addressee WHERE role = ? AND kind = 'to' AND message_id > ? AND message_id <= ?";

    private const string ReadBodiesInPass =
        "SELECT DISTINCT from_id FROM cursor_segments WHERE role = ? AND kind = 'read' "
        + "AND from_id = to_id AND from_id > ? AND from_id <= ?";

    private const string InsertDeclared =
        "INSERT INTO cursor_segments (role, from_id, to_id, kind, basis, authorized, at) "
        + "VALUES (?, ?, ?, 'declared', ?, ?, datetime('now'))";

    /// <summary>Чьим словом разрешён проход заголовками — пишется в каждый объявленный отрезок, как у скрипта.</summary>
    private const string PassAuthorized = "owner:2026-08-12 11:07 UTC («да, со записью способа»)";

    /// <summary>Основание прохода короче этого (после strip, в знаках Unicode) — отказ кодом 2.</summary>
    private const int MinBasisLength = 12;

    /// <summary>Указатель и, с признаком pass, проход заголовками. Код — 0 или 2 (проход без основания).</summary>
    private static int ShowIndex(BodyOutput io, CardsConn conn, ReadModeArgs a, List<NoteRow> rows,
        List<string> conditions, List<object?> parameters, bool markReturned)
    {
        var totalSql = "SELECT COUNT(*) FROM messages";
        if (conditions.Count > 0) totalSql += " WHERE " + string.Join(" AND ", conditions);
        var inScope = (long)conn.One(totalSql, parameters.ToArray())![0]!;
        var markNote = markReturned
            ? "этот указатель отметку прочитанного не сдвигал — её вернула строка возврата выше"
            : "отметка прочитанного НЕ сдвинута";
        io.Print($"📇 УКАЗАТЕЛЬ для {a.RoleArg}: {rows.Count} записок из {inScope} в отборе ({markNote}, ключ НЕ выдан)");
        if (rows.Count < inScope)
        {
            // обрез возможен только при явном --limit: умолчание указателя — весь долг
            io.Print($"   🔴 ПОКАЗАНЫ НЕ ВСЕ: обрезано на --limit {a.Limit}, за краем ещё {inScope - rows.Count} записок.");
            io.Print($"   👉 весь указатель сразу: тот же вызов БЕЗ --limit (или --limit {inScope}). "
                     + "Заголовки дёшевы — в 30–46 раз дешевле тел.");
        }
        if (rows.Count == 0) io.Print("   пусто");

        // Срочность вычисляется здесь и сейчас — по всем строкам до печати первой
        var urgency = Annotate(conn, rows, a.RoleArg);
        foreach (var row in rows)
        {
            var head = HeadLine(row.Body);
            var state = urgency[row.Id];
            var mark = MarkFor(state, row.Priority);
            var why = !state.Burn && state.Why is not null ? $"  ({state.Why})" : "";
            // порядок вычисления — как у f-строки: метка времени, значок, автор шириной 6, заголовок
            var ts = SliceHead(row.Ts, 16);
            io.Print($"  #{row.Id} {ts} {mark} [{PyText.FormatWidth(row.Writer, 6)}] {PyText.Head(head, 96)}{why}");
        }
        var burning = urgency.Values.Count(s => s.Burn);
        if (rows.Count > 0)
        {
            // срочность — по показанным: при обрезе «0 срочных» относится к окну, а не к долгу, и это названо
            var scope = rows.Count < inScope
                ? $"из {rows.Count} ПОКАЗАННЫХ (за краем ещё {inScope - rows.Count} — о них эта строка не говорит НИЧЕГО)"
                : $"из {rows.Count}";
            io.Print($"\n   🔴 срочных СЕЙЧАС: {burning} {scope} — считается на каждом чтении, порог {UrgencyWindowHours} ч");
            // личные обращения — ДО прохода, а не после: источник тот же, что у прохода, счёт — по показанным
            long? personalShown;
            try
            {
                var placeholders = string.Join(",", rows.Select(_ => "?"));
                var values = new List<object?> { a.RoleArg };
                values.AddRange(rows.Select(r => (object?)r.Id));
                personalShown = (long)conn.One(string.Format(PersonalShown, placeholders), values.ToArray())![0]!;
            }
            catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
            {
                personalShown = null;
            }
            if (personalShown is { } n && n != 0)
                io.Print($"   ⚠️ ЛИЧНО К ТЕБЕ обращались в {n} из показанных — их тела не читаны. Реши их судьбу ДО прохода:\n"
                         + "      телами их покажет обычный вызов без --index; проход заголовками скажет писавшим, что тела ты не читала.");
        }
        io.Print();
        io.Print("⚠️ Это ЗАГОЛОВКИ. Обычный вызов без --index покажет своё телами, а остальное так же, заголовками;");
        io.Print("   до обычного чтения с подтверждением показанное остаётся непрочитанным — и это верно.");

        return a.Pass ? PassByIndex(io, conn, a, rows) : 0;
    }

    /// <summary>
    /// Первая непустая строка тела без пробелов по краям, затем без «#», «*», «>» и пробелов слева и снова без пробелов
    /// по краям. Пустое тело (NULL, пустая строка, 0) — пустой заголовок; иное не-текстовое — AttributeError, как у Python.
    /// </summary>
    private static string HeadLine(object? body)
    {
        var text = body switch
        {
            string s => s,
            _ when !PyText.Truthy(body) => "",
            _ => throw new PyError("AttributeError", $"'{PyText.TypeName(body)}' object has no attribute 'splitlines'"),
        };
        var head = PyText.SplitLines(text).Select(PyText.Strip).FirstOrDefault(l => l.Length > 0) ?? "";
        return PyText.Strip(PyText.LStripChars(head, "#*> "));
    }

    /// <summary>значение[:n] у Python для поля: строка — первые n знаков Unicode; иное — TypeError.</summary>
    private static string SliceHead(object? value, int n) =>
        value is string s
            ? PyText.Head(s, n)
            : throw new PyError("TypeError", $"'{PyText.TypeName(value)}' object is not subscriptable");

    /// <summary>
    /// Проход заголовками с основанием: долг убирается из виду, но не из мира — готовая выборка cursor_gaps покажет
    /// писавшим, что их записки до роли не дошли. Тексты отказов и итоговых строк — скрипта.
    /// </summary>
    private static int PassByIndex(BodyOutput io, CardsConn conn, ReadModeArgs a, List<NoteRow> rows)
    {
        if (rows.Count == 0)
        {
            io.Print("\n⛔ Проходить нечего: в отборе пусто. Отметка прочитанного не тронута.");
            return 0;
        }
        if (!PyText.Truthy(a.Basis) || PyText.Length(PyText.Strip(a.Basis!)) < MinBasisLength)
        {
            io.Print("\n⛔ --pass-by-index ОТКЛОНЁН: нужен --basis «чем обосновано» (не короче 12 знаков).\n"
                     + "   Основание — не формальность: оно ЕДИНСТВЕННОЕ, что отличает честный проход\n"
                     + "   от молчаливого пропуска, и читать его будут те, чьи записки ты не прочла телом.");
            return 2;
        }
        var basis = PyText.Strip(a.Basis!);
        var top = rows.Max(r => r.Id);

        // Одна транзакция с замком — до чтения отметки
        conn.Db.Exec("BEGIN IMMEDIATE");
        var cur = conn.One(CursorRow, a.Role);
        object? prev = cur is null ? 0L : cur[0];
        // top <= prev у Python: отметка NULL или строка — TypeError
        if (PyLess("<=", top, prev))
        {
            conn.Rollback();
            io.Print("\n⛔ Отметка прочитанного уже дальше показанного — проходить нечего.");
            return 0;
        }
        var prevId = (long)prev!;
        long? personal;
        try
        {
            personal = (long)conn.One(PersonalInPass, a.Role, prevId, top)![0]!;
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            personal = null;
        }
        // Объявленный отрезок разрезается вокруг уже прочитанных телами записок: иначе писавшему сказали бы «не дошло»
        // про то, что дошло
        var readIds = conn.Execute(ReadBodiesInPass, a.Role, prevId, top)
            .Select(r => r[0] is long id ? id : throw new InvalidOperationException("from_id отрезка в cursor_segments не целое"))
            .Order()
            .ToList();
        var pieces = new List<(long Low, long High)>();
        var start = prevId + 1;
        foreach (var mid in readIds.Append(top + 1))
        {
            if (mid > start) pieces.Add((start, mid - 1));
            start = mid + 1;
        }
        foreach (var (low, high) in pieces)
            conn.Execute(InsertDeclared, a.Role, low, high, basis, PassAuthorized);
        conn.Execute(MoveCursor, top, a.Role);
        conn.Commit();

        io.Print($"\n📄 ПРОЙДЕНО УКАЗАТЕЛЕМ: [{prevId + 1}..{top}] — {top - prevId} записок. Отметка прочитанного {prevId} → {top}.");
        io.Print($"   основание: {basis}");
        long? unreadPersonal = personal is { } p && p != 0 ? p - readIds.Count : personal;
        if (readIds.Count > 0)
            io.Print($"   ✅ Прочитаны ТЕЛАМИ ранее (отбор --to-me): {readIds.Count} — объявленный отрезок разрезан вокруг них "
                     + $"({pieces.Count} шт.),\n      и писавшим об этих записках НЕ будет сказано «не дошло».");
        if (unreadPersonal is { } u && u != 0)
            io.Print($"   ⚠️ Среди них {u} записок, где к тебе ОБРАЩАЛИСЬ полем — их тела ты не читала. "
                     + "Механизм скажет об этом писавшим.");
        io.Print("   ⚖️ Долг убран ИЗ ВИДУ, но НЕ ИЗ МИРА: готовая выборка cursor_gaps покажет писавшим,\n"
                 + "      что их записки до тебя не дошли, и попросит повторить.");
        return 0;
    }
}
