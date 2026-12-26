using System.Text.Json;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Подкоманда assess тела «improve» — первая оценка класса событий (план 16, этап 3 «Мера»). Ровно один исход за вызов:
///   --skip --reason «…» — меру не вводим: только из состояния new; класс → assessed, одна строка журнала класса с телом
///     «skip: причина»;
///   --measure — мера: карточка (те же проверки и тот же код записи, что у backlog add, метка improve, критерий
///     приёмки = способ проверки), строка способа в backlog_tests (в том виде, как её пишет set-registry test), строка
///     improve_measures, класс → measured. Журнал класса: из new — две строки (new → assessed и assessed → measured)
///     с одним часом, из прочих состояний — одна; тело строки «measure: card N».
/// Открытая мера — карточка-мера в состоянии не done, не failed и не dropped (frozen — открытая) И пустой исход меры
/// (этап 4; без шага схемы исхода — только по карточке): при ней отказ обоим исходам. Мера с решённым исходом не
/// открыта, даже если карточку роль ещё не закрыла: иначе класс, чья мера не удержала, застрял бы без новой меры.
/// Значения слоя, вида и чьей меры служба проверяет сама и отказывает словами с перечнем допустимых;
/// CHECK таблицы improve_measures — вторая защита. Срок меры вида text ставит служба (сейчас + 7 суток) и сама пишет
/// способ проверки — окно без нового сбоя (failure или tool-gap), его и судит сверка; у видов check и tool способ
/// (--check) и срок (--due) обязательны, срок — позже текущего часа. Мера сдерживания (containment) вида text не
/// принимается: окном её сверка не проверяет. Вторая мера вида text у класса, чья текстовая мера уже не удержала, —
/// отказ: дальше только check и tool (этап 4). --track — набор карточки-меры, тем же кодом, что у backlog.py add --track.
/// Проверки и запись — одной транзакцией под замком записи с самого начала: любой отказ — откат закрытием соединения,
/// база не меняется. Исходы verified и failed ставят add и settle (ImproveBody.Settle.cs).
/// Цена разбора (план 16, этап 5; слово о цене обязательно с выпуска 19.12) — у обоих исходов роль называет РОВНО один
/// из двух ключей: --tokens N — tokens помощников (subagent, workflow), целое от 1; --own-hand — разбор своей рукой,
/// помощников не было. Цена — это tokens помощников: работа своей рукой в цену не входит и не меряется, и это не ноль.
/// Слово пишется РОВНО в одну строку журнала класса — ту, которой оценка переводит класс в measured (мера) или в
/// assessed (меру не вводим); у нового класса с мерой — только во вторую из двух строк: cost_kind 'tokens' и число в
/// cost_tokens либо cost_kind 'own-hand' и пустой cost_tokens. Ни одного ключа или оба — отказ, называющий оба;
/// --tokens 0 и меньше — отказ с подсказкой --own-hand; шаг схемы 20261219-improve-cost-kind не применён — отказ с его
/// именем (и с именем 20261213-improve-cost, если не применён и он) при любом ключе: шаг применяется до первой оценки
/// после обновления инструментов. Все отказы — до записи, база не тронута. Ложное «своей рукой» служба не видит: она
/// закрывает «забыл назвать», а не «назвал неверно».
/// Мера «инструкция пакета» (план 16, этап 6) — --whose pack: получатель карточки обязан быть назван ключом --role и
/// стоять в таблице ролей контура, иначе отказ до записи; после записи — строка «📮» о том, кто готовит заявку в пакет
/// (ImproveBody.Pack.cs). У мер contour, plugin и role поведение и вывод прежние.
/// </summary>
internal static partial class ImproveBody
{
    private static readonly string[] Layers = ["containment", "cause", "detection", "systemic"];
    private static readonly string[] MeasureKinds = ["text", "check", "tool"];
    private static readonly string[] Owners = ["pack", "contour", "plugin", "role"];
    private static readonly string[] Priorities = ["low", "normal", "high", "critical"];

