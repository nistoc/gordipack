# -*- coding: utf-8 -*-
"""
mezo_stand.py — временные рабочие каталоги проверок: убрать при успехе, СОХРАНИТЬ при провале.

ЗАЧЕМ. Проверки контура создают временный каталог (копия базы, копия скриптов) и не
убирают его никогда. За неделю 18–24.08.2026 так накопилось 3929 каталогов и 34,77 ГБ,
в них 4717 копий рабочей базы координации — во временном каталоге, куда, кроме владельца
машины, имеют доступ ещё три учётных субъекта. Уборка не сломалась: её не писали.

ЧТО ДАЁТ ЭТОТ ПОМОЩНИК. Прогон прошёл — каталоги удаляются молча (одна строка отчёта).
Прогон провалился — каталоги ОСТАЮТСЯ, и их пути ПЕЧАТАЮТСЯ. Без печати путей
«сохраняем для осмотра» было бы обещанием: найти нужный каталог среди тысяч нельзя.

ИСХОД НЕ ОБЪЯВЛЕН = ПРОВАЛ. Если скрипт умер до вызова finish() — упал с ошибкой, вышел
через raise SystemExit, был прерван — каталоги СОХРАНЯЮТСЯ. Направление выбрано намеренно:
лишний каталог стоит двадцать мегабайт, потерянная обстановка упавшей проверки стоит
повторного прогона вслепую.

КАК ПРИМЕНИТЬ (три правки в файле проверки):
    import mezo_stand                                   # 1. рядом с import mezo_paths

    root = mezo_stand.new("bite-r15a-")                 # 2. вместо
                                                        #    Path(tempfile.mkdtemp(prefix="bite-r15a-"))

    sys.exit(mezo_stand.finish(main()))                 # 3. вместо sys.exit(main())

ЗАПУСК ИНСТРУМЕНТОВ СТЕНДА — только со средой стенда (записка #5096):
    subprocess.run([...], env=mezo_stand.stand_env(root))
Без неё инструмент стенда унаследует MEZO_CONTAINER вызывающего и может писать в чужой контур.

СОХРАНИТЬ ВСЁ, ДАЖЕ ПРИ УСПЕХЕ — переменная окружения MEZO_KEEP_STANDS=1. Нужна, когда
разбираешь зелёный прогон и хочешь посмотреть, на чём он был зелёным.

ХРАНИТСЯ ТОЛЬКО ПОСЛЕДНИЙ ПРОВАЛ ПРИЁМКИ (карточка #657, пункт (3); слово владельца «Б1»
02.10.2026 23:47 UTC, чат OPSSRE; план и два дополнения — комментарии карточки, согласованы
с PROTO записками #5422 и #5437). Замер 24.09: стендов старше суток 4 132, 117 ГБ — каждый
провальный прогон оставлял свои, срока у них не было. Теперь:
  · сохраняя стенд, помощник кладёт В НЕГО метку .mezo_stand_kept: полный путь скрипта ·
    его аргументы · корень MEZO_SCRIPTS_ROOT · вид исхода · путь самого стенда · час UTC ·
    час с долями секунды · номер процесса. Пишется только на выходе — прогону, который
    судит содержимое своего стенда, она не мешает, а идущий прогон метки ещё не имеет;
  · сохраняя стенды, помощник убирает стенды ПРЕЖНЕГО прогона ТОГО ЖЕ вызова — только с
    его меткой. Тот же вызов = тот же полный путь скрипта + те же аргументы + тот же корень
    MEZO_SCRIPTS_ROOT: «--break», другой --helper или bite-all с другим --target — это другой
    вызов, и настоящий провал чистого прогона им не стирается (возврат PROTO, записка #5452,
    П1). Аргумент, который есть путь к существующему файлу или каталогу, сравнивается полным
    путём: относительный --helper из другого каталога — другой файл. Рабочий каталог в ключ
    НЕ входит (второй возврат, записка #5459): роли зовут приёмки из разных мест. Имя файла
    ключом не служит: тот же bite-x.py из пакета у соседнего контура — чужой;
  · ВЛОЖЕННЫЕ ВЫЗОВЫ (второй возврат PROTO, записка #5459): приёмка зовёт живой инструмент,
    который сам заводит стенд, и передаёт ему путь СВОЕГО стенда — у каждого такого запуска
    свой ключ, и его провалы копились бы без счёта (замер PROTO 03.10: 38 стендов, 2,14 ГБ
    за минуту общего прогона). Поэтому первый стенд прогона объявляется дочерним процессам
    переменными MEZO_STAND_HOME и MEZO_STAND_HOME_TEMP, и их стенды ложатся ВНУТРЬ него:
    прошедший вызывающий уносит их вместе со своим, провалившийся сохраняет для осмотра.
    Если вызывающий нарочно дал дочернему другую временную папку (TMP/TEMP), его слово
    главнее — стенд ляжет туда. Цена: приёмка, сверяющая ВСЁ дерево своего стенда до и после
    вызова инструмента, увидит вложенный стенд как различие;
  · провал убирает только прежний ПРОВАЛ; отказ мерить (код 2) и падение убирают только
    прежние отказы и падения — отказ доказывает меньше провала и не вправе стирать его (П2);
  · убираются только метки, поставленные РАНЬШЕ начала этого прогона: из двух параллельных
    прогонов хранится тот, что кончил последним, лишь если он и начал позже (П3);
  · каталог БЕЗ метки этой уборкой не трогается: так выглядит прогон, идущий прямо сейчас, и всё,
    накопленное до этой правки (его убирает срок хранения — ниже — или janitor-stands.py); метка,
    указывающая на другой каталог (копия стенда рядом), — тоже; ссылка (junction) — тоже;
    занятый каталог (пробное переименование не прошло) не трогается вовсе, а не по частям;
    строка об уборке печатается ДО списка сохранённых и только когда есть что назвать;
  · стенды, оставленные по MEZO_KEEP_STANDS, не убираются и сами никого не убирают;
  · успех прежний провал НЕ убирает (успешный прогон не доказывает, что сохранённый провал
    больше не нужен), а называет: «стенды прежних неудачных прогонов этого вызова сохранены: N»;
  · код 2 (приёмка отказалась мерить) хранится, но называется своими словами — «прогон
    отказался мерить»;
  · прогон нарочной поломки, чьё ожидание ПОДТВЕРДИЛОСЬ (код 1), — не провал для уборки:
    приёмка зовёт expected_break(), и стенд убирается как при успехе. Код выхода приёмки не
    меняется. При любом другом коде объявление не действует.
ДОДЕЛКА ПО ТРЕТЬЕЙ ПРИЁМКЕ PROTO (её семь мелочей, комментарий карточки 03.10 03:56 UTC):
  · счёт убранных стоит в самой строке «СОХРАНЕНЫ», отдельной строки нет: она вытесняла итог
    приёмки из короткого хвоста вывода, который показывает bite-all;
  · слитный аргумент «--имя=путь» сводится к полному пути так же, как отдельный;
  · дом проверяется перед КАЖДЫМ стендом: если вызывающий оборвался и его стенд убран, прогон
    дальше живёт как верхний — стенды ложатся во временную папку, а первый из них становится
    домом его дочерним. Без этого второй new() падал FileNotFoundError;
  · стенд, отданный release() без new(), домом для вложенных НЕ становится: дочерние такого
    прогона кладут стенды на верхний уровень временной папки;
  · вложенный прогон, сохраняя стенды, говорит, что они лежат ВНУТРИ стенда вызывающего и
    прошедший вызывающий унесёт их вместе со своим. MEZO_KEEP_STANDS=1 у одного дочернего
    этого не отменяет — сохранить всё можно только переменной у вызывающего;
  · метки редакции 16c525f (с полем cwd) убираются как свои: поле cwd не сверяется — тот же
    вызов из другого каталога и есть тот же вызов.
СРОК ХРАНЕНИЯ — В КОРЗИНУ (этап Э6, карточка #680; слово владельца 2026-10-12 17:18:27 UTC, чат COORD,
дословно «2»: в Корзину, автоматически, не чаще раза в час). Замер 12.10: стендов старше 48 ч — 290, 4,97 ГиБ;
сохранённый провал копии пакета из черновой папки не убирался никогда — его ключ «тот же вызов» больше не
повторяется. Теперь:
  · верхний прогон (не вложенный: дома нет) при первом new() переносит в Корзину стенды верхнего уровня
    временной папки СТАРШЕ срока. Срок — MEZO_STAND_MAX_AGE_H в часах, по умолчанию 48; 0 — выключено.
    Не чаще раза в час на временную папку: отметка .mezo_stand_sweep в её корне ставится ДО обхода,
    иначе общий прогон приёмок обходил бы %TEMP% на каждой из них;
  · с меткой — любое начало имени (метка доказывает, что каталог наш), и вид исхода любой, в том числе
    MEZO_KEEP_STANDS: «сохранить всё» нужно для осмотра, 48 ч на это хватает. Возраст — по полю at_ts
    метки (не число — не трогается) И по дате изменения каталога (внутри работают — не трогается);
    метка на чужой каталог (stand) — не трогается;
  · без метки — только известные начала имён: они вычитываются из исходников проверок, как у
    janitor-stands.py (список один, здесь; janitor берёт его отсюда). Чужое во временной папке похоже
    на стенд только началом имени — неизвестное начало не берётся никогда;
  · остаток прерванной уборки «<имя>.removing-<номер>» — по известному началу, отдельным числом;
  · ссылка (junction), занятый каталог (пробное переименование не прошло), общий корень gordi,
    стенды этого прогона — не трогаются; внутрь стендов уборка не спускается;
  · Корзина не должна вытеснять чужое: стенд переносится, только если он вместе с уже лежащим в Корзине
    помещается в её предел (иначе Windows молча удалила бы навсегда старое содержимое Корзины или сам
    стенд). Не помещается — «Корзина мала, не тронуто». Настроек Корзины тома нет, Корзина выключена
    или система не Windows — только показ;
  · строка уборки — одна и только когда есть что назвать: сколько перенесено и сколько ГБ, остатки,
    занятые, «Корзина мала», не перенесённые (Корзина отказала — каталогу возвращается прежнее имя);
  · перенесённым засчитывается только каталог, который ПОЯВИЛСЯ в Корзине: в ней есть новая запись $I
    с его прежним путём (карточка #831: Windows стирала насовсем каталог с путём от 260 знаков внутри,
    вызов возвращал 0, и помощник считал каталог перенесённым). До переноса — отказ, каталог не тронут,
    если внутри есть путь от 260 знаков UTF-16 или дерево не читается. После переноса записи нет —
    строка «УДАЛЕНО МИМО КОРЗИНЫ», записи не прочитать — «приход не проверен»; в обоих случаях перенос
    остальных каталогов этим помощником останавливается.
  Место освобождается, когда Корзина чистит себя сама: копии базы лежат в ней до её очистки (цена,
  названная владельцу). Приёмка подставляет вместо Корзины каталог: MEZO_STAND_TEST_BIN и его
  вместимость MEZO_STAND_TEST_BIN_MB — живая Корзина в приёмке не используется.
⚖️ Границы: кандидатов на уборку ищу среди каталогов с теми же началами имён, что у стендов
этого прогона (полный обход %TEMP% — около 2 с на 21 тыс. каталогов, замер 02.10). Начало
имени, которым этот прогон не пользовался, не смотрится — его стенды остаются до
janitor-stands.py. Инструмент, запущенный С КОПИИ на стенде, каждый раз имеет новый путь —
его прогоны между собой не связываются. Обе стороны безопасные: лишний каталог.
УБРАТЬ СЕЙЧАС И СКАЗАТЬ, ЕСЛИ НЕ ВЫШЛО (карточка #817). Приёмки, у которых уборка уже написана в finally,
звали shutil.rmtree(path, ignore_errors=True). На Windows открытая база и файлы «только чтение» (так git
кладёт .git/objects) удаление срывают, а отказ глушился: каталог оставался, и об этом не говорил никто
(замер STUD 20.11: остаток у 5 приёмок из 33, у одной — копия базы в 152 МБ на каждый прогон). Теперь:
  · remove_tree(path) убирает каталог сразу, при любом исходе прогона (у release() решение другое: оно
    ждёт исхода и провал сохраняет). Перед удалением сборка мусора закрывает брошенные соединения,
    «только чтение» снимается, удаление повторяется несколько раз. Убрал — ни строки, возвращает True.
    Не убрал — ОДНА строка в вывод: путь, сколько файлов и байт осталось, первая причина отказа;
    возвращает False. Исключений не бросает и вердикт приёмки не меняет: приёмка судит свой предмет,
    а не уборку;
  · temp_dir(prefix) — то же для блока with, вместо TemporaryDirectory с глушением отказов уборки.
  Строка одна, а не три: общий прогон показывает короткий хвост вывода приёмки, и длинное
  предупреждение вытеснило бы из него итог.
ПРИЗНАКИ «НУЖЕН» — общий код для уборки стендов и черновых папок (раздел в конце файла). Правило:
стенд и подпапка черновой папки роли живут, пока нужны; ненужное роль убирает сама, без слова
владельца, в Корзину. «Нужен» = верен хоть один признак: ① им пользуются сейчас (правка внутри за
последний час, жив процесс из метки стенда) · ② он назван путём в открытой карточке, её комментарии
или в записке за последние 7 суток · ③ хозяин объявил срок строкой «держу до <дата UTC>: <зачем>» в
карточке, записке (для черновых папок — ещё и в памяти роли), и срок не истёк. Здесь только признаки:
needed_signs() отвечает причинами словами, решение об уборке принимает вызывающий. Поведение уборки
этого помощника (срок хранения, прежний провал) признаки пока НЕ меняют. Уборка без слова владельца —
только в контуре, чей свод несёт оба правила этого порядка: rules_allow_cleanup() читает таблицу rules
(True — действуют, False — каких нет, None — прочитать не удалось: это не «правил нет»).
"""
import ast
import atexit
import contextlib
import datetime as dt
import gc
import io
import json
import math
import os
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
import tokenize
from pathlib import Path

__all__ = ["new", "release", "finish", "keep_reason", "copy_tool", "neighbours_of", "stand_env",
           "snapshot_db", "empty_db", "strip_wall_guard", "arm_wall_guard", "seed_roles", "traces", "tail_traces", "tails_found", "marks_found", "ask_traces", "traces_verdict",
           "base_unreadable", "first_traces",
           "traces_words", "exit_code3", "traces_counter_cases", "crlf_twin", "expected_break",
           "known_prefixes", "prefixes_from_sources", "tool_dirs", "stand_size", "max_age_hours",
           "accepted_with_skips", "remove_tree", "temp_dir",
           "SignsUnreadable", "reference_texts", "hold_texts", "path_spellings", "named_in", "sign_in_use",
           "sign_live_run", "sign_named", "sign_hold", "hold_until", "needed_signs", "rules_allow_cleanup",
           "CLEANUP_RULE_KEYS"]

_stands: list[Path] = []
_prefixes: set[str] = set()           # начала имён, которыми этот прогон заводил стенды
_verdict: bool | None = None          # None — исход не объявлен, считаем провалом
_exit_code: int | None = None         # код, объявленный finish(): различает отказ (2) и провал
_expected_break = False               # приёмка объявила: ожидание нарочной поломки подтвердилось
_accepted_with_skips = False          # приёмка объявила: вердикт «принята», часть случаев не проверена
_ALWAYS_KEEP = os.environ.get("MEZO_KEEP_STANDS", "").strip().lower() in ("1", "yes", "true", "да")
KEPT_MARKER = ".mezo_stand_kept"      # имя метки внутри сохранённого стенда (с точкой — служебное)
_KIND_KEEP_ENV = "keep_env"           # вид исхода в метке: сохранено по MEZO_KEEP_STANDS
_KIND_GROUPS = {"failed": "failed", "refused": "other", "undeclared": "other"}  # кто кого вправе убрать
_MKDTEMP_SUFFIX = 8                   # tempfile.mkdtemp дописывает к началу имени 8 случайных знаков
_RUN_STARTED = time.time()            # час начала прогона: убираются только метки, поставленные раньше
_HOME_ENV = "MEZO_STAND_HOME"         # стенд вызывающего: внутри него ложатся стенды вложенных вызовов
_HOME_TEMP_ENV = "MEZO_STAND_HOME_TEMP"  # временная папка вызывающего: вложение — только при той же
_home: str | None = None              # унаследованный стенд вызывающего (None — этот прогон верхний)
_home_resolved = False
_home_offered = False
MAX_AGE_ENV = "MEZO_STAND_MAX_AGE_H"  # срок хранения стенда в часах; 0 — уборка по сроку выключена
DEFAULT_MAX_AGE_H = 48.0
SWEEP_STAMP = ".mezo_stand_sweep"     # отметка последней уборки по сроку — в корне временной папки
SWEEP_EVERY_S = 3600                  # не чаще раза в час на временную папку
TEST_BIN_ENV = "MEZO_STAND_TEST_BIN"  # приёмка: каталог вместо Корзины Windows
TEST_BIN_MB_ENV = "MEZO_STAND_TEST_BIN_MB"  # приёмка: вместимость такого каталога в МБ (нет — без предела)
_REMOVING = ".removing-"              # остаток прерванной уборки: <имя>.removing-<номер процесса>
_swept = False                        # уборка по сроку в этом прогоне уже решена (была или не нужна)
_REMOVE_ATTEMPTS = 4                  # попыток удаления: открытый файл Windows освобождает не мгновенно
_REMOVE_PAUSE_S = 0.15                # пауза между попытками

