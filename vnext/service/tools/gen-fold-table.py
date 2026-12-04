# -*- coding: utf-8 -*-
"""Порождает ../GordiWall/FoldTable.cs — полную таблицу str.casefold() Python.

ЗАЧЕМ. Прежний скрипт owner-word.py сворачивает регистр средствами Python (casefold),
а в службе на C# своей полной свёртки нет: ToLowerInvariant не знает «ß» -> «ss», «ſ» -> «s»
и прочих многознаковых случаев. Чтобы ответ совпадал знак в знак, таблица снимается С САМОГО
Python: перебор всех знаков Unicode, запись тех, где casefold что-то меняет.
Запуск: C:/Python314/python.exe gen-fold-table.py  (вывод детерминирован: порядок по коду знака).
"""
import io
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'GordiWall', 'FoldTable.cs')


def lit(s):
    """Строка как литерал C# из длинных эскейпов: нет зависимости от кодировки исходника."""
    return '"' + ''.join(chr(92) + 'U%08X' % ord(c) for c in s) + '"'


def main():
    rows = []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        folded = ch.casefold()
        if folded != ch:
            rows.append((cp, folded))
    py = '%d.%d.%d' % sys.version_info[:3]
    lines = [
        '// Собрано генератором tools/gen-fold-table.py, руками не править.',
        f'// Python {py} · Unicode {unicodedata.unidata_version} · знаков, где casefold меняет знак: {len(rows)}',
        'namespace GordiWall;',
        '',
        'internal static class FoldTable',
        '{',
        f'    public const string PythonVersion = "{py}";',
        f'    public const string UnicodeVersion = "{unicodedata.unidata_version}";',
        f'    public const int Count = {len(rows)};',
        '',
        '    // Код знака по возрастанию — по нему идёт двоичный поиск',
        '    public static readonly int[] Keys =',
        '    [',
    ]
    for i in range(0, len(rows), 8):
        lines.append('        ' + ', '.join('0x%X' % cp for cp, _ in rows[i:i + 8]) + ',')
    lines += ['    ];', '', '    // Свёрнутая запись знака с тем же номером в Keys', '    public static readonly string[] Values =', '    [']
    for cp, f in rows:
        lines.append(f'        {lit(f)},')
    lines += ['    ];', '}', '']
    data = '\n'.join(lines).encode('utf-8')
    with open(OUT, 'wb') as fh:
        fh.write(data)
    print(f'{os.path.normpath(OUT)}: знаков {len(rows)}, Python {py}, Unicode {unicodedata.unidata_version}')


if __name__ == '__main__':
    main()
