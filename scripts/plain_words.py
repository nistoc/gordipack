# -*- coding: utf-8 -*-
"""plain_words — СЛОВАРЬ ВНУТРЕННИХ СЛОВ и поиск мест, где они стоят. Базу не пишет; команды — в clean-words.py.

ЗАЧЕМ. Роли годами писали в записках и карточках прозвища вместо обычных слов, и новый человек их не понимает.
Здесь — слово, его формы, обычная замена и значения, которые нельзя перепутать.

ОТКУДА СЛОВА. Правило свода plain-words и счётчик vnext/prototype/measure-old-words.py; приёмка
bite-clean-words.py сличает все три перечня по словам. Способ замены и формы подобраны опытом на копии рабочей базы.

СВОИ СЛОВА КОНТУРА — файл <каталог базы>/local/plain-words.json; его нет — это не ошибка:
    {"words": [{"word": "ёлка", "forms": ["ёлки", "ёлку"], "replace": "ветка разработки"}]}
Слово, которое уже есть здесь, повторять нельзя: сработало бы только здешнее, и своя замена молча не действовала бы.

ЧТО МЕНЯТЬ НЕЛЬЗЯ (такие места называются числом с причиной): всё в кавычках (« », “ ”, „ “, "…", `…`) · адрес со схемой
· чужие слова дословно: строка со словом «дословно», цитата «> …» рядом с упоминанием владельца, совпадение с owner_words
(слово с двумя соседями по сторонам либо с четырьмя по одну — край цитаты) · код: рамка «```» с меткой языка целиком, без метки — строка, похожая на код ·
перечень самих слов («слово → замена») · соседство ключа или пароля. Сама рамка место не закрывает: роли ставят в неё
обычный текст столбцами. Имена файлов образец поиска не берёт.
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

FRAME = re.compile(r"```.*?```", re.S)
MASK = re.compile(r"(?<!`)`[^`\n]+`(?!`)|«[^»]{0,600}»|“[^”]{0,600}”|„[^“”]{0,600}[“”]|\"[^\"\n]{0,300}\"", re.S)
ADDRESS = re.compile(r"\b[a-z][\w+.-]*://\S+", re.I)
QUOTE_EDGE = re.compile(r"«|»|\n[ \t\r]*\n")          # для вложенных «…«…»…»; пустая строка обрывает незакрытую
CODE = re.compile(r"[{};]\s*$|==|=>|\w\(\)|\w\s*=\s*[\"'\[(]|\bre\.|\\[bdswSW]"
                  r"|\b(?:def|import|return|print|assert|elif|SELECT|INSERT|UPDATE|DELETE|WHERE)\b"
                  r"|^\s*(?:python|git|dotnet|npm|curl)\s")
SECRET = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|bearer|парол\w*)\W{0,4}[=:]\s*\S{6,}"
                    # без знака «=» значение узнаётся по виду: латиница и цифры вместе
                    r"|(?:password|passwd|secret|token|api[_-]?key|парол\w*)\s*[—–-]?\s*[`«\"']?"
                    r"(?=[\w!@#$%^&*+/.-]*\d)(?=[\w!@#$%^&*+/.-]*[a-z])[a-z0-9_!@#$%^&*+/.-]{8,}"
                    r"|\bbearer\s+[a-z0-9._~+/=-]{16,}|\beyJ[\w-]{10,}|\bAKIA[0-9A-Z]{16}|://[^\s/:@]+:[^\s@/]+@"
                    r"|gh[pousr]_\w{20,}|glpat-|\bsk-[\w-]{20,}|xox[bp]-")
VERBATIM = re.compile(r"дословно", re.I)              # строка, где чужие слова стоят целиком
OWNER = re.compile(r"владел", re.I)
# перечень самих слов: за стрелкой одно из слов-замен; иначе это обычная запись «было → стало» о ходе работы
GLOSS = re.compile(r"^[^\n→.]{0,30}(?:→|->)[^\n→]{0,40}(?:провер|памят|отметк|нарочн|при[её]м|инструмент|замер|запуск"
                   r"|прогон|сверк|синхрониз|отрез|подход|попытк|сводк|карточк|применени|вставк|вход|границ|вех|групп"
                   r"|экран|отбор|выборк|спит|пометк|объявлени|раздел)", re.I)
KEY = 10                                              # слов по сторонам в ключе места
WIDE = 40                                             # слов по сторонам, которые хранятся для запроса к модели


class DictionaryError(ValueError):
    """Файл своих слов контура есть, но не читается как словарь; текст — причина словами."""


class Dictionary:
    """Слова пакета и свои слова контура, общий образец поиска, перечень для модели и отпечаток."""

    def __init__(self, own=()):
        self.words = WORDS + tuple(own)
        self.any = re.compile(r"(?<![\w/\\.-])(?:"
                              + "|".join(f"(?P<w{i}>{forms})" for i, (_, forms, _) in enumerate(self.words))
                              + r")(?![\w/\\]|[-.]\w)", re.I)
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
        spelled = sorted({word.strip(), *(x.strip() for x in forms)}, key=len, reverse=True)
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


@functools.lru_cache(maxsize=4)
def marked(text: str) -> tuple:
    """(знаки в кавычках, знаки адресов, рамки) — разбор всего текста, один на текст."""
    quoted, address = bytearray(len(text)), bytearray(len(text))
    for x in MASK.finditer(text):
        quoted[x.start():x.end()] = b"\1" * (x.end() - x.start())
    depth = start = 0
    nested = False
    for x in QUOTE_EDGE.finditer(text):
        if x.group() == "«":
            start, nested = (x.start(), False) if not depth else (start, True)
            depth += 1
        elif x.group() != "»":
            depth = 0
        elif depth:
            depth -= 1
            if not depth and nested:            # образец выше кончил бы цитату на первой «»» и открыл бы её хвост
                quoted[start:x.end()] = b"\1" * (x.end() - start)
    for x in ADDRESS.finditer(text):
        address[x.start():x.end()] = b"\1" * (x.end() - x.start())
    return quoted, address, [(*x.span(), re.match(r"```\w", x.group())) for x in FRAME.finditer(text)]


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
    # вплотную к черте стоит часть образца поиска; рамка с меткой языка («```sql») — код целиком, без метки — построчно
    if "|" in (text[start - 1:start], text[end:end + 1]) \
            or any(a0 <= start < a1 and (tag or CODE.search(text[a:b])) for a0, a1, tag in frames):
        return "код"
    word = text[start:end]
    left, right = window(text, start, end, 2)
    near = squeeze(left + word + right)
    if any(near in said for said in owner) or quote_edge(text, start, end, owner):
        return "чужие слова дословно"
    left, right = window(text, start, end, WIDE)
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
            if 0 < a < len(text) and any(mask[a - 1] and mask[a] for mask in marked(text)[:2]):
                return True
        elif closed(text, a, b, owner):
            return True
    return False


def owner_quote(text: str, a: int, b: int) -> bool:
    """Строка [a, b) — цитата «> …», и владелец назван в ней или не дальше 300 знаков перед всей цитатой."""
    if not text[a:b].lstrip().startswith(">"):
        return False
    top = a
    while top:
        up = text.rfind("\n", 0, top - 1) + 1
        if not text[up:top].lstrip().startswith(">"):
            break
        top = up
    return bool(OWNER.search(text[max(0, top - 300):b]))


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
                if rid in skip or not isinstance(body, str) or not words.any.search(body):
                    continue
                for x, why in places(body, words, owner):
                    if why:
                        if untouched is not None:
                            untouched[table, why] += 1
                        continue
                    left, right = window(body, x.start(), x.end(), WIDE)
                    place = found.setdefault(key_of(body, x),
                                             dict(w=int(x.lastgroup[1:]), m=x.group(), l=left, r=right, at=[]))
                    place["at"].append((table, column, rid, x.start()))
    return found