# Начала имён стендов вычитываются из исходников проверок — список один на механизм: отсюда его
# берут и уборка по сроку, и janitor-stands.py (решение В2 плана Э6, записка #5832).
# Два способа завести каталог — tempfile.mkdtemp с указанием prefix и mezo_stand.new.
# Строка в кавычках берётся целиком; у f-строки — начало до первой подстановки:
# prefix=f"bite-birth-{x}-" даёт «bite-birth-». Так заводят каталоги восемь мест в семи
# файлах контура, и прежняя редакция их не видела (замер PROTO 2026-10-10 08:58 UTC).
PREFIX_RE = re.compile(
    r'(?:mkdtemp\s*\(\s*prefix\s*=|mezo_stand\.new\s*\(\s*)'
    r'(?:[fF]["\']([^"\'{]+)|["\']([^"\']+)["\'])')
# Короче — подходит к чужим каталогам (начало «g» снесло бы gordi и всё на «g»)
MIN_PREFIX_LEN = 4
# Имена каталогов в корне временной папки, которые уборка не берёт ни при каком начале
RESERVED_NAMES = {"gordi"}


def _resolve_home() -> None:
    """Один раз, перед первым стендом: запущен ли этот прогон изнутри прогона с mezo_stand.

    Не при загрузке: tempfile.gettempdir() запоминает папку при первом вызове, а приёмка
    вправе поменять TMP после import mezo_stand и до первого стенда.
    """
    global _home, _home_resolved
    if _home_resolved:
        return
    _home_resolved = True
    home = os.environ.get(_HOME_ENV, "")
    home_temp = os.environ.get(_HOME_TEMP_ENV, "")
    # есть ли дом на диске, проверяет _drop_vanished_home() перед каждым стендом: дом исчезает
    # и посреди прогона, а вторая проверка того же здесь позволила бы поломке одной прятаться
    # за другой
    if not home or not home_temp:
        return
    if _real(home_temp) != _real(tempfile.gettempdir()):
        return            # вызывающий нарочно дал другую временную папку — его слово главнее
    _home = home


def _offer_home(p: Path) -> None:
    """Первый собственный стенд верхнего прогона становится домом для стендов дочерних процессов."""
    global _home_offered
    if _home is not None or _home_offered:
        return
    _home_offered = True
    os.environ[_HOME_ENV] = str(p)
    os.environ[_HOME_TEMP_ENV] = tempfile.gettempdir()


def _drop_vanished_home() -> None:
    """Дом исчез (вызывающий оборвался, его стенд убран) — дальше этот прогон живёт как верхний.

    Проверяется перед КАЖДЫМ стендом, а не один раз: дом исчезает и посреди прогона, и тогда
    mkdtemp(dir=дом) падал бы FileNotFoundError (мелочь третьей приёмки PROTO; в 16c525f
    вложения не было, и этот путь не падал).
    """
    global _home
    if _home is not None and not os.path.isdir(_home):
        _home = None


def new(prefix: str) -> Path:
    """Создать временный рабочий каталог. Дальше он убирается сам — по исходу прогона."""
    _resolve_home()
    _drop_vanished_home()
    _sweep_aged_once()
    p = Path(tempfile.mkdtemp(prefix=prefix, dir=_home))
    _stands.append(p)
    _prefixes.add(prefix)
    _offer_home(p)
    return p


def release(path) -> None:
    """Заменяет `shutil.rmtree(path, ignore_errors=True)` в блоке finally.

    Не удаляет каталог прямо сейчас, а откладывает решение до исхода прогона: при
    успехе он будет убран, при провале — сохранён и напечатан. Нужен там, где уборка
    УЖЕ написана и стои́т в finally: такая уборка честно убирает и при провале тоже,
    то есть уносит обстановку, ради осмотра которой её и сохраняли бы.
    """
    p = Path(path)
    if p not in _stands:
        _stands.append(p)
    # Начало имени здесь не передано — выводим его так, как его строит tempfile.mkdtemp
    # (начало + 8 случайных знаков). Вывод неверен — кандидатов просто не найдётся:
    # уборка дополнительно требует метку того же скрипта, лишнего она не тронет.
    if len(p.name) > _MKDTEMP_SUFFIX:
        _prefixes.add(p.name[:-_MKDTEMP_SUFFIX])


def _say(line: str) -> None:
    """Напечатать строку и не упасть на выводе, который не знает её знаков."""
    try:
        print(line, flush=True)
    except Exception:                                     # noqa: BLE001
        try:
            print(line.encode("ascii", "backslashreplace").decode("ascii"), flush=True)
        except Exception:                                 # noqa: BLE001
            pass


def _left_in(p: Path) -> tuple[int, int]:
    """Что осталось в каталоге: (файлов, байт). За ссылки и соединения каталогов не ходит."""
    files = size = 0
    for top, dirs, names in os.walk(p, onerror=lambda _e: None):
        dirs[:] = [x for x in dirs if not _is_link_path(os.path.join(top, x))]
        for name in names:
            files += 1
            try:
                size += os.lstat(os.path.join(top, name)).st_size
            except OSError:
                pass
    return files, size


def _rmtree_noting(p: Path, refusals: list) -> None:
    """Удалить дерево, снимая «только чтение»; каждый отказ дописать в refusals и идти дальше."""

    def retry(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except FileNotFoundError:
            pass                                          # уже убрано кем-то другим — это не отказ
        except Exception as exc:                          # noqa: BLE001 — отказ записан, удаление идёт дальше
            refusals.append(exc)

    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=retry)
    else:
        shutil.rmtree(p, onerror=retry)


def remove_tree(path) -> bool:
    """Убрать временный каталог СЕЙЧАС; не вышло — сказать об этом одной строкой в выводе.

    Заменяет `shutil.rmtree(path, ignore_errors=True)` там, где каталог убирается при любом исходе
    прогона (карточка #817). True — каталога больше нет (или не было). False — что-то осталось, и это
    названо: путь, сколько файлов и байт, первая причина отказа.
    Исключений не бросает и вердикт приёмки не меняет. Ссылку и соединение каталогов не трогает:
    за ними чужое.
    """
    p = Path(path)
    try:
        if not os.path.lexists(p):
            return True
        if _is_link_path(str(p)):
            _say(f"⚠️ ВРЕМЕННЫЙ КАТАЛОГ НЕ УБРАН: {p} · это ссылка или соединение каталогов — "
                 f"за неё уборка не ходит")
            return False
        refusals: list = []
        for attempt in range(_REMOVE_ATTEMPTS):
            # соединение с базой, брошенное без close(), держит файл до сборки мусора
            gc.collect()
            refusals.clear()
            _rmtree_noting(p, refusals)
            if not os.path.lexists(p):
                break
            if attempt + 1 < _REMOVE_ATTEMPTS:
                time.sleep(_REMOVE_PAUSE_S)
        if not os.path.lexists(p):
            return True
        files, size = _left_in(p)
        why = (f"{type(refusals[0]).__name__}: {refusals[0]}" if refusals
               else "система причину не назвала")
        _say(f"⚠️ ВРЕМЕННЫЙ КАТАЛОГ НЕ УБРАН: {p} · осталось файлов: {files}, байт: {size} · "
             f"первая причина: {why}")
        return False
    except Exception as exc:                              # noqa: BLE001 — уборка не вправе уронить приёмку
        _say(f"⚠️ ВРЕМЕННЫЙ КАТАЛОГ НЕ УБРАН: {p} · уборка споткнулась сама: "
             f"{type(exc).__name__}: {exc}")
        return False


@contextlib.contextmanager
def temp_dir(prefix: str):
    """Временный каталог на время блока with; на выходе убирается через remove_tree().

    Вместо TemporaryDirectory с глушением отказов уборки: не убрался — строка в выводе. В перечень
    стендов прогона не входит: его судьбу решает блок, а не исход прогона. Отдаёт путь строкой.
    """
    made = tempfile.mkdtemp(prefix=prefix)
    try:
        yield made
    finally:
        remove_tree(made)


def stand_env(container, **extra) -> dict:
    """Среда для запуска инструментов НА СТЕНДЕ: MEZO_CONTAINER — сам стенд, остальное — как у вызывающего.

    ЗАЧЕМ (замер OPSSRE 13.09, записка #5093; решение PROTO, записка #5096). Инструменты
    ищут «живой» контур СНАЧАЛА по переменной MEZO_CONTAINER и лишь потом — по своему
    расположению. Приёмка, запускающая инструменты стенда без своей среды, отдаёт им среду
    вызывающего: у кого MEZO_CONTAINER указывает на другой контур, у того update-tools.py
    стенда пишет в ЧУЖУЮ базу, а guard-all.py судит смесь двух контуров.
    Направление закрепляет ЗАПУСКАЮЩИЙ, а не mezo_paths: среду ставят нарочно, чтобы
    направить инструменты на песочницу, и отнимать это у среды нельзя.

    extra — переменные поверх (например, PYTHONIOENCODING="utf-8").

    ⚖️ НОМЕР ЧАТА (CLAUDE_CODE_SESSION_ID) СТЕНДУ НЕ ПЕРЕДАЁТСЯ — карточка #466, пункт ①.
    По нему read-messages.py и save-phoenix.py узнают НОВЫЙ чат роли и возвращают отметку
    прочитанного к снимку памяти. Номер вызывающего на стенде сделал бы приёмку зависимой от
    того, ИЗ КАКОГО чата её гонят: из незаписанного чата соседние приёмки получали бы возврат,
    которого не ждут (так в первом круге той карточки провалились две). Кому номер нужен,
    тот ставит его явно — через extra или поверх результата.

    ⚖️ ТЕКУЩАЯ СЕССИЯ И КОПИЯ ПРИЛОЖЕНИЯ (CLAUDE_CODE_HOST_SESSION_ID, CLAUDE_CODE_EXECPATH) —
    тоже не передаются, карточка #833. По ним mezo_sessions.py находит СВОЁ хранилище сессий и
    сверяет контрольное слово. Унаследованные, они повели бы инструменты стенда в НАСТОЯЩЕЕ
    хранилище приложения, а подложное объявили бы чужим — итог приёмки зависел бы от того,
    из какого чата её гонят. Кому они нужны, тот ставит их явно через extra.
    """
    env = dict(os.environ, MEZO_CONTAINER=str(container))
    env.pop("CLAUDE_CODE_SESSION_ID", None)
    env.pop("CLAUDE_CODE_HOST_SESSION_ID", None)
    env.pop("CLAUDE_CODE_EXECPATH", None)
    env.update(extra)
    return env


def neighbours_of(tool) -> list[Path]:
    """Файлы-соседи, без которых инструмент не запустится, — ТРАНЗИТИВНО.

    Сосед — это модуль, подключаемый по голому имени, файл которого лежит в ТОМ ЖЕ
    каталоге, что и сам инструмент. Стандартная библиотека и установленные пакеты
    соседями не считаются: они едут вместе с языком, а не с каталогом.

    Обход транзитивный намеренно: у нас `read-messages.py` тянет `backlog_view.py`,
    а тот — `backlog.py`, а тот ещё четверых. Обход на один шаг привёз бы первого
    и оставил падение на втором — то есть починил бы вид, а не беду.
    """
    tool = Path(tool)
    folder = tool.parent
    siblings = {p.stem: p for p in folder.glob("*.py")}
    found: dict[str, Path] = {}
    queue = [tool]
    seen = {tool.stem}
    while queue:
        source = queue.pop()
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue          # нечитаемое или неразбираемое молча пропускаем: это не наша беда
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots = [node.module.split(".")[0]]
            else:
                continue
            for root in roots:
                if root in siblings and root not in seen:
                    seen.add(root)
                    found[root] = siblings[root]
                    queue.append(siblings[root])
    return [found[k] for k in sorted(found)]


def copy_tool(tool, dest) -> Path:
    """Скопировать инструмент на стенд ВМЕСТЕ с его соседями. Вернуть путь копии.

    ⚡ ЗАЧЕМ ЭТО ЕСТЬ (карточка #572, находка @COORD внутри приёмки карточки #571):
    инструмент, вынесенный на стенд ОДНИМ файлом, падает словами «нет такого модуля» —
    и это сообщение одинаково звучит и когда пакета языка вправду нет, и когда сосед
    просто не поехал вместе с копией. Разбирать его должен был человек.
    📏 Замер 2026-09-05: поодиночке не работают 43 инструмента из 60 в .mezosync/scripts
    и 155 из 188 в vnext-tools ⇒ копирование одного файла ломает инструмент ЧАЩЕ, чем нет.

    ⚖️ ЧЕГО ЭТА ФУНКЦИЯ НЕ ДЕЛАЕТ: она не чинит уже написанные приёмки, которые копируют
    файл своей рукой, — их 62. Там отказ остаётся прежним. Функция закрывает дорогу
    НОВЫМ стендам и даёт старым дешёвый способ перейти: одна строка вместо одной.
    """
    tool = Path(tool)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    copied = dest / tool.name
    shutil.copy2(tool, copied)
    neighbours = neighbours_of(tool)
    for neighbour in neighbours:
        target = dest / neighbour.name
        if not target.exists():
            shutil.copy2(neighbour, target)
    # СЛУЖБА (шаг 7б). Инструменту, которому нужна служба (рядом едет mezo_wall.py), на стенде нужен и адрес службы:
    # без файла wall-origin.txt клиент искал бы её от стенда и не нашёл. Адрес берётся от ИСХОДНОГО места
    # инструмента. Службы там нет — файла не пишем и не падаем: клиент сам откажет кодом 69 с причиной.
    wall_source = next((n for n in neighbours if n.stem == "mezo_wall"), None)
    if wall_source is not None:
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("mezo_wall_for_stand", wall_source)
            wall = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = wall
            spec.loader.exec_module(wall)
            wall.write_origin(dest, wall.locate(tool))
        except Exception:                 # noqa: BLE001 — любой отказ поиска службы: стенд остаётся без адреса
            pass
    return copied


class BrokenServiceRefused(Exception):
    """Нарочную поломку службы построить не удалось: нечего было ломать или сборка не вышла.
    Текст адресован человеку; приёмка называет такой случай «не запустилась», а не «поймана» и не «прошла»."""


def build_broken_service(tool, edits, workdir, log=None) -> Path:
    """Собрать службу с нарочной поломкой и вернуть путь к её исполняемому файлу.

    ЗАЧЕМ (Э4, карточка 806). Тело инструментов переехало в службу на C#, а скрипт-клиент стал тонким: ломать
    правкой текста скрипта больше нечего. Поломка делается в КОПИИ исходников службы: файлы, входящие в отпечаток
    (GordiWall/*.cs, *.csproj, *.manifest), копируются в workdir, в копии правится якорь, копия собирается тем же
    способом, что и сама служба
    (mezo_wall._build_from_sources). Исходники в дереве и готовая сборка не трогаются.

    tool — путь к испытуемому инструменту: от него ищется дерево пакета с исходниками (иначе — от этого файла).
    edits — список (имя файла в GordiWall, якорь, замена); якорь обязан встретиться в файле РОВНО ОДИН раз
    (концы строк не различаются). Нет файла, якоря или сборка не вышла — BrokenServiceRefused с причиной.
    workdir — каталог внутри стенда: он уходит вместе со стендом."""
    wall = _wall_module()
    if wall is None:
        raise BrokenServiceRefused("рядом с mezo_stand.py нет mezo_wall.py — службу собрать нечем")
    service = None
    for start in (Path(tool).resolve().parent, Path(__file__).resolve().parent):
        service = wall.tree_service_dir(start)
        if service is not None:
            break
    if service is None:
        raise BrokenServiceRefused("исходников службы (vnext/service/GordiWall) от испытуемого инструмента не видно")
    try:
        sources = wall._sources(service)
    except wall.WallError as e:
        raise BrokenServiceRefused(str(e)) from e
    copy_root = Path(workdir) / "service"
    copy_dir = copy_root / "GordiWall"
    copy_dir.mkdir(parents=True)
    for path in sources:
        shutil.copyfile(path, copy_dir / path.name)
    for name, anchor, replacement in edits:
        target = copy_dir / name
        if not target.is_file():
            raise BrokenServiceRefused(f"в исходниках службы нет файла {name} — ломать нечего")
        text = target.read_bytes().decode("utf-8").replace("\r\n", "\n")
        found = text.count(anchor)
        if found != 1:
            raise BrokenServiceRefused(f"якорь в {name} найден {found} раз (нужен ровно один) — поломка не построена: "
                                       f"{anchor.strip().splitlines()[0][:110]}")
        target.write_bytes(text.replace(anchor, replacement).encode("utf-8"))
    out_dir = Path(workdir) / "build"
    out_dir.mkdir()
    try:
        wall._build_from_sources(copy_root, None, out_dir, log or (lambda _line: None))
    except wall.WallError as e:
        raise BrokenServiceRefused(f"сборка поломанной копии не удалась: {e}") from e
    return out_dir / wall.EXE_NAME


