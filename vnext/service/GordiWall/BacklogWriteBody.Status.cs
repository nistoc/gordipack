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
                            + $"--foreign {PyText.Show(owner)}");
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
                        + "--note \"пробовал так-то; встало на том-то\"");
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
        // Приёмщик — отдельным событием истории; тот же приёмщик повторно — без события
        if (reviewerName.Length > 0 && !string.Equals(reviewerName, previousReviewer, StringComparison.Ordinal))
            Event(cards, id, actorArg, "reviewer_set",
                $"приёмщик: {reviewerName}"
                + (previousReviewer.Length > 0 ? $" (прежде: {previousReviewer})" : ""));
        cards.Commit();
        // Заголовок и владелец печатаются и в подтверждении, не только в отказе
        var ownerSuffix = string.Equals(actor, ownerUpper, StringComparison.Ordinal) ? "" : $" [карточка {PyText.Show(owner)}]";
        io.Print($"✅ backlog #{number}{ownerSuffix} «{PyText.Show(title)}»: {PyText.Show(old)} → {newStatus}"
                 + (note.Length > 0 ? $" ({note})" : ""));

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
                if (PyText.Truthy(creator)
                    && !string.Equals(PyText.Upper(TextOf(creator, "кто завёл карточку")), actor, StringComparison.Ordinal))
                {
                    io.Print($"   👉 карточку завела роль {PyText.Show(creator)} — по обыкновению контура "
                             + "принимает она:");
                    io.Print($"      backlog.py status {number} in_review --actor {actorArg}{foreignMark} "
                             + $"--reviewer {PyText.Show(creator)}");
                }
                else
                {
                    io.Print("   👉 карточку ты завела себе — рук ей не назначено ничем. Назови "
                             + "роль ИЛИ правило словами:");
                    io.Print($"      backlog.py status {number} in_review --actor {actorArg}{foreignMark} "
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
}
