namespace GordiWall;

/// <summary>
/// Именованные запросы чтения: имя → SQL. Программа называет имя и значения (вопрос «named», ReadSession.cs), а таблицы и
/// столбцы знает только этот файл: переименованный столбец правится здесь, а не в каждой программе.
///
/// ИМЯ — ДОГОВОР. Служба у контура обновляется раньше программ, и прежние программы зовут те же имена. Поэтому у имени не
/// меняются ни столбцы с их порядком, ни порядок строк, ни набор значений: нужен другой ответ — заведи новое имя.
/// Значения — только именованные; программа обязана назвать их все, необязательное — NULL (в тексте «:x IS NULL OR …»).
/// Имя, которое не зовёт ни одна программа, — отказ приёмки vnext/prototype/bite-memory-read.py.
/// </summary>
internal static class ReadQueries
{
    // Контур, где шаг схемы не сведён, читается тем же запросом: столбца нет — SQLite берёт его имя из внешнего
    // «SELECT NULL AS …», и ответ — NULL. Есть ли сам столбец, программа узнаёт запросом memory-parts.
    private const string Confirmed =
        "(SELECT (SELECT confirmed_at FROM phoenix WHERE role = p.role AND section = p.section) FROM (SELECT NULL AS confirmed_at))";
    private const string Layer = "(SELECT (SELECT layer FROM phoenix_records WHERE id = r.id) FROM (SELECT NULL AS layer))";