def point_client_to(client_dir, exe) -> None:
    """Подставить клиенту из client_dir именно эту сборку службы (wall-origin.txt рядом с клиентом) и убедиться,
    что поиск клиента её и находит. Не вышло — BrokenServiceRefused."""
    wall = _wall_module()
    if wall is None:
        raise BrokenServiceRefused("рядом с mezo_stand.py нет mezo_wall.py — подставить службу нечем")
    try:
        wall.write_origin(client_dir, exe)
        wall.client_sees(client_dir, exe)
    except wall.WallError as e:
        raise BrokenServiceRefused(f"подставить поломанную службу клиенту не удалось: {e}") from e


def _refuse_source(func: str, src, dst, why: str) -> None:
    """Отказ «источник копии не читается» — словами об ИСТОЧНИКЕ и кодом 2. Возврата из неё нет.

    ЗАЧЕМ (карточка #804, находка STUD при повторной приёмке). Ошибку чтения источника snapshot_db()
    печатала как беду ЦЕЛИ («цель существует, но не открывается как база») и советовала убрать копию
    во временной папке, когда не читалась база контура; empty_db() на том же падала трассировкой.
    Оба выхода шли кодом 1, и общий прогон приёмок читал их как «сломано».
    Источник не читается — копию снять не с чего, мерить не на чем. Это отказ мерить, а не провал:
    код 2, тот же, что у mezo_paths.live_db_for_check(), когда базы нет вовсе.
    """
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {func}: ИСТОЧНИК не открывается как база SQLite: {src}")
    print(f"     {why}")
    print(f"     Копия не снята, цель не тронута: {dst}")
    print("     Искать и чинить надо источник, а не копию. Это ОТКАЗ мерить, а не провал: код 2.")
    raise SystemExit(finish(2))


def _open_source(func: str, src: Path, dst: Path) -> sqlite3.Connection:
    """Открыть источник копии СТРОГО НА ЧТЕНИЕ и убедиться, что он отвечает как база.

    Библиотека открывает файл лениво: «не база» всплывает только на первом запросе, а у snapshot_db()
    первым запросом было само копирование — и его отказ неотличим от отказа цели. Поэтому источник
    спрашивается ОТДЕЛЬНО и ДО того, как открыта цель: перечень его объектов. Не открылся или не
    ответил — отказ об источнике (_refuse_source); цель при этом не создаётся и не открывается.
    """
    conn = None
    try:
        conn = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True)
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error as e:
        if conn is not None:
            conn.close()
        _refuse_source(func, src, dst, f"{type(e).__name__}: {e}")
    return conn


# ───────────── отказ записи мимо службы на копиях и стендах (шаг 8б) ─────────────
#
# Живая база несёт триггеры отказа записи в rules и owner_words (mezo_wall, приставка GUARD_PREFIX). Подставную базу
# делают, чтобы сеять в неё прямым SQL, — триггеры защищают живую базу, а не её данные, поэтому копия по умолчанию
# идёт БЕЗ них (об этом одна строка на процесс). strip_wall_guard / arm_wall_guard работают ТОЛЬКО на стендах этого
# модуля: не «на живой базе нельзя», а «можно только на стенде» — база соседа или копия другого контура живой не опознаётся.

_GUARD_PREFIX_FALLBACK = "gordi_wall_guard_"       # если рядом нет mezo_wall.py (выпуск без отказа записи)
_wall_guard_said = False                           # строка о снятых триггерах уже сказана в этом процессе
_wall_module_cache = []                            # [модуль] после первой загрузки: файл исполняется один раз на процесс


def _wall_module():
    """mezo_wall.py из каталога этого файла (двойник лежит рядом) или None, если его нет.

    Файл исполняется ОДИН раз на процесс: копии базы делают десятками за прогон, а повторное исполнение модуля
    на каждую копию ничего не добавляет. Отсутствие файла не запоминается — его могут положить позже."""
    if _wall_module_cache:
        return _wall_module_cache[0]
    import importlib.util
    path = Path(__file__).resolve().parent / "mezo_wall.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("mezo_wall_of_stand", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    _wall_module_cache.append(mod)
    return mod


def _guard_prefix() -> str:
    wall = _wall_module()
    return getattr(wall, "GUARD_PREFIX", _GUARD_PREFIX_FALLBACK) if wall is not None else _GUARD_PREFIX_FALLBACK


def _say_wall_guard_stripped(count: int, what: str) -> None:
    """Одна строка на процесс: с копии снято count триггеров отказа записи мимо службы."""
    global _wall_guard_said
    if _wall_guard_said or count <= 0:
        return
    _wall_guard_said = True
    _say(f"ℹ️ {what}: триггеров отказа записи мимо службы снято {count} (приставка {_guard_prefix()}): подставную базу "
         f"делают, чтобы сеять в неё прямым SQL, а триггеры защищают живую базу; оставить их — keep_wall_guard=True")


def _drop_guard_triggers_in(conn) -> int:
    """Снять триггеры с приставкой отказа; сколько снято."""
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name GLOB ?",
                                        (_guard_prefix() + "*",)).fetchall()]
    for name in names:
        conn.execute(f"DROP TRIGGER IF EXISTS {_q(name)}")
    conn.commit()
    return len(names)


def _is_stand_path(path) -> bool:
    """Лежит ли путь внутри стенда ЭТОГО модуля: каталога, заведённого new() / принятого release(), либо дома,
    унаследованного от вызывающего прогона. Тот же перечень, по которому модуль убирает свои каталоги."""
    _resolve_home()
    target = _real(path)
    roots = [Path(s) for s in _stands] + ([Path(_home)] if _home else [])
    for root in roots:
        base = _real(root)
        if target == base or target.startswith(base.rstrip(os.sep) + os.sep):
            return True
    return False


def _require_stand(func: str, db) -> Path:
    db = Path(db)
    if not _is_stand_path(db):
        raise SystemExit(f"ERR: {func}: база {db} лежит не на стенде mezo_stand: снимать и ставить отказ записи мимо "
                         f"службы можно ТОЛЬКО на стенде (каталог, заведённый mezo_stand.new или принятый release); "
                         f"база не тронута")
    if not db.is_file():
        raise SystemExit(f"ERR: {func}: нет файла базы {db}")
    return db


def strip_wall_guard(db) -> int:
    """Снять триггеры отказа записи мимо службы с базы СТЕНДА (только на стенде mezo_stand — иначе отказ, база не
    тронута). Возвращает число снятых; об этом одна строка на процесс."""
    db = _require_stand("strip_wall_guard", db)
    conn = sqlite3.connect(str(db))
    try:
        count = _drop_guard_triggers_in(conn)
    finally:
        conn.close()
    _say_wall_guard_stripped(count, f"на базе стенда {db.name}")
    return count


def arm_wall_guard(db) -> None:
    """Поставить отказ записи мимо службы на базу СТЕНДА (только на стенде mezo_stand). Условий шага включения
    (служба цела, клиенты тонкие) не проверяет: служба и клиенты на стенде тут не судятся. Ставит шесть триггеров
    по тексту mezo_wall.guard_expected() одной транзакцией. Вызывать ПОСЛЕ посева: с триггерами прямая запись отказывает."""
    db = _require_stand("arm_wall_guard", db)
    wall = _wall_module()
    if wall is None or not hasattr(wall, "enable_guard"):
        raise SystemExit(f"ERR: arm_wall_guard: рядом с {Path(__file__).name} нет mezo_wall.py с отказом записи; "
                         f"база не тронута")
    conn = sqlite3.connect(str(db))
    try:
        wall.enable_guard(conn)
    finally:
        conn.close()


def snapshot_db(src, dst, keep_wall_guard=False) -> Path:
    """Согласованная копия БД РЕЗЕРВНЫМ КОПИРОВАНИЕМ библиотеки sqlite3, не копированием файла.

    ЗАЧЕМ (карточка #505, два живых случая). Живая база работает в режиме WAL: свежие
    записи лежат в mezosync.db-wal РЯДОМ с основным файлом, а копирование ОДНОГО
    основного файла (shutil.copy/copy2/copyfile) даёт РВАНЫЙ снимок — то, что ещё не
    перенесено из журнала в основной файл, в копию не попадает. Копия при этом НЕ
    отказывает и не портится: она открывается, отвечает на запросы и молча отдаёт
    СТАРОЕ состояние — признаков неисправности нет ни одного.
        · 30.08 (карточка #493 → заведена #505): bite-phoenix-truncation-named.py,
          скопированный сразу после чужой записи в живую базу, дал 5 из 7 — красные
          случаи выглядели как «работа не сделана»; тот же прогон БЕЗ единой правки
          через 6 минут дал 7 из 7.
        · 13.09 (второй живой случай, усилитель критерия): снятие объявления о правке
          на write-message.py осталось в -wal при держащем читателе; копия ОДНОГО
          основного файла видела released_at=None, bite-duplicate-note.py — 🔴 4 провала
          из 5 случаев; после сброса журнала на ТОЙ ЖЕ базе — 5 из 5 без единой правки кода.
    Проверка, построенная на такой копии, красна по ПОСТОРОННЕЙ причине, и её красное
    неотличимо от настоящей находки — дороже пропуска: пропуск теряет одну находку,
    ложное красное учит не верить проверке целиком.

    ПОЧЕМУ НЕ КОПИРОВАНИЕ ФАЙЛА: sqlite3 Connection.backup() снимает согласованный
    снимок ПОД СВОЕЙ БЛОКИРОВКОЙ ЧТЕНИЯ и сам переносит хвост журнала в цель — штатный
    способ самой библиотеки, а не обходной трюк; тот же приём уже стоит в
    sandbox-bootstrap.py (снятие песочницы из живой базы) — здесь он ОДНО общее место
    для приёмок, а не изобретение нового.

    src открывается СТРОГО НА ЧТЕНИЕ (`file:...?mode=ro`, URI) — функция никогда не
    пишет в источник, даже если он живой.

    ⚖️ ПРАВКА ПО ВОЗВРАТУ PROTO (возврат по карточке #505, ошибка была в самой
    заявке п.2 — «если цель уже есть — отказ»): цель, КОТОРАЯ УЖЕ БАЗА SQLITE, теперь
    получает снимок ПОВЕРХ СЕБЯ, а не отказ. `sqlite3.connect(dst)` открывает
    существующий файл (вместе с его СОБСТВЕННЫМ журналом, если он есть — библиотека
    разбирается с ним сама при открытии, руками -wal/-shm рядом с целью не трогаем);
    backup() заменяет содержимое ЦЕЛИКОМ и СОГЛАСОВАННО, тем же приёмом, что и для
    новой цели. Это ровно то, что раньше давал `shutil.copy` (перезапись), но БЕЗ его
    беды — старое содержимое цели (и её собственный незаписанный хвост, если был)
    после снимка не остаётся, там ровно состояние источника.
    ⛔ ОТКАЗ ОСТАЁТСЯ — но ТОЛЬКО когда существующая цель НЕ база SQLite (текстовый
    файл, чужой формат, повреждённый файл): исключение библиотеки при попытке снять
    снимок перехватывается и называется словами вместе с путём; ЭТОТ файл при отказе
    не трогается — снимать поверх мусора нельзя, а угадывать, что с ним делать, не
    дело этой функции.

    ЧЕГО ФУНКЦИЯ НЕ ДЕЛАЕТ: не создаёт родительские каталоги цели (это забота
    вызывающего — обычно уже сделано mezo_stand.new()); не копирует файлы -wal/-shm
    КАК ФАЙЛЫ — backup() переносит их содержимое ВНУТРЬ целевого основного файла;
    не проверяет заранее, база ли цель, — просто пробует снять снимок и честно
    называет причину, если не вышло.

    ⚖️ ИСТОЧНИК — ОТДЕЛЬНЫЙ ОТКАЗ (карточка #804, находка STUD): источник спрашивается до того,
    как открыта цель (_open_source). Не открылся или не ответил как база — отказ называет ИСТОЧНИК
    и выходит кодом 2 («мерить не на чем»), цель не создаётся. До правки это печаталось отказом
    о цели с советом убрать копию, хотя не читалась база контура.
    """
    src = Path(src)
    dst = Path(dst)
    src_conn = _open_source("snapshot_db", src, dst)
    dst_conn = sqlite3.connect(str(dst))
    try:
        try:
            with dst_conn:
                src_conn.backup(dst_conn)
        except sqlite3.DatabaseError as e:
            raise SystemExit(
                f"ERR: snapshot_db: цель существует, но не открывается как база SQLite: {dst}\n"
                f"     {e}\n"
                f"     Файл НЕ ТРОНУТ. Если он не нужен — убери его сам и повтори.\n"
                f"     Источник перед этим открылся и ответил как база: {src}"
            )
        # шаг 8б: триггеры отказа записи мимо службы — защита живой базы, а не её данные; копия идёт без них
        # (источник не меняется: он открыт только на чтение, снимаем с КОПИИ)
        if not keep_wall_guard:
            _say_wall_guard_stripped(_drop_guard_triggers_in(dst_conn), f"snapshot_db → {dst.name}")
    finally:
        src_conn.close()
        dst_conn.close()
    return dst


# внешнее содержимое таблицы полнотекстового поиска: content='имя' (content='' — без содержимого)
_FTS_CONTENT_RE = re.compile(r"\bcontent\s*=\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)


def _q(name: str) -> str:
    """Имя таблицы или столбца в двойных кавычках — для текста запроса."""
    return '"' + str(name).replace('"', '""') + '"'


def empty_db(src, dst, keep=(), keep_wall_guard=False) -> Path:
    """Подставная база: СХЕМА базы src без её строк — кроме таблиц из keep и журнала шагов схемы.

    ЗАЧЕМ (этап Э6, карточка #680; план atlas.archs/.mezosync/goal-gordi-core/e6/plan-proto.md, §3).
    Приёмки ядра брали копию живой базы (snapshot_db) и судили инструмент на ЖИВЫХ строках
    контура. Проба 17–18.10 по 61 приёмке ядра: на копии без строк тот же итог у 48 (вставка пробы
    по-настоящему дошла до 25 из них — поправки (355) и (356) в плане), а остальные падают или —
    хуже — проходят, судя меньше случаев (13 → 12, 9 → 7). Итог приёмки
    зависел от ленты, памяти и карточек именно этого контура: одна версия пакета давала бы у
    трёх контуров разные итоги. Копия живой базы к тому же весит ≈96 МБ на стенд.

    ЧТО ДЕЛАЕТ.
      · CREATE-тексты берутся из sqlite_master базы src, открытой СТРОГО НА ЧТЕНИЕ: схема — та,
        которой живёт ЭТОТ контур, а не файл схемы пакета (у потребителя его может не быть).
        Служебные таблицы sqlite_* и внутренние таблицы полнотекстового поиска (в PRAGMA
        table_list — shadow) не пишутся: их создаёт сама библиотека;
      · строки копируются только у обычных таблиц из keep и ВСЕГДА у schema_migrations: журнал
        шагов — не данные контура, а запись о том, какие шаги есть в этой схеме. Без него
        контур с полной схемой выглядел бы контуром без единого шага. У скопированной таблицы
        счётчик AUTOINCREMENT — как в src;
      · индексы, виды и триггеры создаются ПОСЛЕ строк — копирование триггеров не запускает;
        таблицу полнотекстового поиска, чьё внешнее содержимое скопировано, перестраивает
        'rebuild' (иначе поиск по копии пуст при полной таблице);
      · размер страницы, user_version, application_id и режим журнала — как у src;
      · цель пишется тем же приёмом, что у snapshot_db (backup): существующая база SQLite
        заменяется целиком; не база — отказ, файл не тронут.

    ⛔ keep с именем, которого в src нет как ОБЫЧНОЙ таблицы (опечатка, вид, виртуальная
    таблица), — отказ с именем: молча пустая таблица читалась бы как «строк нет», а не
    как «не то имя».
    ⚖️ Чего не делает: не сажает строки за приёмку (роли — seed_roles(), остальное — её код);
    не проверяет, хватит ли приёмке пустой базы, — это показывает её прогон.
    ⚖️ Источник не открылся или не ответил как база — отказ об ИСТОЧНИКЕ кодом 2, как у
    snapshot_db() (карточка #804): до правки здесь была трассировка библиотеки с кодом 1.
    """
    src = Path(src)
    dst = Path(dst)
    keep = tuple(dict.fromkeys(str(t) for t in keep))
    src_conn = _open_source("empty_db", src, dst)
    mem = sqlite3.connect(":memory:")
    dst_conn = None
    try:
        kinds = {row[1]: row[2] for row in src_conn.execute("PRAGMA main.table_list")}
        plain = {n for n, t in kinds.items() if t == "table" and not n.startswith("sqlite_")}
        wrong = [t for t in keep if t not in plain]
        if wrong:
            raise SystemExit(
                f"ERR: empty_db: в keep не обычные таблицы базы {src}: {', '.join(wrong)}\n"
                f"     строки копируются только у обычных таблиц; цель НЕ создана.")
        pragmas = {p: src_conn.execute(f"PRAGMA {p}").fetchone()[0]
                   for p in ("page_size", "user_version", "application_id", "journal_mode")}
        mem.execute(f"PRAGMA page_size = {int(pragmas['page_size'])}")
        later = []
        guard_prefix, guard_skipped = _guard_prefix(), 0
        for typ, name, sql in src_conn.execute(
                "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid"):
            if name.startswith("sqlite_") or kinds.get(name) == "shadow":
                continue
            # шаг 8б: триггеры отказа записи мимо службы на подставную базу не переносятся (keep_wall_guard=True — переносятся)
            if typ == "trigger" and name.startswith(guard_prefix) and not keep_wall_guard:
                guard_skipped += 1
                continue
            if typ == "table":            # и виртуальная: её внутренние таблицы создаст библиотека
                mem.execute(sql)
            else:
                later.append(sql)
        copied = list(dict.fromkeys(
            (["schema_migrations"] if "schema_migrations" in plain else []) + list(keep)))
        for table in copied:
            cols = [r[1] for r in src_conn.execute(f"PRAGMA table_xinfo({_q(table)})") if r[6] == 0]
            names = ", ".join(_q(c) for c in cols)
            marks = ", ".join("?" * len(cols))
            mem.executemany(f"INSERT INTO {_q(table)} ({names}) VALUES ({marks})",
                            src_conn.execute(f"SELECT {names} FROM {_q(table)}"))
        # счётчик AUTOINCREMENT скопированной таблицы — как в src: иначе новый номер строки
        # повторил бы номер удалённой, чего в живой базе не бывает
        if "sqlite_sequence" in kinds:
            for table, seq in src_conn.execute("SELECT name, seq FROM sqlite_sequence").fetchall():
                if table in copied:
                    mem.execute("DELETE FROM sqlite_sequence WHERE name = ?", (table,))
                    mem.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (table, seq))
        for sql in later:
            mem.execute(sql)
        for name, typ in kinds.items():
            if typ != "virtual":
                continue
            sql = src_conn.execute("SELECT sql FROM sqlite_master WHERE name = ?",
                                   (name,)).fetchone()[0] or ""
            m = _FTS_CONTENT_RE.search(sql)
            if "fts5" in sql.lower() and m and m.group(1) in copied:
                mem.execute(f"INSERT INTO {_q(name)}({_q(name)}) VALUES ('rebuild')")
        mem.execute(f"PRAGMA user_version = {int(pragmas['user_version'])}")
        mem.execute(f"PRAGMA application_id = {int(pragmas['application_id'])}")
        mem.commit()
        _say_wall_guard_stripped(guard_skipped, f"empty_db → {dst.name}")
        dst_conn = sqlite3.connect(str(dst))
        try:
            with dst_conn:
                mem.backup(dst_conn)
        except sqlite3.DatabaseError as e:
            raise SystemExit(
                f"ERR: empty_db: цель существует, но не открывается как база SQLite: {dst}\n"
                f"     {e}\n"
                f"     Файл НЕ ТРОНУТ. Если он не нужен — убери его сам и повтори.\n"
                f"     Источник перед этим открылся и ответил как база: {src}"
            )
        mode = str(pragmas["journal_mode"]).lower()
        if mode in ("wal", "delete", "truncate", "persist"):   # memory и off у файла не ставим
            dst_conn.execute(f"PRAGMA journal_mode = {mode}").fetchone()
    finally:
        src_conn.close()
        mem.close()
        if dst_conn is not None:
            dst_conn.close()
    return dst


