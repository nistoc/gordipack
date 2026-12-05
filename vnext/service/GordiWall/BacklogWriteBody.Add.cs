using System.Globalization;
using System.Text;
using System.Text.Json;

namespace GordiWall;

/// <summary>
/// Подкоманда add (cmd_add) и то, что живёт при ней в скрипте: вид работы по тегам и вопросы разбора замысла
/// (kind_and_questions, QUESTION_KINDS, OTHER_QUESTIONS, MANDATORY_QUESTION), проверка формы меток (_parse_tags).
/// </summary>
internal static partial class BacklogWriteBody
{
    private const string MandatoryQuestion = "НА ЧЕЙ ВОПРОС ОТВЕЧАЕТ ПРЕДЛАГАЕМОЕ? (умение вещи ≠ нужда спрашивающего)";

    // (ключевые теги, имя вида, три вопроса) — в порядке списка скрипта: первый вид, чей тег встретился, и берётся
    private static readonly (string[] Keys, string Label, string[] Questions)[] QuestionKinds =
    [
        (["rules", "rule", "skills", "norm"], "правило/норма",
        [
            "кому это сказано — зона и адресат (зона рук)?",
            "когда и чем это протухнет — срок годности (порядок)?",
            "чем держится: норма поведения или механизм (режим отказа)?",
        ]),
        (["security", "secrets", "rotation", "access"], "секреты/доступ",
        [
            "что утечёт или сломается при провале (цена ошибки)?",
            "как узнаешь, что защита ОТКАЗАЛА (режим отказа)?",
            "откатывается ли одним ходом (порядок)?",
        ]),
        (["tools", "tool", "acceptance", "guard", "bite", "mezosync"], "инструмент/проверка",
        [
            "какой краевой случай её ослепит (краевой случай)?",
            "у каждого требования есть встречный случай (охват)?",
            "что увидит роль при отказе — молчание или слово (режим отказа)?",
        ]),
    ];

    private static readonly (string Label, string[] Questions) OtherQuestions = ("прочее",
    [
        "есть ли путь дешевле (альтернатива)?",
        "боль в числах: сколько раз и почём (боль в числах)?",
        "чьи руки нужны кроме твоих (зона рук)?",
    ]);

    /// <summary>
    /// kind_and_questions: вид работы по тегам карточки → (имя вида, три вопроса разбора). Кривые теги — не отказ, а «прочее».
    /// Теги — текст JSON из базы: {t.strip().lower() for t in json.loads(теги or "[]")}. Список даёт свои строки, объект — свои
    /// ключи, строка — свои знаки; всё иное (число, не-строка в списке, негодный JSON) у скрипта исключение, то есть пустое множество.
    /// </summary>
    private static (string Label, string[] Questions) KindAndQuestions(object? tagsJson)
    {
        var tagSet = new HashSet<string>(StringComparer.Ordinal);
        try
        {
            if (PyText.Truthy(tagsJson) && tagsJson is not string) throw new JsonException("теги не текст");
            var text = PyText.Truthy(tagsJson) ? (string)tagsJson! : "[]";
            using var doc = JsonDocument.Parse(text, new JsonDocumentOptions { MaxDepth = 900 });
            var root = doc.RootElement;
            switch (root.ValueKind)
            {
                case JsonValueKind.Array:
                    foreach (var item in root.EnumerateArray())
                    {
                        if (item.ValueKind != JsonValueKind.String) throw new JsonException("в списке тегов не строка");
                        tagSet.Add(PyText.Lower(PyText.Strip(item.GetString()!)));
                    }
                    break;
                case JsonValueKind.Object:
                    foreach (var property in root.EnumerateObject())
                        tagSet.Add(PyText.Lower(PyText.Strip(property.Name)));
                    break;
                case JsonValueKind.String:
                {
                    var whole = root.GetString()!;
                    for (var i = 0; i < whole.Length;)
                    {
                        PyText.CodePointAt(whole, i, out var width);
                        tagSet.Add(PyText.Lower(PyText.Strip(whole.Substring(i, width))));
                        i += width;
                    }
                    break;
                }
                default:
                    throw new JsonException("теги не перечислимы");
            }
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or DecoderFallbackException)
        {
            tagSet.Clear();
        }
        foreach (var (keys, label, questions) in QuestionKinds)
            if (keys.Any(tagSet.Contains))
                return (label, questions);
        return OtherQuestions;
    }

    // ───────────── вид значений Python в текстах: repr(строка), repr(список), json.dumps ─────────────

