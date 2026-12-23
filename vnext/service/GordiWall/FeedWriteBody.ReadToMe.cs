namespace GordiWall;

/// <summary>
/// Подкоманда read-to-me тела «feed-write»: отбор «только обращённое ко мне» телами (вызов с --to-me без --index и первая
/// половина обзора --wake) — перенос пути тел scripts/read-messages.py для этого отбора.
///
/// Отбор идёт по полю адресата (message_addressee, kind='to'), а не по разбору тела. Отметку прочитанного он не двигает и
/// ключа не выдаёт: это подмножество ленты, а не её чтение. Зато каждое показанное тело записывается отрезком 'read' по
/// одной записке: без этой записи следующий проход заголовками объявил бы эти записки непрочитанными. Новые отрезки
/// пишутся транзакцией BEGIN IMMEDIATE, и список уже записанных читается внутри неё; новых нет — транзакции нет вовсе.
///
/// Прежняя перевыдача (неподтверждённая выдача ключа роли) сужает показ до её края, как у скрипта. Запрос «первая
/// непоказанная записка» скрипт делал и здесь, но его итог нужен только выдаче ключа — здесь он не повторяется.
/// Строки списка открытых карточек считает клиент (scripts/backlog_view.py) и присылает готовыми.
/// </summary>
internal static partial class FeedWriteBody
{
    private const string BrokenChronology =
        "SELECT COUNT(*) FROM (SELECT id, timestamp,   LAG(timestamp) OVER (ORDER BY id) AS prev FROM messages) "
        + "WHERE prev IS NOT NULL AND timestamp < prev";

    private const string UnreadAfter = "SELECT COUNT(*) FROM messages WHERE id > ?";

    private const string OpenIssue =
        "SELECT token, last_id FROM read_batches WHERE role = ? AND last_id > ? AND acked_at IS NULL "
        + "ORDER BY last_id DESC, issued_at DESC LIMIT 1";

    private const string ReadMarksOfRole =
        "SELECT from_id FROM cursor_segments WHERE role = ? AND kind = 'read' AND from_id = to_id";

    private const string InsertReadMark =
        "INSERT INTO cursor_segments (role, from_id, to_id, kind, basis, authorized, at) "
        + "VALUES (?, ?, ?, 'read', ?, 'self', datetime('now'))";

    private const string ReadMarkBasis = "тело показано отбором --to-me";

    /// <summary>Путь тел для отбора --to-me (и --to-me --all). Код — 0.</summary>
    private static int ShowToMe(BodyOutput io, CardsConn conn, ReadModeArgs a, List<NoteRow> rows, object? lastRead)
    {
        if (BrokenChronologyLine(conn) is { } warning) io.Print(warning);

        if (rows.Count == 0)
        {
            var unread = (long)conn.One(UnreadAfter, lastRead)![0]!;
            io.Print($"[{a.Role}] Обращённого ЛИЧНО к тебе среди непрочитанных НЕТ (cursor={PyText.Show(lastRead)})");
            if (unread != 0)
            {
                io.Print($"   ⚠️ В ЛЕНТЕ непрочитанных: {unread} — лента не дочитана: копии, объявления всем и "
                         + "заголовки остального покажет обычное чтение.");
                io.Print($"   👉 читать: python {a.Client} --role {a.Role}");
            }
            else
            {
                io.Print("   ✅ И в самой ленте непрочитанного нет — отметка прочитанного у головы.");
            }
            return 0;
        }

        // Неподтверждённая выдача ключа этой роли: показ сужается до её края, пока край в окне выборки
        if (!a.All)
        {
            var issued = conn.One(OpenIssue, a.Role, lastRead);
            if (issued is not null)
            {
                var edge = issued[1];
                var kept = rows.Where(r => PyLess("<=", r.Id, edge)).ToList();
                if (kept.Count > 0) rows = kept;
            }
        }

        var urgency = Annotate(conn, rows, a.RoleArg);
        foreach (var row in rows)
        {
            var tags = TagsText(row.Tags);
            io.Print($"--- #{row.Id} [{PyText.Show(row.Writer)}] {LocalTime.UtcToLocal(row.Ts)}"
                     + $"{BodyMark(urgency[row.Id], row.Priority)} {tags}");
            io.Print(PyText.Show(row.Body));
            io.Print();
        }

        foreach (var line in a.Reminder!) io.Print(line);
        io.Print();

        if (a.All)
        {
            io.Print($"[--all] разведка без отметки прочитанного: {rows.Count} нот, токен не выдан");
            return 0;
        }

        var shown = rows.Select(r => r.Id).ToList();
        var fresh = FreshReadMarks(conn, a.Role, shown);
        if (fresh.Count > 0)
        {
            conn.Db.Exec("BEGIN IMMEDIATE");
            // под замком — заново: параллельный вызов той же роли мог записать те же отметки
            fresh = FreshReadMarks(conn, a.Role, shown);
            foreach (var mid in fresh)
                conn.Execute(InsertReadMark, a.Role, mid, mid, ReadMarkBasis);
            conn.Commit();
        }
        io.Print($"📝 ЗАПИСАНО: тела показаны — записок {shown.Count}, новых отметок {fresh.Count}. "
                 + "Отметка прочитанного НЕ двинута.");
        io.Print("   ⚖️ Зачем запись: без неё следующий проход заголовками объявит эти же записки непрочитанными,\n"
                 + "      и писавшим будет сказано «не дошло» про то, что дошло. Теперь проход их вычитает.");
        return 0;
    }