def seed_roles(db, names) -> list[str]:
    """Посадить роли на подставную базу: реестр ролей (roles) и отметка прочитанного с нуля.

    Та же посадка, что у сборки свежего контура (scripts/init-group.py, шаг 5): роль живая и
    в составе. Нужна приёмкам на empty_db(): без строки в реестре write-message.py не знает
    адресата, без отметки прочитанного read-messages.py отвечает «роли нет». До Э6 приёмки
    брали роли из копии живой базы — то есть из состава ЭТОГО контура.
    ⛔ Имя не в верхнем регистре или длиной не 2–16 знаков — отказ: в базе на это стоит
    CHECK, а INSERT OR IGNORE пропустил бы такую строку МОЛЧА. По той же причине после
    посадки роли пересчитываются. Уже посаженная роль не дублируется.
    Вернуть список посаженных имён.
    """
    names = list(dict.fromkeys(str(n) for n in names))
    bad = [n for n in names if n != n.upper() or not 2 <= len(n) <= 16]
    if bad:
        raise SystemExit(f"ERR: seed_roles: имя роли — верхний регистр, 2–16 знаков: {', '.join(bad)}")
    if not names:
        return names
    conn = sqlite3.connect(str(db))
    try:
        with conn:
            for role in names:
                conn.execute(
                    "INSERT OR IGNORE INTO roles (role, lifecycle, lifecycle_at, lifecycle_by, "
                    "lifecycle_reason, in_roster) VALUES (?, 'alive', datetime('now'), "
                    "'mezo_stand.seed_roles', 'посажена приёмкой на подставной базе', 1)", (role,))
                conn.execute("INSERT OR IGNORE INTO read_cursors (reader_role, last_read_id) "
                             "VALUES (?, 0)", (role,))
        marks = ", ".join("?" * len(names))
        in_roles = {r[0] for r in conn.execute(
            f"SELECT role FROM roles WHERE role IN ({marks})", names)}
        in_reads = {r[0] for r in conn.execute(
            f"SELECT reader_role FROM read_cursors WHERE reader_role IN ({marks})", names)}
    finally:
        conn.close()
    lost = [n for n in names if n not in in_roles or n not in in_reads]
    if lost:
        raise SystemExit(f"ERR: seed_roles: роли не легли в базу {db}: {', '.join(lost)}")
    return names


def traces(db, marks) -> dict:
    """Сколько строк базы несут СВОИ СЛЕДЫ приёмки: значение столбца, РАВНОЕ одной из меток.

    ЗАЧЕМ (карточка #483; проба Э6 18.10, plan-proto.md §2-бис). Случай «живая база прогоном
    не изменилась» сличал размер и время правки файла живой базы до и после — и проваливался
    от ЛЮБОЙ записи за время прогона: за 41 с её сменили две чужие роли (подтверждение чтения
    ленты, сохранение памяти), сама приёмка не писала. Чужую запись приёмка запретить не может;
    судить можно своё — роли ZZ*, пулы, метки, которые она сажает на стенд. Попали они в живую
    базу — инструмент писал не туда.
    КАК: база открыта СТРОГО НА ЧТЕНИЕ; обходятся все столбцы всех обычных таблиц; совпадение —
    точное (значение = метка), не подстрока: в записках о приёмках имена ZZ-ролей стоят в
    тексте, и подстрока находила бы их всегда. Вернуть {«таблица.столбец»: число строк} —
    только где число не ноль.
    Звать до и после прогона: следов не должно ПРИБАВИТЬСЯ (прежние — чужая история).
    ⚖️ Граница: запись без единой метки (инструмент написал в живую базу строку без своих
    имён) этим не ловится; ловится запись хотя бы с одной меткой в любом столбце.
    """
    marks = list(dict.fromkeys(str(m) for m in marks))
    found: dict[str, int] = {}
    if not marks:
        return found
    conn = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        inlist = ", ".join("?" * len(marks))
        for row in conn.execute("PRAGMA main.table_list").fetchall():
            name, typ = row[1], row[2]
            if typ != "table" or name.startswith("sqlite_"):
                continue
            for col in conn.execute(f"PRAGMA table_xinfo({_q(name)})").fetchall():
                if col[6] != 0:
                    continue
                n = conn.execute(f"SELECT count(*) FROM {_q(name)} WHERE {_q(col[1])} IN ({inlist})",
                                 marks).fetchone()[0]
                if n:
                    found[f"{name}.{col[1]}"] = n
    finally:
        conn.close()
    return found


_TAIL_TRIM = " \t\r\n"


def tail_traces(db, tails) -> dict:
    """Сколько строк базы несут СВОЙ СЛЕД В КОНЦЕ значения: текст столбца кончается одной из строк tails.

    ЗАЧЕМ (карточка #804). traces() берёт точное совпадение и не видит след, который приёмка может
    оставить только внутри большого значения: она сохраняет память НАСТОЯЩЕЙ роли, и своё у такой
    записи — лишь пробная строка в конце тела. Пробелы и переводы строк в конце значения в счёт не
    идут: сохранение вправе их добавить или снять. База открыта СТРОГО НА ЧТЕНИЕ; обходятся все
    столбцы всех обычных таблиц. Вернуть {«таблица.столбец»: число строк} — только где число не ноль.
    """
    tails = [t for t in dict.fromkeys(str(t).rstrip(_TAIL_TRIM) for t in tails) if t]
    found: dict[str, int] = {}
    if not tails:
        return found
    conn = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        params = [x for t in tails for x in (_TAIL_TRIM, -len(t), t)]
        for row in conn.execute("PRAGMA main.table_list").fetchall():
            name, typ = row[1], row[2]
            if typ != "table" or name.startswith("sqlite_"):
                continue
            for col in conn.execute(f"PRAGMA table_xinfo({_q(name)})").fetchall():
                if col[6] != 0:
                    continue
                c = _q(col[1])
                ends = " OR ".join(f"substr(rtrim({c}, ?), ?) = ?" for _ in tails)
                n = conn.execute(f"SELECT count(*) FROM {_q(name)} WHERE typeof({c}) = 'text' AND ({ends})",
                                 params).fetchone()[0]
                if n:
                    found[f"{name}.{col[1]}"] = n
    finally:
        conn.close()
    return found


def tails_found(db, tails) -> set:
    """Какие из окончаний встречаются в базе хотя бы в одном столбце — пара к marks_found()."""
    return {t for t in dict.fromkeys(str(t) for t in tails) if tail_traces(db, [t])}


def _own_traces(db, marks, tails) -> dict:
    """Свои следы одним словарём: точное совпадение (traces) и окончание значения (tail_traces)."""
    found = traces(db, marks)
    for key, n in tail_traces(db, tails).items():
        found[key] = found.get(key, 0) + n
    return found


def marks_found(db, marks) -> set:
    """Какие из меток встречаются в базе хотя бы в одном столбце — точное совпадение, один проход.

    Нужна, чтобы вопрос о своих следах не ослеп молча: метка, которую приёмка перестала сеять
    (переименовали пробную роль, сменили заголовок подсадки), в живой базе не найдётся никогда, и суд
    «следов нет» будет проходить при любой утечке. База открывается СТРОГО НА ЧТЕНИЕ.
    """
    marks = list(dict.fromkeys(str(m) for m in marks))
    seen: set = set()
    if not marks:
        return seen
    conn = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        inlist = ", ".join("?" * len(marks))
        for row in conn.execute("PRAGMA main.table_list").fetchall():
            name, typ = row[1], row[2]
            if typ != "table" or name.startswith("sqlite_"):
                continue
            for col in conn.execute(f"PRAGMA table_xinfo({_q(name)})").fetchall():
                if col[6] != 0:
                    continue
                seen.update(str(r[0]) for r in conn.execute(
                    f"SELECT DISTINCT {_q(col[1])} FROM {_q(name)} WHERE {_q(col[1])} IN ({inlist})", marks))
    finally:
        conn.close()
    return seen


def ask_traces(db, marks, need, tails=()) -> tuple:
    """Спросить базу о своих следах так, чтобы её молчание не читалось как чистота (карточка #804).

    Вернуть (словарь traces(), "") либо (None, причина). need — таблицы, в которые приёмка сеет свои
    пробные имена: нет хотя бы одной — вопрос о следах задать не на чем (пустой или чужой файл
    ответил бы «следов нет» на что угодно), и это третий исход, а не первый. Пустой need — отказ:
    без него пустой файл неотличим от чистой базы.
    tails — следы, которые приёмка оставляет только в КОНЦЕ значения (tail_traces): пробная строка
    в конце тела памяти настоящей роли. Считаются в тот же словарь, что и точные совпадения.
    База открывается СТРОГО НА ЧТЕНИЕ. Не открылась или не ответила — (None, причина).
    """
    need = tuple(dict.fromkeys(str(t) for t in need))
    if not need:
        raise SystemExit("ERR: ask_traces: назови таблицы, в которые приёмка сеет пробные имена (need): "
                         "без них пустой файл неотличим от чистой базы")
    try:
        conn = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
        try:
            have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        lacking = [t for t in need if t not in have]
        if lacking:
            return None, "в базе нет таблиц: " + ", ".join(lacking)
        return _own_traces(db, marks, tails), ""
    except (sqlite3.Error, OSError) as e:
        return None, f"{type(e).__name__}: {e}"[:120]


def base_unreadable(db) -> str:
    """Почему база не читается ВОВСЕ — либо пустая строка (читается).

    Читается: открылась строго на чтение и назвала хотя бы один свой объект. Причина словами —
    когда файла нет, файл не база SQLite, либо в нём нет ни одного объекта: пустой файл (0 байт)
    библиотека открывает как базу без таблиц, такой оставляет подключение к несуществующему пути.
    ⚖️ Есть ли в базе таблицы, нужные приёмке, здесь НЕ спрашивается — это вопрос ask_traces().
    """
    db = Path(db)
    try:
        if not db.is_file():
            return "файла нет"
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            objects = conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as e:
        return f"{type(e).__name__}: {e}"[:160]
    return "" if objects else "в файле нет ни одной таблицы: он пуст либо это база без схемы"


def first_traces(db, marks, need, tails=()) -> tuple:
    """Первый вопрос о своих следах — ДО стенда и до любого другого чтения базы контура (карточка #804).

    ЗАЧЕМ (находка STUD при повторной приёмке). Третий исход «НЕ ПРОВЕРЕНО» наступал, только когда
    база переставала отвечать на ВТОРОМ вопросе о следах. Не ответила на первый — приёмка шла дальше,
    к снятию копии или к своему чтению базы, и выходила кодом 1: отказом помощника о копии либо
    трассировкой библиотеки. Общий прогон приёмок читал это как «сломано», а не как «отказ мерить».
    ЧТО ДЕЛАЕТ. База читается — ответ тот же, что у ask_traces(): (словарь, "") либо (None, причина),
    и приёмка идёт дальше. Не читается вовсе (base_unreadable: файла нет · файл не база · в файле
    нет ни одной таблицы) — стенд снять не с чего и судить нечем: строка «НЕ ПРОВЕРЕНО» с причиной
    и путём базы, код выхода 2. Возврата в этом случае нет.
    ⚖️ Граница: база читается, но в ней нет таблиц из need, — НЕ этот случай. Тогда отвечает
    ask_traces(), и что делать дальше, решает приёмка: у части из них на это свой отказ.
    Звать ПЕРВЫМ обращением приёмки к базе контура и до mezo_stand.new(): при коде 2 стенд
    сохраняется, а пустой стенд разбирать незачем.
    """
    why = base_unreadable(db)
    if why:
        print(f"⏳ НЕ ПРОВЕРЕНО: база контура недоступна с начала прогона ({why})")
        print(f"   база: {db}")
        print("   стенд снять не с чего, ни один случай не судился; прогон выходит кодом 2, "
              "а не «прошёл» и не «провален»")
        raise SystemExit(finish(2))
    return ask_traces(db, marks, need, tails)


def traces_verdict(before, after) -> tuple:
    """Суд «база прогоном не тронута» по ПРИБАВКЕ своих следов между двумя ask_traces() — три исхода.

    ("clean", [], "") — своих следов не прибавилось;
    ("traces", ["таблица.столбец +N", …], "") — прибавились и названы поимённо;
    ("unknown", [], причина) — хотя бы один из двух вопросов остался без ответа.
    Прежние следы (до прогона) — чужая история и в счёт не идут. Разница состояния (размер файла,
    время правки, отпечаток, число строк таблицы) НЕ судится: её меняет любая честная запись соседа
    за время прогона, а настоящий свой след она может и пропустить (карточка #483, карточка #804).
    """
    for found, why in (before, after):
        if found is None:
            return "unknown", [], why
    grown = sorted(f"{key} +{n - before[0].get(key, 0)}"
                   for key, n in after[0].items() if n > before[0].get(key, 0))
    return ("traces" if grown else "clean"), grown, ""


def traces_words(outcome, names, why) -> str:
    """Слова исхода traces_verdict() — у каждого свои, чтобы третий не читался как первый."""
    if outcome == "clean":
        return "своих следов в базе нет"
    if outcome == "traces":
        return "СЛЕДЫ ЕСТЬ: " + ", ".join(names)
    return f"НЕ ПРОВЕРЕНО: база не ответила на вопрос о следах ({why})"


def exit_code3(fail, unchecked) -> int:
    """Код выхода приёмки с третьим исходом: провал — 1, часть не проверена — 2, иначе 0."""
    return 1 if fail else (2 if unchecked else 0)


