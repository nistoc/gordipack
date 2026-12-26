using System.Text.Json;

namespace GordiWall;

internal static partial class MemoryWriteBody
{
    /// <summary>
    /// Ключи запроса с тем, что вводит человек. Кусков прежнего текста (lost, moved, records) здесь нет: они в базе уже
    /// лежат, и отказ по ним не дал бы вынуть из раздела пароль, попавший туда раньше.
    /// </summary>
    private static readonly (string Key, string Field)[] Typed =
    [
        ("body", "текст раздела"), ("note", "чем снята запись"), ("address", "адрес"), ("source", "источник"),
        ("expiry_cond", "условие"), ("subject", "предмет"),
    ];

    /// <summary>Что эта подкоманда пишет — для проверок записи и счёта отказов.</summary>
    private static WriteItem ItemOf(JsonElement r, string cmd, string db, bool dryRun, string actor) =>
        new(db, dryRun, $"memory:{cmd}", actor,
            // memory-records.py ключа --actor не знает: рука у неё — переменная среды
            cmd.StartsWith("record", StringComparison.Ordinal) ? "MEZO_ROLE=" : "--actor ",
            WriteChecks.ChatIn(r),
            WriteChecks.Texts([.. WriteChecks.BiteBroken("old-text-judged") && r.TryGetProperty("lost", out var gone)
                                 && gone.ValueKind == JsonValueKind.Object
                    ? new (string, string?)[] { ("прежний текст", gone.GetProperty("body").GetString()) }
                    : Array.Empty<(string, string?)>(),
                .. Typed.Select(t =>
                (t.Field, r.TryGetProperty(t.Key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null))]));
}