    /// <summary>Состояния карточки-меры, в которых мера закрыта; во всех прочих, и во frozen, она открыта.</summary>
    private static readonly string[] ClosedCardStatuses = ["done", "failed", "dropped"];

    /// <summary>Окно меры вида text, суток: срок ставит служба.</summary>
    private const int TextWindowDays = 7;

    private const string EventsStep = "20261212-improve-events";
    private const string MeasuresStep = "20261213-improve-measures";
    private const string CostStep = "20261213-improve-cost";
    private const string CostKindStep = "20261219-improve-cost-kind";

    /// <summary>Вид цены разбора в столбце cost_kind журнала класса: число tokens помощников либо разбор своей рукой.</summary>
    private const string CostKindTokens = "tokens";
    private const string CostKindOwnHand = "own-hand";

    /// <summary>Оба ключа слова о цене — одними словами в каждом отказе.</summary>
    private const string CostKeysWords = "--tokens N (tokens помощников, целое от 1) либо --own-hand (разбор своей рукой, "
                                         + "помощников не было)";

    /// <summary>Таблицы, без которых оценку писать некуда, и шаги схемы, которые их заводят.</summary>
    private static readonly (string Table, string Step)[] AssessTables =
        [("improve_classes", EventsStep), ("improve_class_log", EventsStep), ("improve_measures", MeasuresStep)];

    private const string SetStateSql = "UPDATE improve_classes SET state = ? WHERE class_key = ?";

    // Срок проверки: «ГГГГ-ММ-ДД» или «ГГГГ-ММ-ДД ЧЧ:ММ[:СС]», цифры ASCII; \A и \z — без перевода строки в конце
    private static readonly Regex DueForm =
        new(@"\A([0-9]{4}-[0-9]{2}-[0-9]{2})(?: ([0-9]{2}:[0-9]{2})(:[0-9]{2})?)?\z", RegexOptions.CultureInvariant);

    private sealed record AssessArgs(
        bool Skip, string? Reason, string? Title, string? Layer, string? MeasureKind, string? Whose, string? Body,
        string? BodyFile, string? Role, string Priority, string? Check, string? Due, string? RefsChecker, string Python,
        string? EnvRole, string? Track, long? Tokens, bool OwnHand);

    // ───────────── слова для человека ─────────────

    private static string LayerWords(object? layer) => layer switch
    {
        "containment" => "сдержать",
        "cause" => "устранить причину",
        "detection" => "обнаружить",
        "systemic" => "изменить систему",
        _ => Show(layer),
    };

    private static string MeasureKindWords(object? kind) => kind switch
    {
        "text" => "текст",
        "check" => "проверка",
        "tool" => "инструмент",
        _ => Show(kind),
    };

    private static string OwnerWords(object? owner) => owner switch
    {
        "pack" => "пакет",
        "contour" => "контур",
        "plugin" => "plugin",
        "role" => "роль",
        _ => Show(owner),
    };

    // ───────────── запрос ─────────────

