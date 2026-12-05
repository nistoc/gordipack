using System.Globalization;
using System.Numerics;

namespace GordiWall;

/// <summary>Подкоманда claim (cmd_claim): объявить работу над карточкой или снять объявление.</summary>
internal static partial class BacklogWriteBody
{
    // Хвост пояснений после взятия: текст постоянный (без номера карточки), иначе отметка показа менялась бы при каждом вызове
    private const string ClaimTailHint =
        "   Видно коллегам при пробуждении и в общем прогоне проверок. Гаснет само —\n"
        + "   снимать не обязательно; досрочно: backlog.py claim <id> --actor <роль> --release\n"
        + "   ⚖️ проверено ТОЛЬКО против взятий ИНСТРУМЕНТОМ: объявление комментарием "
        + "или запиской в ленте машина не читает";

    private static void Claim(CardsConn cards, BodyOutput io, Args a)
    {
        var id = Bind(a.Id);
        var number = PyText.Show(a.Id!.Value);
        var actor = a.Actor!;
        var note = a.Note!;
        var found = cards.Execute("SELECT role, status, title, parent_track FROM backlog WHERE id=?", id);
        if (found.Count == 0) throw Die(io, $"⛔ карточки #{number} нет");
        var owner = found[0][0];
        var status = found[0][1];
        var title = found[0][2];
        var track = found[0][3];
        // track and track in active_pool_tracks(conn): пулы спрашиваются, только когда набор у карточки назван
        var inPool = PyText.Truthy(track) && track is string trackName && CardsCommon.ActivePoolTracks(cards).Contains(trackName);

        if (a.Release)
        {
            // Снятие с пустым итогом не записывается вовсе: объявление гаснет само, код 0
            if (PyText.Strip(note).Length == 0)
            {
                io.Print("⚠️ снимаешь объявление БЕЗ итога: что получилось? Коллега увидит "
                         + "только «работа окончена» — добавь --note");
                io.Print("   объявление НЕ снято — оно гаснет само; снять с итогом: "
                         + $"backlog.py claim {number} --actor {actor} --release "
                         + "--note \"что получилось\"");
                return;
            }
            Event(cards, id, actor, "claim_release", note);
            cards.Commit();
            io.Print($"🔓 снято объявление о работе над #{number} «{PyText.Head(TextOf(title, "заголовок карточки"), 50)}»");
            return;
        }

        if (PyText.Strip(note).Length == 0)
            throw Die(io, "⛔ скажи, ЧТО делаешь: коллега видит эту строку и по ней решает, ждать "
                          + "ему или браться самому. «Работаю» ему не говорит ничего.");

        // Взятие карточки вне единственного активного набора — предупреждение с живой долей; причина --off-pool ложится событием
        var focus = CardsCommon.DirectionFocus(cards);
        var off = a.OffPool;
        if (off is not null && PyText.Strip(off).Length == 0)
            throw Die(io, "⛔ --off-pool требует ПРИЧИНУ словами: пустая причина "
                          + "не отличима от её отсутствия");
        var cardTrack = PyText.Truthy(track) ? TextOf(track, "набор карточки") : "";
        if (!string.IsNullOrEmpty(focus) && !string.Equals(cardTrack, focus, StringComparison.Ordinal))
        {
            if (off is not null)
            {
                Event(cards, id, actor, "off_pool", PyText.Strip(off));
                io.Print($"📝 взято ВНЕ направления {focus} с причиной вслух — "
                         + "она в журнале карточки");
            }
            else
            {
                var (outside, all) = CardsCommon.OffpoolShare(cards, focus);
                io.Print($"⚠️ карточка ВНЕ направления контура ({focus}). За 3 суток "
                         + $"так взято {PyText.Show(outside)} из {PyText.Show(all)}. Есть причина — назови её вслух: "
                         + "--off-pool \"<причина>\" (ляжет событием в журнал)");
            }
        }
        else if (off is not null)
        {
            if (!string.IsNullOrEmpty(focus))
                // причина при взятии карточки самого направления — не ошибка, но событие не пишется
                io.Print("ℹ️ карточка в направлении — причина --off-pool не нужна, "
                         + "событие не пишется");
            else
            {
                Event(cards, id, actor, "off_pool", PyText.Strip(off));
                io.Print("📝 направления сейчас НЕТ (активных наборов не один) — причина "
                         + "всё равно записана событием в журнал карточки: иначе летопись "
                         + "«кто брал вне направления и почему» несла бы дыру за этот период");
            }
        }

        // Карточку уже держит другая роль — предупреждение, не отказ: последнее взятие роли без более позднего снятия, срок не истёк
        var nowText = TextOf(cards.Execute("SELECT datetime('now')")[0][0], "час базы");
        var holders = cards.Execute(
            "SELECT e.actor_role, e.body_md FROM backlog_events e "
            + "WHERE e.backlog_id=? AND e.event_type='claim' "
            + "AND UPPER(e.actor_role)<>UPPER(?) "
            + "AND e.id=(SELECT MAX(e2.id) FROM backlog_events e2 "
            + "          WHERE e2.backlog_id=e.backlog_id AND e2.event_type='claim' "
            + "          AND UPPER(e2.actor_role)=UPPER(e.actor_role)) "
            + "AND NOT EXISTS (SELECT 1 FROM backlog_events r "
            + "          WHERE r.backlog_id=e.backlog_id AND r.event_type='claim_release' "
            + "          AND UPPER(r.actor_role)=UPPER(e.actor_role) AND r.id>e.id)",
            id, actor);
        foreach (var holder in holders)
        {
            var who = holder[0];
            var holderNote = OrEmpty(holder[1], "тело события взятия");
            var holderUntil = ClaimUntil(holderNote);
            if (holderUntil is null || PyText.CompareCodePoints(holderUntil, nowText) <= 0) continue;
            // (тело).split('·', 1)[-1].strip()[:100]: слова после первой точки-разделителя
            var cut = holderNote.IndexOf('·');
            var what = PyText.Head(PyText.Strip(cut >= 0 ? holderNote[(cut + 1)..] : holderNote), 100);
            io.Print($"⚠️ карточку #{number} УЖЕ ДЕРЖИТ {PyText.Show(who)} — до {PyText.Head(holderUntil, 16)} UTC: "
                     + $"«{what}»");
            io.Print("   Двое на одной карточке иногда законны (сдающий и приёмщик), чаще — "
                     + "столкновение. Твоё взятие всё равно записано ниже, оба видны в журнале.");
        }

        // Шаг карточки пула — 60 минут вместо 120; длиннее 90 — предупреждение
        var minutes = a.Minutes ?? (inPool ? 60 : 120);
        var minutesText = minutes.ToString(CultureInfo.InvariantCulture);
        if (inPool && minutes > 90)
            io.Print($"⚠️ шаг длинный ({minutesText} мин) для карточки пула — раздели: "
                     + "норма пула 60, потолок без вопросов 90");
        var until = cards.Execute("SELECT datetime('now', ?)", $"+{minutesText} minutes")[0][0];
        Event(cards, id, actor, "claim", $"до {PyText.Show(until)} UTC · {note}");
        if (status is string statusText && statusText == "open")
            cards.Execute("UPDATE backlog SET status='in_progress', updated_at=datetime('now')"
                        + " WHERE id=?", id);
        cards.Commit();
        var foreignMark = string.Equals(PyText.Upper(TextOf(owner, "владелец карточки")), PyText.Upper(actor), StringComparison.Ordinal)
            ? ""
            : $" (карточка роли {PyText.Show(owner)})";
        var titleHead = PyText.Head(TextOf(title, "заголовок карточки"), 50);
        // Сдвиг, который база не приняла, даёт пустой срок: событие уже записано, а срез срока у скрипта падает
        var untilHead = PyText.Head(TextOf(until, "срок объявления"), 16);
        io.Print($"🔧 ВЗЯТО В РАБОТУ #{number}{foreignMark} «{titleHead}» до {untilHead} UTC");
        io.Print($"   что делаешь: {note}");
        Hints.Show(io, cards, PyText.Upper(actor), "backlog-claim-как-снять", ClaimTailHint, full: a.Full);
        // Взятие и есть «чем занята роль» — статус тем же вызовом; сбой здесь не отменяет записанное объявление
        try
        {
            WriteRoleStatus(cards, PyText.Upper(actor),
                $"взял в работу карточку #{number} (до {untilHead} UTC): "
                + $"{PyText.Head(note, 140)}");
        }
        catch (Exception e) when (IsScriptException(e))
        {
            io.PrintErr($"⚠️ статус роли НЕ обновлён ({PyClassOf(e)}) — объявление записано");
        }
    }
}
