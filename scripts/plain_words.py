# -*- coding: utf-8 -*-
"""plain_words — СЛОВАРЬ ВНУТРЕННИХ СЛОВ и поиск мест, где они стоят. Базу не пишет; команды — в clean-words.py.

ЗАЧЕМ. Роли годами писали в записках и карточках прозвища вместо обычных слов, и новый человек их не понимает.
Здесь — слово, его формы, обычная замена и значения, которые нельзя перепутать.

ОТКУДА СЛОВА. Правило свода plain-words и счётчик vnext/prototype/measure-old-words.py; приёмка
bite-clean-words.py сличает все три перечня по словам. Способ замены и формы подобраны опытом на копии рабочей базы.

СВОИ СЛОВА КОНТУРА — файл <каталог базы>/local/plain-words.json; его нет — это не ошибка:
    {"words": [{"word": "ёлка", "forms": ["ёлки", "ёлку"], "replace": "ветка разработки"}]}
Слово, которое уже есть здесь, повторять нельзя: сработало бы только здешнее, и своя замена молча не действовала бы.

ЧТО МЕНЯТЬ НЕЛЬЗЯ (такие места называются числом с причиной): всё в кавычках (« », “ ”, „ “, "…", `…`, ``…``) любой
длины; не сошлись пары — закрыто от незакрытой открывающей до лишней закрывающей, хоть и через абзацы, а нет второй из них —
до края абзаца; нечётное число «"» в строке — вся строка, а началась в ней цитата — и все до второй такой же · адрес со
схемой · чужие слова дословно: строка со словом «дословно», цитата «> …» рядом с упоминанием владельца или с его подписью,
совпадение с owner_words
(слово с двумя соседями по сторонам либо с четырьмя по одну — край цитаты) · код: рамка «```» (с начала строки; без
конца — до конца текста) с меткой языка целиком, без метки — строка, похожая на код · перечень самих слов: «слово →
замена», «=>», тире, ячейки таблицы · соседство ключа или пароля. Сама рамка место не закрывает: роли ставят в неё
обычный текст столбцами. Слово внутри составного («STOP-гейт») и в имени файла не берётся, число таких мест называется.
Те же места закрыты и для соседних слов: замена берёт кусок с согласованием, и touches() не даёт ей задеть закрытое.

ЦВЕТА О ПРОВЕРКАХ («красное», «зелёное») в словарь не входят: по самому слову не отличить проверку от обычного цвета.
"""
from __future__ import annotations

import collections
import difflib
import functools
import hashlib
import json
import re
from pathlib import Path

import mezo_paths

OWN_WORDS_FILE = "plain-words.json"