    /// <summary>
    /// Ключи assess. Ровно один из skip и measure, у measure — заголовок карточки; срочность — из перечня (иначе
    /// негодный запрос, код 64: клиент иного не пришлёт). Слой, вид и чья мера здесь НЕ сверяются: их сверяет исполнение
    /// и отказывает словами (код 1).
    /// </summary>
    private static Args ParseAssess(JsonElement r, string cmd, string db)
    {
        var actor = Req(r, "actor");
        if (PyText.Strip(actor).Length == 0)
            throw new BodyRequestException("ключ «actor»: пусто — назови, кто оценивает класс");
        var key = Req(r, "class_key");
        var skip = Flag(r, "skip");
        if (skip == Flag(r, "measure"))
            throw new BodyRequestException("ключи «skip» и «measure»: нужен ровно один — --skip (меру не вводим) или --measure");
        var title = Opt(r, "title");
        if (!skip && title is null)
            throw new BodyRequestException("в запросе нужен ключ «title» (строка) для --measure");
        var priority = Opt(r, "priority") ?? "normal";
        RequireChoice("priority", priority, Priorities);
        // Слово о цене разбора (этап 5, выпуск 19.12): запрос прежнего клиента ключей tokens и own_hand не несёт вовсе —
        // это то же, что null и false. Назван ли ровно один, судит исполнение и отказывает словами (код 1), а не разбор
        var tokens = r.TryGetProperty("tokens", out _) ? OptInteger(r, "tokens") : null;
        var ownHand = r.TryGetProperty("own_hand", out _) && Flag(r, "own_hand");
        var assess = new AssessArgs(skip, Opt(r, "reason"), title, Opt(r, "layer"), Opt(r, "measure_kind"), Opt(r, "whose"),
            Opt(r, "body"), Opt(r, "body_file"), Opt(r, "role"), priority, Opt(r, "check"), Opt(r, "due"),
            Opt(r, "refs_checker"), Req(r, "python"), Opt(r, "env_role"), Opt(r, "track"), tokens, ownHand);
        return new Args(cmd, db, false, actor, null, null, key, null, null, null, null, null, null, false, null, 0, assess);
    }

    // ───────────── исполнение ─────────────

    private static bool HasTable(CardsConn conn, string name) =>
        conn.One("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", name) is not null;

    /// <summary>Шаг схемы цены разбора (этап 5) применён: у журнала класса есть столбец cost_tokens.</summary>
    private static bool HasCost(CardsConn conn) =>
        HasTable(conn, "improve_class_log")
        && conn.One("SELECT COUNT(*) FROM pragma_table_info('improve_class_log') WHERE name = 'cost_tokens'")![0] is 1L;

    /// <summary>Шаг схемы вида цены разбора (выпуск 19.12) применён: у журнала класса есть столбец cost_kind.</summary>
    private static bool HasCostKind(CardsConn conn) =>
        HasTable(conn, "improve_class_log")
        && conn.One("SELECT COUNT(*) FROM pragma_table_info('improve_class_log') WHERE name = 'cost_kind'")![0] is 1L;

    private static int Assess(BodyOutput io, Args a, WriteItem? measure)
    {
        var m = a.Assess!;
        var what = m.Skip ? "оценка" : "мера";
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: true);

        // Шаг схемы не применён — отказ словами с именем шага, а не сбой «нет таблицы»
        var missingTables = AssessTables.Where(t => !HasTable(conn, t.Table)).ToList();
        if (missingTables.Count > 0)
        {
            io.PrintErr($"⛔ {what} НЕ записана — в базе нет таблиц {string.Join(", ", missingTables.Select(t => t.Table))}: "
                        + $"шаг схемы {string.Join(" и ", missingTables.Select(t => t.Step).Distinct())} не применён.");
            io.PrintErr("   применить шаг: python <КОНТУР>/.mezosync/scripts/migrations/<шаг>.py (порядок — документ выпуска); "
                        + "база не тронута");
            throw new CardsExit(1);
        }

