namespace GordiWall;

/// <summary>Запросы к ролям, их правам и умениям и к записям контура о себе (таблица meta). Договор имён — ReadQueries.cs.</summary>
internal static partial class ReadQueries
{
    // Столбцы поздних шагов схемы: в базе, где шаг не сведён, вместо столбца — NULL
    private const string Lifecycle = "(SELECT (SELECT lifecycle FROM roles WHERE role = x.role) FROM (SELECT NULL AS lifecycle))";
    private const string Since = "(SELECT (SELECT lifecycle_at FROM roles WHERE role = x.role) FROM (SELECT NULL AS lifecycle_at))";
    private const string Reason = "(SELECT (SELECT lifecycle_reason FROM roles WHERE role = x.role) FROM (SELECT NULL AS lifecycle_reason))";
    private const string Zone = "(SELECT (SELECT zone FROM roles WHERE role = x.role) FROM (SELECT NULL AS zone))";
    private const string Expired = "(SELECT (SELECT expired_at FROM role_skill WHERE id = x.id) FROM (SELECT NULL AS expired_at))";

    private static Dictionary<string, string> Roles() => new()
    {
        // роли контура по алфавиту (role — одна названная, NULL — все), закрытые тоже: их отличает lifecycle
        ["role-list"] = $"""
            SELECT role, {Lifecycle} AS lifecycle, {Since} AS lifecycle_at, {Reason} AS lifecycle_reason, {Zone} AS zone
              FROM roles x WHERE :role IS NULL OR role = :role ORDER BY role
            """,

        // умения роли, поздно замеренные сверху; у протухшего заполнен expired_at
        ["role-skills"] = $"""
            SELECT skill, evidence, measured_at, until_cond, written_by, {Expired} AS expired_at
              FROM role_skill x WHERE role = :role ORDER BY measured_at DESC, id
            """,

        // права, которые у роли есть сейчас: её собственные и общие всем (role = 'ALL'), не отозванные и не потраченные
        ["right-live"] = """
            SELECT role, right_key, scope, kind, authorized_by, granted_at, source_ref, note FROM role_rights
             WHERE role IN (:role, 'ALL') AND coalesce(revoked_at, '') = '' AND coalesce(spent_at, '') = '' ORDER BY id
            """,

        // одно право по номеру, отозванное и потраченное тоже: чем оно держится
        ["right-by-id"] = "SELECT role, right_key, authorized_by, granted_at, source_ref, declared_by FROM role_rights WHERE id = :id",

        // запись контура о себе: имя группы, откуда поставлен пакет, опоры сверки правил
        ["meta-value"] = "SELECT value FROM meta WHERE key = :key",

        // номер, который получит следующая строка журнала правок: его печатает холостой прогон
        ["meta-audit-next"] = "SELECT coalesce(max(id), 0) + 1 AS id FROM audit_log",

        // столбцы таблицы; пусто — таблицы в базе нет. Отличает «не заполнено» от «шаг схемы не сведён»
        ["meta-columns"] = "SELECT name FROM pragma_table_info(:table) ORDER BY cid",
    };
}
