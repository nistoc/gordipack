using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Мера — инструкция пакета (план 16, этап 6 «Пакет и соседи»): чья мера pack значит, что менять нужно пакет, а не контур,
/// и у такой меры с дня оценки есть получатель. Два места:
///   assess --measure --whose pack (ImproveBody.Assess.cs зовёт RequirePackAddressee до любой записи) — ключ --role
///     обязателен: редактор пакета контура, а где своего редактора нет — координатор. Без ключа отказ называет
///     координатора из данных (BacklogWriteCoordinator.Find — второго поиска нет); названной роли нет в таблице ролей —
///     отказ с перечнем живых ролей. После записи — строка «📮» с командой pack-body. У мер contour, plugin и role
///     поведение и вывод прежние, роль по таблице ролей не сверяется;
///   pack-body --class КЛЮЧ — тело заявки в пакет по последней мере класса: три раздела в той форме, какую проверяет канал
///     scripts/gordi-issue.py create (заголовок «## ИМЯ» отдельной строкой, раздел непуст). Только чтение: базу не меняет.
/// В тело не идут тексты событий, имена ролей (кто записал, кто оценил, чья карточка), номера карточек и записок:
/// репозиторий пакета публичный. Виды и источники событий — только числами, в порядке перечней Kinds и Sources, нулевые
/// не печатаются. Текст класса — тело карточки-меры (разбор класса по трём вопросам): своего текста у класса в базе нет.
/// Текст класса, название и способ проверки меры пишет роль, и имя роли контура может оказаться в них: каждое имя из
/// таблицы ролей, найденное в теле целым словом с учётом регистра, называется строкой в потоке ошибок (имя и раздел);
/// тело и код выхода (0) от этого не меняются. Пути машины подкоманда не ищет: их по всему телу проверяет канал.
/// </summary>
internal static partial class ImproveBody
{
    /// <summary>Чья мера «инструкция пакета».</summary>
    private const string PackOwner = "pack";

    /// <summary>Разделы тела заявки — в порядке и в словах проверки канала gordi-issue.py (SECTIONS).</summary>
    private static readonly string[] PackSections = ["ЗАМЕР", "КЛАСС", "ПРЕДЛОЖЕНИЕ"];

    // ───────────── assess --whose pack: получатель карточки ─────────────

    /// <summary>
    /// Мера — инструкция пакета: получатель карточки назван ключом --role и стоит в таблице ролей контура (сравнение
    /// имён — в верхнем регистре). Иначе отказ словами (код 1) до любой записи. У прочих мер — ничего.
    /// </summary>
    private static void RequirePackAddressee(CardsConn conn, BodyOutput io, AssessArgs m)
    {
        if (m.Whose != PackOwner) return;
        var named = PyText.Strip(m.Role ?? "");
        if (named.Length == 0)
            throw NoPackAddressee(conn, io);
        if (!KnownRole(conn, named))
            throw CardsCommon.Die(io, $"⛔ мера НЕ записана — роли {PyText.Upper(named)} в таблице ролей контура нет: "
                                      + $"карточку-меру получить некому. Живые роли: {AliveRolesWords(conn)}.");
        if (ClosedRole(conn, named))
            throw CardsCommon.Die(io, $"⛔ мера НЕ записана — роль {PyText.Upper(named)} закрыта: "
                                      + $"карточку-меру получить некому. Живые роли: {AliveRolesWords(conn)}.");
    }

    /// <summary>Отказ «получатель не назван»: что назвать и кто координатор контура по данным (один — имя, иначе — слова).</summary>
    private static CardsExit NoPackAddressee(CardsConn conn, BodyOutput io)
    {
        io.PrintErr("⛔ мера НЕ записана — мера «инструкция пакета» (--whose pack): назови получателя карточки ключом --role — "
                    + "редактора пакета контура, а если своего редактора в контуре нет — координатора");
        var coordinator = BacklogWriteCoordinator.Find(conn.Db);
        io.PrintErr(coordinator is null
            ? "   координатор в данных контура не назван однозначно"
            : $"   координатор контура сейчас: {coordinator}");
        return new CardsExit(1);
    }

    /// <summary>Роль есть в таблице ролей контура (в любом состоянии); таблицы ролей нет — роли нет.</summary>
    private static bool KnownRole(CardsConn conn, string named)
    {
        if (!HasTable(conn, "roles")) return false;
        var wanted = PyText.Upper(named);
        return conn.Db.Query("SELECT role FROM roles").Any(r => r[0] is string role && PyText.Upper(role) == wanted);
    }

