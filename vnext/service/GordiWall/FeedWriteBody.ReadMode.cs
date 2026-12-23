using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace GordiWall;

/// <summary>
/// Подкоманды чтения ленты тела «feed-write», перенесённые из scripts/read-messages.py. read-feed — обычное чтение
/// с выдачей ключа подтверждения (вызов без режимов; FeedWriteBody.ReadFeed.cs — там и свой порядок шагов после касания).
/// Без ключа — две: read-to-me — отбор «только обращённое ко мне» телами (вызов с --to-me); read-index — указатель
/// заголовками (вызов с --index, в том числе вместе с --to-me) и проход заголовками с основанием (--pass-by-index --basis).
/// Обзор пробуждения --wake клиент собирает из двух вызовов: read-to-me, затем read-index.
///
/// Порядок внутри вызова без ключа — по шагам, и в коде ниже он читается так же:
///   ① касание нового чата своей записывающей транзакцией (FeedWriteBody.ReadTouch.cs); --register касания не делает;
///   ② печать строк касания — после фиксации и сразу за ней;
///   ③ чтение отметки прочитанного; роли нет — прежний отказ кодом 1 (или явное заведение отметки с --register);
///   ④ отбор записок;
///   ⑤ печать: указатель (FeedWriteBody.ReadIndex.cs) или тела (FeedWriteBody.ReadToMe.cs); срочность —
///      FeedWriteBody.Urgency.cs;
///   ⑥ запись режима своей транзакцией: проход — отрезки «declared» и сдвиг отметки, отбор --to-me — отрезки «read»;
///   ⑦ итоговые строки;
///   ⑧ служебная строка — последней строкой stdout.
///
/// Служебная строка — один объект JSON: nonce (случайное число из запроса), cmd, done (true при кодах 0, 1, 2), touched
/// (транзакция касания зафиксирована в этом вызове), mark_returned (возврат отметки был в первой половине --wake или в этом
/// вызове); у read-feed ещё tail — конец вывода, который клиент печатает последним. Клиент считает служебной только
/// последнюю строку stdout и только со своим числом. Сбой после касания — служебная строка с done=false и настоящими
/// touched и mark_returned, затем исключение уходит в Bodies.Run: строка «тело feed-write: причина» в stderr и код 70,
/// незафиксированное откатывается закрытием соединения. Сбой до касания (база не открылась) — без служебной строки: тогда
/// не записано ничего.
///
/// Клиент считает и присылает готовым: путь базы, имя роли верхним регистром и как набрано, номер чата (значение
/// CLAUDE_CODE_SESSION_ID как есть или null — из своей среды тело номер не читает никогда), --register, --all, --tag,
/// --limit (десятичной строкой: её вид проверяется здесь, а в запрос она вставляется текстом, как у скрипта), --basis,
/// полный путь клиента, пути read-messages.py и db-q.py рядом с read_mark.py и ключ «--db» печатаемых команд
/// (read_mark._db_option), строки списка открытых карточек (read-feed и read-to-me) и признак возврата отметки первой
/// половиной --wake. Событий об отказе чтение не пишет.
/// </summary>
internal static partial class FeedWriteBody
{
    /// <summary>Начало строки касания «отметку вернул новый чат». Скрипт ставил признак возврата по этому началу; тело берёт
    /// признак из исхода касания (TouchResult.Returned), а строку только печатает.</summary>
    private const string ReturnedPrefix = "↩ ОТМЕТКА ПРОЧИТАННОГО ВОЗВРАЩЕНА";

    private const string SelectNotes = "SELECT id, writer_role, timestamp, body_md, tags, priority FROM messages";

    private const string ToMeCondition =
        "id IN (SELECT message_id FROM message_addressee WHERE role = ? AND kind = 'to')";

    private const string KnownReaders = "SELECT reader_role FROM read_cursors ORDER BY reader_role";

    private const string RegisterReader = "INSERT INTO read_cursors (reader_role, last_read_id) VALUES (?, 0)";

    private const string AddresseeCovered = "SELECT COUNT(DISTINCT message_id) FROM message_addressee";

