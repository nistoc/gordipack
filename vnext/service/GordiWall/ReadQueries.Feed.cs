namespace GordiWall;

/// <summary>
/// Запросы к ленте: записки и их адресаты, выдачи, отметки прочитанного, счёт по авторам. Договор имён — ReadQueries.cs.
/// «Живая лента» — записки, которые ещё не унесены в архив; «вся лента» — вместе с архивом и давней историей, а столбец
/// source говорит, откуда строка: live, archive, history.
/// </summary>
internal static partial class ReadQueries
{
    // В базе, рождённой на ранней схеме, столбца нет: объявления в ней столбцом не помечены — 0
    private const string Broadcast = "(SELECT (SELECT broadcast FROM messages WHERE id = m.id) FROM (SELECT 0 AS broadcast))";
    private const string Named = "substr(m.body_md, 1, 200) LIKE '%@' || :role || '%'";

    private static Dictionary<string, string> Feed() => new()
    {
        // что в этой базе есть из ленты: по слову на строку. Шаги схемы у контуров сведены не все: addressee — адресаты
        // отдельной таблицей, batches — выдачи ленты, shown_max и acked_at — поздние столбцы выдач
        ["feed-parts"] = """
            SELECT CASE name WHEN 'read_batches' THEN 'batches' ELSE 'addressee' END AS part
              FROM sqlite_master WHERE type = 'table' AND name IN ('read_batches', 'message_addressee')
            UNION ALL SELECT name FROM pragma_table_info('read_batches') WHERE name IN ('shown_max', 'acked_at')
            """,

        // ── отметки прочитанного и выдачи ──

        // до какой записки роль прочла ленту (role = NULL — все роли)
        ["feed-marks"] = "SELECT reader_role, last_read_id FROM read_cursors WHERE :role IS NULL OR reader_role = :role ORDER BY reader_role",

        // до какой записки показала роли выдача с этим ключом; выдачи нет — строки нет
        ["feed-batch"] = "SELECT COALESCE(shown_max, last_id) AS shown FROM read_batches WHERE token = :token AND role = :role",

        // этот чат уже читал ленту за роль: строка — час первого чтения
        ["feed-chat-seen"] = "SELECT first_at FROM chat_seen WHERE role = :role AND chat_id = :chat",

        // ── записки ──

        // живая лента после записки after и до upto включительно (upto = NULL — до конца); head — начало текста, сам текст —
        // только при texts = 1
        ["feed-notes"] = $"""
            SELECT id, writer_role, timestamp, priority, tags, {Broadcast} AS broadcast, substr(body_md, 1, 200) AS head,
                   CASE WHEN :texts THEN body_md END AS body
              FROM messages m WHERE id > :after AND (:upto IS NULL OR id <= :upto) ORDER BY id
            """,

        // адресаты записок с first по last: имя, как записано, вид (to — кому, cc — копия) и имя верхним регистром
        ["feed-addressees"] = """
            SELECT message_id, role, kind, upper(role) AS name FROM message_addressee
             WHERE message_id BETWEEN :first AND :last ORDER BY message_id, kind DESC, role
            """,

        // записки роли позже часа since по всей ленте, старые сверху
        ["feed-own"] = "SELECT id, timestamp, body_md FROM messages_all WHERE writer_role = :role AND timestamp > :since ORDER BY id",

        // последняя записка роли по всей ленте
        ["feed-last-own"] = "SELECT id, timestamp FROM messages_all WHERE writer_role = :role ORDER BY id DESC LIMIT 1",

        // номер последней живой записки (not_by — не этого автора); записок нет — NULL
        ["feed-last"] = "SELECT max(id) AS id FROM messages WHERE :not_by IS NULL OR writer_role <> :not_by",

        // последняя живая записка автора by, где адресатом записана роль to, и последняя его записка вообще
        ["feed-last-to"] = """
            SELECT (SELECT max(m.id) FROM messages m JOIN message_addressee a ON a.message_id = m.id
                     WHERE m.writer_role = :by AND upper(a.role) = :to) AS addressed,
                   (SELECT max(id) FROM messages WHERE writer_role = :by) AS latest
            """,

        // самые новые записки всей ленты
        ["feed-latest"] = "SELECT id, writer_role, timestamp, body_md FROM messages_all ORDER BY id DESC LIMIT :limit",

        // записки об ошибке двойной записи (метка DWERR) по всей ленте; resolved = 1 — разрешена
        ["feed-write-errors"] = """
            SELECT id, writer_role, timestamp, priority, tags, resolved, source, body_md
              FROM messages_all WHERE tags LIKE '%"DWERR"%' ORDER BY id
            """,

        // ── счёт ──

        // чужие для роли живые записки после записки after: сколько, в скольких роль названа в начале текста (@РОЛЬ),
        // сколько важных и сколько самых срочных
        ["feed-unread"] = $"""
            SELECT count(*) AS notes, sum({Named}) AS named, sum(priority = 'high') AS high, sum(priority = 'critical') AS critical
              FROM messages m WHERE m.id > :after AND m.writer_role <> :role
            """,

        // то же, но named — и те, где роль записана адресатом (нужна таблица адресатов: feed-parts, слово addressee)
        ["feed-unread-addressed"] = $"""
            SELECT count(*) AS notes,
                   sum({Named} OR EXISTS (SELECT 1 FROM message_addressee a WHERE a.message_id = m.id AND a.role = :role AND a.kind = 'to')) AS named,
                   sum(priority = 'high') AS high, sum(priority = 'critical') AS critical
              FROM messages m WHERE m.id > :after AND m.writer_role <> :role
            """,

        // сколько записок с номером больше after и до upto (NULL — до конца) и сколько в них байт: по строке на source
        ["feed-size"] = """
            SELECT source, count(*) AS notes, sum(length(CAST(body_md AS BLOB))) AS bytes
              FROM messages_all WHERE id > :after AND (:upto IS NULL OR id <= :upto) GROUP BY source ORDER BY source
            """,

        // сколько живых записок за последние minutes минут
        ["feed-recent-count"] = "SELECT count(*) AS notes FROM messages WHERE timestamp >= datetime('now', '-' || :minutes || ' minutes')",

        // сколько записок всей ленты в каждый день, начиная с since
        ["feed-days"] = """
            SELECT substr(timestamp, 1, 10) AS day, count(*) AS notes FROM messages_all
             WHERE substr(timestamp, 1, 10) >= :since GROUP BY day ORDER BY day
            """,

        // авторы всей ленты: сколько записок, номер последней и её час
        ["feed-authors"] = """
            SELECT writer_role, count(*) AS notes, max(id) AS last_id, max(timestamp) AS last_at
              FROM messages_all GROUP BY writer_role ORDER BY writer_role
            """,

        // авторы живой ленты
        ["feed-writers"] = "SELECT DISTINCT writer_role FROM messages ORDER BY writer_role",

        // сколько часов роль молчит — с последней своей записки или последней отметки прочитанного, что позже, до тысячных;
        // не было ни того ни другого — NULL. roles — перечень JSON, порядок строк — его же
        ["feed-silence"] = """
            SELECT r.value AS role,
                   round((julianday('now') - julianday(max(COALESCE(c.updated_at, ''), COALESCE(m.last_at, '')))) * 24, 3) AS hours
              FROM json_each(:roles) r
              LEFT JOIN read_cursors c ON c.reader_role = r.value
              LEFT JOIN (SELECT writer_role, max(timestamp) AS last_at FROM messages GROUP BY writer_role) m ON m.writer_role = r.value
             ORDER BY r.key
            """,
    };
}
