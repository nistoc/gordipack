using System.Globalization;
using System.Numerics;

namespace GordiWall;

/// <summary>Тело «backlog-read», подкоманды show (одна карточка целиком) и queue (очередь приёмок по всем ролям).</summary>
internal static partial class BacklogReadBody
{
    // ───────────── show ─────────────

    /// <summary>Номер карточки — базе: целое шире 64 бит у Python — OverflowError при передаче параметра.</summary>
    private static long CardNumber(string id)
    {
        var n = BigInteger.Parse(id, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        if (n < long.MinValue || n > long.MaxValue)
            throw new PyFailure("OverflowError: Python int too large to convert to SQLite INTEGER");
        return (long)n;
    }

    private static void Show(CardsConn conn, BodyOutput io, string id, string? envRole)
    {
        var number = CardNumber(id);
        var found = conn.Execute(
            "SELECT id, role, title, body_md, status, priority, tags, parent_id, parent_track, "
            + "blocked_reason, created_by, created_at, updated_at, done_when, reviewer FROM backlog WHERE id = ?",
            number);
        if (found.Count == 0)
        {
            io.PrintErr($"ERR: backlog #{id} не найден");
            throw new CardsExit(1);
        }
        var row = found[0];
        var bid = row[0];
        var body = row[3];
        var parent = row[7];
        var track = row[8];
        var blocked = row[9];
        var doneWhen = row[13];
        var reviewer = row[14];

        io.Print($"# backlog #{PyText.Show(bid)} — {PyText.Show(row[2])}");
        var tagItems = TagItems(row[6], out _) ?? throw new PyFailure("TypeError: can only join an iterable");
        for (var i = 0; i < tagItems.Count; i++)
            if (tagItems[i].OtherType is { } other)
                throw new PyFailure($"TypeError: sequence item {i}: expected str instance, {other} found");
        var tagsText = string.Join(", ", tagItems.Select(t => t.Text));
        io.Print($"роль: {PyText.Show(row[1])} · статус: {PyText.Show(row[4])} · приоритет: {PyText.Show(row[5])} · "
                 + $"теги: {(tagsText.Length > 0 ? tagsText : "—")}");

        // Цепочка предков целиком; повтор номера обрывает подъём (петля в данных не вешает показ)
        if (PyText.Truthy(parent))
        {
            var chain = new List<object>();
            var p = parent;
            while (PyText.Truthy(p) && !chain.Any(seen => SameValue(seen, p)))
            {
                chain.Add(p!);
                var next = conn.Execute("SELECT parent_id FROM backlog WHERE id = ?", p);
                p = next.Count > 0 ? next[0][0] : null;
            }
            io.Print("родитель: " + string.Join(" → ", chain.Select(c => $"#{PyText.Show(c)}")));
        }
        var children = conn.Execute("SELECT id FROM backlog WHERE parent_id = ? ORDER BY id", number);
        if (children.Count > 0)
            io.Print("потомки: " + string.Join(" ", children.Select(c => $"#{PyText.Show(c[0])}")));
        if (PyText.Truthy(track)) io.Print($"трек: {PyText.Show(track)}");
        if (PyText.Truthy(blocked)) io.Print($"⛔ причина блокировки: {PyText.Show(blocked)}");
        // Приёмщик печатается всегда — имя или «не назначен»: молчание читалось как «приёмщика нет»
        var reviewerText = PyText.Truthy(reviewer) ? PyText.Strip(PyText.Show(reviewer)) : "";
        io.Print($"🫱 приёмщик: {(reviewerText.Length > 0 ? reviewerText : "не назначен")}");
        io.Print(new CardsTurn(conn, number).Line(number, PyText.Upper(PyText.Strip(envRole ?? ""))));
        // Критерий печатается всегда — и когда он есть, и когда его нет
        if (PyText.Truthy(doneWhen))
        {
            io.Print($"🎯 критерий готовности: {PyText.Show(doneWhen)}");
        }
        else
        {
            io.Print("✎ критерий готовности: НЕ ЗАДАН — чем докажешь, что сделано?");
            io.Print($"   записать: backlog.py criterion {PyText.Show(bid)} --actor <РОЛЬ> --text \"...\"");
        }
        io.Print($"создал: {PyText.Show(row[10])} @ {LocalTime.UtcToLocal(row[11])} · обновлён: {LocalTime.UtcToLocal(row[12])}");
        io.Print($"\n{(PyText.Truthy(body) ? PyText.Show(body) : "(нет описания)")}\n");

        var tests = conn.Execute("SELECT id, title, method, status FROM backlog_tests WHERE backlog_id = ? ORDER BY id", number);
        if (tests.Count > 0)
        {
            io.Print("## Тесты");
            foreach (var t in tests)
                io.Print($"  [{PyText.Show(t[3])}] ({PyText.Show(t[2])}) {PyText.Show(t[1])}  (test #{PyText.Show(t[0])})");
            io.Print();
        }

        io.Print("## История");
        var events = conn.Execute(
            "SELECT at, actor_role, event_type, from_status, to_status, body_md "
            + "FROM backlog_events WHERE backlog_id = ? ORDER BY id", number);
        foreach (var e in events)
        {
            var arrow = e[2] as string == "status_change" ? $" {PyText.Show(e[3])}→{PyText.Show(e[4])}" : "";
            var extra = PyText.Truthy(e[5]) ? $" — {PyText.Show(e[5])}" : "";
            var what = e[2] as string == "turn" && CardsTurn.PassedTo(PyText.Show(e[5])) is { } to
                ? $"передала ход: {to}"
                : $"{PyText.Show(e[2])}{arrow}{extra}";
            io.Print($"  {LocalTime.UtcToLocal(e[0])} [{PyText.Show(e[1])}] {what}");
        }
    }

    /// <summary>Равенство значений из базы, как «in» у списка Python: число с числом, текст с текстом.</summary>
    private static bool SameValue(object? x, object? y) => (x, y) switch
    {
        (long a, long b) => a == b,
        (string a, string b) => string.Equals(a, b, StringComparison.Ordinal),
        _ => false,
    };

    // ───────────── queue ─────────────

    private static void Queue(CardsConn conn, BodyOutput io, QueueArgs a)
    {
        // Час замера печатает сама команда запросом к базе: роль не может приписать чужому часу свой список
        var dbNow = PyText.Show(conn.Execute("SELECT strftime('%Y-%m-%d %H:%M:%S', 'now')")[0][0]);
        var aliveRoles = PyText.Show(conn.Execute("SELECT COUNT(*) FROM roles WHERE lifecycle='alive'")[0][0]);
        var rows = conn.Execute(
            "SELECT b.id, b.role, b.title,"
            + " (SELECT MAX(e.at) FROM backlog_events e WHERE e.backlog_id = b.id"
            + "   AND e.to_status = 'in_review') AS сдано,"
            + " CAST((julianday('now') - julianday(COALESCE("
            + "   (SELECT MAX(e.at) FROM backlog_events e WHERE e.backlog_id = b.id"
            + "     AND e.to_status = 'in_review'), b.updated_at))) * 24 AS INTEGER),"
            + " CASE WHEN instr(b.body_md, 'python ') > 0 OR EXISTS("
            + "   SELECT 1 FROM backlog_events e2 WHERE e2.backlog_id = b.id"
            + "    AND e2.event_type = 'comment' AND instr(e2.body_md, 'python ') > 0)"
            + "  THEN 1 ELSE 0 END,"
            + " b.reviewer"
            + " FROM backlog b WHERE b.status = 'in_review' ORDER BY сдано");
        // Строка с часом — копируемая целиком в записку
        io.Print($"🧾 ОЧЕРЕДЬ ПРИЁМОК — замер {dbNow} UTC · ролей просмотрено {aliveRoles} (alive)");
        if (rows.Count == 0)
        {
            io.Print("   очередь приёмок ПУСТА: карточек на приёмке (in_review) — 0");
            return;
        }

        // Свои приёмки — первыми: карточки, где приёмщик — спрашивающая роль, помечены 👉. Сравнение — по имени роли целиком,
        // без учёта регистра; приёмщик, записанный правилом словами, не принадлежит никому. Порядок внутри частей — по часу сдачи.
        var asker = PyText.Upper(PyText.Strip(a.Role ?? ""));
        bool IsMine(object? reviewer) =>
            asker.Length > 0 && PyText.Upper(PyText.Strip(PyText.Truthy(reviewer) ? PyText.Show(reviewer) : "")) == asker;

        if (asker.Length > 0)
        {
            rows = rows.OrderBy(r => IsMine(r[6]) ? 0 : 1).ToList();
            io.Print($"   👉 первыми — где приёмщик ты ({asker}): " + $"{rows.Count(r => IsMine(r[6]))}");
        }
        foreach (var r in rows)
        {
            var submittedAt = r[3];
            var reviewer = r[6];
            var isNew = !string.IsNullOrEmpty(a.Since) && PyText.Truthy(submittedAt)
                        && PyText.CompareCodePoints(PyText.Show(submittedAt), a.Since) > 0;
            var newMark = (IsMine(reviewer) ? "👉 " : "") + (isNew ? "🆕 " : "");
            // Возраст: от двух суток — днями, меньше — часами
            if (r[4] is not long ageHours)
                throw new PyFailure("TypeError: '>=' not supported between instances of 'NoneType' and 'int'");
            var ageText = ageHours >= 48 ? $"{ageHours / 24} дн" : $"{ageHours} ч";
            var reviewerText = PyText.Truthy(reviewer) ? PyText.Strip(PyText.Show(reviewer)) : "";
            io.Print($"   {newMark}карточка #{PyText.Show(r[0])} [{PyText.Show(r[1])}] «{PyText.Head(PyText.Show(r[2]), 64)}» — на приёмке "
                     + $"{ageText} · приёмщик: {(reviewerText.Length > 0 ? reviewerText : "не назначен")} · "
                     + $"рецепт (python-строка в теле/комментариях): {(PyText.Truthy(r[5]) ? "есть" : "НЕ ВИДНО")}");
        }
        io.Print($"   итого {rows.Count} · сданное после твоего прошлого запроса помечает " + $"--since \"{dbNow}\"");
    }
}
