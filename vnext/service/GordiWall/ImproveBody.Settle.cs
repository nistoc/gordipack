namespace GordiWall;

/// <summary>
/// Исход меры класса событий (план 16, этап 4 «Закрытие по доказательству»): столбцы outcome, outcome_at и
/// outcome_note таблицы improve_measures (шаг схемы 20261213-improve-outcome). Две дороги к исходу:
///   add (ImproveBody.cs) — сбой (failure или tool-gap) класса после его меры: мера не удержала, класс → failed,
///     в той же транзакции, что и событие (FailOnEvent). Шаг схемы этапа 4 не применён — переход не судится, событие
///     пишется как прежде: события пишут сами инструменты на путях отказа, ломать их нельзя;
///   settle — сверка мер (Settle): кандидаты — последние у своего класса меры с пустым исходом при классе «мера
///     внесена». По каждой по порядку: сбой после меры (слой не containment) → failed, «event: N» самого раннего; вид
///     text, слой не containment, карточка не закрыта как failed или dropped, срок вышел → verified, «window»
///     (близкие промахи окна названы: «window; near-miss:
///     N, M», меру они не роняют); виды check и tool — карточка done и на ней «принято» роли, не владеющей карточкой →
///     verified, «accepted: N»; иначе — строка, почему мера не проверена. Без --apply сверка только показывает, что
///     поставила бы, и базу не трогает; с --apply пишет одной транзакцией под замком записи.
/// Статусы карточек служба не трогает — их закрывает роль: строки называют «карточка N — закрой её», когда карточка
/// меры ещё не закрыта. Мера с решённым исходом не открыта, даже при открытой карточке (OpenMeasure).
/// Позднее событие роняет и проверенную меру; прежний исход не стирается, а остаётся в примечании:
/// «event: N (было verified: прежнее примечание, прежний час)».
/// Этап 5 («Контроль и числа»): событие роняет меру и при карточке, закрытой не как done, — примечание тогда
/// «event: N (карточка dropped)» или «event: N (карточка failed)», и в add, и в сверке. Правило о событии — первое; за ним
/// карточка failed (мера любого вида, кто бы карточку ни закрыл) — исход failed, «card: failed», тем же путём записи;
/// карточка dropped — исход не ставится: «мера не проверяется», такие меры считаются отдельно и в «ждут» не входят.
/// Первая строка сверки — число мер без исхода с вышедшим сроком (PastDueUndecided, ImproveBody.Watch.cs — та же функция
/// у строки сводки brief); строка итога делит ждущие на «срок вышел» и «срок не вышел». Близкие промахи окна text
/// называются только от часа меры до её срока проверки включительно.
/// </summary>
internal static partial class ImproveBody
{
    private const string OutcomeStep = "20261213-improve-outcome";

    /// <summary>Виды событий, которые роняют меру: сбой и нехватка инструмента. Новый тип задачи и близкий промах — нет.</summary>
    private static readonly string[] FailureKinds = ["failure", "tool-gap"];

    /// <summary>Кандидат сверки — последняя мера своего класса.</summary>
    private const string LastMeasureFilter = "m.id = (SELECT MAX(id) FROM improve_measures WHERE class_key = m.class_key)";

    /// <summary>Кандидат сверки — исход ещё не решён, класс в состоянии «мера внесена».</summary>
    private const string UndecidedFilter = "m.outcome IS NULL AND c.state = 'measured'";

    /// <summary>Шаг схемы этапа 4 применён: у таблицы мер есть все три столбца исхода.</summary>
    private static bool HasOutcome(CardsConn conn) =>
        HasTable(conn, "improve_measures")
        && conn.One("SELECT COUNT(*) FROM pragma_table_info('improve_measures') "
                    + "WHERE name IN ('outcome', 'outcome_at', 'outcome_note')")![0] is 3L;

    /// <summary>Час <paramref name="later"/> СТРОГО позже часа <paramref name="earlier"/>; оба — через datetime().</summary>
    private static bool IsAfter(CardsConn conn, string later, string earlier) =>
        conn.One("SELECT datetime(?) > datetime(?)", later, earlier)![0] is 1L;

    /// <summary>Час <paramref name="at"/> не позже часа <paramref name="bound"/> (равный — входит); оба — через datetime().</summary>
    private static bool NotLater(CardsConn conn, string at, string bound) =>
        conn.One("SELECT datetime(?) <= datetime(?)", at, bound)![0] is 1L;

    private static bool CardClosed(object? status) => status is string s && Array.IndexOf(ClosedCardStatuses, s) >= 0;

