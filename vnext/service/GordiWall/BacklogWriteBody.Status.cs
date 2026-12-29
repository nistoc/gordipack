namespace GordiWall;

/// <summary>Подкоманда status (cmd_status): смена состояния карточки со всеми её проверками и побочной записью статуса роли.</summary>
internal static partial class BacklogWriteBody
{
    private static void Status(CardsConn cards, BodyOutput io, Args a)
    {
        var newStatus = a.NewStatus!;
        var actorArg = a.Actor!;
        var number = PyText.Show(a.Id!.Value);
        if (Array.IndexOf(CardsCommon.Statuses, newStatus) < 0)
        {
            // {STATUSES}: список Python печатается в квадратных скобках, имена в одинарных кавычках
            io.PrintErr($"ERR: статус должен быть из [{string.Join(", ", CardsCommon.Statuses.Select(s => $"'{s}'"))}]");
            throw new CardsExit(1);
        }
        var id = Bind(a.Id);
        var found = cards.Execute("SELECT status, done_when, title, role, parent_track, tags FROM backlog WHERE id = ?", id);
        if (found.Count == 0)
        {
            io.PrintErr($"ERR: backlog #{number} не найден");
            throw new CardsExit(1);
        }
        var old = found[0][0];
        var doneWhen = found[0][1];
        var title = found[0][2];
        var owner = found[0][3];
        var cardTrack = found[0][4];
        var cardTags = found[0][5];

        // Перевод в работу карточки вне единственного активного набора — предупреждение с живой долей
        if (newStatus == "in_progress")
        {
            var focus = CardsCommon.DirectionFocus(cards);
            var trackText = PyText.Truthy(cardTrack) ? TextOf(cardTrack, "набор карточки") : "";
            if (!string.IsNullOrEmpty(focus) && !string.Equals(trackText, focus, StringComparison.Ordinal))
            {
                var (outside, all) = CardsCommon.OffpoolShare(cards, focus);
                io.Print($"⚠️ карточка ВНЕ направления контура ({focus}). За 3 суток "
                         + $"взятий вне направления {PyText.Show(outside)} из {PyText.Show(all)}. Есть причина — возьми через "
                         + "claim с --off-pool \"<причина>\": она ляжет событием в журнал");
            }
        }

        // Чужую карточку двигаешь — назови её владельца: названное имя сверяется с базой
        var actor = PyText.Upper(actorArg);
        var ownerUpper = PyText.Upper(OrEmpty(owner, "владелец карточки"));
        if (!string.Equals(actor, ownerUpper, StringComparison.Ordinal))
        {
            var named = PyText.Upper(a.Foreign ?? "");
            if (!string.Equals(named, ownerUpper, StringComparison.Ordinal))
            {
                io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» принадлежит роли {PyText.Show(owner)}, а ты {actorArg}.");
                if (named.Length > 0)
                    io.PrintErr($"   Ты назвал владельцем {a.Foreign} — не совпало с базой. "
                                + "Возможно, это НЕ та карточка.");
                else
                    io.PrintErr("   Чужую карточку двигать можно, но её владельца надо НАЗВАТЬ:");
                io.PrintErr($"   backlog.py status {number} {newStatus} --actor {actorArg} "
                            + $"--foreign {PyText.Show(owner)}{EventsHint(newStatus, a.Events)}");
                io.PrintErr("   ⚠️ Если ты ждал СВОЮ карточку — номер получен рассуждением, а не ответом "
                            + $"инструмента. Посмотри: backlog.py show {number}");
                throw new CardsExit(1);
            }
        }

        // done без критерия приёмки — отказ
        if (newStatus == "done" && PyText.Strip(OrEmpty(doneWhen, "критерий карточки")).Length == 0)
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» — КРИТЕРИЯ ПРИЁМКИ НЕТ, закрыть как done нельзя.");
            io.PrintErr("   Чем докажешь, что сделано? Критерий пишется ДО закрытия — написанный после,");
            io.PrintErr("   он описывает уже полученный результат, а не проверяет его.");
            io.PrintErr($"   backlog.py criterion {number} --actor {actorArg} --text \"...\"");
            io.PrintErr("   ⚠️ Отменяешь, а не сделал? Это `dropped` — критерий там не нужен, "
                        + "но ПРИЧИНА обязательна (--note).");
            throw new CardsExit(1);
        }