    private const string CommonInDebt =
        "SELECT COUNT(*) FROM messages m WHERE m.id > ? AND m.writer_role <> ? "
        + "AND NOT EXISTS (SELECT 1 FROM message_addressee a WHERE a.message_id = m.id)";

    /// <summary>--limit: целое десятичной записью — так его печатает str() у клиента; другого вида запрос не принимает.</summary>
    private static readonly Regex LimitForm = new(@"^-?[0-9]+\z", RegexOptions.CultureInvariant);

    /// <summary>
    /// Запрос подкоманд чтения. ToMe у read-to-me всегда true, у read-feed — false; Pass и Basis — только у read-index;
    /// Reminder (строки списка открытых карточек) — у read-feed и read-to-me. ReaderScript, DbOption и DbQ нужны строкам
    /// касания и есть, когда известен номер чата; DbOption и DbQ у read-feed есть всегда: ими печатаются его команды.
    /// </summary>
    private sealed record ReadModeArgs(
        string Cmd, string Db, string Role, string RoleArg, string? Chat, bool Register, bool All, string? Tag,
        string Limit, string Client, string? ReaderScript, string? DbOption, string? DbQ, bool MarkReturned,
        string Nonce, bool ToMe, bool Pass, string? Basis, List<string>? Reminder)
    {
        public bool IsIndex => Cmd == "read-index";

        public bool IsFeed => Cmd == "read-feed";
    }

    /// <summary>Строка отбора: номер записки — целое всегда (первичный ключ messages), остальное — как пришло из базы.
    /// Broadcast (объявление колонкой) читает только read-feed.</summary>
    private sealed record NoteRow(long Id, object? Writer, object? Ts, object? Body, object? Tags, object? Priority,
        bool Broadcast = false)
    {
        public static NoteRow Of(SqliteRow r) =>
            new(r[0] is long id ? id : throw new InvalidOperationException("номер записки в messages не целое"),
                r[1], r[2], r[3], r[4], r[5]);
    }

    /// <summary>Запрос подкоманд чтения: у них свой состав полей, разбор broadcast их не касается.</summary>
    private static bool IsReadMode(JsonElement r) =>
        r.ValueKind == JsonValueKind.Object && r.TryGetProperty("cmd", out var c)
        && c.ValueKind == JsonValueKind.String && c.GetString() is "read-feed" or "read-to-me" or "read-index";

    private static ReadModeArgs ParseReadMode(JsonElement r)
    {
        var cmd = Req(r, "cmd");
        var index = cmd == "read-index";
        var limit = Req(r, "limit");
        if (!LimitForm.IsMatch(limit))
            throw new BodyRequestException("ключ «limit»: нужно целое десятичной записью");
        var a = new ReadModeArgs(
            cmd, Req(r, "db"), Req(r, "role"), Req(r, "role_arg"), OptText(r, "chat"), Flag(r, "register"),
            Flag(r, "all"), OptText(r, "tag"), limit, Req(r, "client"), OptText(r, "reader_script"),
            OptText(r, "db_option"), OptText(r, "dbq"), Flag(r, "mark_returned"), Req(r, "nonce"),
            index ? Flag(r, "to_me") : cmd == "read-to-me",
            index && Flag(r, "pass"),
            index ? OptText(r, "basis") : null,
            index ? null : Texts(r, "reminder"));
        if (a.Chat is not null && (a.ReaderScript is null || a.DbOption is null || a.DbQ is null))
            throw new BodyRequestException("при номере чата нужны ключи «reader_script», «db_option» и «dbq» (строки)");
        if (a.IsFeed && (a.DbOption is null || a.DbQ is null))
            throw new BodyRequestException("у read-feed нужны ключи «db_option» и «dbq» (строки)");
        if (a.IsFeed && a.All)
            throw new BodyRequestException("ключ «all»: у read-feed его нет — обычное чтение идёт от отметки прочитанного");
        return a;
    }

    private static int RunReadMode(JsonElement request, BodyOutput io)
    {
        var a = ParseReadMode(request);
        try
        {
            return ReadMode(io, a);
        }
        catch (CardsExit e)
        {
            return e.Code;
        }
    }

