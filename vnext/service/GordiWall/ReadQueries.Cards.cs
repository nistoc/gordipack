namespace GordiWall;

/// <summary>Запросы к карточкам задач, объявлениям о взятии и пулам связанных задач. Договор имён — ReadQueries.cs.</summary>
internal static partial class ReadQueries
{
    // Столбцы поздних шагов схемы: в базе, где шаг не сведён, вместо столбца — NULL
    private const string Reviewer = "(SELECT (SELECT reviewer FROM backlog WHERE id = b.id) FROM (SELECT NULL AS reviewer))";
    private const string Skills = "(SELECT (SELECT skills FROM tracks WHERE track_id = t.track_id) FROM (SELECT NULL AS skills))";
    private const string Claims = "event_type IN ('claim', 'claim_release')";

    private static Dictionary<string, string> Cards() => new()
    {
        // незакрытые карточки роли (role = NULL — всех ролей). open = 1 — открытые: то, что живо сейчас, без отложенных и
        // неудавшихся. age_days — дней с создания, still_hours — часов без правок; текст — только при texts = 1
        ["card-list"] = $"""
            SELECT id, role, title, status, priority, done_when, CAST(julianday('now') - julianday(created_at) AS INTEGER) AS age_days,
                   parent_track, blocked_reason, {Reviewer} AS reviewer, updated_at,
                   CAST((julianday('now') - julianday(updated_at)) * 24 AS INTEGER) AS still_hours, CASE WHEN :texts THEN body_md END AS body,
                   tags
              FROM backlog b
             WHERE (:role IS NULL OR role = :role) AND status NOT IN ('done', 'rejected', 'closed', 'dropped')
               AND (NOT :open OR status IN ('open', 'in_progress', 'blocked', 'awaiting_word', 'in_review'))
             ORDER BY status, id
            """,

        // карточки, в метках которых есть этот кусок
        ["card-tagged"] = "SELECT id, status FROM backlog WHERE tags LIKE '%' || :tag || '%' ORDER BY id",

        // карточки, ждущие слова владельца, долгие сверху; часы — с перевода в это состояние
        ["card-questions"] = """
            SELECT b.id, b.role, b.blocked_reason,
                   CAST((julianday('now') - julianday(COALESCE(
                       (SELECT max(e.at) FROM backlog_events e WHERE e.backlog_id = b.id AND e.to_status = 'awaiting_word'),
                       b.updated_at))) * 24 AS INTEGER) AS hours
              FROM backlog b WHERE b.status = 'awaiting_word' ORDER BY hours DESC
            """,

        // последнее объявление о взятии или его снятие у карточки (card = NULL — у каждой) и час последнего события того же
        // автора на ней
        ["card-claims"] = $"""
            SELECT e.backlog_id, b.title, b.status, e.event_type, e.actor_role, e.body_md, e.at,
                   (SELECT max(at) FROM backlog_events WHERE backlog_id = e.backlog_id AND actor_role = e.actor_role) AS actor_last_at
              FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id
             WHERE e.id IN (SELECT max(id) FROM backlog_events WHERE {Claims} AND (:card IS NULL OR backlog_id = :card) GROUP BY backlog_id)
             ORDER BY e.id
            """,

        // все объявления о взятии за сутки, новые сверху; last_event — чем кончилось: последнее объявление или снятие у карточки
        ["card-claims-day"] = $"""
            SELECT e.backlog_id, b.title, e.actor_role, e.body_md, e.at,
                   (SELECT event_type FROM backlog_events WHERE backlog_id = e.backlog_id AND {Claims} ORDER BY id DESC LIMIT 1) AS last_event
              FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id
             WHERE e.event_type = 'claim' AND e.at > datetime('now', '-24 hours') ORDER BY e.at DESC
            """,

        // пулы связанных задач; active = 1 — только идущие
        ["card-tracks"] = $"""
            SELECT track_id, title, status, {Skills} AS skills, owner_decision, updated_at
              FROM tracks t WHERE NOT :active OR status = 'active' ORDER BY rowid
            """,
    };
}