    /// <summary>str.isprintable() для одного знака: не печатаются управляющие, форматные, суррогаты, частные, неназначенные
    /// и разделители, кроме пробела U+0020. Категории берутся у платформы .NET (у Python — из его таблицы Unicode).</summary>
    private static bool IsPrintable(int cp)
    {
        if (cp == 0x20) return true;
        return CharUnicodeInfo.GetUnicodeCategory(cp) is not (UnicodeCategory.Control or UnicodeCategory.Format
            or UnicodeCategory.Surrogate or UnicodeCategory.PrivateUse or UnicodeCategory.OtherNotAssigned
            or UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator or UnicodeCategory.SpaceSeparator);
    }

    /// <summary>repr(строка) у Python: одинарные кавычки, двойные — когда в тексте есть одинарная и нет двойной;
    /// обратная косая и кавычка-ограничитель экранируются, непечатаемое — \xNN, \uNNNN или \UNNNNNNNN.</summary>
    private static string PyRepr(string s)
    {
        var quote = s.Contains('\'') && !s.Contains('"') ? '"' : '\'';
        var sb = new StringBuilder(s.Length + 2);
        sb.Append(quote);
        for (var i = 0; i < s.Length;)
        {
            var cp = PyText.CodePointAt(s, i, out var width);
            if (cp == quote || cp == '\\') sb.Append('\\').Append((char)cp);
            else if (cp == '\t') sb.Append("\\t");
            else if (cp == '\n') sb.Append("\\n");
            else if (cp == '\r') sb.Append("\\r");
            else if (cp < 0x20 || cp == 0x7F) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp < 0x7F || IsPrintable(cp)) sb.Append(s, i, width);
            else if (cp <= 0xFF) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp <= 0xFFFF) sb.Append("\\u").Append(cp.ToString("x4", CultureInfo.InvariantCulture));
            else sb.Append("\\U").Append(cp.ToString("x8", CultureInfo.InvariantCulture));
            i += width;
        }
        return sb.Append(quote).ToString();
    }

    /// <summary>json.dumps(список строк, ensure_ascii=False): «["a", "b"]»; экранируются кавычка, обратная косая и знаки до U+0020.</summary>
    private static string JsonDumpList(List<string> items)
    {
        var sb = new StringBuilder("[");
        for (var n = 0; n < items.Count; n++)
        {
            if (n > 0) sb.Append(", ");
            sb.Append('"');
            foreach (var c in items[n])
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    case '\b': sb.Append("\\b"); break;
                    case '\f': sb.Append("\\f"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            sb.Append('"');
        }
        return sb.Append(']').ToString();
    }

    /// <summary>
    /// _parse_tags: форма меток проверяется на входе. Единственная форма — через запятую «a,b,c»; похожее на JSON и пустая
    /// метка между запятыми — отказ со словом. Возврат: (список меток, слово-предупреждение или null).
    /// </summary>
    private static (List<string> Items, string? Notice) ParseTags(BodyOutput io, string? rawArg)
    {
        var raw = PyText.Strip(rawArg ?? "");
        if (raw.Length == 0) return ([], null);
        if (raw[0] is '[' or '{')
        {
            io.PrintErr($"⛔ метки НЕ приняты — вход похож на JSON: {PyRepr(PyText.Head(raw, 60))}");
            io.PrintErr("   форма меток ЕДИНСТВЕННАЯ — через запятую: --tags \"a,b,c\"");
            io.PrintErr("   JSON не разбирается НАМЕРЕННО: вторая законная форма входа — вторая жизнь"
                        + " этой же порчи (карточка #447)");
            throw new CardsExit(1);
        }
        var parts = raw.Split(',');
        var items = parts.Select(PyText.Strip).ToList();
        if (items.Any(t => t.Length == 0))
        {
            io.PrintErr($"⛔ метки НЕ приняты — пустая метка между запятыми: {PyRepr(raw)}");
            io.PrintErr("   форма: --tags \"a,b,c\" без пустот; не нужны метки — не передавай --tags");
            throw new CardsExit(1);
        }
        string? notice = null;
        if (!items.SequenceEqual(parts, StringComparer.Ordinal))
            // принято, но не молча: показ списком, а не строкой через «, » — её не отличить от необрезанного входа
            notice = $"⚠️ пробелы вокруг меток обрезаны, записано: [{string.Join(", ", items.Select(PyRepr))}]";
        return (items, notice);
    }

    // ───────────── add ─────────────

    private static void Add(CardsConn cards, BodyOutput io, Args a)
    {
        var role = a.Role!;
        var title = a.Title!;
        var body = CardsCommon.Text(a.Body, a.BodyFile);
        var (tagItems, tagsNotice) = ParseTags(io, a.Tags);
        var tags = JsonDumpList(tagItems);
        var doneWhenText = PyText.Strip(CardsCommon.Text(a.DoneWhen, a.DoneWhenFile));
        var doneWhen = doneWhenText.Length > 0 ? doneWhenText : null;
        var hand = !string.IsNullOrEmpty(a.Actor) ? a.Actor : role;   // a.actor or a.role

        // Критерий приёмки и непустое тело обязательны при заведении; отказ объясняет, что это такое
        var missing = new List<string>();
        if (doneWhen is null) missing.Add("критерий приёмки (--done-when / --done-when-file)");
        if (PyText.Strip(body).Length == 0) missing.Add("тело задачи (--body / --body-file)");
        if (missing.Count > 0)
        {
            io.PrintErr($"⛔ карточка НЕ заведена «{title}» — не хватает: {string.Join(" и ", missing)}");
            if (doneWhen is null)
            {
                io.PrintErr("   критерий — это ЧЕМ ДОКАЖЕШЬ, что сделано: что прогнать, что увидеть,");
                io.PrintErr("   что засчитать НЕЛЬЗЯ. Не «сделать хорошо».");
            }
            if (PyText.Strip(body).Length == 0)
            {
                io.PrintErr("   тело — описание предмета. Три карточки контура закрыты с пустым телом,");
                io.PrintErr("   и что в них делали, не восстановимо ничем.");
            }
            io.PrintErr($"   backlog.py add --role {role} --actor {hand} "
                        + $"--title \"{title}\" --body-file <файл> --done-when-file <файл>");
            throw new CardsExit(1);
        }

        // Предупреждение о неразрешимых ссылках — после проверок отказа и до записи
        var reader = Hints.Reader(a.Actor, a.Role, a.EnvRole);
        RefsCheck.WarnDangling(io, body, "тело карточки", reader, a.Full, a.Db, a.RefsChecker, a.Python);
        RefsCheck.WarnDangling(io, doneWhen, "критерий", reader, a.Full, a.Db, a.RefsChecker, a.Python);
        if (tagsNotice is not null) io.Print(tagsNotice);

        // При единственном активном наборе новое вне его рождается замороженным с условием разморозки;
        // при нескольких — предупреждение; пула нет — строки нет
        var pools = CardsCommon.ActivePoolTracks(cards);
        var focus = pools.Count == 1 ? pools.First() : null;
        var initialStatus = "open";
        string? freezeReason = null;
        if (pools.Count > 0 && string.IsNullOrEmpty(a.Track))
        {
            if (!string.IsNullOrEmpty(focus))
            {
                initialStatus = "frozen";
                freezeReason = $"направление-фокус: заведена вне направления {focus} — "
                               + "разморозка после закрытия набора; раньше — слово владельца "
                               + "или status <id> open --note <причина>";
                io.Print($"🧊 направление контура — {focus}: карточка ВНЕ его заводится "
                         + "ЗАМОРОЖЕННОЙ (заявка не теряется и не соблазняет). Разморозить: "
                         + "после закрытия набора, раньше — слово владельца или причина вслух");
            }
            else
                io.Print($"⚠️ активных наборов {pools.Count} — норма ОДИН, фокус не судится; "
                         + $"новое — только в пул ({string.Join(", ", PyText.Sorted(pools))}): назови пул "
                         + "(--track) или причину, почему карточка живёт вне его");
        }

        cards.Execute(
            "INSERT INTO backlog (role, title, body_md, status, blocked_reason, priority, tags, parent_id, parent_track, created_by, done_when) "
            + "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            PyText.Upper(role), title, body, initialStatus, freezeReason, a.Priority, tags, Bind(a.Parent),
            a.Track, PyText.Upper(hand), doneWhen);
        var newId = cards.LastRowId;
        Event(cards, newId, hand, "created", $"created: {title}", null, initialStatus);
        if (doneWhen is not null)
            Event(cards, newId, hand, "criterion_set", $"критерий: {doneWhen}");
        cards.Commit();
        io.Print($"✅ backlog #{newId.ToString(CultureInfo.InvariantCulture)} [{PyText.Upper(role)}] «{title}» ({a.Priority}, {initialStatus})");
        if (doneWhen is not null)
        {
            io.Print($"   🎯 критерий: {doneWhen}");
            // приём так же честен, как отказ: «критерий есть» — не «карточка в порядке»
            io.Print("   ⚖️ записан — проверяет ли он то, что нужно, машина не знает");
        }

        // Три вопроса разбора — подсказкой, после записи; текст зависит только от вида разбора
        var (kindName, questions) = KindAndQuestions(tags);
        var questionsText =
            $"   💬 разбор замысла — три вопроса к себе (вид: {kindName}; подсказка, а не запрет):\n"
            + string.Join("\n", questions.Select(question => $"      · {question}"));
        Hints.Show(io, cards, reader, "backlog-add-три-вопроса", questionsText, full: a.Full);
    }
}
