namespace GordiWall;

/// <summary>Запросы экзамена памяти (scripts/memory-exam.py): прежние версии разделов, права с номерами, последняя отметка об
/// экзамене. Договор имён — ReadQueries.cs.</summary>
internal static partial class ReadQueries
{
    private static Dictionary<string, string> Exam() => new()
    {
        // Версии разделов роли от часа since до часа until и по одной перед ними — той, что действовала в час since. Прежние версии
        // лежат в двух таблицах, и второй у контура может не быть, поэтому имён два; последнюю «перед часом» выбирает программа.
        // Отбор по часу — один на раздел, до чтения текстов: час записи стои́т в строке после текста, а тексты бывают по 400 тысяч знаков
        ["memory-versions"] = """
            WITH earlier AS (SELECT section, max(id) AS id FROM phoenix_history WHERE role = :role AND saved_at < :since GROUP BY section)
            SELECT h.section, h.id, h.saved_at, h.body FROM phoenix_history h LEFT JOIN earlier e ON e.section = h.section
             WHERE h.role = :role AND h.id >= ifnull(e.id, 0) AND h.saved_at <= :until ORDER BY h.section, h.id
            """,

        // то же из версий, убранных в архив истории
        ["memory-versions-folded"] = """
            WITH earlier AS (SELECT section, max(id) AS id FROM phoenix_history_archive WHERE role = :role AND saved_at < :since GROUP BY section)
            SELECT h.section, h.id, h.saved_at, h.body FROM phoenix_history_archive h LEFT JOIN earlier e ON e.section = h.section
             WHERE h.role = :role AND h.id >= ifnull(e.id, 0) AND h.saved_at <= :until ORDER BY h.section, h.id
            """,

        // права, которые у роли есть сейчас, — свои и общие всем (role = 'ALL') — с номером записи: он и есть адрес права
        ["right-live-numbered"] = """
            SELECT id, role, right_key, kind, scope, note FROM role_rights
             WHERE role IN (:role, 'ALL') AND coalesce(revoked_at, '') = '' AND coalesce(spent_at, '') = '' ORDER BY id
            """,

        // последний экзамен памяти роли: час отметки и итог документом JSON; строки нет — экзамена не было
        ["memory-exam"] = """
            SELECT timestamp, diff_md FROM audit_log WHERE action = 'memory_exam' AND target = 'phoenix.' || :role ORDER BY id DESC LIMIT 1
            """,
    };
}