        // Слово о цене разбора (этап 5, выпуск 19.12): ровно один из двух ключей, ноль и меньше — не цена, без шагов схемы
        // цены слову некуда лечь — отказ с их именами. Всё до BEGIN: база не тронута
        if (m.Tokens is not null && m.OwnHand)
            throw CardsCommon.Die(io, $"⛔ {what} НЕ записана — названы оба ключа цены разбора, а нужен ровно один: "
                                      + CostKeysWords);
        if (m.Tokens is null && !m.OwnHand)
            throw CardsCommon.Die(io, $"⛔ {what} НЕ записана — нет слова о цене разбора: назови ровно один ключ — "
                                      + CostKeysWords);
        if (m.Tokens is long given && given <= 0)
            throw CardsCommon.Die(io, $"⛔ {what} НЕ записана — --tokens {Number(given)}: цена — целое от 1; помощников не "
                                      + "было — назови --own-hand, а не ноль");
        var costSteps = new (string Step, bool Applied)[] { (CostStep, HasCost(conn)), (CostKindStep, HasCostKind(conn)) };
        var missingCostSteps = costSteps.Where(s => !s.Applied).Select(s => s.Step).ToList();
        if (missingCostSteps.Count > 0)
        {
            io.PrintErr($"⛔ {what} НЕ записана — шаг схемы {string.Join(" и ", missingCostSteps)} не применён: слову о цене "
                        + "разбора нет столбца в журнале класса.");
            io.PrintErr("   шаг применяется до первой оценки после обновления инструментов: python "
                        + "<КОНТУР>/.mezosync/scripts/migrations/<шаг>.py (порядок — документ выпуска); база не тронута");
            throw new CardsExit(1);
        }

        // До замка: сбой проверки считается отдельным соединением
        if (measure is not null && !WriteChecks.BiteBroken("no-call-measure")) WriteChecks.BeforeMeasure(io, conn, measure, "⛔ мера НЕ записана");

