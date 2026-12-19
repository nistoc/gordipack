# -*- coding: utf-8 -*-
"""Порождает ../GordiWall/TextTables.cs: таблицы правил текста Python, которых нет в .NET.

ЗАЧЕМ. Прежний скрипт owner-word.py режет и делит строки по правилам Python: str.strip() и str.split()
работают по множеству str.isspace(), str.lower() и str.upper() дают полные (многознаковые) результаты,
а \\d и int() принимают любые десятичные цифры Unicode. В .NET множества другие и версия Unicode другая,
поэтому таблицы снимаются С САМОГО Python: перебор всех знаков Unicode.

Что в таблицах:
  SpaceRanges  - отрезки знаков, у которых str.isspace() истинно (они же \\s у re для строк);
  DigitStarts  - начала десятков десятичных цифр: знак начала + k даёт цифру k (проверено перебором);
  LowerKeys/LowerValues - где str.lower() меняет знак (без U+03A3: у неё результат зависит от соседей; он считается правилом конечной сигмы);
  UpperKeys/UpperValues - где str.upper() меняет знак (контекста у upper нет).
  WordRanges - отрезки знаков, на которые отвечает re.fullmatch(r'\\w', знак) (граница слова \\b у re считается по ним); суррогаты не пробуются.
  PrintableRanges - отрезки знаков, у которых str.isprintable() истинно: по этому признаку repr() строки печатает знак
    вне ASCII как есть, а прочие — последовательностью \\x.., \\u.... или \\U........ (тело feed-write печатает список
    тегов так же, как print() списка у прежнего broadcast.py). Перебор всех знаков, суррогаты входят (у них ложно).
  CaseIgnorableRanges, CasedRanges - множества для правила конечной сигмы у str.lower(): снимаются ПРОБАМИ lower() по каждому
    знаку (а не догадкой по unicodedata) и проверяются обратной подстановкой на четырёх пробах (см. sigma_sets).
    Правило Python: Σ -> «ς», если перед ней (мимо Case_Ignorable) стоит Cased и после неё (мимо Case_Ignorable) Cased нет; иначе «σ».
Запуск: python gen-text-tables.py  (вывод детерминирован: порядок по коду знака).
"""
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'GordiWall', 'TextTables.cs')
SIGMA = 0x3A3


def lit(s):
    """Строка как литерал C# из длинных эскейпов: нет зависимости от кодировки исходника."""
    return '"' + ''.join(chr(92) + 'U%08X' % ord(c) for c in s) + '"'


def ranges(codes):
    out = []
    for cp in codes:
        if out and out[-1][1] + 1 == cp:
            out[-1][1] = cp
        else:
            out.append([cp, cp])
    return out


def case_rows(method):
    rows = []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF or cp == SIGMA:
            continue
        ch = chr(cp)
        mapped = getattr(ch, method)()
        if mapped != ch:
            rows.append((cp, mapped))
    return rows


def sigma_sets():
    """Case_Ignorable и Cased (без Case_Ignorable) — по пробам lower() для каждого знака, кроме суррогатов."""
    ignorable, cased = [], []
    probes = {}
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        c = chr(cp)
        before_a = ('A' + c + 'Σ').lower()[-1]     # перед Σ стоит «A», затем c
        before_c = (c + 'Σ').lower()[-1]           # перед Σ стоит c
        after = ('AΣ' + c).lower()[1]              # после Σ идёт c (перед ней «A»)
        ign = before_a == 'ς' and before_c == 'σ'
        cas = before_c == 'ς'
        # прямая проба «после» обязана сойтись с выводом «перед»: σ <=> c это Cased без Case_Ignorable
        if (after == 'σ') != cas:
            sys.exit(f'пробы «до» и «после» расходятся на U+{cp:04X}')
        if ign:
            ignorable.append(cp)
        elif cas:
            cased.append(cp)
        probes[cp] = (ign, cas)
    # обратная подстановка: правило по собранным множествам обязано дать те же ответы на четырёх пробах по всем знакам
    ign_set, cas_set = set(ignorable), set(cased)

    def final(prev, nxt):
        p = None
        for ch in reversed(prev):
            if ord(ch) not in ign_set:
                p = ch
                break
        if p is None or ord(p) not in cas_set:
            return False
        for ch in nxt:
            if ord(ch) not in ign_set:
                return ord(ch) not in cas_set
        return True

    for cp in probes:
        c = chr(cp)
        for text, prev, nxt, where in (('AΣ' + c, 'A', c, 1), ('AΣ' + c + 'A', 'A', c + 'A', 1),
                                       (c + 'Σ', c, '', -1), ('A' + c + 'Σ', 'A' + c, '', -1)):
            # «ς» стоит либо на втором месте (после «A»), либо последним знаком
            want = text.lower()[where]
            got = 'ς' if final(prev, nxt) else 'σ'
            if want != got:
                sys.exit(f'обратная подстановка не сошлась: U+{cp:04X}, проба {text!r}')
    return ignorable, cased