def traces_counter_cases(judge_db, marks, need, foreign, own, planted=None, tails=(), expect=None) -> list:
    """Встречные случаи суда по своим следам — на КОПИИ базы и теми же функциями, что судят живую.

    ЗАЧЕМ (карточка #804). Случай «живая база прогоном не тронута» сам не показывает, что его суд жив:
    на стенде соседей нет, и он проходит при любом способе. Три встречных показывают обе стороны:
      а — запись соседа БЕЗ пробных имён случай не роняет (суд по разнице состояния тут провалился бы);
      б — свой след роняет и назван поимённо: следы сажаются по одному, каждый шаг обязан назвать
          ровно накопленное;
      в — база недоступна (файла нет · файл не база · файл пуст) — третий исход «НЕ ПРОВЕРЕНО»
          со своими словами и своим кодом выхода, а не «следов нет»;
      г — (когда названа planted) каждое пробное имя на стенде НАХОДИТСЯ: имя, которое приёмка сеять
          перестала, в живой базе не найдётся никогда, и случай «не тронута» проходил бы слепым.
    judge_db — копия или подставная база (empty_db) в каталоге стенда: подсадки пишутся в неё,
    настоящая живая база здесь не открывается вовсе. Рядом с ней кладутся три пробных файла случая «в».
    foreign — [(sql, параметры)]: записи соседа, пробных имён в них нет.
    own — [(подпись, sql, параметры, {«таблица.столбец», …})]: свои следы по одному; множество —
          то, что суд обязан назвать после этого шага.
    planted — база стенда ПОСЛЕ подсадок приёмки (копия, в которую она сеяла) либо несколько таких баз
          (у приёмки с базой на каждый случай): по ним судится «г», имя засчитано, если есть хоть в одной.
    tails — следы в конце значения (как у ask_traces): судятся вместе с marks во всех четырёх случаях.
    expect — какие из marks и tails обязаны найтись на стенде в «г»; по умолчанию — все. Называется,
          когда часть имён приёмка сеет не в каждом прогоне (посев срабатывает лишь на бедной базе).
    Вернуть [(буква, заголовок, прошёл ли, подробность)] — строки а, б, в и, при planted, г.
    """
    judge_db = Path(judge_db)
    base = ask_traces(judge_db, marks, need, tails)
    conn = sqlite3.connect(str(judge_db))
    try:
        written = conn.total_changes
        for sql, params in foreign:
            conn.execute(sql, params)
        conn.commit()
        written = conn.total_changes - written
        o_a, n_a, w_a = traces_verdict(base, ask_traces(judge_db, marks, need, tails))
        steps = []
        for label, sql, params, want in own:
            conn.execute(sql, params)
            conn.commit()
            outcome, names, _ = traces_verdict(base, ask_traces(judge_db, marks, need, tails))
            steps.append((label, outcome, names, set(want)))
    finally:
        conn.close()
    a_ok = base[0] is not None and bool(foreign) and written >= len(foreign) and o_a == "clean"
    bad = [label for label, outcome, names, want in steps
           if not (outcome == "traces" and {x.split(" +")[0] for x in names} == want)]
    b_ok = bool(steps) and not bad
    gone = judge_db.with_name("no-such-base.db")
    garbage = judge_db.with_name("broken-base.db")
    garbage.write_bytes("это не база данных, а просто текст".encode("utf-8") * 8)
    empty = judge_db.with_name("empty-base.db")
    empty.write_bytes(b"")
    unknown = {p.name: traces_verdict(base, ask_traces(p, marks, need, tails)) for p in (gone, garbage, empty)}
    clean_words = traces_words("clean", [], "")
    found_words = traces_words("traces", ["таблица.столбец +1"], "")
    words_ok = all(r[0] == "unknown" and "НЕ ПРОВЕРЕНО" in traces_words(*r)
                   and "нет" not in traces_words(*r).split("(")[0] for r in unknown.values())
    codes = (exit_code3(0, 0), exit_code3(1, 0), exit_code3(0, 1))
    # Тот же признак, по которому first_traces() выходит кодом 2 ДО стенда: все три пробных файла
    # названы нечитаемыми, а подставная база — читаемой (иначе ранний выход слеп либо срабатывает всегда).
    blind = {p.name: base_unreadable(p) for p in (gone, garbage, empty)}
    judge_reads = not base_unreadable(judge_db)
    c_ok = (words_ok and "НЕ ПРОВЕРЕНО" not in clean_words and "НЕ ПРОВЕРЕНО" not in found_words
            and len(set(codes)) == 3 and codes[2] == 2 and all(blind.values()) and judge_reads)
    last = steps[-1][2] if steps else []
    rows = [
        ("а", "чужая запись в «живую» базу между началом и концом прогона случай НЕ роняет", a_ok,
         f"чужих записей: {written}; суд: {traces_words(o_a, n_a, w_a)}"),
        ("б", "свой след в «живой» базе случай РОНЯЕТ и назван поимённо", b_ok,
         f"шагов {len(steps)}; на последнем: {traces_words('traces', last, '')}"
         + (f" · НЕ ТО на шагах: {bad}" if bad else "")),
        ("в", "база недоступна — третий исход «НЕ ПРОВЕРЕНО»: свои слова и свой код, не «следов нет»", c_ok,
         "исходы: " + ", ".join(f"{k}→{v[0]}" for k, v in unknown.items())
         + f"; коды (следов нет / следы есть / не проверено): {codes}"
         + f"; с начала прогона названы нечитаемыми: {sum(1 for v in blind.values() if v)} из {len(blind)}"
         + f", подставная база читается: {'да' if judge_reads else 'НЕТ'}"),
    ]
    if planted is not None:
        exact = list(dict.fromkeys(str(m) for m in marks))
        ends = list(dict.fromkeys(str(t) for t in tails))
        names = exact + ends if expect is None else list(dict.fromkeys(str(m) for m in expect))
        bases = [planted] if isinstance(planted, (str, Path)) else list(planted)
        try:
            seen = set()
            for one in bases:
                seen |= marks_found(one, [m for m in names if m in exact])
                seen |= tails_found(one, [t for t in names if t in ends])
            lost = [m for m in names if m not in seen]
            d_ok, d_said = bool(names) and not lost, (
                f"пробных имён {len(names)}, найдено на стенде {len(names) - len(lost)}"
                + (f" · НЕ НАЙДЕНЫ: {', '.join(lost)}" if lost else ""))
        except (sqlite3.Error, OSError) as e:
            d_ok, d_said = False, f"база стенда не ответила: {type(e).__name__}: {e}"[:160]
        rows.append(("г", "пробные имена на стенде находятся все — вопрос к живой базе не слеп", d_ok, d_said))
    return rows