        // Проверки и запись — одной транзакцией под замком записи с самого начала: две одновременные оценки одного класса
        // иначе обе увидели бы его «новым». Отказ ниже — откат закрытием соединения
        conn.Db.Exec("BEGIN IMMEDIATE");
        var now = Show(conn.One("SELECT datetime('now')")![0]);
        var key = PyText.Strip(a.ClassKey ?? "");
        var classRow = conn.One("SELECT state FROM improve_classes WHERE class_key = ?", key);
        if (classRow is null)
            throw CardsCommon.Die(io, $"⛔ {what} НЕ записана — класса «{key}» нет; классы и их состояния: improve.py list");
        var state = classRow?[0] as string;
        var actor = ActorName(a.Actor!);
        return m.Skip ? AssessSkip(conn, io, m, key, state, actor, now) : AssessMeasure(conn, io, a, m, key, state, actor, now);
    }

    /// <summary>
    /// Строка журнала класса: из какого состояния в какое, кто, когда и тело, которое разбирает программа. cost — слово о
    /// цене разбора (этап 5, выпуск 19.12): только у строки, которой оценка переводит класс, — cost_kind и cost_tokens
    /// (число у 'tokens', пусто у 'own-hand'). Без него столбцы цены не называются вовсе: так строку пишут и settle, и
    /// add, которым до шагов схемы цены дела нет.
    /// </summary>
    private static void WriteClassLog(CardsConn conn, string key, string at, string actor, string? from, string to, string note,
        AssessArgs? cost = null)
    {
        if (cost is not null)
            conn.Execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note, cost_tokens, "
                         + "cost_kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", key, at, actor, from, to, note, cost.Tokens,
                CostKind(cost));
        else
            conn.Execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note) "
                         + "VALUES (?, ?, ?, ?, ?, ?)", key, at, actor, from, to, note);
    }

    /// <summary>Вид цены разбора для столбца cost_kind: --own-hand — «своей рукой», иначе — число tokens помощников.</summary>
    private static string CostKind(AssessArgs m) => m.OwnHand ? CostKindOwnHand : CostKindTokens;

    /// <summary>Строка вывода оценки о цене разбора: число tokens помощников либо «своей рукой».</summary>
    private static void PrintCost(BodyOutput io, AssessArgs m) =>
        io.Print(m.Tokens is long given
            ? $"   цена разбора: {Number(given)} tokens помощников"
            : "   цена разбора: своей рукой (помощников не было)");

    /// <summary>
    /// Открытая мера класса — номер её карточки и состояние карточки — или null (последняя по записи). Открыта — карточка
    /// не закрыта и исход меры пуст; шаг схемы исхода (этап 4) не применён — только по карточке, как в этапе 3.
    /// </summary>
    private static (long Card, string Status)? OpenMeasure(CardsConn conn, string key)
    {
        var closed = string.Join(", ", ClosedCardStatuses.Select(s => $"'{s}'"));
        var undecided = HasOutcome(conn) ? " AND m.outcome IS NULL" : "";
        var row = conn.One("SELECT m.backlog_id, b.status FROM improve_measures m JOIN backlog b ON b.id = m.backlog_id "
                           + $"WHERE m.class_key = ? AND b.status NOT IN ({closed}){undecided} ORDER BY m.id DESC LIMIT 1", key);
        return row is null ? null : ((long)row[0]!, Show(row[1]));
    }

    /// <summary>
    /// Текстовая мера класса, которая не удержала (этап 4): номер её карточки (последней такой) или null. Шаг схемы
    /// исхода не применён — исходов нет, и null.
    /// </summary>
    private static long? FailedTextMeasure(CardsConn conn, string key)
    {
        if (!HasOutcome(conn)) return null;
        const string textOnly = " AND kind = 'text'";
        return conn.One("SELECT backlog_id FROM improve_measures WHERE class_key = ? AND outcome = 'failed'" + textOnly
                        + " ORDER BY id DESC LIMIT 1", key)?[0] as long?;
    }

    // ───────────── --skip ─────────────

    private static int AssessSkip(CardsConn conn, BodyOutput io, AssessArgs m, string key, string? state, string actor, string now)
    {
        var reason = PyText.Strip(m.Reason ?? "");
        if (reason.Length == 0)
            throw CardsCommon.Die(io, "⛔ оценка НЕ записана — причина пуста: почему меру не вводим? --skip --reason \"…\"");
        var open = OpenMeasure(conn, key);
        if (open is not null)
            throw CardsCommon.Die(io, $"⛔ оценка НЕ записана — у класса «{key}» открытая мера: карточка "
                                      + $"{Number(open.Value.Card)} ({open.Value.Status}); «меру не вводим» при ней не пишется");
        if (state is not "new")
            throw CardsCommon.Die(io, $"⛔ оценка НЕ записана — класс «{key}» уже оценён: состояние «{StateWords(state)}» "
                                      + $"({Show(state)}); первая оценка бывает одна, строка журнала не добавлена");
        conn.Execute(SetStateSql, "assessed", key);
        // Тело разбирает программа: первым словом «skip:», дальше причина. Слово о цене разбора — в этой же строке: ею
        // оценка переводит класс в assessed
        WriteClassLog(conn, key, now, actor, state, "assessed", $"skip: {reason}", m);
        conn.Commit();
        io.Print($"✅ класс «{key}» оценён: меру не вводим · {StateWords(state)} → {StateWords("assessed")}");
        io.Print($"   причина: {reason}");
        PrintCost(io, m);
        return 0;
    }

    // ───────────── --measure ─────────────

    /// <summary>Значение из перечня; иначе отказ словами (код 1) с перечнем допустимых.</summary>
    private static void RequireListed(BodyOutput io, string? value, string flag, string what, string[] allowed,
        Func<object?, string> words)
    {
        if (value is not null && Array.IndexOf(allowed, value) >= 0) return;
        var list = string.Join(" · ", allowed.Select(v => $"{v} ({words(v)})"));
        throw CardsCommon.Die(io, value is null
            ? $"⛔ мера НЕ записана — не назван ключ {flag} ({what}); допустимы: {list}"
            : $"⛔ мера НЕ записана — {what} «{value}» не из перечня ({flag}); допустимы: {list}");
    }

    /// <summary>
    /// Срок проверки в виде базы «ГГГГ-ММ-ДД ЧЧ:ММ:СС»: дата без часа — конец этих суток (23:59:59), час без секунд —
    /// «:00». Дата и час обязаны существовать: SQLite переносит «31 февраля» на март — значение, не равное своему же
    /// datetime(), не принимается.
    /// </summary>
    private static string DueText(CardsConn conn, BodyOutput io, string raw)
    {
        var match = DueForm.Match(PyText.Strip(raw));
        string? due = null;
        if (match.Success)
            due = match.Groups[1].Value + " " + (match.Groups[2].Success
                ? match.Groups[2].Value + (match.Groups[3].Success ? match.Groups[3].Value : ":00")
                : "23:59:59");
        if (due is null || conn.One("SELECT datetime(?)", due)![0] as string != due)
            throw CardsCommon.Die(io, $"⛔ мера НЕ записана — срок «{raw}» не по форме: ГГГГ-ММ-ДД (хранится концом этих "
                                      + "суток, 23:59:59) или «ГГГГ-ММ-ДД ЧЧ:ММ[:СС]», UTC");
        return due;
    }

    private static int AssessMeasure(CardsConn conn, BodyOutput io, Args a, AssessArgs m, string key, string? state,
        string actor, string now)
    {
        RequireListed(io, m.Layer, "--layer", "слой", Layers, LayerWords);
        RequireListed(io, m.MeasureKind, "--kind", "вид", MeasureKinds, MeasureKindWords);
        RequireListed(io, m.Whose, "--whose", "чья мера", Owners, OwnerWords);
        // Мера «инструкция пакета» (этап 6, ImproveBody.Pack.cs): получатель карточки назван --role и есть в таблице
        // ролей — иначе отказ до любой записи; у прочих мер проверки нет
        RequirePackAddressee(conn, io, m);
        var body = CardsCommon.Text(m.Body, m.BodyFile);
        if (PyText.Strip(body).Length == 0)
        {
            io.PrintErr("⛔ мера НЕ записана — тело карточки пусто: --body \"…\" или --body-file <файл>");
            io.PrintErr("   тело — разбор класса по трём вопросам: почему случилось · почему не поймали · почему система позволила");
            throw new CardsExit(1);
        }
        // Мера сдерживания закрывает дыру на время: окно «без нового сбоя» её не проверяет (сверка окном её не судит),
        // поэтому вид text у неё не принимается — только вид, который проверяет программа или приёмка (этап 4)
        if (m.MeasureKind == "text" && m.Layer == "containment")
            throw CardsCommon.Die(io, "⛔ мера НЕ записана — мера сдерживания словами не проверяется — вид check или tool: "
                                      + "--kind check или --kind tool, с --check и --due");

        string due, method;
        if (m.MeasureKind == "text")
        {
            // Текстовая мера по классу уже не удержала (этап 4) — вторая текстовая не принимается: только check и tool
            if (FailedTextMeasure(conn, key) is long failedCard)
                throw CardsCommon.Die(io, $"⛔ мера НЕ записана — текстовая мера по классу «{key}» уже не удержала "
                                          + $"(карточка {Number(failedCard)}): теперь принимаются только --kind check и --kind tool");
            // У вида text срок и способ проверки ставит служба: ключи, которые их назвали бы, — отказ, а не молчаливый пропуск
            if (m.Check is not null)
                throw CardsCommon.Die(io, "⛔ мера НЕ записана — у вида text ключ --check не принимается: способ проверки "
                                          + $"служба пишет сама — «окно {TextWindowDays} суток без нового сбоя (failure или "
                                          + "tool-gap) класса»");
            if (m.Due is not null)
                throw CardsCommon.Die(io, "⛔ мера НЕ записана — у вида text ключ --due не принимается: срок ставит служба — "
                                          + $"сейчас + {TextWindowDays} суток");
            due = Show(conn.One("SELECT datetime(?, ?)", now, $"+{TextWindowDays} days")![0]);
            // Способ говорит то, что судит сверка (settle): окно без нового сбоя, близкие промахи меру не роняют
            method = $"окно {TextWindowDays} суток без нового сбоя (failure или tool-gap) класса {key}";
        }
        else
        {
            method = PyText.Strip(m.Check ?? "");
            if (method.Length == 0)
                throw CardsCommon.Die(io, $"⛔ мера НЕ записана — у вида {m.MeasureKind} нужен способ проверки: --check "
                                          + "\"чем проверить, что мера держит\"; пусто и одни пробелы не принимаются");
            if (m.Due is null)
                throw CardsCommon.Die(io, $"⛔ мера НЕ записана — у вида {m.MeasureKind} нужен срок проверки: --due ГГГГ-ММ-ДД "
                                          + "(конец этих суток) или \"ГГГГ-ММ-ДД ЧЧ:ММ[:СС]\", UTC");
            due = DueText(conn, io, m.Due);
            // Сравнение — через datetime() с обеих сторон, как в этапе 2
            if (conn.One("SELECT datetime(?) <= datetime(?)", due, now)![0] is not 0L)
                throw CardsCommon.Die(io, $"⛔ мера НЕ записана — срок проверки {due} UTC не позже текущего часа ({now} UTC): "
                                          + "нужен срок впереди");
        }

        var open = OpenMeasure(conn, key);
        if (open is not null)
            throw CardsCommon.Die(io, $"⛔ мера НЕ записана — у класса «{key}» открытая мера: карточка {Number(open.Value.Card)} "
                                      + $"({open.Value.Status}); новая мера — после её закрытия: done, failed или dropped");

        // Карточка-мера: чья — названная --role, иначе оценивающая роль; рука — оценивающая роль
        var role = PyText.Strip(m.Role ?? "").Length > 0 ? m.Role! : a.Actor!;
        var card = BacklogWriteBody.AddMeasureCard(conn, io, new BacklogWriteBody.MeasureCard(
            a.Db, role, a.Actor!, m.Title!, body, m.Priority, method, m.RefsChecker, m.Python, m.EnvRole, m.Track));
        var cardNumber = Number(card.Id);
        conn.Execute("INSERT INTO backlog_tests (backlog_id, title, method, spec_md, command, expected, created_by) "
                     + "VALUES (?,?,?,?,?,?,?)",
            card.Id, method, m.MeasureKind, $"мера класса {key} · слой {m.Layer} · чья {m.Whose} · срок {due} UTC",
            null, null, actor);
        conn.Execute("INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, created_at, "
                     + "created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            card.Id, key, m.Layer, m.MeasureKind, m.Whose, due, now, actor);
        conn.Execute(SetStateSql, "measured", key);
        // Журнал класса одним часом: из new — через assessed (первая оценка и есть мера), из прочих — одна строка.
        // Тело разбирает программа: первым словом «measure:», затем «card N»
        var note = $"measure: card {cardNumber}";
        var from = state;
        if (state is "new")
        {
            WriteClassLog(conn, key, now, actor, "new", "assessed", note);
            from = "assessed";
        }
        // Слово о цене разбора — только в строке, которой оценка переводит класс в measured (у нового класса — во второй)
        WriteClassLog(conn, key, now, actor, from, "measured", note, m);
        conn.Commit();

        io.Print($"✅ мера записана · класс «{key}»: {StateWords(state)} → {StateWords("measured")} · карточка-мера "
                 + $"{cardNumber} [{PyText.Upper(role)}] «{m.Title}» ({m.Priority}, {card.Status})");
        io.Print($"   слой: {m.Layer} ({LayerWords(m.Layer)}) · вид: {m.MeasureKind} ({MeasureKindWords(m.MeasureKind)}) · "
                 + $"чья: {m.Whose} ({OwnerWords(m.Whose)})" + (m.Track is null ? "" : $" · набор: {m.Track}"));
        io.Print($"   срок проверки: {due} UTC");
        io.Print($"   способ проверки: {method}");
        io.Print($"   ⚖️ принять меру может не хозяин карточки: backlog.py accept {cardNumber} --actor <ПРИЁМЩИК> "
                 + "--note \"что проверено\"");
        if (m.Whose == PackOwner) PrintPackMailbox(io, role, key);
        PrintCost(io, m);
        return 0;
    }
}