    public static readonly Dictionary<string, string> Texts = new()
    {
        // ── память ролей: разделы и их версии ──

        // что в этой базе есть из памяти ролей: по слову на строку. Шаги схемы у контуров сведены не все
        ["memory-parts"] = """
            SELECT CASE name WHEN 'phoenix_history' THEN 'history' WHEN 'phoenix_history_archive' THEN 'history-archive'
                             WHEN 'phoenix_archive' THEN 'archive' WHEN 'phoenix_records' THEN 'records' ELSE 'search' END AS part
              FROM sqlite_master
             WHERE type = 'table' AND name IN ('phoenix_history', 'phoenix_history_archive', 'phoenix_archive', 'phoenix_records', 'phoenix_records_fts')
            UNION ALL SELECT 'confirmed' FROM pragma_table_info('phoenix') WHERE name = 'confirmed_at'
            UNION ALL SELECT 'layer' FROM pragma_table_info('phoenix_records') WHERE name = 'layer'
            """,

        // разделы роли (role = NULL — всех ролей) с часами и длиной; сам текст — только при texts = 1
        ["memory-sections"] = $"""
            SELECT role, section, saved_at, {Confirmed} AS confirmed_at, length(body) AS chars, CASE WHEN :texts THEN body END AS body
              FROM phoenix p WHERE :role IS NULL OR role = :role ORDER BY role, section
            """,

        // один раздел: текст, час записи, длина, тот же час и нынешний — в секундах
        ["memory-section"] = """
            SELECT body, saved_at, length(body) AS chars, CAST(strftime('%s', saved_at) AS INTEGER) AS saved_epoch,
                   CAST(strftime('%s', 'now') AS INTEGER) AS now_epoch
              FROM phoenix WHERE role = :role AND section = :section
            """,

        // номер последней версии раздела; версий нет — NULL
        ["memory-last-version"] = "SELECT max(id) AS id FROM phoenix_history WHERE role = :role AND section = :section",

        // текст раздела и последняя его версия одним запросом: оба принадлежат одному состоянию базы
        ["memory-section-version"] = """
            SELECT p.body, h.id, h.actor, h.saved_at, h.body AS version_body
              FROM phoenix p LEFT JOIN phoenix_history h
                ON h.id = (SELECT max(id) FROM phoenix_history WHERE role = p.role AND section = p.section)
             WHERE p.role = :role AND p.section = :section
            """,

        // версии раздела, новые сверху
        ["memory-history"] = """
            SELECT id, saved_at, body_chars, actor, reason, prev_chars, body
              FROM phoenix_history WHERE role = :role AND section = :section ORDER BY id DESC
            """,

        // то же вместе с версиями, убранными в архив истории; сам текст — только при texts = 1: у иных разделов это сотни мегабайт
        ["memory-history-full"] = """
            SELECT id, saved_at, body_chars, actor, reason, prev_chars, CASE WHEN :texts THEN body END AS body
              FROM phoenix_history WHERE role = :role AND section = :section
            UNION ALL
            SELECT id, saved_at, body_chars, actor, reason, prev_chars, CASE WHEN :texts THEN body END
              FROM phoenix_history_archive WHERE role = :role AND section = :section
             ORDER BY id DESC
            """,

        // ── архив памяти: куски, унесённые из разделов ──

        // куски архива роли; сам текст — только при texts = 1: у иных ролей его больше мегабайта
        ["memory-archive"] = """
            SELECT id, section, topic, body_chars, substr(moved_at, 1, 16) AS moved_at, CASE WHEN :texts THEN body END AS body
              FROM phoenix_archive WHERE role = :role ORDER BY id
            """,

        // часы записи раздела, из которых унесены куски за промежуток. Исчезнувшие строки сюда не входят: их кладёт в архив
        // само сохранение, а не перенос, и раздел от этого короче не становится
        ["memory-archive-origins"] = """
            SELECT origin_saved_at FROM phoenix_archive
             WHERE role = :role AND section = :section AND moved_at >= :since AND moved_at <= :until
               AND topic NOT GLOB '⟨без адреса⟩ *' AND topic NOT GLOB '⟨адрес: *'
            """,

        // куски без адреса — строки, исчезнувшие при сохранении раздела, пока роль не назвала, куда ушло дело; сам текст —
        // только при texts = 1
        ["memory-archive-lost"] = """
            SELECT id, section, topic, moved_at, origin_saved_at, body_chars,
                   length(body) - length(replace(body, char(10), '')) + 1 AS lines, CASE WHEN :texts THEN body END AS body
              FROM phoenix_archive WHERE role = :role AND topic GLOB '⟨без адреса⟩ *' ORDER BY id
            """,

        // ── записи памяти: разделы, разобранные на куски с полями ──

        // записи роли с отбором. word — образец LIKE, регистр сворачивает fold; subjects — перечень JSON: записи с этими
        // предметами берутся вместе с найденными по word; revoked = 1 — только снятые, undecided = 1 — без условия снятия
        ["memory-records"] = $"""
            SELECT id, section, subject, body_chars, happened_at, source, expiry_cond, alive, revoked_at, revoked_note, ord,
                   created_at, {Layer} AS layer, body
              FROM phoenix_records r
             WHERE role = :role AND (:section IS NULL OR section = :section) AND (:layer IS NULL OR {Layer} = :layer)
               AND (:word IS NULL OR fold(subject) LIKE fold(:word) OR fold(body) LIKE fold(:word)
                    OR subject IN (SELECT value FROM json_each(:subjects)))
               AND (:happened_at IS NULL OR happened_at = :happened_at)
               AND (NOT :revoked OR alive = 'revoked') AND (NOT :undecided OR expiry_cond IS NULL)
             ORDER BY section, ord
            """,

        // чья это запись и в каком она слое
        ["memory-record"] = $"SELECT role, {Layer} AS layer FROM phoenix_records r WHERE id = :id",

        // счёт записей по разделам: всего, знаков, снятых, без источника, без условия снятия, с решением «условия нет»,
        // с полями, проставленными рукой, и наименьшая и наибольшая длина текста, из которого раздел разобран
        ["memory-record-counts"] = $"""
            SELECT section, count(*) AS records, sum(body_chars) AS chars, sum(alive = 'revoked') AS revoked,
                   sum(source IS NULL) AS no_source, sum(expiry_cond IS NULL) AS undecided,
                   sum(ifnull(expiry_cond, '') LIKE 'никогда%') AS without_condition,
                   sum(ifnull(source, '') <> '' OR ifnull(expiry_cond, '') <> '' OR alive <> 'active' OR ifnull({Layer}, 'hot') <> 'hot') AS by_hand,
                   min(ifnull(origin_chars, -1)) AS origin_least, max(ifnull(origin_chars, -1)) AS origin_most
              FROM phoenix_records r WHERE role = :role AND (:section IS NULL OR section = :section)
             GROUP BY section ORDER BY section
            """,

        // поиск по записям: words — запрос FTS5; лучшие сверху, excerpt — кусок текста вокруг найденного
        ["memory-search"] = $"""
            SELECT r.id, r.section, r.subject, r.happened_at, r.alive, r.revoked_at, r.revoked_note, r.source, r.body,
                   snippet(phoenix_records_fts, 1, '[', ']', '…', 24) AS excerpt, phoenix_records_fts.rank, {Layer} AS layer
              FROM phoenix_records_fts JOIN phoenix_records r ON r.id = phoenix_records_fts.rowid
             WHERE phoenix_records_fts MATCH :words AND r.role = :role AND (:section IS NULL OR r.section = :section)
               AND (NOT :revoked OR r.alive = 'revoked') AND (:layer IS NULL OR {Layer} = :layer)
             ORDER BY rank LIMIT :limit
            """,

        // отстала ли память роли: раздел (state, без него — самый свежий), сколько секунд назад его сохранили или перечитали и
        // сколько записей роль сделала с тех пор — событий карточек и записок; записи одной секунды — один вызов программы
        ["memory-work-since-save"] = $"""
            SELECT s.section, CAST(strftime('%s', 'now') AS INTEGER) - CAST(strftime('%s', s.seen) AS INTEGER) AS seconds,
                   (SELECT count(*) FROM (SELECT at FROM backlog_events WHERE actor_role = :role AND at > s.seen
                                          UNION SELECT timestamp FROM messages WHERE writer_role = :role AND timestamp > s.seen)) AS records
              FROM (SELECT ifnull({Confirmed}, saved_at) AS seen, section FROM phoenix p WHERE role = :role
                     ORDER BY section = 'state' DESC, seen DESC LIMIT 1) s
            """,

        // последняя отметка «прочитано», сохранённая вместе с памятью роли
        ["memory-read-mark"] = "SELECT id, read_mark, at, how FROM phoenix_read_marks WHERE role = :role ORDER BY id DESC LIMIT 1",
    };
}