def crlf_twin(text: str) -> str:
    """CRLF-двойник опытного текста — та же строка с окончаниями строк Windows ("\\r\\n").

    ЗАЧЕМ (карточка #626, три случая одного дня 14.09: #609 · #505 · #617). Приёмка
    обычно строит мир опыта в форме СВОЕГО АВТОРА — пишет файлы контура так, как пишет
    сама (обычно "\\n"), и её зелёное свидетельствует только про эту форму, а не про
    предмет. Контуры на Windows (core.autocrlf=true) держат рабочие файлы в CRLF;
    встречный случай «тот же опыт, файлы контура в чужой форме» — общая проверка, что
    подопытный инструмент судит СОДЕРЖИМОЕ, а не байты конкретной записи.

    Сначала текст СВОДИТСЯ к "\\n" (на случай уже смешанных/CRLF окончаний на входе),
    и только потом "\\n" → "\\r\\n" — иначе повторный прогон по уже-CRLF-тексту задвоил
    бы разделитель ("\\r\\r\\n"), как в живой находке @COORD (карточка #576, записка
    #4904): перенос в образец читал байтами, писал текстом, и Windows-запись сама
    превращала "\\n" в "\\r\\n" поверх уже бывшего "\\r\\n".
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.replace("\n", "\r\n")


def finish(code: int) -> int:
    """Объявить исход прогона. Возвращает тот же код — чтобы писалось одной строкой.

    Ноль — успех, каталоги убираются. Любое другое число — провал, каталоги остаются.
    Код 2 — приёмка отказалась мерить: каталоги остаются так же, но называется это своими словами.
    Код 2 ВМЕСТЕ с объявлением accepted_with_skips() — приёмка принята, часть случаев не проверена:
    каталоги УБИРАЮТСЯ, разбирать в них нечего (карточка #729).
    """
    global _verdict, _exit_code
    _verdict = (code == 0)
    _exit_code = code
    return code


def expected_break() -> None:
    """Приёмка объявляет: это прогон нарочной поломки, и её ожидание ПОДТВЕРДИЛОСЬ.

    ЗАЧЕМ (дополнение-2 к плану карточки #657, согласовано с PROTO запиской #5437). Прогон
    с --break кончается кодом 1, хотя приёмка сделала свою работу: поломка поймана ровно так,
    как записано заранее. Замер 02.10 22:43–22:47 UTC: два круга по 27 поломок одной приёмки
    оставили 54 стенда, ≈4 ГБ, 54 копии живой базы. Хранить обстановку подтверждённой
    поломки незачем — разбирать в ней нечего.
    Код выхода приёмки этим НЕ меняется: его читают общий прогон и сверка поломок. Меняется
    только решение о стенде. Ожидание НЕ подтвердилось — не зови: стенд сохранится как провал.
    Объявление без finish() не действует: упавший прогон сохраняется всегда. Действует только
    при коде 1 — подтверждённая поломка кончается им; при коде 2 (отказ мерить) стенд
    сохраняется, даже если объявление прозвучало (находка PROTO, возврат карточки #657).
    """
    global _expected_break
    _expected_break = True


def _break_confirmed() -> bool:
    """Ожидание нарочной поломки подтвердилось и прогон кончился кодом 1."""
    return _expected_break and _exit_code == 1


def accepted_with_skips() -> None:
    """Приёмка объявляет: вердикт «ПРИНЯТА», но часть случаев проверить было НЕ НА ЧЁМ.

    ЗАЧЕМ (карточка #729, замер COORD 28.10 17:03 UTC). Такая приёмка выходит кодом 2 —
    тем же, которым выходит приёмка, отказавшаяся мерить вовсе. По коду они неотличимы,
    и стенды сохранялись у обеих. У bite-launcher-forms.py это 41 каталог на прогон:
    за 28.10 четыре прогона оставили 164 каталога с меткой «прогон отказался мерить»,
    хотя все 25 случаев были приняты, а не проверен ОДИН — на свежем контуре не на чем.
    Разбирать в такой обстановке нечего, а хранить её дорого.
    РЕШЕНИЕ ЖИВЁТ ЗДЕСЬ, В МЕХАНИЗМЕ, а не в приёмках: приёмка объявляет ФАКТ пропуска,
    а о стендах судит mezo_stand. Иначе правило «пропуск — не отказ» разошлось бы
    по шести приёмкам шестью редакциями.
    Код выхода приёмки этим НЕ меняется: код 2 читают общий прогон и сверка поломок.
    Меняется только решение о стенде. Действует ТОЛЬКО вместе с finish(2): объявление
    при провале (код 1) или без finish() стенд не убирает — провал и настоящий отказ
    сохраняются по-прежнему (встречные случаи приёмки bite-stand-cleanup.py).
    """
    global _accepted_with_skips
    _accepted_with_skips = True


def _skips_confirmed() -> bool:
    """Объявлен пропуск при принятом вердикте, и прогон кончился кодом 2."""
    return _accepted_with_skips and _exit_code == 2


def _outcome_kind() -> str:
    """Вид исхода для метки: keep_env · undeclared · refused · failed."""
    if _ALWAYS_KEEP:
        return _KIND_KEEP_ENV
    if _verdict is None:
        return "undeclared"
    return "refused" if _exit_code == 2 else "failed"


def keep_reason() -> str | None:
    """Почему каталоги будут сохранены; None — если будут убраны. Для проверок этого помощника."""
    if _ALWAYS_KEEP:
        return "указано переменной окружения MEZO_KEEP_STANDS"
    if _verdict is None:
        return "исход прогона не объявлен (падение или прерывание) — сохранено на всякий случай"
    if _verdict is False and not _break_confirmed() and not _skips_confirmed():
        return "прогон отказался мерить" if _exit_code == 2 else "прогон провалился"
    return None


def _script_key() -> str | None:
    """Полный путь запущенного скрипта — ключ «тот же скрипт». None — скрипта-файла нет.

    Берётся при ЗАГРУЗКЕ помощника: к выходу скрипт мог сменить рабочий каталог, и
    относительный sys.argv[0] указал бы не туда.
    """
    main = sys.argv[0] if sys.argv else ""
    if not main or main in ("-c", "-m"):
        return None
    p = Path(main)
    if not p.is_file():
        return None
    return os.path.normcase(str(p.resolve()))


def _norm(path) -> str:
    """Путь для сравнения внутри одного прогона: абсолютный, регистр и разделители сведены."""
    return os.path.normcase(os.path.abspath(path))


def _real(path) -> str:
    """Путь для сравнения МЕЖДУ прогонами: короткое имя 8.3 и длинное сводятся к одному."""
    return os.path.normcase(os.path.realpath(path))


def _arg_key(arg: str) -> str:
    """Аргумент для ключа: путь к существующему файлу или каталогу — полным путём, прочее — как есть.

    Относительный --helper mezo_stand.py.bak из другого каталога — другой файл; полным путём
    это различие видно без рабочего каталога в ключе (второй возврат PROTO, записка #5459).
    Слитная форма «--helper=путь» сводится так же: иначе разные файлы под одним относительным
    именем сливались бы в один вызов (мелочь третьей приёмки PROTO).
    """
    if arg.startswith("-") and "=" in arg:
        name, _, value = arg.partition("=")
        return f"{name}={_arg_key(value)}" if value else arg
    if arg and not arg.startswith("-") and os.path.exists(arg):
        return _real(arg)
    return arg


def _call_key() -> dict | None:
    """Ключ «тот же вызов»: скрипт · аргументы · корень MEZO_SCRIPTS_ROOT. None — скрипта-файла нет.

    ЗАЧЕМ АРГУМЕНТЫ И КОРЕНЬ (возврат PROTO, карточка #657, П1): ключом по одному скрипту
    режимы одной приёмки сливались — чистый провал стирался прогоном с --break (у четырёх
    приёмок подтверждённая поломка кончается кодом 1), с другим --helper или bite-all с
    другим --target. Рабочего каталога в ключе НЕТ: роли и помощники зовут приёмки из разных
    мест, bite-all его не задаёт — с ним копились бы лишние стенды, а из удалённого каталога
    рождались бы сироты (второй возврат PROTO, записка #5459).
    Берётся при ЗАГРУЗКЕ помощника: к выходу скрипт мог сменить рабочий каталог, и
    относительный путь в аргументах указал бы не туда.
    """
    script = _script_key()
    if script is None:
        return None
    root = os.environ.get("MEZO_SCRIPTS_ROOT", "")
    return {
        "script": script,
        "args": json.dumps([_arg_key(a) for a in sys.argv[1:]], ensure_ascii=True),
        "root": _real(root) if root else "",
    }


_CALL_KEY = _call_key()


def _read_marker(path: Path) -> dict | None:
    """Метка сохранённого стенда как словарь; None — метку прочитать нельзя (такой стенд не трогаем)."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    fields = {}
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep:
            fields[name.strip()] = value.strip()
    return fields if fields.get("script") else None


def _is_link(entry: os.DirEntry) -> bool:
    """Ссылка на каталог (symlink или junction). Её не трогаем и не считаем: удаление убрало бы
    саму ссылку, а счётчик назвал бы стенд убранным при целой цели (находка PROTO, #657)."""
    if entry.is_symlink():
        return True
    is_junction = getattr(entry, "is_junction", None)
    if is_junction is not None and is_junction():
        return True
    attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _previous_kept(call: dict, kinds, before: float | None) -> list[Path]:
    """Сохранённые стенды ПРЕЖНИХ прогонов того же вызова с исходом из kinds.

    Отбор: метка читается · вызов совпал по всем полям ключа · метка указывает на СВОЙ
    каталог (stand=), а не на тот, с которого её скопировали · не ссылка. before — брать
    только метки, поставленные раньше этого часа (начала прогона); None — без отбора по часу.
    Ищутся рядом со стендами этого прогона и только среди имён с теми же началами
    (полный обход %TEMP% слишком дорог для каждого прогона — см. шапку).
    """
    prefixes = [p for p in _prefixes if p]
    if not prefixes:
        return []
    current = {_norm(p) for p in _stands}
    found = []
    for parent in {p.parent for p in _stands}:
        try:
            with os.scandir(parent) as it:
                entries = list(it)
        except OSError:
            continue
        for entry in entries:
            if not any(entry.name.startswith(pr) for pr in prefixes):
                continue
            try:
                if _is_link(entry) or not entry.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            if _norm(entry.path) in current:
                continue
            marker = _read_marker(Path(entry.path) / KEPT_MARKER)
            if marker is None or marker.get("kind") not in kinds:
                continue
            if any(marker.get(name) != value for name, value in call.items()):
                continue
            if marker.get("stand") != _real(entry.path):
                continue
            if before is not None:
                try:
                    if float(marker.get("at_ts", "")) >= before:
                        continue
                except ValueError:
                    continue
            found.append(Path(entry.path))
    return sorted(found)


def _write_markers(call: dict, kind: str, why: str) -> list[Path]:
    """Положить метку в каждый сохраняемый стенд. Вернуть стенды, куда положить не удалось."""
    now = time.time()
    stamp = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    failed = []
    for p in _stands:
        if not p.is_dir():
            continue
        fields = dict(call, kind=kind, stand=_real(p), reason=why, at=stamp,
                      at_ts=repr(now), pid=str(os.getpid()))
        body = "".join(f"{name}={value}\n" for name, value in fields.items())
        try:
            (p / KEPT_MARKER).write_text(body, encoding="utf-8")
        except OSError:
            failed.append(p)
    return failed


def _force_writable(func, path, _exc):
    """Windows не даёт удалить файл, помеченный только для чтения. Снять метку и повторить."""
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        raise


def _remove_all(paths) -> tuple[int, list[Path]]:
    """Убрать каталоги с повторами. Вернуть (сколько убрано, какие остались)."""
    # ⚠️ Windows не даёт удалить каталог, пока внутри открыт файл. Проверки почти все
    # работают с базой и соединение обычно НЕ закрывают явно — на момент уборки оно ещё
    # живо. Сборка мусора закрывает такие соединения (у них есть финализатор), поэтому
    # сначала зовём её, а потом делаем несколько заходов с крошечной паузой: файл
    # освобождается не мгновенно. Замер 2026-08-24: без этого спотыкались 16 проверок
    # из 51 — и уборка честно печатала предупреждение, которого раньше не было.
    gc.collect()
    removed = 0
    remaining = []
    for p in paths:
        for attempt in range(4):
            try:
                shutil.rmtree(p, onerror=_force_writable)
                removed += 1
                break
            except OSError:
                if attempt == 3:
                    remaining.append(p)
                else:
                    time.sleep(0.15)
    return removed, remaining


def _remove_previous(paths, discard=None) -> tuple[int, list[Path], list[Path]]:
    """Убрать стенды прежних прогонов. Вернуть (сколько убрано, занятые — не тронуты, убранные не до конца).

    discard — чем убрать переименованный каталог, с тем же видом, что у _remove_all (список →
    сколько убрано, какие остались); None — удалить. Уборка по сроку передаёт перенос в Корзину:
    пробное переименование одно на обе уборки (условие У2 OPSSRE, записка #5832).

    Сначала ПРОБНОЕ ПЕРЕИМЕНОВАНИЕ: Windows не даёт переименовать каталог, в котором открыт
    файл. Занятый стенд (его как раз осматривают) так не трогается вовсе — раньше удаление
    выпотрашивало его частично: метка и часть файлов уходили, а остаток без метки этот
    механизм больше не убрал бы (находка PROTO, возврат карточки #657). Если удаление
    переименованного всё же споткнётся, остаток носит другое имя, а его метка указывает на
    прежнее — следующие прогоны его не тронут, его уберёт janitor-stands.py; называется он
    своими словами, а не «занято». Каталог, исчезнувший до переименования, убрал соседний
    прогон (гонка уборщиков) — это не занятость, и его путь не печатается.
    """
    removed = 0
    busy: list[Path] = []
    partial: list[Path] = []
    for p in paths:
        probe = p.with_name(f"{p.name}{_REMOVING}{os.getpid()}")
        try:
            os.rename(p, probe)
        except FileNotFoundError:
            continue
        except OSError:
            busy.append(p)
            continue
        done, rest = (discard or _remove_all)([probe])
        removed += done
        partial.extend(rest)
    return removed, busy, partial


# ── список начал имён (один на механизм) ──

def tool_dirs(own) -> list[Path]:
    """Все каталоги контура, где живут инструменты, — ПО ПРИЗНАКУ, а не одним путём. own — откуда смотреть.

    🩸 Первая редакция janitor-stands.py брала ОДИН каталог (свой) и знала 72 начала имён. Каталогов
    оказалось два: инструменты роли и инструменты согласования, и во втором лежали
    ещё 7 начал — среди них `gordi-src-`, по которому накопилось 245 каталогов
    (замер PROTO 2026-08-24 16:43 UTC, 0.31 ГБ).
    ⚖️ Смотреть приходится из ОБОИХ: уборка по сроку идёт из той копии помощника, которой
    пользуется первый за час прогон, — из vnext-tools или из .mezosync/scripts. Из второго
    каталога прежний поиск первого не видел (vnext-tools лежит рядом с .mezosync, а не под ним) —
    отсюда кандидат «<контейнер>/vnext-tools».
    """
    own = Path(own)
    dirs = [own]
    root = own.parent
    for candidate in (root / ".mezosync" / "scripts", root.parent / ".mezosync" / "scripts",
                      own.parent / "scripts", root.parent / "vnext-tools"):
        if candidate.is_dir() and all(candidate.resolve() != m.resolve() for m in dirs):
            dirs.append(candidate)
    # + инструменты соседних репозиториев контура, если контур так разложен
    try:
        for d in sorted(root.iterdir()):
            sub = d / ".mezosync" / "scripts"
            if sub.is_dir() and all(sub.resolve() != m.resolve() for m in dirs):
                dirs.append(sub)
    except OSError:
        pass
    return dirs


def code_without_comments(text: str) -> str:
    """Исходник без комментариев. Разбор языком: «#» внутри строки — не комментарий.

    Файл, который язык не разбирает, — откат к построчному признаку (строка, начатая «#»):
    хвостовой комментарий у такого файла останется, и это названо, а не скрыто.
    """
    try:
        comments = [t.start for t in tokenize.generate_tokens(io.StringIO(text).readline)
                    if t.type == tokenize.COMMENT]
    except (tokenize.TokenError, SyntaxError, IndentationError, ValueError):
        return "\n".join(line for line in text.splitlines()
                         if not line.lstrip().startswith("#"))
    lines = text.splitlines(keepends=True)
    for row, col in comments:
        line = lines[row - 1]
        ending = line[len(line.rstrip("\r\n")):]
        lines[row - 1] = line[:col] + ending
    return "".join(lines)


def prefixes_from_sources(tools_dirs) -> tuple[set[str], int]:
    """Собрать начала имён из исходников проверок. Возвращает (начала, сколько файлов прочитано)."""
    if isinstance(tools_dirs, Path):
        tools_dirs = [tools_dirs]
    found, read = set(), 0
    for folder in tools_dirs:
        for f in sorted(Path(folder).glob("*.py")):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            read += 1
            found.update(a or b for a, b in PREFIX_RE.findall(code_without_comments(text)))
    return found, read


def split_short(prefixes) -> tuple[set[str], set[str]]:
    """(годные, короткие): короткое начало подходит к чужим каталогам — его не берём."""
    good = {p for p in prefixes if len(p) >= MIN_PREFIX_LEN}
    return good, set(prefixes) - good


def known_prefixes(own=None) -> set[str]:
    """Годные начала имён из исходников всех каталогов инструментов (по умолчанию — смотря отсюда)."""
    found, _ = prefixes_from_sources(tool_dirs(own or Path(__file__).resolve().parent))
    return split_short(found)[0]


def _is_link_path(path: str) -> bool:
    """Ссылка или соединение каталогов (junction) по пути: для os.path.islink соединение — не ссылка."""
    return os.path.islink(path) or (hasattr(os.path, "isjunction") and os.path.isjunction(path))


def stand_size(p) -> int:
    """Размер стенда в байтах: os.lstat, за ссылки и соединения каталогов не ходит.

    rmtree и перенос в Корзину файлов за соединением не трогают, а os.walk на Windows соединение
    проходит — размер вырос бы на чужое. os.lstat, а не getsize: ссылка на файл весит как ссылка
    (замечание OPSSRE 10.10, перенесено в Э6 с карточки #657).
    """
    total = 0
    for top, dirs, files in os.walk(p, onerror=lambda _e: None):
        dirs[:] = [x for x in dirs if not _is_link_path(os.path.join(top, x))]
        for name in files:
            try:
                total += os.lstat(os.path.join(top, name)).st_size
            except OSError:
                pass
    return total


# ── срок хранения: перенос в Корзину ──

def max_age_hours() -> float | None:
    """Срок хранения стенда в часах из MEZO_STAND_MAX_AGE_H; None — уборка по сроку выключена."""
    raw = os.environ.get(MAX_AGE_ENV, "").strip()
    if not raw:
        return DEFAULT_MAX_AGE_H
    try:
        hours = float(raw.replace(",", "."))
    except ValueError:
        print(f"⚠️ {MAX_AGE_ENV}={raw!r} — не число часов; уборка стендов по сроку выключена")
        return None
    return hours if hours > 0 and math.isfinite(hours) else None


def _sweep_due(temp: Path) -> bool:
    """Пора ли убирать по сроку: отметки нет, ей час и больше или она из будущего. Ставит отметку ДО обхода.

    Отметку поставить нельзя — уборки нет: без отметки каждый прогон обходил бы временную папку заново.
    """
    stamp = temp / SWEEP_STAMP
    now = time.time()
    try:
        age = now - stamp.stat().st_mtime
    except FileNotFoundError:
        age = None
    except OSError:
        return False
    if age is not None and 0 <= age < SWEEP_EVERY_S:
        return False
    try:
        stamp.write_text(dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                         + f" pid={os.getpid()}\n", encoding="utf-8")
    except OSError:
        return False
    return True


def _aged_candidates(temp: Path, limit_s: float):
    """Верхний уровень временной папки старше срока: (с меткой, без метки, остатки прежней уборки).

    Начала имён здесь НЕ сверяются: без метки и остатки сверяет вызывающий, и только если такие
    нашлись — вычитывание начал из исходников стоит секунды. Вниз по каталогам обход не идёт.
    """
    now = time.time()
    own = {_norm(p) for p in _stands}
    marked: list[Path] = []
    unmarked: list[Path] = []
    leftovers: list[tuple[Path, str]] = []
    try:
        with os.scandir(temp) as it:
            entries = list(it)
    except OSError:
        return marked, unmarked, leftovers
    for entry in entries:
        try:
            if _is_link(entry) or not entry.is_dir(follow_symlinks=False):
                continue
            changed = entry.stat(follow_symlinks=False).st_mtime
        except OSError:
            continue
        path = Path(entry.path)
        if _norm(path) in own or entry.name.lower() in RESERVED_NAMES:
            continue
        if now - changed <= limit_s:
            continue
        base, sep, pid = entry.name.rpartition(_REMOVING)
        if sep and pid.isdigit():
            leftovers.append((path, base))
            continue
        label = path / KEPT_MARKER
        if not os.path.lexists(label):
            unmarked.append(path)
            continue
        fields = _read_marker(label)
        if fields is None or fields.get("stand") != _real(path):
            continue                       # метка не читается или указывает на другой каталог
        try:
            kept_at = float(fields.get("at_ts", ""))
        except ValueError:
            continue
        if now - kept_at > limit_s:
            marked.append(path)
    return marked, unmarked, leftovers


LONG_PATH = 260   # предел MAX_PATH вместе с завершающим нулём, в знаках UTF-16 — граница та же, что у scratch-folders.py


def _u16len(s: str) -> int:
    """Длина пути в знаках UTF-16 — так меряет предел MAX_PATH Windows (знак вне BMP — два)."""
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def _extended(path: str) -> str:
    """Путь с приставкой \\\\?\\ на Windows: без неё путь от 260 знаков не читается там, где длинные пути выключены."""
    if os.name != "nt" or path.startswith("\\\\"):
        return path
    return "\\\\?\\" + path


def _longest_inside(top: str):
    """Самый длинный путь в дереве top: (путь, длина в знаках UTF-16, None) или (None, None, почему не измерен).

    Длина считается от ОБЕИХ записей начала — как дано и полной (короткое имя 8.3 и длинное различаются
    по длине), засчитывается бо́льшая: какой из них пользуется оболочка Windows, снаружи не видно. Внутрь
    ссылок и соединений каталогов обход не идёт: Корзина берёт саму ссылку. Не читается хоть один каталог —
    длина неизвестна, и это ответ «не измерено», а не «коротко».
    """
    starts = {top, os.path.realpath(top)}
    worst = ""                      # самый длинный путь ВНУТРИ, от начала дерева
    stack = [""]
    while stack:
        rel = stack.pop()
        here = os.path.join(top, rel) if rel else top
        try:
            with os.scandir(_extended(here)) as it:
                entries = list(it)
        except OSError as e:
            return None, None, f"каталог внутри не читается: {here} ({type(e).__name__})"
        for entry in entries:
            sub = os.path.join(rel, entry.name) if rel else entry.name
            if _u16len(sub) > _u16len(worst):
                worst = sub
            try:
                link = entry.is_symlink() or bool(getattr(entry, "is_junction", lambda: False)())
                inner = not link and entry.is_dir(follow_symlinks=False)
            except OSError as e:
                return None, None, f"вид записи не определён: {os.path.join(top, sub)} ({type(e).__name__})"
            if inner:
                stack.append(sub)
    longest = max(_u16len(os.path.join(s, worst) if worst else s) for s in starts)
    return (os.path.join(top, worst) if worst else top), longest, None


def _bin_records(volume_root: str):
    """Записи Корзины тома: (множество путей файлов $I, None) или (None, почему не прочитаны).

    Корзина тома — каталог $Recycle.Bin в его корне, в нём по каталогу на пользователя (имя — SID).
    Чужие закрыты — пропускаются. Каталога $Recycle.Bin нет — Корзиной тома не пользовались, записей нет.
    """
    root = os.path.join(volume_root, "$Recycle.Bin")
    found = set()
    try:
        with os.scandir(root) as it:
            owners = [e.path for e in it if e.is_dir(follow_symlinks=False)]
    except FileNotFoundError:
        return found, None
    except OSError as e:
        return None, f"записи Корзины не читаются: {root} ({type(e).__name__})"
    for owner in owners:
        try:
            with os.scandir(owner) as it:
                found.update(e.path for e in it if e.name.startswith("$I"))
        except PermissionError:
            continue                # Корзина другого пользователя
        except OSError as e:
            return None, f"записи Корзины не читаются: {owner} ({type(e).__name__})"
    return found, None


def _bin_original(record: str):
    """Прежний путь предмета из записи $I Корзины или None — запись не прочитана либо формат незнаком.

    Формат 2 (Windows 10 и новее): версия, размер, час удаления — по 8 байт, длина имени в знаках — 4 байта,
    затем имя в UTF-16 с завершающим нулём. Формат 1 (Vista — 8.1): то же без длины, имя — 520 байт.
    """
    try:
        data = Path(record).read_bytes()
    except OSError:
        return None
    if len(data) < 28:
        return None
    version = int.from_bytes(data[0:8], "little")
    if version == 2:
        size = int.from_bytes(data[24:28], "little")
        raw = data[28:28 + 2 * size]
    elif version == 1:
        raw = data[24:24 + 520]
    else:
        return None
    try:
        return raw.decode("utf-16-le").split("\0", 1)[0]
    except UnicodeDecodeError:
        return None


def _move_checked(paths, delete_one, volume_root: str, state: dict):
    """Перенести каталоги в Корзину по одному; перенесённым засчитать только то, что в ней ПОЯВИЛОСЬ.

    delete_one(путь) — сам перенос (у Windows — SHFileOperationW). state — общий для всех вызовов одного
    помощника: после потери перенос останавливается и в следующих вызовах. → (перенесено, не перенесено [пути]),
    вид тот же, что у _test_bin.

    Перед каждым каталогом: путь внутри от 260 знаков UTF-16 или дерево не измерено — отказ, каталог не тронут
    (опыт карточки #831: путь 259 знаков Корзина берёт, с 260 Windows стирает каталог насовсем, а вызов
    возвращает 0). После: исчезнувший каталог засчитан, только если в Корзине появилась запись $I с его прежним
    путём. Записи нет — «УДАЛЕНО МИМО КОРЗИНЫ»; записи не прочитать — «приход не проверен». В обоих случаях
    перенос остальных останавливается: следующий каталог ушёл бы тем же путём.
    """
    moved, left = 0, []
    for p in paths:
        full = os.path.abspath(p)
        if state.get("stop"):
            print(f"⏸ не перенесено, каталог не тронут: {full} — перенос остановлен: {state['stop']}")
            left.append(p)
            continue
        where, longest, why = _longest_inside(full)
        if why is None and longest >= LONG_PATH:
            why = (f"путь внутри — {longest} знаков UTF-16, а Windows берёт в Корзину не длиннее 259 "
                   f"(самый длинный: {where}); Корзина такой каталог не берёт, Windows стёрла бы его насовсем")
        if why is None:
            before, why = _bin_records(volume_root)
        if why is not None:
            print(f"⛔ не перенесено в Корзину, каталог не тронут: {full} — {why}")
            left.append(p)
            continue
        forms = {os.path.normcase(full), os.path.normcase(os.path.realpath(full))}
        delete_one(full)
        if os.path.lexists(full):
            left.append(p)          # Корзина отказала: каталог на месте
            continue
        after, why = _bin_records(volume_root)
        if why is None:
            originals = [_bin_original(r) for r in sorted(after - before)]
            if any(o is not None and os.path.normcase(o.rstrip("\\/")) in forms for o in originals):
                moved += 1
                continue
            if None in originals:
                why = "новая запись Корзины не прочитана"
        if why is None:
            print(f"⛔ УДАЛЕНО МИМО КОРЗИНЫ: {full} — каталога нет на месте, а записи с его прежним путём "
                  f"в Корзине не появилось: вернуть его из Корзины нельзя. Перенос остальных остановлен")
            state["stop"] = f"прежний каталог удалён мимо Корзины ({full})"
        else:
            print(f"⚠️ каталога нет на месте, а приход в Корзину не проверен: {full} — {why}. "
                  f"Перенесённым не засчитан, перенос остальных остановлен")
            state["stop"] = f"приход прежнего каталога в Корзину не проверен ({full})"
        left.append(p)
    return moved, left


def _test_bin():
    """Приёмка: каталог вместо Корзины. (свободно байт, перенос, None) или (None, None, почему нет)."""
    folder = Path(os.environ[TEST_BIN_ENV].strip())
    raw = os.environ.get(TEST_BIN_MB_ENV, "").strip()
    try:
        capacity = float(raw) * 1024 ** 2 if raw else math.inf
    except ValueError:
        return None, None, f"{TEST_BIN_MB_ENV}={raw!r} не число"
    used = stand_size(folder) if folder.is_dir() else 0

    def move(paths):
        folder.mkdir(parents=True, exist_ok=True)
        moved, left = 0, []
        for p in paths:
            try:
                os.replace(p, folder / Path(p).name)
                moved += 1
            except OSError:
                left.append(p)
        return moved, left
    return capacity - used, move, None


def _windows_bin(temp: Path):
    """Корзина тома временной папки. (свободно байт, перенос, None) или (None, None, почему только показ).

    Предел Корзины — из настроек тома (MaxCapacity, МБ), занятость — SHQueryRecycleBinW. Перенос —
    SHFileOperationW с FOF_ALLOWUNDO (в Корзину) без окон и вопросов. ⚠️ Без окон Windows молча удаляет
    НАВСЕГДА то, что в Корзину не помещается, и вытесняет из неё старое: поэтому вызывающий переносит
    только то, что помещается в свободное место целиком. ⚠️ Так же насовсем уходит каталог с путём от 260
    знаков внутри — и вызов возвращает 0 (опыт карточки #831). Поэтому перенос идёт через _move_checked:
    отказ на длинном пути до переноса и сверка с записями Корзины после. Записи Корзины не читаются —
    помощника нет, только показ: без сверки «перенесено» снова значило бы «исчезло».
    """
    import ctypes
    import winreg
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    wide = 64 if ctypes.sizeof(ctypes.c_void_p) == 8 else 32

    class QueryInfo(ctypes.Structure):           # SHQUERYRBINFO
        _pack_ = 8 if wide == 64 else 1
        _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong),
                    ("i64NumItems", ctypes.c_longlong)]

    class FileOp(ctypes.Structure):              # SHFILEOPSTRUCTW
        _pack_ = 8 if wide == 64 else 1
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                    ("pTo", ctypes.c_void_p), ("fFlags", ctypes.c_ushort),
                    ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", ctypes.c_void_p)]

    kernel32.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    kernel32.GetVolumePathNameW.restype = wintypes.BOOL
    kernel32.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    kernel32.GetVolumeNameForVolumeMountPointW.restype = wintypes.BOOL
    shell32.SHQueryRecycleBinW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(QueryInfo)]
    shell32.SHQueryRecycleBinW.restype = ctypes.c_long
    shell32.SHFileOperationW.argtypes = [ctypes.POINTER(FileOp)]
    shell32.SHFileOperationW.restype = ctypes.c_int

    root = ctypes.create_unicode_buffer(300)
    if not kernel32.GetVolumePathNameW(str(temp), root, len(root)):
        return None, None, "том временной папки не определён"
    volume = ctypes.create_unicode_buffer(64)
    if not kernel32.GetVolumeNameForVolumeMountPointW(root.value, volume, len(volume)):
        return None, None, "имя тома временной папки не определено"
    guid = volume.value[volume.value.find("{"):volume.value.find("}") + 1]
    key = "Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\BitBucket\\Volume\\" + guid
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            capacity_mb = winreg.QueryValueEx(k, "MaxCapacity")[0]
            try:
                nuke = winreg.QueryValueEx(k, "NukeOnDelete")[0]
            except FileNotFoundError:
                nuke = 0
    except OSError:
        return None, None, f"предел Корзины тома {root.value} не найден в настройках"
    if nuke:
        return None, None, f"Корзина тома {root.value} выключена — удаление шло бы мимо неё"
    info = QueryInfo()
    info.cbSize = ctypes.sizeof(QueryInfo)
    if shell32.SHQueryRecycleBinW(root.value, ctypes.byref(info)) != 0:
        return None, None, f"занятость Корзины тома {root.value} не определена"
    _records, why = _bin_records(root.value)
    if why is not None:
        return None, None, f"{why} — приход в Корзину не проверить"

    def delete_one(full):
        names = ctypes.create_unicode_buffer(full + "\0")   # список путей кончается двумя нулями
        op = FileOp(hwnd=None, wFunc=3, pFrom=ctypes.addressof(names), pTo=None,   # 3 — FO_DELETE
                    fFlags=0x40 | 0x10 | 0x4 | 0x400 | 0x200)
        # 0x40 FOF_ALLOWUNDO (в Корзину) · 0x10 FOF_NOCONFIRMATION · 0x4 FOF_SILENT ·
        # 0x400 FOF_NOERRORUI · 0x200 FOF_NOCONFIRMMKDIR — ни одного окна: прогон идёт без человека.
        # Код возврата и «прервано» не судятся: при пути от 260 знаков они говорят «успех», а каталог стёрт.
        # Судит _move_checked — по месту каталога и по записям Корзины
        shell32.SHFileOperationW(ctypes.byref(op))

    state: dict = {}

    def move(paths):
        return _move_checked(paths, delete_one, root.value, state)
    return capacity_mb * 1024 ** 2 - info.i64Size, move, None


def _recycle_bin(temp: Path):
    """Куда уходят стенды старше срока: (свободно байт, перенос, None) или (None, None, почему только показ)."""
    if os.environ.get(TEST_BIN_ENV, "").strip():
        return _test_bin()
    if os.name != "nt":
        return None, None, "Корзины на этой системе нет"
    return _windows_bin(temp)


def _sweep_aged_once() -> None:
    """Перенести в Корзину стенды старше срока. Только верхний прогон, только первый new(), не чаще раза в час.

    Сбой уборки прогон не роняет: печатается одной строкой, проверка идёт дальше.
    """
    global _swept
    if _home is not None or _swept:
        return
    _swept = True
    try:
        _sweep_aged()
    except Exception as e:  # noqa: BLE001 — уборка вспомогательна, прогон важнее
        print(f"⚠️ уборка стендов по сроку не выполнена: {type(e).__name__}: {e}")


def _run_name() -> str:
    """Имя верхнего скрипта прогона: по нему видно, чей это процесс (карточка #790).

    У вызова «python -c …» файла нет, и sys.argv[0] равен «-c»: голое «-c» в строке читается как опечатка,
    поэтому такой запуск назван словами.
    """
    main = sys.argv[0] if sys.argv else ""
    if main == "-c":
        return "python -c (код из командной строки, файла нет)"
    return (Path(main).name if main else "") or "?"


def _announce_sweep(temp: Path, hours: float) -> None:
    """Сказать ДО обхода временной папки, что он начался: обход идёт минуты и без строки читается как зависание.

    Строка идёт в stderr и сразу (flush): её читают из потока процесса ДО его завершения, а stdout у приёмок
    разбирают — новая строка туда не попадает. Номер процесса и имя верхнего скрипта стоят в той же строке:
    чужая рука видит, чей это обход. Тот же номер носит остаток прерванной уборки «<имя>.removing-<номер>».
    Печать не удалась (поток закрыт, кодировка) — уборку это не отменяет.
    """
    line = (f"уборка стендов по сроку: обхожу временную папку {temp} — срок {hours:g} ч, "
            f"обход может занять минуты, это не зависание · процесс pid={os.getpid()} · "
            f"верхний скрипт прогона: {_run_name()}")
    try:
        print(line, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


def _sweep_aged() -> None:
    hours = max_age_hours()
    if hours is None:
        return
    temp = Path(tempfile.gettempdir())
    if not _sweep_due(temp):
        return
    limit_s = hours * 3600
    _announce_sweep(temp, hours)
    marked, unmarked, leftovers = _aged_candidates(temp, limit_s)
    if unmarked or leftovers:
        known = known_prefixes()
        unmarked = [p for p in unmarked if p.name.startswith(tuple(known))]
        leftovers = [(p, base) for p, base in leftovers if base.startswith(tuple(known))]
    stands = marked + unmarked
    rests = [p for p, _ in leftovers]
    if not stands and not rests:
        return
    sizes = {p: stand_size(p) for p in stands + rests}

    def gb(paths) -> str:
        return f"{sum(sizes[p] for p in paths) / 1024 ** 3:.2f} ГБ"

    room, move, why_not = _recycle_bin(temp)
    if move is None:
        print(f"🧺 стенды старше {hours:g} ч: {len(stands)} ({gb(stands)})"
              + (f" · остатков прежней уборки: {len(rests)}" if rests else "")
              + f" — только показ: {why_not}")
        return
    def changed(q) -> float:
        try:
            return q.stat(follow_symlinks=False).st_mtime
        except OSError:
            return 0.0

    # Сначала старейшие: не поместится всё — уйдёт самое старое. В Корзину — только то, что помещается
    # вместе с уже лежащим в ней: иначе Windows вытеснит её старое содержимое или удалит стенд навсегда.
    fits, no_room = [], []
    for p in sorted(stands + rests, key=changed):
        if sizes[p] <= room:
            fits.append(p)
            room -= sizes[p]
        else:
            no_room.append(p)
    moved_paths = []

    def discard(probes):
        done, left = move(probes)
        moved_paths.extend(q for q in probes if q not in left)
        for q in left:
            # Корзина отказала — вернуть прежнее имя: иначе каждый час имя росло бы ещё одним «.removing-»
            former = q.name.rpartition(_REMOVING)[0]
            if not former:
                continue
            try:
                os.rename(q, q.with_name(former))
            except OSError:
                pass
        return done, left
    n_st, busy, partial = _remove_previous([p for p in fits if p in stands], discard)
    n_rest, busy_r, partial_r = _remove_previous([p for p in fits if p in rests], discard)
    busy += busy_r
    partial += partial_r
    moved_names = {q.name.rpartition(_REMOVING)[0] for q in moved_paths}
    moved_st = [p for p in stands if p.name in moved_names]
    test = " (проверочная, вместо Корзины)" if os.environ.get(TEST_BIN_ENV, "").strip() else ""
    print(f"🧺 стенды старше {hours:g} ч → в Корзину{test}: {n_st} ({gb(moved_st)})"
          + (f" · остатков прежней уборки: {n_rest}" if rests else "")
          + (f" · занятых не тронуто: {len(busy)}" if busy else "")
          + (f" · Корзина мала, не тронуто: {len(no_room)} ({gb(no_room)})" if no_room else "")
          + (f" · не перенесено: {len(partial)}" if partial else ""))


def _prune_for_keep() -> tuple[str, list[Path]]:
    """Сохраняя стенды: убрать прежний прогон того же вызова с тем же исходом.

    Вернуть (хвост строки «СОХРАНЕНЫ» со счётом убранных — или пустую строку, когда называть
    нечего; прежние стенды, которые убрать не вышло). Счёт стоит В САМОЙ строке «СОХРАНЕНЫ»:
    отдельная строка вытесняла итог приёмки из короткого хвоста вывода, который показывает
    bite-all (находка PROTO во второй приёмке, мелочь — в третьей).
    """
    kind = _outcome_kind()
    if _CALL_KEY is None or kind == _KIND_KEEP_ENV:
        return "", []
    # Провал убирает только прежний провал; отказ мерить и падение — только прежние
    # отказы и падения: отказ доказывает меньше провала и стирать его не вправе (П2).
    group = _KIND_GROUPS[kind]
    kinds = {k for k, g in _KIND_GROUPS.items() if g == group}
    removed, busy, partial = _remove_previous(_previous_kept(_CALL_KEY, kinds, before=_RUN_STARTED))
    if removed or busy or partial:
        label = "провала" if group == "failed" else "отказа или падения"
        tail = (f" · стендов прежнего {label} этого вызова убрано: {removed}"
                + (f" · занято, не тронуто: {len(busy)}" if busy else "")
                + (f" · удалено не до конца (остаток уберёт janitor-stands.py): {len(partial)}"
                   if partial else ""))
        return tail, busy + partial
    return "", []


def _mark_kept(why: str) -> None:
    """Пометить сохраняемые стенды, чтобы следующий прогон того же вызова мог их найти."""
    kind = _outcome_kind()
    if _CALL_KEY is None:
        print("   метка не поставлена: скрипт не файл (python -c, импорт) — прежние стенды не убираются")
        return
    if kind == _KIND_KEEP_ENV:
        print("   по MEZO_KEEP_STANDS прежние стенды этой приёмки не убираются")
    for p in _write_markers(_CALL_KEY, kind, why):
        print(f"   ⚠️ метку положить не удалось — этот стенд следующим прогоном не уберётся: {p}")


@atexit.register
def _at_exit() -> None:
    if not _stands:
        return
    why = keep_reason()
    if why is not None:
        pruned, untouched = _prune_for_keep()
        print(f"\n📂 Временные рабочие каталоги СОХРАНЕНЫ ({why}) — всего {len(_stands)}{pruned}:")
        for p in _stands:
            print(f"   {p}")
        for p in untouched:
            print(f"   прежний, не убран: {p}")
        # Вложенный прогон: его стенды внутри стенда вызывающего, и прошедший вызывающий унесёт их
        # вместе со своим — «Осмотрите» было бы обещанием, которое не сбудется (мелочь PROTO)
        if _home is not None:
            print(f"   ⚠️ лежат внутри стенда вызывающего прогона: пройдёт он — уберёт их вместе со своим; "
                  f"сохранить всё — MEZO_KEEP_STANDS=1 у вызывающего. Стенд вызывающего: {_home}")
        else:
            print("   Осмотрите и удалите; старые уберёт janitor-stands.py.")
        _mark_kept(why)
        return
    removed, remaining = _remove_all(_stands)
    print(f"🧹 убрано временных каталогов: {removed}"
          + (f" · занято другим процессом, останутся до уборки janitor-stands.py: {len(remaining)}"
             if remaining else "")
          + (" (ожидание нарочной поломки подтвердилось — для уборки это не провал)"
             if _verdict is False and _break_confirmed() else "")
          + (" (приёмка принята, часть случаев не проверена — для уборки это не отказ)"
             if _verdict is False and _skips_confirmed() else ""))
    for p in remaining:
        print(f"   {p}")
    if _CALL_KEY is not None:
        previous = _previous_kept(_CALL_KEY, set(_KIND_GROUPS), before=None)
        if previous:
            print(f"📂 стенды прежних неудачных прогонов этого вызова сохранены: {len(previous)} "
                  f"(успех их не убирает; старые уберёт janitor-stands.py)")


# ═══ ПРИЗНАКИ «НУЖЕН»: стенд и подпапка черновой папки живут, пока нужны ═══════════════════
# «Нужен» = верен хоть один признак (правило — в шапке файла):
#   ① им пользуются сейчас ... правка внутри за последний час, идёт прогон (жив процесс из метки стенда)
#   ② он назван путём ........ в ОТКРЫТОЙ карточке (или её комментарии) или в записке за последние 7 суток
#   ③ хозяин объявил срок .... строка «держу до <дата UTC>: <зачем>» в карточке, записке (для черновых
#                              папок — ещё и в памяти роли); срок истёк — признак снят
# ⚖️ НАПРАВЛЕНИЕ ОШИБКИ выбрано заранее: ложное «нужен» безопасно (каталог остаётся), ложное «не нужен» —
# нет. Поэтому написаний пути несколько, а у чтения базы ТРИ исхода: прочитано · данных нет · не смог
# прочитать. Третье никогда не становится вторым: неудача чтения — исключение SignsUnreadable, и
# needed_signs() отвечает на него «нужен», а не «нигде не назван».
# Здесь только признаки. Уборку они не делают и уборку этого помощника (срок хранения) пока не меняют.

SIGN_FRESH_S = 3600                   # ① правка моложе — каталогом пользуются
SIGN_NOTE_DAYS = 7                    # ② записки за столько суток называют каталог
SIGN_WALK_LIMIT = 200_000             # ① предел записей обхода дерева; упёрся — «нужен: не досчитал»
SIGN_NAME_MIN = 12                    # имя каталога — отдельное написание пути, если не короче
SIGN_CLOSED_STATUSES = ("done", "dropped")   # карточка в этих статусах — не открытая
_HOLD_WORDS = re.compile(r"держу\s+до", re.IGNORECASE)
# ③ дата обязательна, час — по желанию; «UTC» принимается и без пробела, а его отсутствие не отменяет
# срок: в контуре время всегда UTC, и строгость здесь дала бы ложное «не нужен»
_HOLD_RE = re.compile(r"держу\s+до\s+(\d{4}-\d{2}-\d{2})(?:[ T]+(\d{1,2}):(\d{2}))?(?:\s*UTC)?",
                      re.IGNORECASE)
# SQL LIKE регистр кириллицы не сводит: «держу» и «Держу» ловятся общей частью, «ДЕРЖУ» — своей
_HOLD_LIKE = ("%ержу%", "%ЕРЖУ%")
_PID_ALIVE_CODE = 259                 # STILL_ACTIVE у GetExitCodeProcess
_NORM_CACHE: dict = {}                # исходный текст → сведённый (разделители и регистр); один на процесс


class SignsUnreadable(Exception):
    """База не прочиталась — признаки ② и ③ НЕ проверены (это не «данных нет»).

    errors — что именно не прочиталось, словами; partial — подписанные тексты, которые успели
    прочитаться (для показа; решать по ним об уборке нельзя)."""

    def __init__(self, errors, partial=()):
        super().__init__("; ".join(errors))
        self.errors = list(errors)
        self.partial = list(partial)


def _ro_connect(db_path):
    """Соединение СТРОГО на чтение: URI mode=ro и query_only. Нет файла — исключение, а не пустая база:
    sqlite3.connect() на отсутствующий путь без mode=ro молча создал бы новую пустую базу."""
    import urllib.parse
    p = Path(db_path)
    if not p.is_file():
        raise sqlite3.OperationalError("файла нет")
    uri = "file:" + urllib.parse.quote(p.resolve().as_posix(), safe="/:") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    con.execute("PRAGMA query_only = ON")
    return con


def _has_table(con, name: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                       (name,)).fetchone() is not None


def _memory_texts(con, texts: list, errors: list, holds_only: bool) -> None:
    """Память ролей (таблица phoenix): «память <РОЛЬ> · <раздел>». Ошибка — в errors, а не тишина."""
    try:
        for role, section, body in con.execute("SELECT role, section, body FROM phoenix ORDER BY role, section"):
            if holds_only and not _HOLD_WORDS.search(body or ""):
                continue
            texts.append((f"память {(role or '').upper()} · {section}", body or ""))
    except sqlite3.Error as e:
        errors.append(f"память ролей: {e}")


def reference_texts(db_path, *, days=SIGN_NOTE_DAYS, with_memory=False, now=None) -> list[tuple[str, str]]:
    """Тексты, где каталог может быть НАЗВАН (признак ②): [(подпись источника, текст)].

    «карточка #N» — открытая карточка (статус не done и не dropped): заголовок, тело, критерий приёмки,
    причина блокировки — и каждый её комментарий отдельным текстом; «записка #N» — записки за последние
    days суток (отсчёт от now, по умолчанию — сейчас); при with_memory — «память <РОЛЬ> · <раздел>».
    Записки — только из messages: свёртка ленты (messages-fold) не уносит записки моложе 7 суток,
    так что окно в days ≤ 7 суток целиком лежит в живой ленте.
    Пустой список — данных нет. Не прочиталось хоть что-то — SignsUnreadable (с прочитанным в .partial)."""
    stamp = time.time() if now is None else float(now)
    try:
        con = _ro_connect(db_path)
    except (sqlite3.Error, OSError) as e:
        raise SignsUnreadable([f"база {db_path}: {e}"]) from e
    texts: list = []
    errors: list = []
    open_cards = f"status NOT IN ({', '.join(repr(s) for s in SIGN_CLOSED_STATUSES)})"
    try:
        try:
            for cid, title, body, done_when, blocked in con.execute(
                    "SELECT id, title, body_md, done_when, blocked_reason FROM backlog "
                    f"WHERE {open_cards}"):
                texts.append((f"карточка #{cid}", "\n".join(x or "" for x in (title, body, done_when, blocked))))
        except sqlite3.Error as e:
            errors.append(f"карточки: {e}")
        try:
            for cid, body in con.execute(
                    "SELECT e.backlog_id, e.body_md "
                    "FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id "
                    f"WHERE b.{open_cards}"):
                texts.append((f"карточка #{cid}", body or ""))
        except sqlite3.Error as e:
            errors.append(f"комментарии карточек: {e}")
        try:
            for mid, body in con.execute(
                    "SELECT id, body_md FROM messages WHERE timestamp >= datetime(?, 'unixepoch', ?)",
                    (stamp, f"-{days} days")):
                texts.append((f"записка #{mid}", body or ""))
        except sqlite3.Error as e:
            errors.append(f"записки: {e}")
        if with_memory:
            _memory_texts(con, texts, errors, holds_only=False)
    finally:
        con.close()
    if errors:
        raise SignsUnreadable(errors, texts)
    return texts


def hold_texts(db_path, *, with_memory=False) -> list[tuple[str, str]]:
    """Тексты ЛЮБОГО возраста и статуса со словами «держу до» (признак ③): [(подпись, текст)].

    Карточки (все статусы — заголовок, тело, критерий, причина блокировки), их комментарии, записки
    из трёх таблиц: живая лента (messages), унесённые свёрткой ленты (messages_archive) и ретро-импорт
    прежних каналов (messages_history); при with_memory — память ролей. Архива и истории записок у
    контура может не быть — это «данных нет», а не ошибка; ошибка чтения СУЩЕСТВУЮЩЕЙ таблицы — в
    errors. Срок ограничивает сама дата в строке, а не возраст записки и не статус карточки. Ошибки —
    как у reference_texts(): SignsUnreadable, а не пустой список."""
    try:
        con = _ro_connect(db_path)
    except (sqlite3.Error, OSError) as e:
        raise SignsUnreadable([f"база {db_path}: {e}"]) from e
    texts: list = []
    errors: list = []
    like = " OR ".join(["body_md LIKE ?"] * len(_HOLD_LIKE))

    def take(label: str, text) -> None:
        if text and _HOLD_WORDS.search(text):
            texts.append((label, text))

    try:
        try:
            for cid, title, body, done_when, blocked in con.execute(
                    "SELECT id, title, body_md, done_when, blocked_reason FROM backlog"):
                take(f"карточка #{cid}", "\n".join(x or "" for x in (title, body, done_when, blocked)))
        except sqlite3.Error as e:
            errors.append(f"карточки: {e}")
        try:
            for cid, body in con.execute(f"SELECT backlog_id, body_md FROM backlog_events WHERE {like}", _HOLD_LIKE):
                take(f"карточка #{cid}", body)
        except sqlite3.Error as e:
            errors.append(f"комментарии карточек: {e}")
        for table in ("messages", "messages_archive", "messages_history"):
            try:
                if table != "messages" and not _has_table(con, table):
                    continue                  # архива и истории записок у контура может не быть — «данных нет»
                for mid, body in con.execute(f"SELECT id, body_md FROM {table} WHERE {like}", _HOLD_LIKE):
                    take(f"записка #{mid}", body)
            except sqlite3.Error as e:
                errors.append(f"записки ({table}): {e}")
        if with_memory:
            _memory_texts(con, texts, errors, holds_only=True)
    finally:
        con.close()
    if errors:
        raise SignsUnreadable(errors, texts)
    return texts


def path_spellings(path, *, with_name=True) -> list[str]:
    """Написания пути, по которым его ищут в тексте.

    Полный путь с «/» и с «\\» — и в том виде, как назван, и с раскрытыми ссылками и короткими именами;
    хвост из двух последних частей без диска (в записках пути пишут без диска: «github/s803»); имя
    каталога — если оно не короче SIGN_NAME_MIN знаков (with_name=False — без него: вызывающий ищет имя
    своим, более точным правилом). Сравнение без учёта регистра и вида разделителя (_spelled_in)."""
    forms: list = []
    for full in (os.path.abspath(path), os.path.realpath(path)):
        p = full.replace("\\", "/").rstrip("/")
        if p.startswith("//?/"):
            p = p[4:]
        parts = [x for x in os.path.splitdrive(p)[1].split("/") if x]
        cands = [p, p.replace("/", "\\")]
        if len(parts) >= 2:
            tail = "/".join(parts[-2:])
            cands += [tail, tail.replace("/", "\\")]
        if with_name and parts and len(parts[-1]) >= SIGN_NAME_MIN:
            cands.append(parts[-1])
        for c in cands:
            if c and c not in forms:
                forms.append(c)
    return forms


def _normalized(text: str) -> str:
    """Текст для сравнения с написанием: «\\» → «/», повторы «/» — один, регистр сведён."""
    got = _NORM_CACHE.get(text)
    if got is None:
        if len(_NORM_CACHE) > 50_000:
            _NORM_CACHE.clear()
        got = re.sub(r"/{2,}", "/", text.replace("\\", "/")).casefold()
        _NORM_CACHE[text] = got
    return got


def _spelled_in(norm_text: str, spellings) -> bool:
    """Есть ли в сведённом тексте хоть одно написание ЦЕЛИКОМ: «s803» не находится в «s8031» и в
    «s803.bak», а «…/scratchpad/w1» — в «…/scratchpad/w12». Перед написанием — не знак имени, после —
    не знак имени и не «.знак» (точка в конце фразы границу не портит)."""
    for sp in spellings:
        n = _normalized(sp)
        if not n or n not in norm_text:
            continue
        if re.search(r"(?<![\w.\-])" + re.escape(n) + r"(?![\w\-]|\.[\w\-])", norm_text):
            return True
    return False


def named_in(path, texts, *, with_name=True) -> list[str]:
    """Подписи текстов, где путь назван хоть одним написанием, — по порядку, без повторов."""
    spellings = path_spellings(path, with_name=with_name)
    found: list = []
    for label, text in texts:
        if label not in found and _spelled_in(_normalized(text or ""), spellings):
            found.append(label)
    return found


def _few(labels) -> str:
    return " · ".join(labels[:3]) + (f" и ещё {len(labels) - 3}" if len(labels) > 3 else "")


def sign_named(path, texts, *, with_name=True) -> str | None:
    """Признак ②: путь назван в одном из текстов (обычно — reference_texts()). Ответ — с подписью источника."""
    labels = named_in(path, texts, with_name=with_name)
    return f"назван путём: {_few(labels)}" if labels else None


def _hold_deadline(m) -> float | None:
    """Конец срока строки «держу до …» в секундах UTC; дата без часа — до конца этих суток UTC.
    Дата или час не существуют (2026-02-30, 25:00) — None: такой строкой срок не объявлен."""
    try:
        day = dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    if m.group(2) is None:
        return (day + dt.timedelta(days=1)).timestamp()
    hours, minutes = int(m.group(2)), int(m.group(3))
    if hours > 23 or minutes > 59:
        return None
    return (day + dt.timedelta(hours=hours, minutes=minutes)).timestamp()


def _line_holds(line: str, moment: float) -> list:
    """Неистёкшие сроки одной строки: [(конец срока, «держу до …» как написано)]."""
    found = []
    for m in _HOLD_RE.finditer(line):
        end = _hold_deadline(m)
        if end is not None and moment < end:
            found.append((end, m.group(0).strip()))
    return found


def hold_until(line: str, *, now=None) -> str | None:
    """Неистёкший срок «держу до …» в ОДНОЙ строке (самый поздний) — как написан; нет или истёк — None.
    Путь строки здесь не сверяется: это делает sign_hold() или вызывающий своим правилом ссылки."""
    found = _line_holds(line, time.time() if now is None else float(now))
    return max(found)[1] if found else None


def sign_hold(path, texts, *, now=None, with_name=True) -> str | None:
    """Признак ③: в ОДНОЙ строке текста есть написание пути и «держу до <ГГГГ-ММ-ДД>[ <ЧЧ:ММ>] UTC», и срок
    не истёк. Строка «держу до» без пути в ней — не признак; истёкший срок — не признак. Ответ — со сроком
    и подписью источника; срок самый поздний из найденных."""
    moment = time.time() if now is None else float(now)
    spellings = path_spellings(path, with_name=with_name)
    best = None
    for label, text in texts:
        if not text or not _HOLD_WORDS.search(text):
            continue
        for line in text.splitlines():
            if not _HOLD_WORDS.search(line) or not _spelled_in(_normalized(line), spellings):
                continue
            for end, phrase in _line_holds(line, moment):
                if best is None or end > best[0]:
                    best = (end, phrase, label)
    if best is None:
        return None
    return f"срок объявлен: «{best[1]}» — {best[2]}"


def _pid_alive(pid: int) -> bool:
    """Жив ли процесс — только спросить, ничего не посылая (на Windows os.kill его бы убил).
    Не узнать (нет прав на чужой процесс) — живым: ошибка в безопасную сторону."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = k.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5           # ERROR_ACCESS_DENIED: процесс есть, прав нет
        try:
            code = wintypes.DWORD()
            if not k.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == _PID_ALIVE_CODE
        finally:
            k.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def sign_live_run(path) -> str | None:
    """Признак ① (идёт прогон): в метке стенда номер процесса, и процесс жив. Метки нет — None;
    метка есть, но не читается — «нужен»: чей это прогон, не узнать."""
    marker = Path(path) / KEPT_MARKER
    if not os.path.lexists(marker):
        return None
    try:
        text = marker.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return f"нужен: метка стенда не читается ({e})"
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "pid" and value.strip().isdigit():
            pid = int(value.strip())
            if _pid_alive(pid):
                return f"идёт прогон: жив процесс {pid} из метки стенда"
    return None


def sign_in_use(path, *, now=None, window_s=SIGN_FRESH_S, limit=SIGN_WALK_LIMIT) -> str | None:
    """Признак ①: самая свежая правка внутри (файл или каталог, час — os.lstat каждого: запись каталога у
    файла, открытого на дописывание, отстаёт) моложе window_s, либо в метке стенда номер живого процесса.

    Обход не ходит за ссылки и соединения каталогов и останавливается на limit записях — упёрся: «нужен:
    не досчитал». Не читается часть дерева — «нужен»: свежесть непрочитанного не узнать. Каталога нет — None."""
    moment = time.time() if now is None else float(now)
    live = sign_live_run(path)
    if live:
        return live
    top = str(path)
    try:
        newest = os.lstat(top).st_mtime
    except FileNotFoundError:
        return None
    except OSError as e:
        return f"нужен: не читается {top} ({e.strerror or e})"

    def fresh(mtime: float, where: str) -> str | None:
        age = moment - mtime
        if age < window_s:
            return f"им пользуются: правка {max(age, 0) / 60:.0f} мин назад ({where})"
        return None

    said = fresh(newest, top)
    if said:
        return said
    seen = 0
    stack = [top]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as it:
                entries = list(it)
        except FileNotFoundError:
            return f"им пользуются: каталог исчез во время обхода ({folder})"
        except OSError as e:
            return f"нужен: часть дерева не читается ({folder}: {e.strerror or e})"
        for entry in entries:
            seen += 1
            if seen > limit:
                return f"нужен: не досчитал — в дереве больше {limit} записей, обход остановлен"
            try:
                st = os.lstat(entry.path)
                link = _is_link(entry)
            except FileNotFoundError:
                return f"им пользуются: исчезло во время обхода ({entry.path})"
            except OSError as e:
                return f"нужен: не читается {entry.path} ({e.strerror or e})"
            said = fresh(st.st_mtime, entry.path)
            if said:
                return said
            if not link and stat.S_ISDIR(st.st_mode):
                stack.append(entry.path)
    return None


CLEANUP_RULE_KEYS = ("stand-lives-while-needed", "own-scratch-folders")


def rules_allow_cleanup(db_path, keys=CLEANUP_RULE_KEYS) -> tuple[bool | None, str]:
    """Несёт ли свод правил контура (таблица rules его базы) ВСЕ ключи keys со status = 'active'.

    Уборка ненужного без слова владельца — порядок, который контур берёт из пакета правилами; контур, ещё
    не взявший их, живёт прежним порядком «удаление — только по слову владельца». Инструмент исполняет
    правило контура, а не решает за контур. Ответ — (вердикт, слова):
      True  — все ключи действуют;
      False — слова называют недостающие (нет в своде · снято, со статусом);
      None  — базу или таблицу rules прочитать не удалось, слова называют причину. Это не «правил нет»
              и не «правила есть»: вызывающий обязан остановиться. База открывается только на чтение."""
    keys = tuple(keys)
    try:
        con = _ro_connect(db_path)
    except (sqlite3.Error, OSError) as e:
        return None, f"база {db_path} не открылась: {e}"
    try:
        marks = ", ".join("?" * len(keys))
        rows = con.execute(f"SELECT rule_key, status FROM rules WHERE rule_key IN ({marks})", keys).fetchall()
    except sqlite3.Error as e:
        return None, f"таблица rules не читается: {e}"
    finally:
        con.close()
    status = {key: (state or "").strip().lower() for key, state in rows}
    absent = [k for k in keys if k not in status]
    retired = [f"{k} (status={status[k] or 'пусто'})" for k in keys if k in status and status[k] != "active"]
    if absent or retired:
        parts = ([f"нет в своде: {', '.join(absent)}"] if absent else []) + \
                ([f"снято: {', '.join(retired)}"] if retired else [])
        return False, " · ".join(parts)
    return True, f"в своде действуют: {', '.join(keys)}"


def needed_signs(path, *, db_path=None, now=None, with_memory=False, note_unchecked=False) -> list[str]:
    """Почему каталог НУЖЕН — причины человеческими словами; пустой список — не нужен ни по одному признаку.

    ① проверяется всегда; ② и ③ — по базе db_path (with_memory — ③ ищется и в памяти ролей).
    db_path=None — ② и ③ не проверялись: молча (только ①), а с note_unchecked=True — отдельной причиной
    «не проверены», и тогда список не пуст: непроверенное считается нужным.
    База не прочиталась — причина «базу прочитать не удалось — считаю нужным: …»: неудача чтения обязана
    останавливать удаление, а не читаться как «нигде не назван»."""
    reasons: list = []
    used = sign_in_use(path, now=now)
    if used:
        reasons.append(used)
    if db_path is None:
        if note_unchecked:
            reasons.append("признаки ② и ③ не проверены: база не названа — считаю нужным")
        return reasons
    try:
        refs = reference_texts(db_path, now=now)
        holds = hold_texts(db_path, with_memory=with_memory)
    except SignsUnreadable as e:
        reasons.append(f"базу прочитать не удалось — считаю нужным: {'; '.join(e.errors)}")
        return reasons
    for said in (sign_named(path, refs), sign_hold(path, holds, now=now)):
        if said:
            reasons.append(said)
    return reasons