    /// <summary>Роль закрыта. Спящая роль и роль с неизвестным состоянием закрытыми не считаются: карточку они получат.</summary>
    private static bool ClosedRole(CardsConn conn, string named)
    {
        var wanted = PyText.Upper(named);
        return conn.Db.Query("SELECT role FROM roles WHERE lifecycle = 'closed'")
            .Any(r => r[0] is string role && PyText.Upper(role) == wanted);
    }

    /// <summary>Живые роли контура через запятую — для слов отказа; нет ни одной — так и сказано.</summary>
    private static string AliveRolesWords(CardsConn conn)
    {
        var alive = new List<string>();
        if (HasTable(conn, "roles"))
            alive.AddRange(conn.Db.Query("SELECT role FROM roles WHERE lifecycle = 'alive' ORDER BY role").Select(r => Show(r[0])));
        return alive.Count > 0 ? string.Join(", ", alive) : "нет ни одной";
    }

    /// <summary>
    /// Строки после записи меры «инструкция пакета»: у кого карточка, чем координатор собирает тело заявки и что текст
    /// меры уйдёт в публичную заявку как написан.
    /// </summary>
    private static void PrintPackMailbox(BodyOutput io, string role, string key)
    {
        io.Print($"📮 мера — инструкция пакета: карточка у роли {PyText.Upper(role)}; заявку в пакет готовит координатор: "
                 + $"improve.py pack-body --class {key} --out <файл>");
        io.Print("   ✍️ название, предложение и способ проверки этой меры уйдут в публичную заявку пакета как написаны: "
                 + "пиши их без номеров записок и карточек, имён ролей и цитат — служба их из текста не убирает");
    }

    // ───────────── pack-body ─────────────

    /// <summary>
    /// Тело заявки в пакет по последней мере класса. Отказы (код 1) разными словами: класса нет · у класса нет меры ·
    /// мера не «инструкция пакета» (с тем, чья она). Вывод — ровно тело: заголовок раздела строкой «## ИМЯ», под ним
    /// строки раздела; ничего до и после. Имена ролей контура в теле — строками в потоке ошибок.
    /// </summary>
    private static int PackBody(BodyOutput io, Args a)
    {
        var key = PyText.Strip(a.ClassKey ?? "");
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: false);
        var missingTables = AssessTables.Where(t => !HasTable(conn, t.Table)).ToList();
        if (missingTables.Count > 0)
            throw CardsCommon.Die(io, "⛔ тело заявки НЕ собрано — в базе нет таблиц "
                                      + $"{string.Join(", ", missingTables.Select(t => t.Table))}: шаг схемы "
                                      + $"{string.Join(" и ", missingTables.Select(t => t.Step).Distinct())} не применён");
        if (conn.One("SELECT 1 FROM improve_classes WHERE class_key = ?", key) is null)
            throw CardsCommon.Die(io, $"⛔ тело заявки НЕ собрано — класса «{key}» нет; классы и их состояния: improve.py list");
        var measure = conn.One("SELECT backlog_id, layer, kind, owner, check_due FROM improve_measures WHERE class_key = ? "
                               + "ORDER BY id DESC LIMIT 1", key);
        if (measure is null)
            throw CardsCommon.Die(io, $"⛔ тело заявки НЕ собрано — у класса «{key}» нет меры: заявку в пакет несёт мера "
                                      + $"«инструкция пакета» — improve.py assess {key} --measure --whose pack --role "
                                      + "<ПОЛУЧАТЕЛЬ> …");
        var owner = Show(measure[3]);
        if (owner != PackOwner)
            throw CardsCommon.Die(io, $"⛔ тело заявки НЕ собрано — последняя мера класса «{key}» не инструкция пакета: "
                                      + $"чья — {owner} ({OwnerWords(owner)}); тело заявки собирается только по мере "
                                      + "--whose pack");

