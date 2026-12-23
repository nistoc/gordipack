namespace GordiWall;

/// <summary>Подкоманды comment (cmd_comment), criterion (cmd_criterion) и edit (cmd_edit).</summary>
internal static partial class BacklogWriteBody
{
    // ───────────── comment ─────────────

    private static void Comment(CardsConn cards, BodyOutput io, Args a)
    {
        var id = Bind(a.Id);
        var number = PyText.Show(a.Id!.Value);
        var actor = a.Actor!;
        if (cards.Execute("SELECT id FROM backlog WHERE id = ?", id).Count == 0)
        {
            io.PrintErr($"ERR: backlog #{number} не найден");
            throw new CardsExit(1);
        }
        var body = CardsCommon.Text(a.Body, a.BodyFile);
        if (PyText.Strip(body).Length == 0)
        {
            io.PrintErr("ERR: пустой комментарий");
            throw new CardsExit(1);
        }
        var turn = CardsTurn.CheckTurn(cards, io, a.Turn, (long)id!, actor, null);
        RefsCheck.WarnDangling(io, body, "комментарий", PyText.Upper(actor), a.Full, a.Db, a.RefsChecker, a.Python);
        Event(cards, id, actor, "comment", body);
        if (turn is not null) Event(cards, id, actor, "turn", turn);
        cards.Execute("UPDATE backlog SET updated_at = datetime('now') WHERE id = ?", id);
        cards.Commit();
        io.Print($"✅ комментарий добавлен к backlog #{number}");
    }

    // ───────────── criterion ─────────────

    /// <summary>Путь записи критерия приёмки у существующей карточки; прежний критерий остаётся в истории событием.</summary>
    private static void Criterion(CardsConn cards, BodyOutput io, Args a)
    {
        var id = Bind(a.Id);
        var number = PyText.Show(a.Id!.Value);
        var found = cards.Execute("SELECT title, done_when FROM backlog WHERE id = ?", id);
        if (found.Count == 0)
        {
            io.PrintErr($"ERR: backlog #{number} не найден");
            throw new CardsExit(1);
        }
        var title = found[0][0];
        var old = found[0][1];
        var text = PyText.Strip(CardsCommon.Text(a.Text, a.TextFile));
        if (text.Length == 0)
        {
            io.PrintErr("ERR: пустой критерий. Пустое поле неотличимо от «не заполняли» — это и лечим.");
            throw new CardsExit(1);
        }
        RefsCheck.WarnDangling(io, text, "критерий", PyText.Upper(a.Actor!), a.Full, a.Db, a.RefsChecker, a.Python);
        cards.Execute("UPDATE backlog SET done_when = ?, updated_at = datetime('now') WHERE id = ?", text, id);
        var hadOld = PyText.Truthy(old);
        Event(cards, id, a.Actor!, "criterion_set",
            hadOld ? $"критерий изменён: {PyText.Show(old)} → {text}" : $"критерий: {text}");
        cards.Commit();
        if (hadOld)
            io.Print($"✅ backlog #{number} критерий ИЗМЕНЁН (прежний сохранён в истории)\n   было: {PyText.Show(old)}\n   стало: {text}");
        else
            io.Print($"✅ backlog #{number} «{PyText.Show(title)}» — критерий записан:\n   🎯 {text}");
    }

    // ───────────── edit ─────────────

    /// <summary>Правка заголовка и/или набора заведённой карточки — со следом-событием: прежнее значение ложится в историю.</summary>
    private static void Edit(CardsConn cards, BodyOutput io, Args a)
    {
        var id = Bind(a.Id);
        var number = PyText.Show(a.Id!.Value);
        var actorArg = a.Actor!;
        var note = a.Note!;
        var found = cards.Execute("SELECT role, title, parent_track FROM backlog WHERE id=?", id);
        if (found.Count == 0) throw Die(io, $"⛔ карточки #{number} нет");
        var owner = found[0][0];
        var oldTitle = found[0][1];
        var oldTrack = found[0][2];
        if (a.Title is null && a.Track is null)
            throw Die(io, "⛔ скажи, ЧТО правишь: --title «новое имя» и/или --track НАБОР");
        if (a.Title is not null && PyText.Strip(a.Title).Length == 0)
            throw Die(io, "⛔ пустое имя НЕ записывается: карточка без заголовка невидима "
                          + "в списках вернее, чем с неверным");
        // Проверка чужой карточки — та же, что у смены состояния: названный владелец сверяется с базой
        var actor = PyText.Upper(actorArg);
        var ownerUpper = PyText.Upper(OrEmpty(owner, "владелец карточки"));
        if (!string.Equals(actor, ownerUpper, StringComparison.Ordinal))
        {
            var named = PyText.Upper(a.Foreign ?? "");
            if (!string.Equals(named, ownerUpper, StringComparison.Ordinal))
            {
                io.PrintErr($"⛔ backlog #{number} «{PyText.Head(TextOf(oldTitle, "заголовок карточки"), 50)}» принадлежит роли {PyText.Show(owner)}, "
                            + $"а ты {actorArg}.");
                if (named.Length > 0)
                    io.PrintErr($"   Ты назвал владельцем {a.Foreign} — не совпало с базой. "
                                + "Возможно, это НЕ та карточка.");
                else
                    io.PrintErr("   Чужую карточку править можно, но её владельца надо НАЗВАТЬ: "
                                + $"--foreign {PyText.Show(owner)}");
                throw new CardsExit(1);
            }
        }
        var reasonTail = PyText.Strip(note).Length > 0 ? $" · причина: {note}" : "";
        if (a.Title is not null)
        {
            var newTitle = PyText.Strip(a.Title);
            if (!(oldTitle is string oldTitleText && string.Equals(newTitle, oldTitleText, StringComparison.Ordinal)))
            {
                cards.Execute("UPDATE backlog SET title=?, updated_at=datetime('now') WHERE id=?", newTitle, id);
                Event(cards, id, actorArg, "retitle",
                    $"ПРЕЖНЕЕ имя: «{PyText.Show(oldTitle)}» → новое: «{newTitle}»" + reasonTail);
                io.Print($"✏️ заголовок #{number} заменён; прежнее имя лежит СОБЫТИЕМ в истории");
            }
        }
        if (a.Track is not null)
        {
            var oldTrackShown = PyText.Truthy(oldTrack) ? PyText.Show(oldTrack) : "—";
            var newTrackShown = a.Track.Length > 0 ? a.Track : "—";
            cards.Execute("UPDATE backlog SET parent_track=?, updated_at=datetime('now') "
                        + "WHERE id=?", a.Track.Length > 0 ? a.Track : null, id);
            Event(cards, id, actorArg, "retrack",
                $"ПРЕЖНИЙ набор: «{oldTrackShown}» → новый: «{newTrackShown}»" + reasonTail);
            io.Print($"📦 набор #{number}: «{oldTrackShown}» → «{newTrackShown}»; "
                     + "прежний лежит СОБЫТИЕМ в истории");
        }
        cards.Commit();
    }
}