A = "а|у|ом|е|ы|ов|ам|ами|ах"          # мужской род
F = "а|ы|и|е|у|ой|ою|ам|ами|ах"        # женский
# (слово, формы образцом, замена и значения, которые модель обязана различить)
WORDS = (
    ("сторож", "сторож(?:а|у|ом|е|и|ей|ам|ами|ах)?", "проверка"),
    ("решето", "реш(?:ет(?:о|а|у|ом|е|ам|ами|ах)|ёт)", "проверка памяти на устаревшие утверждения"),
    ("градусник", "градусник(?:а|у|ом|е|и|ов|ам|ами|ах)?", "замер"),
    ("рубеж", "рубеж(?:а|у|ом|е|и|ей|ам|ами|ах)?",
     "отметка версии (о схеме базы); база сравнения (об объёме памяти или текста); защита или проверка (о том, "
     "что не пускает ошибку дальше); срок (о времени)"),
    ("витрина", f"витрин(?:{F})?",
     "экран, отбор или готовая выборка, по смыслу; «витрина данных» в хранилище данных (DWH, BigQuery, data mart) "
     "— оставь"),
    ("слепок", "слеп(?:ок|ка|ку|ком|ке|ки|ков|кам|ками|ках)",
     "память роли; «секция слепка» — раздел памяти; слепок базы, файла или состояния — копия"),
    ("курсор", f"курсор(?:{A})?",
     "отметка прочитанного; курсор базы данных, мыши, ввода или постраничной выдачи — оставь"),
    ("мутант", f"мутант(?:{A})?", "нарочная поломка"),
    ("укус", f"укус(?:{A})?", "приёмка (файл bite-*.py); случай приёмки (об отдельном случае)"),
    ("прибор", f"прибор(?:{A})?", "проверка или инструмент, по смыслу"),
    ("врезка", "врез(?:ка|ки|ке|ку|кой|кою|ок|кам|ками|ках)",
     "применение (миграции, схемы, правила, механизма); вставка (в код, в текст, на экран)"),
    ("дверь, единый вход", r"двер(?:ь|и|ью|ей|ям|ями|ях)|един(?:ый|ого|ому|ым|ом)\s+вход[^\W\d_]*",
     "общий запуск инструментов (когда речь о запуске инструментов контура через один файл); вход или путь (о том, "
     "через что программа или роль попадает внутрь: «машинная дверь» — вход для программ); единый вход "
     "пользователей (SSO) и настоящая дверь — оставь"),
    ("гейт, ворота", f"гейт(?:{A})?|ворот(?:а|ам|ами|ах)?",
     "запуск всех проверок (о действии); проверки (о наборе); «STOP-гейт» — точка остановки; гейт доступа — "
     "проверка доступа; условие (о том, без чего дальше нельзя)"),
    ("надгробие, могила", f"надгроби(?:е|я|ю|ем|и|й|ям|ями|ях)|могил(?:{F})?", "пометка о снятии"),
    ("заход", f"заход(?:{A})?",
     "рабочий отрезок; «первый, второй заход» о попытке — попытка или подход; «одним заходом» — оставь"),
    ("синк", "синк(?:а|у|ом|е|и|ов|ам|ами|ах)?",
     "сверка с коллегами; синк файлов, данных, копий — синхронизация"),
    ("паёк", "па[её]к|пайк(?:а|у|ом|е|и|ов|ам|ами|ах)", "стартовая сводка роли"),
    ("хребет", "хреб(?:ет|та|ту|том|те|ты|тов)", "главная карточка набора"),
    ("дормант", r"дормант[^\W\d_]*", "роль спит; прилагательное — спящая"),
    ("аренда", f"аренд(?:{F})?",
     "объявление о правке (роль заняла общий инструмент на время); аренда помещения, сервера, машины — оставь"),
    ("ведро", "вед(?:ро|ра|ру|ром|ре|рам|рами|рах)|в[её]дер",
     "группа, разряд или набор (только в переносном смысле)"),
)

FENCE = re.compile(r"^[ \t]*(?:>[ \t]*)*```", re.M)     # рамка кода открывается только с начала строки
MASK = re.compile(r"``[^\n]+?``|(?<!`)`[^`\n]+`(?!`)")
ADDRESS = re.compile(r"(?<![\w+.-])[\w+.-]+://\S+")     # начало — только в начале цепочки: иначе время растёт как квадрат
# „так" с прямой кавычкой в конце пишут часто: разбор видит в ней закрывающую
LOW_HIGH = re.compile(r'„([^„“”"\n]{0,600})"')
BLANK = re.compile(r"\n[ \t\r]*\n")                     # пустая строка обрывает незакрытую цитату
QUOTE_KINDS = (re.compile("[«»]"), re.compile("[“”„]"))
OPENS, CLOSES = re.compile(r'(?<![^\s(\[{«:])"(?=\S)'), re.compile(r'(?<=[^\s(\[{«])"(?![^\s).,;:!?»—–-])')
CODE = re.compile(r"[{};]\s*$|==|=>|\w\(\)|\w\s*=\s*[\"'\[(]|\bre\.|\\[bdswSW]"
                  r"|\b(?:def|import|return|print|assert|elif|SELECT|INSERT|UPDATE|DELETE|WHERE)\b"
                  r"|^\s*(?:python|git|dotnet|npm|curl)\s")