    /// <summary>Касание — общее; дальше read-feed идёт своим порядком (ShowFeed), остальные — шагами ②–⑧ из описания
    /// класса.</summary>
    private static int ReadMode(BodyOutput io, ReadModeArgs a)
    {
        CardsConn conn;
        try
        {
            // writes: соединение несёт функцию, по которой триггеры отказа узнают запись службы (так у всех пишущих тел)
            conn = CardsCommon.Conn(io, a.Db, dry: false, writes: true);
        }
        catch (CardsExit e)
        {
            // Файла базы нет: «ERR: БД не найдена: путь» и код 1 — отказ словами, а не сбой. Ничего не записано, исход
            // известен — поэтому служебная строка есть (клиент иначе прочёл бы ответ как «исход неизвестен»)
            PrintServiceLine(io, a, done: true, touched: false, a.MarkReturned);
            return e.Code;
        }
        using (conn)
        {
            // ① касание нового чата своей транзакцией. Сбой касания ловится внутри и становится одной строкой ⚠️:
            // чтение идёт дальше, как у скрипта
            var touch = a.Register ? TouchResult.None : TouchNewChat(conn, a);
            // признак возврата — из исхода касания, а не из текста его строк
            var markReturned = a.MarkReturned || touch.Returned;
            // у обычного чтения первая строка — с половиной ключа, поэтому строки касания печатает оно само
            if (a.IsFeed) return ShowFeed(io, conn, a, touch, markReturned);
            int code;
            try
            {
                // ② строки касания — сразу после фиксации касания: ключа эти режимы не выдают, и строки идут первыми
                foreach (var line in touch.Lines) io.Print(line);
                // ③–⑦
                code = ReadSelected(io, conn, a, markReturned);
            }
            catch (Exception)
            {
                // Любой сбой после касания проходит здесь: клиент узнаёт, записано ли касание, и только потом — причину
                PrintServiceLine(io, a, done: false, touch.Touched, markReturned);
                throw;
            }
            // ⑧ служебная строка — последней строкой stdout
            PrintServiceLine(io, a, done: true, touch.Touched, markReturned);
            return code;
        }
    }

    /// <summary>Служебная строка для клиента: один объект JSON последней строкой stdout; tail — только у read-feed.</summary>
    private static void PrintServiceLine(BodyOutput io, ReadModeArgs a, bool done, bool touched, bool markReturned,
        string tail = "")
    {
        var line = new JsonObject
        {
            ["nonce"] = a.Nonce,
            ["cmd"] = a.Cmd,
            ["done"] = done,
            ["touched"] = touched,
            ["mark_returned"] = markReturned,
        };
        if (a.IsFeed) line["tail"] = tail;
        io.Print(line.ToJsonString(AnswerJson));
    }

    /// <summary>Шаги ③–⑦: отметка прочитанного, отбор, печать режима и его запись. Код — 0, 1 (роли нет) или 2 (проход
    /// без основания).</summary>
    private static int ReadSelected(BodyOutput io, CardsConn conn, ReadModeArgs a, bool markReturned)
    {
        // ③ отметка прочитанного
        var cursorRow = conn.One(CursorRow, a.Role);
        object? lastRead;
        if (cursorRow is null)
        {
            if (!a.Register)
            {
                PrintUnknownRole(io, conn, a.Role);
                return 1;
            }
            conn.Execute(RegisterReader, a.Role);
            conn.Commit();
            io.Print(RegisteredLine(a.Role));
            lastRead = 0L;
        }
        else
        {
            lastRead = cursorRow[0];
        }

        // ④ отбор. Порядок — по времени, номер — лишь порядок внутри одной секунды и носитель отметки прочитанного.
        // Отбор --to-me идёт ПО ПОЛЮ адресата, а не по разбору тела: записки без объявленного адресата сюда не попадут
        var (conditions, parameters) = Conditions(a, lastRead);
        var sql = SelectNotes;
        if (conditions.Count > 0) sql += " WHERE " + string.Join(" AND ", conditions);
        sql += $" ORDER BY timestamp ASC, id ASC LIMIT {a.Limit}";
        var rows = conn.Execute(sql, parameters.ToArray()).Select(NoteRow.Of).ToList();

        // Охват отбора --to-me печатается всегда, когда он включён: без этих строк пустой ответ читается как «мне никто не
        // писал», хотя может значить «поле ещё никто не заполнял»
        if (a.ToMe) ToMeHeader(io, conn, a, lastRead);

        // ⑤–⑦
        return a.IsIndex
            ? ShowIndex(io, conn, a, rows, conditions, parameters, markReturned)
            : ShowToMe(io, conn, a, rows, lastRead);
    }

