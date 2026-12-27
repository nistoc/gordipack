namespace GordiWall;

/// <summary>Запросы к своду правил контура и к базе правил пакета. Договор имён — ReadQueries.cs.</summary>
internal static partial class ReadQueries
{
    // Действует ли правило, отвечает столбец in_force: условие на все запросы одно, RuleStatus.InForceSql. Поля состояния в
    // базе нет (шаг схемы не сведён) — NULL, и судит текст правила: in_force() в scripts/rule_status.py
    private const string Status = "(SELECT (SELECT status FROM rules WHERE rule_key = x.rule_key) FROM (SELECT NULL AS status))";

    private static Dictionary<string, string> Rules() => new()
    {
        // состояние правила; строки нет — такого правила в своде нет
        ["rule-status"] = "SELECT status FROM rules WHERE rule_key = :key",

        // правило по ключу
        ["rule-one"] = $"""
            SELECT rule_key, body, locked_by, updated_at, {Status} AS status, {RuleStatus.InForceSql} AS in_force
              FROM rules x WHERE rule_key = :key
            """,

        // на чём правило стоит, до какого срока и чем снято
        ["rule-terms"] = $"""
            SELECT basis, expiry_kind, expiry_cond, status, revoked_at, revoked_by, revoked_reason, superseded_by, updated_at,
                   {RuleStatus.InForceSql} AS in_force
              FROM rules x WHERE rule_key = :key
            """,

        // весь свод, снятые правила тоже
        ["rule-list"] = $"SELECT rule_key, body, locked_by, {RuleStatus.InForceSql} AS in_force FROM rules x ORDER BY rowid",

        // правила, правленные после этого часа, поздние сверху
        ["rule-changed"] = """
            SELECT rule_key, version, coalesce(status, 'active') AS status FROM rules
             WHERE updated_at > :after ORDER BY updated_at DESC, rowid
            """,

        // ── база правил пакета, rules/pack-rules.db: её открывает служба того контура, который сверяется ──

        // тексты всех наборов пакета; у убранного из пакета заполнен removed_at
        ["rule-pack"] = """
            SELECT rule_set, rule_key, body, locked_by, text_sha, pack_updated_at, pack_commit, removed_at
              FROM pack_rules ORDER BY rowid
            """,

        // версия текста по её отпечатку; строки нет — такой у пакета не было
        ["rule-pack-text"] = """
            SELECT body, first_seen_at FROM pack_rules_history WHERE rule_set = :set AND rule_key = :key AND text_sha = :sha
            """,
    };
}