# повторы ограничены: на длинной слитной строке «\w*» с просмотром вперёд занимал бы минуты
SECRET = re.compile(r"(?i)(?:password|passwd|secret|token|api[_-]?key|bearer|парол\w{0,6})\W{0,4}[=:]\s*\S{6,}"
                    # без знака «=» значение узнаётся по виду: латиница и цифры вместе
                    r"|(?:password|passwd|secret|token|api[_-]?key|парол\w{0,6})\s{0,9}[—–-]?\s{0,9}[`«\"']?"
                    r"(?=[\w!@#$%^&*+/.-]{0,60}\d)(?=[\w!@#$%^&*+/.-]{0,60}[a-z])[a-z0-9_!@#$%^&*+/.-]{8,}"
                    r"|\bbearer\s+[a-z0-9._~+/=-]{16,}|\beyJ[\w-]{10,}|\bAKIA[0-9A-Z]{16}|://[^\s/:@]+:[^\s@/]+@"
                    r"|gh[pousr]_\w{20,}|github_pat_\w{20,}|glpat-|\bgl[a-z]{2,5}-[\w-]{16,}|\bsk-[\w-]{20,}"
                    r"|\bxox[a-z]-|\bxapp-|hooks\.slack\.com/services/|\bpwd\s*[=:]\s*\S{6,}"
                    r"|pass\s*[=:]\s*\S{6,}|-----(?:BEGIN|END) [A-Z ]*PRIVATE KEY"
                    # «пароль от базы — …», «токен: …», «пароль:» и рамка кода — значение не сразу за словом
                    r"|(?:(?:парол|токен|секрет)\w{0,6}|password|token|secret|api[ _-]?key)\b[^\n]{0,40}?(?:[:=|/—–]|\bis\b|(?<=\s))"
                    r"\s{0,9}(?:```\w*\s*)?[`«\"'*]{0,4}(?=[^\s/]{0,60}\d)(?=[^\s/]{0,60}[a-z])[a-z0-9_!@#$%^&*+-]{8,}(?![\w/]|\.\w)")
VERBATIM = re.compile(r"дословно", re.I)              # строка, где чужие слова стоят целиком
OWNER = re.compile(r"владел", re.I)
QUOTED_ON, SIGNED = re.compile(r"(?:\n[ \t]*>[^\n]*)*"), re.compile(r"\s*[—–(-]+\s*владел", re.I)   # хвост цитаты; подпись
# перечень самих слов: за стрелкой, тире или чертой таблицы одно из слов-замен; иначе это обычная запись о ходе работы
_SAYS = (r"(?:провер|памят|отметк|нарочн|при[её]м|инструмент|замер|запуск|прогон|сверк|синхрониз|отрез|подход|попытк"
         r"|сводк|карточк|применени|вставк|вход|границ|вех|групп|экран|отбор|выборк|спит|пометк|объявлени|раздел)")
GLOSS = re.compile(r"^(?:[^\n→.]{0,30}(?:→|->|=>)[^\n→]{0,40}" + _SAYS
                   + r"|[^|\n]{0,20}\|[ \t*`«]*" + _SAYS + ")", re.I)
# тире обычно связывает части фразы; перечнем оно делает только слово на месте пункта: после начала строки или знака
DASH_GLOSS = re.compile(r"^[»\"`*]*(?:[ \t]*[—–]|[ \t]+-(?=[ \t]))[ \t]*[«\"`*]*" + _SAYS, re.I)
LIST_AT = re.compile(r"(?:^|[\n:;,·(])[ \t]*(?:(?:[-*•>]|\d+[.)])[ \t]+)?[«\"`*]*$")
GLUED = "слитно с соседним словом или в имени файла"
KEY = 10                                              # слов по сторонам в ключе места
WIDE = 40                                             # слов по сторонам, которые хранятся для запроса к модели


class DictionaryError(ValueError):
    """Файл своих слов контура есть, но не читается как словарь; текст — причина словами."""