    /// <summary>Незнакомая роль — ошибка, а не тихое заведение: отметку новой роли заводит только явный --register (иначе
    /// опечатка в --role заводила бы призрака, а закрытую роль воскрешал бы первый же вызов).</summary>
    private static void PrintUnknownRole(BodyOutput io, CardsConn conn, string role)
    {
        var known = PyText.JoinStr(", ", conn.Execute(KnownReaders).Select(r => r[0]));
        io.PrintErr($"ERR: роли {role} нет среди читателей (есть: {known}).\n"
                    + "     Новая роль? Заведи явно: --register. Опечатка? Поправь --role.");
    }

    private static string RegisteredLine(string role) =>
        $"[register] отметка прочитанного роли {role} заведена с 0 (явный --register)";

    /// <summary>Условия отбора и их значения — как у скрипта: без --all — после отметки; --tag — подстрокой поля tags;
    /// --to-me — адресат полем, роль верхним регистром.</summary>
    private static (List<string> Conditions, List<object?> Parameters) Conditions(ReadModeArgs a, object? lastRead)
    {
        var conditions = new List<string>();
        var parameters = new List<object?>();
        if (!a.All)
        {
            conditions.Add("id > ?");
            parameters.Add(lastRead);
        }
        if (PyText.Truthy(a.Tag))
        {
            conditions.Add("tags LIKE ?");
            parameters.Add($"%\"{a.Tag}\"%");
        }
        if (a.ToMe)
        {
            conditions.Add(ToMeCondition);
            parameters.Add(a.Role);
        }
        return (conditions, parameters);
    }

    /// <summary>
    /// Шапка отбора --to-me: что это подмножество, а не чтение ленты; охват поля адресата; сколько в долге записок без
    /// адресата вовсе. Нет таблицы адресатов — охват 0. Пустая лента — деление на ноль у скрипта, здесь — сбой с кодом 70
    /// после первой строки, как там.
    /// </summary>
    private static void ToMeHeader(BodyOutput io, CardsConn conn, ReadModeArgs a, object? lastRead)
    {
        long covered;
        try
        {
            covered = (long)conn.One(AddresseeCovered)![0]!;
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            covered = 0;
        }
        var total = (long)conn.One("SELECT COUNT(*) FROM messages")![0]!;
        io.Print("⚖️ ОТБОР «ТОЛЬКО ОБРАЩЁННОЕ КО МНЕ». Отметка прочитанного НЕ двигается, ключа "
                 + "подтверждения НЕ будет: это подмножество ленты, а не её чтение.");
        if (total == 0) throw new PyError("ZeroDivisionError", "float division by zero");
        var share = PyText.FormatFixed(100.0 * covered / total, 1);
        io.Print($"   охват поля: адресат объявлен у {covered} записок из {total} ({share} %). Остальные сюда НЕ ПОПАДУТ — "
                 + "их адресат живёт прозой в теле, и механизм честно этого не знает.");
        if (covered == 0)
            io.Print("   🔴 ПОЛЕ НЕ ЗАПОЛНЕНО НИ У ОДНОЙ ЗАПИСКИ: пустой ответ ниже значит "
                     + "«механизму нечем отбирать», а НЕ «вам никто не писал».");
        // Общие — те, у кого адресата нет вовсе: без этой строки пустой отбор читается как «в ленте пусто»
        try
        {
            var common = conn.One(CommonInDebt, lastRead, a.Role)![0];
            io.Print($"   в вашем долге БЕЗ АДРЕСАТА ВОВСЕ: {PyText.Show(common)} — этот отбор их не покажет. "
                     + "Пустой список ниже значит «лично вам не писали», а НЕ «в ленте пусто».");
        }
        catch (SqliteException e) when (CardsCommon.IsOperationalError(e))
        {
            io.Print($"   ⚠️ число общих записок НЕ СОБРАНО ({e.Message}) — это не «их нет»");
        }
    }
}