    /// <summary>Хвост строки для роли: карточка меры ещё не закрыта — закрыть её роли (служба статус не трогает).</summary>
    private static string CloseCardWords(long card, object? status) =>
        CardClosed(status) ? "" : $"; карточка {Number(card)} не закрыта ({Show(status)}) — закрой её";

    /// <summary>Хвост примечания «event: N» при карточке меры, закрытой не как done (этап 5): « (карточка dropped)».</summary>
    private static string ClosedNotDoneNote(object? status) =>
        status is "dropped" or "failed" ? $" (карточка {Show(status)})" : "";

    // ───────────── add: мера не удержала ─────────────

    /// <summary>
    /// Сбой класса после его меры — мера не удержала. Зовётся из add после записи события, в той же транзакции.
    /// Условия: шаг схемы этапа 4 применён; вид события failure или tool-gap; класс в состоянии measured или verified;
    /// у последней (по id) меры класса исход пуст или verified; слой меры не containment; час события СТРОГО позже часа
    /// записи меры. Тогда: исход failed, его час — час события, примечание «event: N» (у проверенной — с прежним исходом
    /// в скобках; у карточки, закрытой не как done, — с хвостом « (карточка dropped)» или « (карточка failed)»);
    /// класс → failed; строка журнала класса с тем же «event: N …». Возврат — строка для роли или null.
    /// </summary>
    private static string? FailOnEvent(CardsConn conn, string key, long eventId, string kind, string at, string actor)
    {
        if (!HasOutcome(conn)) return null;
        if (Array.IndexOf(FailureKinds, kind) < 0) return null;
        var state = conn.One("SELECT state FROM improve_classes WHERE class_key = ?", key)?[0] as string;
        if (state is not ("measured" or "verified")) return null;
        var m = conn.One("SELECT m.id, m.backlog_id, m.layer, m.kind, m.created_at, m.outcome, m.outcome_note, m.outcome_at, "
                         + "b.status FROM improve_measures m LEFT JOIN backlog b ON b.id = m.backlog_id "
                         + "WHERE m.class_key = ? ORDER BY m.id DESC LIMIT 1", key);
        if (m is null) return null;
        if (m[5] is not (null or "verified")) return null;
        if (m[2] is "containment") return null;
        if (!IsAfter(conn, at, Show(m[4]))) return null;

        var eventNote = $"event: {Number(eventId)}" + ClosedNotDoneNote(m[8]);
        var note = m[5] is null ? eventNote : $"{eventNote} (было verified: {Show(m[6])}, {Show(m[7])})";
        conn.Execute("UPDATE improve_measures SET outcome = 'failed', outcome_at = ?, outcome_note = ? WHERE id = ?",
            at, note, m[0]);
        conn.Execute(SetStateSql, "failed", key);
        WriteClassLog(conn, key, at, actor, state, "failed", eventNote);
        var card = (long)m[1]!;
        return $"⚠️ мера класса «{key}» (карточка {Number(card)}) не удержала: событие {Number(eventId)} пришло после неё; "
               + $"следующая мера — improve.py assess {key} --measure …" + CloseCardWords(card, m[8])
               + (m[3] is "text" ? "; текстовая мера по этому классу больше не принимается — только --kind check или tool" : "");
    }

    // ───────────── settle ─────────────

    /// <summary>Самый ранний сбой (failure или tool-gap) класса СТРОГО позже часа меры: (номер, час) или null.</summary>
    private static (long Id, string At)? FirstFailureAfter(CardsConn conn, string key, string measureAt)
    {
        var kinds = string.Join(", ", FailureKinds.Select(k => $"'{k}'"));
        foreach (var e in conn.Db.Query($"SELECT id, at FROM improve_events WHERE class_key = ? AND kind IN ({kinds}) "
                                        + "ORDER BY id", key))
            if (IsAfter(conn, Show(e[1]), measureAt))
                return ((long)e[0]!, Show(e[1]));
        return null;
    }

    /// <summary>
    /// Примечание исхода окна: «window», а при близких промахах класса в окне меры — «window; near-miss: N, M». Окно — от
    /// часа меры (строго позже) до её срока проверки включительно (этап 5): промах после срока — уже не про это окно.
    /// </summary>
    private static string WindowNote(CardsConn conn, string key, string measureAt, string due)
    {
        var misses = conn.Db.Query("SELECT id, at FROM improve_events WHERE class_key = ? AND kind = 'near-miss' ORDER BY id", key)
            .Where(e => IsAfter(conn, Show(e[1]), measureAt) && NotLater(conn, Show(e[1]), due))
            .Select(e => Show(e[0]))
            .ToList();
        return misses.Count == 0 ? "window" : $"window; near-miss: {string.Join(", ", misses)}";
    }