class Dictionary:
    """Слова пакета и свои слова контура, общий образец поиска, перечень для модели и отпечаток."""

    def __init__(self, own=()):
        self.words = WORDS + tuple(own)
        forms = [f"(?P<w{i}>{forms})" for i, (_, forms, _) in enumerate(self.words)]
        # свои слова — раньше слов пакета: иначе в «курсор чтения» узнавался бы только «курсор»
        self.any = re.compile(r"(?<![\w/\\.-])(?:" + "|".join(forms[len(WORDS):] + forms[:len(WORDS)])
                              + r")(?![\w/\\]|[-.]\w)", re.I)
        # то же слово внутри составного («STOP-гейт», «паёк/заход») или имени файла: такие места только считаются
        self.anywhere = re.compile(r"(?<![^\W\d_])(?:" + "|".join(forms for _, forms, _ in self.words) + r")(?![^\W\d_])", re.I)
        self.listing = "\n".join(f"- {word} → {say}" for word, _, say in self.words)
        # по отпечатку видно, что вышел новый словарь: вопрос владельцу тогда задаётся снова
        self.print = hashlib.sha256(json.dumps(self.words, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def load(db) -> Dictionary:
    """Словарь для базы db: слова пакета и файл своих слов рядом с ней."""
    path = mezo_paths.local_dir(db) / OWN_WORDS_FILE
    return Dictionary(_own_words(path) if path.exists() else ())


def _own_words(path: Path) -> list:
    where = f"файл своих слов {path.as_posix()}"
    shape = '{"words": [{"word": "…", "forms": ["…"], "replace": "…"}]}'
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise DictionaryError(f"{where} не читается ({e.__class__.__name__}: {str(e)[:120]}); нужен вид {shape}") from e
    items = data.get("words") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise DictionaryError(f"{where}: нет списка «words»; нужен вид {shape}")
    pack, own = Dictionary().any, []
    for n, item in enumerate(items, 1):
        item = item if isinstance(item, dict) else {}
        word, forms, say = item.get("word"), item.get("forms", []), item.get("replace")
        texts = [word, say, *(forms if isinstance(forms, list) else [None])]
        if not all(isinstance(x, str) and x.strip() for x in texts):
            raise DictionaryError(f"{where}: слово {n} заполнено не целиком; нужен вид {shape}")
        # порядок без случая: по перечню форм считается отпечаток словаря, он один во всех запусках
        spelled = sorted({word.strip(), *(x.strip() for x in forms)}, key=lambda x: (-len(x), x))
        known = [x for x in spelled if pack.fullmatch(x)]
        if known:
            raise DictionaryError(f"{where}: «{known[0]}» уже есть в словаре пакета — убери его из файла")
        own.append((word.strip(), "|".join(re.escape(x) for x in spelled), say.strip()))
    return own


def flat(text: str) -> str:
    """Одна строка для модели той же длины: позиции в ней и в исходном тексте совпадают."""
    return text.replace("\r", " ").replace("\n", "⏎")


def squeeze(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def window(text: str, a: int, b: int, k: int) -> tuple:
    """k слов слева и справа от куска [a, b)."""
    left, right = text[max(0, a - 40 * k - 40):a], text[b:b + 40 * k + 40]
    starts = [x.start() for x in re.finditer(r"\S+", left)]
    ends = [x.end() for x in re.finditer(r"\S+", right)]
    return (left[starts[-k]:] if len(starts) > k else left), (right[:ends[k - 1]] if len(ends) > k else right)


def places(text: str, words: Dictionary, owner: list) -> list:
    """[(совпадение образца, причина, почему его менять нельзя, — или None)]. owner — слова владельца, каждые в одну строку."""
    return [(x, closed(text, x.start(), x.end(), owner)) for x in words.any.finditer(text)]


def open_places(text: str, words: Dictionary, owner: list) -> int:
    """Сколько мест текста ещё можно менять."""
    return sum(not why for _x, why in places(text, words, owner))


@functools.lru_cache(maxsize=4)
def marked(text: str) -> tuple:
    """(знаки в кавычках, знаки адресов, рамки) — разбор всего текста, один на текст."""
    quoted, address = bytearray(len(text)), bytearray(len(text))

    def shut(mask, a, b):
        mask[a:b] = b"\1" * (b - a)
    paired = LOW_HIGH.sub("„\\1“", text)                 # та же длина: позиции не сдвигаются
    for x in MASK.finditer(text):
        shut(quoted, x.start(), x.end())
    edges = [0, *(x.end() for x in BLANK.finditer(text)), len(text)]
    for kind in QUOTE_KINDS:
        since = None                             # где открылась цитата, не закрытая в своём абзаце
        for a, b in zip(edges, edges[1:]):
            spans, stray, opened = quote_spans(paired, kind, a, b, since is not None and text[since] == "„")
            if stray is not None:                # закрылась здесь — закрыто и всё между; открытой не было — с начала абзаца
                spans.append((a if since is None else since, stray))
                since = None
            if opened is not None:
                spans.append((opened, b))
                since = opened
            for span in spans:
                shut(quoted, *span)
    a, odd = 0, None                             # odd — строка, где открылась и не закрылась цитата в прямых кавычках
    for line in paired.split("\n"):
        marks = [a + x.start() for x in re.finditer('"', line)]
        if len(marks) % 2:                      # «5"» сдвинуло бы все пары дальше; вторая такая строка кончает цитату
            if odd is not None and not CLOSES.search(line) and BLANK.search(paired, odd, a):
                odd = None                      # через пустую строку цитату кончает только кавычка, стоящая как закрывающая
            shut(quoted, a if odd is None else odd, a + len(line))
            odd = a if odd is None and OPENS.search(line) else None
        else:
            if any(OPENS.match(paired, x) for x in marks[1::2]):         # цитата в цитате: "назови это "так" сам"
                shut(quoted, marks[0], marks[-1])
            for first, last in zip(marks[::2], marks[1::2]):
                shut(quoted, first, last + 1)
        a += len(line) + 1
    for x in ADDRESS.finditer(text):
        shut(address, x.start(), x.end())
    frames, pos = [], 0
    while fence := FENCE.search(text, pos):
        start, end = fence.end() - 3, text.find("```", fence.end())
        pos = len(text) if end < 0 else end + 3
        frames.append((start, pos, re.match(r"```\w", text[start:start + 4])))
    return quoted, address, frames


def quote_spans(text: str, kind, a: int, b: int, low: bool) -> tuple:
    """Кавычки одного вида в абзаце [a, b): (закрытые отрезки, конец последней лишней закрывающей, начало первой незакрытой).
    low — с прошлых абзацев открыта „: её закрывает “, которая сама по себе открывает. Пары не сошлись — закрыто и всё от
    первой открывающей до последней закрывающей: где чья цитата, тогда не понять."""
    opened, spans, first, last, stray = [], [], None, None, None
    for x in kind.finditer(text, a, b):
        mark = x.group()
        if mark in "«„" or mark == "“" and not (opened[-1][0] == "„" if opened else low):
            opened.append((mark, x.start()))
            first = x.start() if first is None else first
            continue
        last = x.end()
        if not opened:
            stray, low = last, False
            continue
        start = opened.pop()[1]
        if not opened:
            spans.append((start, last))
    if (opened or stray is not None) and first is not None and last is not None:
        spans.append((first, max(last, opened[-1][1] if opened else 0)))
    return spans, stray, opened[0][1] if opened else None


def closed(text: str, start: int, end: int, owner: list):
    """Почему кусок [start, end) менять нельзя; можно — None."""
    quoted, address, frames = marked(text)
    if any(quoted[start:end]):
        return "в кавычках"
    if any(address[start:end]):
        return "в адресе"
    a = text.rfind("\n", 0, start) + 1
    b = text.find("\n", end)
    b = len(text) if b < 0 else b
    if VERBATIM.search(text[a:b]) or owner_quote(text, a, b):
        return "чужие слова дословно"
    if GLOSS.search(text[end:b]):
        return "перечень самих слов"
    if DASH_GLOSS.search(text[end:b]) and LIST_AT.search(text[max(0, start - 80):start]):
        return "перечень самих слов"
    # вплотную к черте стоит часть образца поиска; рамка с меткой языка («```sql») — код целиком, без метки — построчно
    if "|" in (text[start - 1:start], text[end:end + 1]) \
            or any(a0 <= start < a1 and (tag or CODE.search(text[a:b])) for a0, a1, tag in frames):
        return "код"
    word = text[start:end]
    left, right = window(text, start, end, 2)
    near = squeeze(left + word + right)
    if any(near in said for said in owner) or quote_edge(text, start, end, owner):
        return "чужие слова дословно"
    left, right = window(text, start, end, WIDE + 8)      # с запасом: слово «пароль» стоит раньше самого значения
    return "рядом ключ или пароль" if SECRET.search(left + word + right) else None


def quote_edge(text: str, start: int, end: int, owner: list) -> bool:
    """Слово на краю записанной цитаты: с ней совпали оно и четыре соседа по одну сторону."""
    left, right = window(text, start, end, 4)
    for side in (left + text[start:end], text[start:end] + right):
        side = squeeze(side).strip(" .,:;!?—–-*_()\"'«»>")
        if len(side.split()) >= 5 and any(side in said for said in owner):
            return True
    return False


def touches(text: str, i: int, was: str, say: str, owner: list) -> bool:
    """Меняет ли замена куска was (стоит в text с позиции i) на say то, что закрыто для замены."""
    before, after = (re.findall(r"\s+|\w+|[^\w\s]", x) for x in (was, say))
    at = [i]
    for token in before:
        at.append(at[-1] + len(token))
    for op, i1, i2, _j1, _j2 in difflib.SequenceMatcher(None, before, after, False).get_opcodes():
        if op == "equal":
            continue
        a, b = at[i1], at[i2]
        if a == b:                              # вставка: закрыто, когда закрыты знаки по обе стороны
            if 0 < a < len(text) and closed(text, a - 1, a, owner) and closed(text, a, a + 1, owner):
                return True
        elif closed(text, a, b, owner):
            return True
    return False


def owner_quote(text: str, a: int, b: int) -> bool:
    """Строка [a, b) — цитата «> …», и владелец назван в ней, не дальше 300 знаков перед всей цитатой или подписью под ней."""
    if not text[a:b].lstrip().startswith(">"):
        return False
    top = a
    while top:
        up = text.rfind("\n", 0, top - 1) + 1
        if text[up:top].strip() and not text[up:top].lstrip().startswith(">"):     # абзацы цитаты делит и пустая строка
            break
        top = up
    below = QUOTED_ON.match(text, b).end()
    return bool(OWNER.search(text[max(0, top - 300):b]) or SIGNED.match(text, below))


def key_of(text: str, x) -> str:
    """Ключ места — слово с соседями: по нему запись находит место в базе заново, а не по позиции."""
    left, right = window(text, x.start(), x.end(), KEY)
    return re.sub(r"\s+", " ", left + "\1" + x.group() + "\1" + right).lower()


def columns(conn, table: str) -> set:
    """Колонки таблицы; таблицы нет — пусто (база старой схемы — не ошибка)."""
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def owner_texts(conn) -> list:
    if "text_verbatim" not in columns(conn, "owner_words"):
        return []
    return [squeeze(r[0]) for r in conn.execute("SELECT text_verbatim FROM owner_words WHERE text_verbatim IS NOT NULL")]


def scan(conn, words: Dictionary, tables: dict, skip_rules=(), untouched=None) -> dict:
    """{ключ места: {w — номер слова, m — как написано, l и r — соседи, at — [(таблица, колонка, строка, позиция)]}}.

    skip_rules — ключи правил, где эти слова сами предмет текста; untouched — Counter, куда сложить места, которые
    менять нельзя: {(таблица, причина): число}."""
    owner, found = owner_texts(conn), collections.OrderedDict()
    for table, wanted in tables.items():
        have = columns(conn, table)
        skip = set()
        if table == "rules" and "rule_key" in have:
            skip = {rid for rid, key in conn.execute("SELECT rowid, rule_key FROM rules") if key in skip_rules}
        for column in wanted:
            if column not in have:
                continue
            for rid, body in conn.execute(f'SELECT rowid, "{column}" FROM {table} WHERE "{column}" IS NOT NULL'):
                if rid in skip or not isinstance(body, str) or not words.anywhere.search(body):
                    continue
                seen = places(body, words, owner)
                if untouched is not None:
                    glued = {x.start() for x in words.anywhere.finditer(body)} - {x.start() for x, _why in seen}
                    if glued:
                        untouched[table, GLUED] += len(glued)
                for x, why in seen:
                    if why:
                        if untouched is not None:
                            untouched[table, why] += 1
                        continue
                    left, right = window(body, x.start(), x.end(), WIDE)
                    place = found.setdefault(key_of(body, x),
                                             dict(w=int(x.lastgroup[1:]), m=x.group(), l=left, r=right, at=[]))
                    place["at"].append((table, column, rid, x.start()))
    return found
