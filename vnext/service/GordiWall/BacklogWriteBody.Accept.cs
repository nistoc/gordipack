namespace GordiWall;

/// <summary>
/// Подкоманда accept — «принято» не автора событием карточки (план 16, этап 2; решение владельца 12.12.2026).
/// Устроена по образцу comment: карточки нет — отказ; событие и отметка времени карточки — тем же соединением,
/// холостой прогон — общий для пишущих подкоманд (копия базы в памяти, CardsCommon.Conn в Run).
/// Хозяин карточки (поле role; сравнение без учёта регистра, как сверка владельца у status) свою работу не принимает:
/// отказ, код 1, ничего не записано. Роль, бравшая карточку в работу (у неё есть событие claim на этой карточке),
/// принять может, но слышит подсказку: приёмка считается чужой, только если работу делала не она.
/// Тело события accepted разбирает программа: первая строка «claimed: yes» или «claimed: no», со второй — текст заметки.
/// Закрытие done считает «принято» только от роли, не равной хозяину (BacklogWriteBody.Status.cs).
/// </summary>
internal static partial class BacklogWriteBody
{
    private static void Accept(CardsConn cards, BodyOutput io, Args a)
    {
        var id = Bind(a.Id);
        var number = PyText.Show(a.Id!.Value);
        var actorArg = a.Actor!;
        var found = cards.Execute("SELECT role, title FROM backlog WHERE id = ?", id);
        if (found.Count == 0)
        {
            io.PrintErr($"ERR: backlog #{number} не найден");
            throw new CardsExit(1);
        }
        var owner = found[0][0];
        var title = found[0][1];
        var actor = PyText.Upper(actorArg);
        if (string.Equals(actor, PyText.Upper(OrEmpty(owner, "владелец карточки")), StringComparison.Ordinal))
        {
            io.PrintErr($"⛔ backlog #{number} «{PyText.Show(title)}»: принять свою карточку нельзя — приёмка считается "
                        + "только от другой роли.");
            io.PrintErr($"   Карточка принадлежит роли {PyText.Show(owner)}; «принято» записывает роль, проверившая работу.");
            throw new CardsExit(1);
        }

        // Бравшая карточку роль: событие claim на этой карточке (роль в событии — в верхнем регистре, сравнение — так же)
        var claimed = cards.Execute("SELECT actor_role FROM backlog_events WHERE backlog_id = ? AND event_type = 'claim'", id)
            .Any(r => r[0] is string claimer && string.Equals(PyText.Upper(claimer), actor, StringComparison.Ordinal));
        var note = CardsCommon.Text(a.Note, a.NoteFile);
        if (PyText.Strip(note).Length > 0)
            RefsCheck.WarnDangling(io, note, "заметка приёмки", actor, a.Full, a.Db, a.RefsChecker, a.Python);
        var body = (claimed ? "claimed: yes" : "claimed: no") + (note.Length > 0 ? "\n" + note : "");
        Event(cards, id, actorArg, "accepted", body);
        cards.Execute("UPDATE backlog SET updated_at = datetime('now') WHERE id = ?", id);
        cards.Commit();
        io.Print($"✅ «принято» записано на backlog #{number} «{PyText.Show(title)}» рукой {actor}");
        if (claimed)
            io.Print("   ⚠️ ты брала эту карточку в работу; приёмка считается чужой, только если работу делала не ты");
    }
}