        var note = CardsCommon.Text(a.Note, a.NoteFile);

        // «не вышло» без рассказа, что пробовали
        if (newStatus == "failed" && PyText.Strip(note).Length == 0)
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» — НЕ ВЫШЛО, но не сказано ЧТО ПРОБОВАЛИ.");
            io.PrintErr("   Следующий возьмётся за то же и потратит то же время. Назови попытку и на чём встала.");
            io.PrintErr($"   backlog.py status {number} failed --actor {actorArg} "
                        + "--note \"пробовал так-то; встало на том-то\"" + EventsHint(newStatus, a.Events));
            throw new CardsExit(1);
        }

        // «жду слова» без вопроса
        if (newStatus == "awaiting_word" && PyText.Strip(note).Length == 0)
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» — ЖДЁТ СЛОВА, но вопрос не назван.");
            io.PrintErr("   Напиши сам вопрос: его увидит владелец, а не тот, кто ставил состояние.");
            throw new CardsExit(1);
        }

        // Вынос владельцу без объявленного разбора замысла — предупреждение с именами незаданных вопросов, не отказ
        if (newStatus == "awaiting_word" && !a.Interviewed)
        {
            var (kindName, questions) = KindAndQuestions(cardTags);
            io.Print("⚠️ вынос владельцу БЕЗ объявленного разбора замысла "
                     + $"(правило interview-before-recommend). Незаданные вопросы (вид: {kindName}):");
            io.Print($"   · {MandatoryQuestion}");
            foreach (var question in questions.Take(2))
                io.Print($"   · {question}");
            io.Print("   разбор пройден — скажи это флагом --interviewed; перевод НЕ задержан");
        }

        if (newStatus == "dropped" && PyText.Strip(note).Length == 0)
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» — ПРИЧИНЫ НЕТ, объявить устаревшей нельзя.");
            io.PrintErr("   Почему предмет больше не нужен? Если заменён — назови заменившую карточку.");
            io.PrintErr($"   backlog.py status {number} dropped --actor {actorArg} "
                        + "--note \"причина; заменено: карточка #N\"");
            throw new CardsExit(1);
        }

        // «заморожена» без условия разморозки не бывает
        if (newStatus == "frozen" && PyText.Strip(note).Length == 0)
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}» — ЗАМОРОЗИТЬ БЕЗ УСЛОВИЯ РАЗМОРОЗКИ нельзя.");
            io.PrintErr("   Что её разбудит? Событие или дата. «Отпала насовсем» — это dropped.");
            io.PrintErr($"   backlog.py status {number} frozen --actor {actorArg} "
                        + "--note \"условие разморозки: <событие или дата>\"");
            throw new CardsExit(1);
        }

        // Ответ «были ли события по ходу работы» (план 16, этап 2; решение владельца 12.12.2026): закрытие done и failed
        // без него — отказ сразу, без периода предупреждений. Сверка стоит после прежних отказов и до первой записи:
        // отказ ничего не меняет в базе. dropped и frozen ответа НЕ требуют — это решение, а не пропуск: работа по
        // карточке не доведена (отменена или отложена до условия), о событиях её хода спрашивает закрытие done или failed.
        // При них и при прочих состояниях ключ --events молча принимается и не записывается
        EventsAnswer? answer = null;
        if (newStatus is "done" or "failed")
            answer = CheckEventsAnswer(cards, io, a, id, number, actorArg, newStatus);
        var turn = CardsTurn.CheckTurn(cards, io, a.Turn, (long)id!, actorArg, newStatus);

        // Ссылки «#N» в заметке — до первой записи: проверка идёт отдельным процессом и сама отмечает в этой же базе
        // показанную подсказку, под замком записи она ждала бы и отказала. Без заметки проверять нечего
        if (PyText.Strip(note).Length > 0)
            RefsCheck.WarnDangling(io, note, "заметка о состоянии", PyText.Upper(actorArg), a.Full, a.Db, a.RefsChecker, a.Python);

        // причина стоянки хранится одинаково для «жду чужую работу», «жду слово» и «заморожена»
        var blockedReason = newStatus is "blocked" or "awaiting_word" or "frozen" ? note : null;
        var reviewerName = PyText.Strip(a.Reviewer ?? "");
        var previousReviewer = "";
        if (reviewerName.Length > 0)
        {
            previousReviewer = PyText.Strip(OrEmpty(
                FirstValue(cards.Execute("SELECT reviewer FROM backlog WHERE id = ?", id)), "приёмщик карточки"));
            cards.Execute("UPDATE backlog SET reviewer = ? WHERE id = ?", reviewerName, id);
        }
        cards.Execute("UPDATE backlog SET status = ?, blocked_reason = ?, updated_at = datetime('now') WHERE id = ?",
            newStatus, blockedReason, id);
        Event(cards, id, actorArg, "status_change", note, old, newStatus);
        // Ответ о событиях — событием карточки сразу за сменой состояния, той же транзакцией
        if (answer is not null)
            Event(cards, id, actorArg, "events_answer", EventsBody(answer));
        // Приёмщик — отдельным событием истории; тот же приёмщик повторно — без события
        if (reviewerName.Length > 0 && !string.Equals(reviewerName, previousReviewer, StringComparison.Ordinal))
            Event(cards, id, actorArg, "reviewer_set",
                $"приёмщик: {reviewerName}"
                + (previousReviewer.Length > 0 ? $" (прежде: {previousReviewer})" : ""));
        if (turn is not null) Event(cards, id, actorArg, "turn", turn);
        cards.Commit();
        // Заголовок и владелец печатаются и в подтверждении, не только в отказе
        var ownerSuffix = string.Equals(actor, ownerUpper, StringComparison.Ordinal) ? "" : $" [карточка {PyText.Show(owner)}]";
        io.Print($"✅ backlog #{number}{ownerSuffix} «{PyText.Show(title)}»: {PyText.Show(old)} → {newStatus}"
                 + (note.Length > 0 ? $" ({note})" : ""));
        if (answer is not null)
        {
            io.Print(answer.Word == "none" ? "   события по карточке: не было"
                     : answer.NoTables ? "   события по карточке: были"
                     : $"   события по карточке: были, {PyText.Show((long)answer.Counted.Count)} (события {EventNumbers(answer.Counted)})");
            if (answer.NoTables && answer.Word == "yes")
                io.Print("   ⚠️ сверить нечем: таблиц событий в контуре нет — ответ записан без сверки");
        }

        // «Принято» не автора (план 16, этап 2; решение владельца 12.12.2026): закрытие без него проходит
        // с предупреждением. В счёт идут события accepted роли, не равной хозяину карточки (без учёта регистра, как сверка
        // владельца выше); «принято» самого хозяина — например, хозяин сменился после приёмки — не в счёт
        if (newStatus == "done")
        {
            var accepted = cards.Execute(
                "SELECT actor_role FROM backlog_events WHERE backlog_id = ? AND event_type = 'accepted' ORDER BY id", id);
            var acceptedByOthers = accepted.Select(r => r[0] as string ?? "")
                .Where(role => !string.Equals(PyText.Upper(role), ownerUpper, StringComparison.Ordinal)).ToList();
            if (acceptedByOthers.Count > 0)
                io.Print($"   🫱 принято: {acceptedByOthers[^1]}");
            else
            {
                io.Print("⚠️ «принято» от другой роли на карточке нет"
                         + (accepted.Count > 0 ? " (есть только от хозяина — оно не в счёт)" : "")
                         + ": карточка закрыта без чужой приёмки.");
                io.Print("   Это предупреждение, не отказ. Приёмщик записывает приёмку так:");
                io.Print($"   backlog.py accept {number} --actor <ПРИЁМЩИК> --note \"что проверено\"");
            }
        }

        // Кто принимает — спрашивает инструмент в момент сдачи; подсказка, а не запрет
        if (newStatus == "in_review" && reviewerName.Length == 0)
        {
            var existingReviewer = FirstValue(cards.Execute("SELECT reviewer FROM backlog WHERE id=?", id));
            if (PyText.Strip(OrEmpty(existingReviewer, "приёмщик карточки")).Length == 0)
            {
                var creator = FirstValue(cards.Execute("SELECT created_by FROM backlog WHERE id=?", id));
                io.Print("⚠️ ПРИЁМЩИК НЕ НАЗНАЧЕН. Правило требует чужую руку, но КТО именно — "
                         + "не назначает никто, и такая работа ждёт втрое дольше.");
                // на чужой карточке подсказка несёт и --foreign: иначе скопированная строка ведёт в отказ
                var foreignMark = !string.Equals(actor, ownerUpper, StringComparison.Ordinal) ? $" --foreign {PyText.Show(owner)}" : "";
                var tool = a.Tool ?? "backlog.py";
                if (PyText.Truthy(creator)
                    && !string.Equals(PyText.Upper(TextOf(creator, "кто завёл карточку")), actor, StringComparison.Ordinal))
                {
                    io.Print($"   👉 карточку завела роль {PyText.Show(creator)} — по обыкновению контура "
                             + "принимает она:");
                    io.Print($"      {tool} status {number} in_review --actor {actorArg}{foreignMark} "
                             + $"--reviewer {PyText.Show(creator)}");
                }
                else
                {
                    io.Print("   👉 карточку ты завела себе — рук ей не назначено ничем. Назови "
                             + "роль ИЛИ правило словами:");
                    io.Print($"      {tool} status {number} in_review --actor {actorArg}{foreignMark} "
                             + "--reviewer \"любая, не писавшая правку\"");
                }
            }
        }
        else if (newStatus == "in_review")
            io.Print($"   🫱 приёмщик: {reviewerName}");

        // Карточка, рождённая каналом issues, при закрытии напоминает закрыть и issue; любая беда здесь — молча
        if (newStatus is "done" or "dropped" or "failed")
        {
            try
            {
                var tagText = OrEmpty(FirstValue(cards.Execute("SELECT tags FROM backlog WHERE id=?", id)), "теги карточки");
                var issue = IssueNumber(tagText);
                if (issue is not null)
                {
                    // Закрывает issue рука координатора контура — имя берётся из данных; не определилось — заполнитель
                    var name = BacklogWriteCoordinator.Find(cards.Db);
                    var closer = string.IsNullOrEmpty(name) ? "<координатор>" : name;
                    io.Print($"📮 карточка несёт тег gordi-issue #{issue} — закрой и issue "
                             + $"ссылкой на коммит: gordi-issue.py close --role {closer} "
                             + $"--number {issue} --note \"починено: <коммит>\" (рукой {closer})");
                }
            }
            catch (Exception e) when (IsScriptException(e))
            {
            }
        }

        // Взятие карточки пула в работу требует живого объявления — пока предупреждением
        if (newStatus == "in_progress")
        {
            try
            {
                var pools = CardsCommon.ActivePoolTracks(cards);
                var parentTrack = FirstValue(cards.Execute("SELECT parent_track FROM backlog WHERE id=?", id));
                if (PyText.Truthy(parentTrack) && parentTrack is string trackName && pools.Contains(trackName))
                {
                    var (alive, _) = CardsCommon.LiveAndOverdue(cards, [(long)id!]);
                    if (alive.Count == 0)
                        io.Print("⚠️ карточка пула взята в работу БЕЗ живого объявления — "
                                 + $"скажи, что и на сколько: backlog.py claim {number} "
                                 + $"--actor {actorArg} --note \"…\"");
                }
            }
            catch (Exception e) when (IsScriptException(e))
            {
                io.PrintErr($"⚠️ проверка объявления не выполнена ({PyClassOf(e)})");
            }
        }

        // Закрытие карточки и есть событие «чем занята роль»: статус роли тем же вызовом. Сбой здесь не отменяет смену состояния
        if (newStatus is "done" or "failed" or "dropped")
        {
            try
            {
                var pools = CardsCommon.ActivePoolTracks(cards);
                var cardPool = FirstValue(cards.Execute("SELECT parent_track FROM backlog WHERE id = ?", id));
                var cardInPool = PyText.Truthy(cardPool) && cardPool is string poolName && pools.Contains(poolName);
                var message = $"карточка #{number} «{PyText.Head(TextOf(title, "заголовок карточки"), 70)}» → {newStatus}"
                              + (note.Length > 0 ? $" — {PyText.Head(note, 120)}" : "")
                              + (cardInPool ? $" (пул {PyText.Show(cardPool)})" : "")
                              + " [записано закрытием карточки]";
                WriteRoleStatus(cards, actor, message);
                io.Print($"📌 статус роли {actor} обновлён ТЕМ ЖЕ вызовом"
                         + (cardInPool ? $" (пул {PyText.Show(cardPool)})" : ""));
            }
            catch (Exception e) when (IsScriptException(e))
            {
                io.PrintErr($"⚠️ статус роли НЕ обновлён ({PyClassOf(e)}) — карточка закрыта, "
                            + "статус запиши рукой");
            }
        }
    }

    /// <summary>conn.execute(…).fetchone()[0]: первое поле первой строки; строки нет — у скрипта TypeError.</summary>
    private static object? FirstValue(List<SqliteRow> rows) =>
        rows.Count > 0 ? rows[0][0] : throw new PyError("TypeError", "строка карточки пропала между двумя чтениями: у скрипта здесь TypeError");

    /// <summary>re.search(r"gordi-issue #(\d+)", текст): цифры номера первого такого тега или null. \d — десятичные цифры Unicode.</summary>
    private static string? IssueNumber(string text)
    {
        const string mark = "gordi-issue #";
        var from = 0;
        while (true)
        {
            var at = text.IndexOf(mark, from, StringComparison.Ordinal);
            if (at < 0) return null;
            var start = at + mark.Length;
            var i = start;
            while (i < text.Length)
            {
                var cp = PyText.CodePointAt(text, i, out var width);
                if (PyText.DecimalValue(cp) < 0) break;
                i += width;
            }
            if (i > start) return text[start..i];
            from = at + 1;
        }
    }

    // ───────────── ответ о событиях при закрытии (план 16, этап 2) ─────────────

    /// <summary>
    /// Проверенный ответ --events: слово (yes | none), засчитанные события по возрастанию номера и признак «таблиц событий
    /// в базе нет» (шаг схемы этапа 1 не применён — сверить нечем).
    /// </summary>
    private sealed record EventsAnswer(string Word, List<long> Counted, bool NoTables);

    /// <summary>Сколько номеров событий пишется в тело ответа и печатается; остальные — одним словом «+K».</summary>
    private const int EventsBodyLimit = 20;

    /// <summary>
    /// Заполнитель ответа в печатаемой готовой команде, когда ключа в вызове не было. В кавычках: знак «&lt;» без них
    /// оболочка читает как перенаправление ввода; скопированный как есть, заполнитель упрётся в перечень значений
    /// разбора аргументов клиента, а не в запись.
    /// </summary>
    private const string EventsPlaceholder = "\"<none или yes>\"";

    /// <summary>Ключ ответа о событиях в печатаемой готовой команде: у done и failed — названный в вызове, иначе заполнитель.</summary>
    private static string EventsHint(string newStatus, string? events) =>
        newStatus is "done" or "failed" ? $" --events {events ?? EventsPlaceholder}" : "";

    /// <summary>
    /// Сверить ответ --events при закрытии done или failed. Отказ — код 1, база не тронута (сверка стоит до первой записи).
    /// yes засчитывает (а) события с номером этой карточки и (б) события без номера карточки, записанные закрывающей ролью
    /// (без учёта регистра) не раньше точки отсчёта — её первого взятия карточки (claim), а если роль карточку не брала, —
    /// заведения карточки: события отказов инструментов этапа 1 номера карточки не несут. Событие с номером ДРУГОЙ
    /// карточки сюда не идёт: оно названо событием той карточки. Ноль засчитанных — отказ.
    /// none при событиях с номером этой карточки — отказ; события роли без номера на none не влияют: они могут быть
    /// о другой её работе.
    /// </summary>
    private static EventsAnswer CheckEventsAnswer(CardsConn cards, BodyOutput io, Args a, object? id, string number,
        string actorArg, string newStatus)
    {
        if (a.Events is null)
        {
            io.PrintErr($"⛔ backlog #{number} не переведена в {newStatus}: нет ответа, были ли по ходу работы над ней "
                        + "события (сбои, отказы, недоразумения).");
            io.PrintErr("   добавь к своей команде --events none или --events yes");
            throw new CardsExit(1);
        }

        // Шаг схемы этапа 1 не применён — таблиц событий нет: ответ принимается как есть, о том, что сверить нечем,
        // говорит строка подтверждения
        if (cards.One("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'improve_events'") is null)
            return new EventsAnswer(a.Events, [], NoTables: true);

        var bound = cards.Execute("SELECT id FROM improve_events WHERE backlog_id = ? ORDER BY id", id)
            .Select(r => (long)r[0]!).ToList();
        if (a.Events == "none")
        {
            if (bound.Count > 0)
            {
                io.PrintErr($"⛔ backlog #{number} не переведена в {newStatus}: ответ «событий не было», а к карточке "
                            + $"привязаны события {EventNumbers(bound)}.");
                io.PrintErr("   замени --events none на --events yes");
                throw new CardsExit(1);
            }
            return new EventsAnswer("none", [], NoTables: false);
        }

        // Точка отсчёта для событий роли без номера карточки: её первое взятие карточки, иначе заведение карточки.
        // Времена у backlog_events.at, backlog.created_at и improve_events.at пишутся одним видом datetime('now');
        // сравнение всё равно идёт через datetime() с обеих сторон — значение, записанное иначе, не ломает порядок
        var actorUpper = PyText.Upper(actorArg);
        string? since = null;
        var sinceWhat = "первого взятия карточки (claim)";
        foreach (var row in cards.Execute(
                     "SELECT actor_role, at FROM backlog_events WHERE backlog_id = ? AND event_type = 'claim' "
                     + "ORDER BY datetime(at), id", id))
        {
            if (row[0] is string claimer && row[1] is string claimedAt
                && string.Equals(PyText.Upper(claimer), actorUpper, StringComparison.Ordinal))
            {
                since = claimedAt;
                break;
            }
        }
        if (since is null)
        {
            since = cards.One("SELECT created_at FROM backlog WHERE id = ?", id)?[0] as string;
            sinceWhat = "заведения карточки";
        }
        var own = new List<long>();
        if (since is not null)
        {
            foreach (var row in cards.Execute(
                         "SELECT id, actor_role FROM improve_events WHERE backlog_id IS NULL "
                         + "AND datetime(at) >= datetime(?) ORDER BY id", since))
            {
                if (row[1] is string author && string.Equals(PyText.Upper(author), actorUpper, StringComparison.Ordinal))
                    own.Add((long)row[0]!);
            }
        }
        var counted = bound.Union(own).Order().ToList();
        if (counted.Count == 0)
        {
            var sinceText = since is null ? "" : $" {since} UTC";
            io.PrintErr($"⛔ backlog #{number} не переведена в {newStatus}: ответ «события были», а записанных событий "
                        + $"нет — ни с номером карточки, ни твоих ({actorArg}) с {sinceWhat}{sinceText}.");
            io.PrintErr("   Запиши каждое событие и повтори закрытие:");
            io.PrintErr($"   improve.py add --actor {actorArg} --kind failure --class \"<ключ>\" "
                        + $"--text \"что случилось\" --card {number}");
            io.PrintErr("   вид (--kind): failure · tool-gap · new-task · near-miss; событий не было — --events none");
            throw new CardsExit(1);
        }
        return new EventsAnswer("yes", counted, NoTables: false);
    }

    /// <summary>
    /// Тело события events_answer — его разбирает программа: первое слово yes или none; после yes — номера засчитанных
    /// событий через пробел (не больше EventsBodyLimit, остальные — одним словом «+K»). Таблиц событий нет — просто yes.
    /// </summary>
    private static string EventsBody(EventsAnswer answer)
    {
        if (answer.Counted.Count == 0) return answer.Word;
        var rest = answer.Counted.Count - EventsBodyLimit;
        return answer.Word + " " + string.Join(' ', answer.Counted.Take(EventsBodyLimit).Select(n => PyText.Show(n)))
               + (rest > 0 ? $" +{PyText.Show((long)rest)}" : "");
    }

    /// <summary>Номера событий человеку: «#5, #7» (не больше EventsBodyLimit, остальные — «и ещё K»).</summary>
    private static string EventNumbers(List<long> numbers)
    {
        var rest = numbers.Count - EventsBodyLimit;
        return string.Join(", ", numbers.Take(EventsBodyLimit).Select(n => "#" + PyText.Show(n)))
               + (rest > 0 ? $" и ещё {PyText.Show((long)rest)}" : "");
    }
}