    /// <summary>
    /// Последнее событие «принято» (этап 2) на карточке от роли, не владеющей ею (сравнение без учёта регистра, как у
    /// закрытия done в BacklogWriteBody.Status.cs): номер события карточки или null.
    /// </summary>
    private static long? AcceptedByOther(CardsConn conn, long card, object? owner)
    {
        var ownerUpper = PyText.Upper(owner as string ?? "");
        long? found = null;
        foreach (var e in conn.Db.Query("SELECT id, actor_role FROM backlog_events WHERE backlog_id = ? "
                                        + "AND event_type = 'accepted' ORDER BY id", card))
            if (!string.Equals(PyText.Upper(e[1] as string ?? ""), ownerUpper, StringComparison.Ordinal))
                found = (long)e[0]!;
        return found;
    }

    private static int Settle(BodyOutput io, Args a)
    {
        // Показ базу не пишет — и запись службы у соединения не объявляет: только --apply
        using var conn = CardsCommon.Conn(io, a.Db, dry: false, writes: a.Apply);

        // Шаги схемы не применены — отказ словами с именами шагов, база не тронута
        var missing = new List<string>();
        if (!HasTable(conn, "improve_classes") || !HasTable(conn, "improve_events") || !HasTable(conn, "improve_class_log"))
            missing.Add(EventsStep);
        if (!HasTable(conn, "improve_measures"))
            missing.Add(MeasuresStep);
        if (!HasOutcome(conn))
            missing.Add(OutcomeStep);
        if (missing.Count > 0)
        {
            io.PrintErr(missing.Count == 1
                ? $"⛔ сверка НЕ сделана — шаг схемы {missing[0]} не применён; база не тронута"
                : $"⛔ сверка НЕ сделана — шаги схемы {string.Join(" и ", missing)} не применены; база не тронута");
            io.PrintErr("   применить шаг: python <КОНТУР>/.mezosync/scripts/migrations/<шаг>.py (порядок — документ выпуска)");
            throw new CardsExit(1);
        }

        // Показ — без транзакции и без записи; запись — одной транзакцией под замком записи с самого начала
        var write = a.Apply;
        if (write) conn.Db.Exec("BEGIN IMMEDIATE");
        var now = NowText(conn);
        var actor = ActorName(a.Actor!);
        var key = a.ClassKey is null ? null : PyText.Strip(a.ClassKey);
        if (key is not null && conn.One("SELECT 1 FROM improve_classes WHERE class_key = ?", key) is null)
            throw CardsCommon.Die(io, $"⛔ сверка НЕ сделана — класса «{key}» нет; классы и их состояния: improve.py list");

        // Первая строка — то же число, что у строки сводки brief (одна функция, ImproveBody.Watch.cs); сверка одного
        // класса — число по этому классу
        io.Print($"мер без исхода с вышедшим сроком: {Number(PastDueUndecided(conn, now, key))}"
                 + (key is null ? "" : $" (класс «{key}»)"));

        var filters = new List<string> { LastMeasureFilter, UndecidedFilter };
        if (key is not null) filters.Add("m.class_key = ?");
        var sql = "SELECT m.id, m.class_key, m.backlog_id, m.layer, m.kind, m.check_due, m.created_at, b.status, b.role, "
                  + "c.state FROM improve_measures m JOIN improve_classes c ON c.class_key = m.class_key "
                  + "LEFT JOIN backlog b ON b.id = m.backlog_id WHERE " + string.Join(" AND ", filters)
                  + " ORDER BY m.class_key, m.id";
        var candidates = key is null ? conn.Db.Query(sql) : conn.Db.Query(sql, key);

        io.Print(write
            ? $"📋 СВЕРКА МЕР · кандидатов {Number(candidates.Count)} · час сверки {now} UTC"
            : $"📋 СВЕРКА МЕР — ПОКАЗ, база не меняется · кандидатов {Number(candidates.Count)} · час сверки {now} UTC");
        if (key is not null && candidates.Count == 0)
            io.Print($"   у класса «{key}» нет меры, ждущей сверки: сверяется последняя мера класса с пустым исходом "
                     + "при состоянии «мера внесена» (improve.py show " + key + ")");

        long verified = 0, failed = 0, waiting = 0, waitingDue = 0, waitingLater = 0, notChecked = 0;
        foreach (var c in candidates)
        {
            var measureId = (long)c[0]!;
            var cls = Show(c[1]);
            var card = (long)c[2]!;
            var layer = Show(c[3]);
            var kind = Show(c[4]);
            var due = Show(c[5]);
            var measureAt = Show(c[6]);
            var status = c[7];
            string? outcome = null, note = null, outcomeAt = null, reason = null;
            var cardDropped = false;

            // 1. Сбой после меры роняет её (кроме меры сдерживания): сверка добирает то, что не поймал add; карточка
            //    закрыта не как done — примечание это называет
            if (layer != "containment" && FirstFailureAfter(conn, cls, measureAt) is { } fell)
                (outcome, note, outcomeAt) = ("failed", $"event: {Number(fell.Id)}" + ClosedNotDoneNote(status), fell.At);
            // 2. Карточка меры закрыта failed — мера не удержала: любой вид меры, кто бы карточку ни закрыл
            else if (status is "failed")
                (outcome, note, outcomeAt) = ("failed", "card: failed", now);
            // 3. Карточка снята — мера не проверяется: исход не ставится, считается отдельно, в «ждут» не входит
            else if (status is "dropped")
            {
                cardDropped = true;
                reason = "карточка снята (dropped) — мера не проверяется";
            }
            else if (kind == "text")
            {
                // 4. Окно меры text: срок вышел без сбоя — мера удержала; мера сдерживания окном не проверяется
                if (layer == "containment")
                    reason = "мера сдерживания окном не проверяется — нужна мера вида check или tool";
                else if (conn.One("SELECT datetime(?) <= datetime(?)", due, now)![0] is not 1L)
                    reason = $"срок не вышел — окно до {due} UTC";
                else
                    (outcome, note, outcomeAt) = ("verified", WindowNote(conn, cls, measureAt, due), now);
            }
            else
            {
                // 5. Виды check и tool: карточка закрыта done и на ней «принято» роли, не владеющей карточкой
                //    (закрытые failed и dropped разобраны выше)
                var accepted = AcceptedByOther(conn, card, c[8]);
                if (status is not "done")
                    reason = $"карточка не закрыта ({Show(status)})";
                else if (accepted is null)
                    reason = "нет «принято» не владельца карточки: backlog.py accept " + Number(card)
                             + " --actor <ПРИЁМЩИК> --note \"что проверено\"";
                else
                    (outcome, note, outcomeAt) = ("verified", $"accepted: {Number(accepted.Value)}", now);
            }

            if (outcome is null)
            {
                if (cardDropped)
                {
                    notChecked++;
                    io.Print($"   ⏸ «{cls}» · карточка {Number(card)}: {reason}");
                    continue;
                }
                // Ждущие делятся по сроку тем же сравнением, что у окна: срок не позже «сейчас» — вышел
                waiting++;
                if (NotLater(conn, due, now)) waitingDue++;
                else waitingLater++;
                io.Print($"   ⏳ «{cls}» · карточка {Number(card)}: мера не проверена — {reason}");
                continue;
            }
            if (outcome == "verified") verified++; else failed++;
            if (write)
            {
                conn.Execute("UPDATE improve_measures SET outcome = ?, outcome_at = ?, outcome_note = ? WHERE id = ?",
                    outcome, outcomeAt, note, measureId);
                conn.Execute(SetStateSql, outcome, cls);
                // Тело строки журнала разбирает программа: примечание исхода, затем «card N»
                WriteClassLog(conn, cls, now, actor, c[9] as string, outcome, $"{note} · card {Number(card)}");
            }
            var verb = outcome == "verified"
                ? (write ? "мера проверена — verified" : "поставила бы verified")
                : (write ? "мера не удержала — failed" : "поставила бы failed");
            var next = outcome == "failed" ? $"; следующая мера — improve.py assess {cls} --measure …" : "";
            var mark = !write ? "👁" : outcome == "verified" ? "✅" : "⚠️";
            io.Print($"   {mark} «{cls}» · карточка {Number(card)}: {verb} ({note}) · класс → "
                     + $"{StateWords(outcome)}{next}{CloseCardWords(card, status)}");
        }
        if (write) conn.Commit();
        io.Print($"итог: проверено {Number(verified)} · не удержали {Number(failed)} · ждут {Number(waiting)} "
                 + $"(срок вышел {Number(waitingDue)} · срок не вышел {Number(waitingLater)}) · не проверяются "
                 + $"{Number(notChecked)} (карточка dropped)"
                 + (write ? "" : " — показ, база не тронута; записать — тот же вызов с --apply"));
        return 0;
    }
}