    /// <summary>Номер записки — носитель отметки, а порядок показа — по времени: разрыв между ними называется строкой;
    /// разрывов нет — null.</summary>
    private static string? BrokenChronologyLine(CardsConn conn)
    {
        var broken = (long)conn.One(BrokenChronology)![0]!;
        if (broken == 0) return null;
        return $"⚠️  ВНИМАНИЕ: хронология id сломана ({broken} разрывов) — отметка может перепрыгнуть непрочитанное. "
               + "Не доверяй хвосту, читай по дате. Сообщи COORD.\n";
    }

    /// <summary>Срочность в шапке тела: горит, погасла с причиной или пометки не было.</summary>
    private static string BodyMark((bool Burn, string? Why) state, object? priority)
    {
        if (state.Burn) return $" ⚠️{PyText.Show(priority)}";
        return IsMarked(priority) && !string.IsNullOrEmpty(state.Why)
            ? $" ⚠️{PyText.Show(priority)}·снято: {state.Why}"
            : "";
    }

    /// <summary>Показанные записки, у которых ещё нет отрезка 'read' по одной записке за этой ролью, — в порядке показа.</summary>
    private static List<long> FreshReadMarks(CardsConn conn, string role, List<long> shown)
    {
        var already = conn.Execute(ReadMarksOfRole, role).Select(r => r[0]).OfType<long>().ToHashSet();
        return shown.Where(id => !already.Contains(id)).ToList();
    }

    /// <summary>
    /// " ".join(f"[{t}]" for t in (json.loads(tags) if tags else [])): список — его элементы, словарь — ключи, строка —
    /// её знаки; элемент печатается как str() у Python. Пустое поле — пусто; непустое число — TypeError json.loads;
    /// число, булево и null после разбора — TypeError обхода; текст не JSON — сбой, как падение скрипта.
    /// </summary>
    private static string TagsText(object? tags) =>
        PyText.Truthy(tags) ? string.Join(" ", TagItems(TagsRoot(tags)).Select(t => $"[{t}]")) : "";

    /// <summary>json.loads(непустое поле tags): число — TypeError, текст не JSON — сбой.</summary>
    private static object? TagsRoot(object? tags)
    {
        if (tags is not string text)
            throw new PyError("TypeError", $"the JSON object must be str, bytes or bytearray, not {PyText.TypeName(tags)}");
        try
        {
            return BacklogReadBody.PyJsonReader.Loads(text);
        }
        catch (BacklogReadBody.JsonTextError)
        {
            // Текст сообщения у Python свой (место и ожидание разборщика) — он здесь не повторяется, повторяется класс
            throw new InvalidOperationException("json.decoder.JSONDecodeError: поле tags записки не разбирается как JSON");
        }
        catch (NotSupportedException)
        {
            throw new InvalidOperationException("поле tags записки вложено глубже 400 уровней: такой разбор здесь не повторяется");
        }
    }

    /// <summary>map(str, разобранное поле tags): что именно обходится — в описании TagsText.</summary>
    private static List<string> TagItems(object? root)
    {
        var items = new List<string>();
        switch (root)
        {
            case List<object?> list:
                items.AddRange(list.Select(BacklogReadBody.PyStr));
                break;
            case BacklogReadBody.PyDict dict:
                items.AddRange(dict.Keys);
                break;
            case string s:
                for (var i = 0; i < s.Length;)
                {
                    PyText.CodePointAt(s, i, out var width);
                    items.Add(s.Substring(i, width));
                    i += width;
                }
                break;
            default:
                throw new PyError("TypeError", $"'{BacklogReadBody.PyTypeName(root)}' object is not iterable");
        }
        return items;
    }
}