        // Карточка-мера: название, тело (текст класса) и критерий; строки нет — поля пусты, тело всё равно собирается
        var card = measure[0] as long?;
        var cardRow = card is long id ? conn.One("SELECT title, body_md, done_when FROM backlog WHERE id = ?", id) : null;
        var classText = RoleText(cardRow?[1]);
        var title = RoleText(cardRow?[0]);
        var classSection = new List<string> { ClassLine(key, classText) };
        var proposal = new List<string>
        {
            title.Length > 0 ? title : "—",
            $"Слой: {Show(measure[1])} ({LayerWords(measure[1])}) · вид: {Show(measure[2])} ({MeasureKindWords(measure[2])})",
            $"Способ проверки: {MeasureMethod(conn, card, cardRow?[2])}",
            $"Срок проверки: {Show(measure[4])} UTC",
        };
        var sections = new List<(string Name, List<string> Lines)>
        {
            (PackSections[0], MeasurementLines(conn, key)),
            (PackSections[1], classSection),
            (PackSections[2], proposal),
        };
        foreach (var (name, lines) in sections)
        {
            io.Print($"## {name}");
            foreach (var line in lines)
                io.Print(line);
        }
        WarnRoleNames(conn, io, sections);
        return 0;
    }

    /// <summary>Текст, который пишет роль: концы строк — «\n», пробельные края сняты; не текст или пусто — пустая строка.</summary>
    private static string RoleText(object? value) =>
        value is string text ? PyText.Strip(text.Replace("\r\n", "\n").Replace('\r', '\n')) : "";

    /// <summary>Строка раздела КЛАСС: ключ и текст класса через тире; текста нет — один ключ.</summary>
    private static string ClassLine(string key, string text) => text.Length > 0 ? $"{key} — {text}" : key;

    /// <summary>
    /// Способ проверки меры: первая непустая строка способа карточки-меры (backlog_tests, в том виде, как её пишет оценка),
    /// а без неё — критерий приёмки карточки; нет ни того, ни другого — «—».
    /// </summary>
    private static string MeasureMethod(CardsConn conn, long? card, object? doneWhen)
    {
        if (card is long id)
            foreach (var row in conn.Db.Query("SELECT title FROM backlog_tests WHERE backlog_id = ? ORDER BY id", id))
                if (RoleText(row[0]) is { Length: > 0 } method)
                    return method;
        var criterion = RoleText(doneWhen);
        return criterion.Length > 0 ? criterion : "—";
    }

    /// <summary>
    /// Раздел ЗАМЕР: число событий класса, день первого и последнего (UTC), числа по видам и по источникам — в порядке
    /// перечней, нулевые не печатаются. Ни текстов событий, ни их авторов.
    /// </summary>
    private static List<string> MeasurementLines(CardsConn conn, string key)
    {
        var head = conn.One("SELECT COUNT(*), substr(MIN(at), 1, 10), substr(MAX(at), 1, 10) FROM improve_events "
                            + "WHERE class_key = ?", key)!;
        var total = head[0] as long? ?? 0;
        if (total == 0)
            return ["Событий класса: 0"];
        var zamer = new List<string>
        {
            $"Событий класса: {Number(total)} · первое {Show(head[1])} · последнее {Show(head[2])}",
            "По видам: " + EventCounts(conn, key, "kind", Kinds),
            "По источникам: " + EventCounts(conn, key, "source", Sources),
        };
        return zamer;
    }

    /// <summary>Числа событий класса по столбцу (kind или source) — «значение N» через « · » в порядке перечня, без нулей.</summary>
    private static string EventCounts(CardsConn conn, string key, string column, string[] order)
    {
        var counts = new Dictionary<string, long>(StringComparer.Ordinal);
        foreach (var row in conn.Db.Query($"SELECT {column}, COUNT(*) FROM improve_events WHERE class_key = ? GROUP BY {column}", key))
            if (row[0] is string value)
                counts[value] = row[1] as long? ?? 0;
        return string.Join(" · ", order.Where(v => counts.GetValueOrDefault(v) > 0).Select(v => $"{v} {Number(counts[v])}"));
    }

    /// <summary>
    /// Имена ролей контура в теле заявки — по строке в поток ошибок на каждую пару «имя · раздел». Имя — как в таблице
    /// ролей, целым словом (соседний знак — не буква, не цифра и не «_»), с учётом регистра. Таблицы ролей нет — молчит.
    /// </summary>
    private static void WarnRoleNames(CardsConn conn, BodyOutput io, List<(string Name, List<string> Lines)> sections)
    {
        if (!HasTable(conn, "roles")) return;
        var names = PyText.Sorted(conn.Db.Query("SELECT role FROM roles")
            .Select(r => r[0] as string ?? "")
            .Where(n => PyText.Strip(n).Length > 0)
            .Distinct(StringComparer.Ordinal));
        foreach (var (section, lines) in sections)
        {
            var text = string.Join("\n", lines);
            foreach (var name in names)
                if (WholeWord(name).IsMatch(text))
                    io.PrintErr($"⚠️ в разделе {section} тела заявки имя роли контура «{name}»: репозиторий пакета публичный — "
                                + "обезличь перед подачей");
        }
    }

    /// <summary>Имя целым словом: по краям — не буква, не цифра и не «_»; регистр различается.</summary>
    private static Regex WholeWord(string name) =>
        new($@"(?<![\p{{L}}\p{{N}}_]){Regex.Escape(name)}(?![\p{{L}}\p{{N}}_])", RegexOptions.CultureInvariant);
}
