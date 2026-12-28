namespace GordiWall;

/// <summary>
/// Именованные запросы чтения: имя → SQL. Программа называет имя и значения (вопрос «named», ReadSession.cs), а таблицы и
/// столбцы знает только служба: переименованный столбец правится здесь, а не в каждой программе. Тексты — по предметам:
/// ReadQueries.Memory.cs — память ролей, ReadQueries.Exam.cs — её экзамен, ReadQueries.Feed.cs — лента,
/// ReadQueries.Cards.cs — карточки и пулы, ReadQueries.Rules.cs — правила контура и пакета, ReadQueries.Roles.cs — роли, их права
/// и умения, таблица meta, ReadQueries.Refusals.cs — счёт отказов записи.
///
/// ИМЯ — ДОГОВОР. Служба у контура обновляется раньше программ, и прежние программы зовут те же имена. Поэтому у имени не
/// меняются ни столбцы с их порядком, ни порядок строк, ни набор значений: нужен другой ответ — заведи новое имя.
/// Значения — только именованные; программа обязана назвать их все, необязательное — NULL (в тексте «:x IS NULL OR …»).
/// Имя, которое не зовёт ни одна программа, — отказ приёмки vnext/prototype/bite-memory-read.py. Текст стои́т строкой у имени, а не
/// собран методом: приёмка bite-read-session.py берёт его из исходника и сличает ответы.
/// </summary>
internal static partial class ReadQueries
{
    // Части — методы, а не поля: порядок, в каком создаются поля разных файлов одного класса, язык не обещает.
    // Имя, повторенное в двух частях, — отказ при первом же вопросе
    public static readonly Dictionary<string, string> Texts =
        Memory().Concat(Exam()).Concat(Feed()).Concat(Cards()).Concat(Rules()).Concat(Roles()).Concat(Refusals()).ToDictionary(q => q.Key, q => q.Value);
}