def emit_ranges(lines, name, comment, codes):
    pairs = ranges(codes)
    lines += [f'    // {comment}', f'    public static readonly int[] {name} =', '    [']
    for i in range(0, len(pairs), 6):
        lines.append('        ' + ', '.join('0x%X, 0x%X' % (a, b) for a, b in pairs[i:i + 6]) + ',')
    lines += ['    ];', '']


def emit_case(lines, name, rows):
    lines += [f'    // Код знака по возрастанию — по нему идёт двоичный поиск', f'    public static readonly int[] {name}Keys =', '    [']
    for i in range(0, len(rows), 8):
        lines.append('        ' + ', '.join('0x%X' % cp for cp, _ in rows[i:i + 8]) + ',')
    lines += ['    ];', '', f'    // Результат для знака с тем же номером в {name}Keys', f'    public static readonly string[] {name}Values =', '    [']
    for _, mapped in rows:
        lines.append(f'        {lit(mapped)},')
    lines += ['    ];', '']


def main():
    spaces = [cp for cp in range(0x110000) if chr(cp).isspace()]
    decimals = [cp for cp in range(0x110000) if chr(cp).isdecimal()]
    starts = [cp for cp in decimals if unicodedata.decimal(chr(cp)) == 0]
    # Каждый десяток обязан идти подряд со значениями 0..9 — иначе таблица начал врёт
    for cp in starts:
        for k in range(10):
            if not chr(cp + k).isdecimal() or unicodedata.decimal(chr(cp + k)) != k:
                sys.exit(f'десяток цифр с начала U+{cp:04X} не подряд — таблица начал неприменима')
    if len(decimals) != 10 * len(starts):
        sys.exit('есть десятичные цифры вне десятков 0..9 — таблица начал неприменима')
    # \w у re: проба по каждому знаку самим re (а не догадкой по isalnum), суррогаты пропущены
    word_re = re.compile(r'\w')
    words = [cp for cp in range(0x110000) if not 0xD800 <= cp <= 0xDFFF and word_re.fullmatch(chr(cp))]
    lower = case_rows('lower')
    upper = case_rows('upper')
    ignorable, cased = sigma_sets()
    printable = [cp for cp in range(0x110000) if chr(cp).isprintable()]
    py = '%d.%d.%d' % sys.version_info[:3]
    lines = [
        '// Собрано генератором tools/gen-text-tables.py, руками не править.',
        f'// Python {py} · Unicode {unicodedata.unidata_version} · пробельных {len(spaces)} · начал десятков цифр {len(starts)}'
        f' · lower {len(lower)} · upper {len(upper)} · Case_Ignorable {len(ignorable)} · Cased {len(cased)} · слов(\\w) {len(words)}'
        f' · печатаемых {len(printable)}',
        'namespace GordiWall;',
        '',
        'internal static class TextTables',
        '{',
        f'    public const string PythonVersion = "{py}";',
        f'    public const string UnicodeVersion = "{unicodedata.unidata_version}";',
        '',
        '    // Отрезки знаков, у которых str.isspace() истинно: пары (первый, последний)',
        '    public static readonly int[] SpaceRanges =',
        '    [',
    ]
    pairs = ranges(spaces)
    for i in range(0, len(pairs), 6):
        lines.append('        ' + ', '.join('0x%X, 0x%X' % (a, b) for a, b in pairs[i:i + 6]) + ',')
    lines += ['    ];', '', '    // Первый знак каждого десятка десятичных цифр (значение 0); следующие девять — значения 1..9',
              '    public static readonly int[] DigitStarts =', '    [']
    for i in range(0, len(starts), 8):
        lines.append('        ' + ', '.join('0x%X' % cp for cp in starts[i:i + 8]) + ',')
    lines += ['    ];', '']
    emit_ranges(lines, 'CaseIgnorableRanges', 'Знаки Case_Ignorable (по пробам lower): пары (первый, последний)', ignorable)
    emit_ranges(lines, 'CasedRanges', 'Знаки Cased, не Case_Ignorable (по пробам lower): пары (первый, последний)', cased)
    emit_ranges(lines, 'WordRanges', 'Знаки, на которые отвечает re.fullmatch(r"\\w", знак): пары (первый, последний)', words)
    emit_ranges(lines, 'PrintableRanges', 'Знаки, у которых str.isprintable() истинно (по ним repr() печатает знак как есть): '
                'пары (первый, последний)', printable)
    emit_case(lines, 'Lower', lower)
    emit_case(lines, 'Upper', upper)
    lines += ['}', '']
    data = '\n'.join(lines).encode('utf-8')
    with open(OUT, 'wb') as fh:
        fh.write(data)
    print(f'{os.path.normpath(OUT)}: Case_Ignorable {len(ignorable)}, Cased {len(cased)}, слов {len(words)}, пробельных {len(spaces)}, десятков цифр {len(starts)}, lower {len(lower)}, '
          f'upper {len(upper)}, печатаемых {len(printable)}, Python {py}, Unicode {unicodedata.unidata_version}')


if __name__ == '__main__':
    main()
