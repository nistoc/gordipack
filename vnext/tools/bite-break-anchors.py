# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ НАРОЧНЫХ ПОЛОМОК: vnext/tools/guard-break-anchors.py.

ЧТО ПРОВЕРЯЕТ. Проверка без запуска приёмок сверяет: каждая нетривиальная замена текста в приёмке (в реестре, в коде,
в вызове помощника, в лямбде) сверена с испытуемым файлом — образец стоит там ровно один раз — или снята поимённо, а
каждая приёмка с признаками поломок или хотя бы с одной нетривиальной заменой текста стоит в перечне
vnext/tools/break-anchors.tsv одной строкой состояния. Приёмка
строит маленькие деревья-подделки пакета во временном каталоге (tempfile.mkdtemp; после себя убирает только его) и
гоняет проверку ключом --pack: по одному случаю с каждой стороны каждой границы. Последний случай — на НАСТОЯЩЕМ
дереве пакета, отдельным процессом. Службу не зовёт и не требует.

ГДЕ ЖИВЁТ. В vnext/tools, рядом с проверкой: это инструмент самого пакета, в контур он не ставится. Проверка судит
приёмки vnext/prototype, поэтому образцы своих поломок эта приёмка сверяет сама — каждым прогоном, без ключа.

СЛУЧАИ (имя — как в наборах случаев реестра BREAKS ниже)
  count-0 · count-1 · count-2        образец найден 0 (отказ), 1 (проходит), 2 раза (отказ)
  chain-ok · chain-broken            две пары одной поломки: вторая находится только после первой замены (проходит);
                                     первая замена уничтожает образец второй (отказ)
  empty                              пустой образец — отказ
  outside-signs · outside-plain      приёмка вне перечня: с признаками (отказ); без признаков и без нетривиальных
                                     замен (не судится — проходит, в счёт отбора не входит)
  nosign-outside · nosign-check-ok · nosign-check-gone
                                     приёмка без признаков с нетривиальной заменой: вне перечня — отказ; в check с
                                     «файл=» — образец сверен (проходит); образец найден 0 раз — отказ
  nosign-none-aside · nosign-none-left
                                     та же приёмка в none: замена снята «мимо=» (проходит); после «мимо=» осталась
                                     другая замена (отказ)
  sub-only-outside · sub-only-skip   приёмка без признаков только с re.sub: вне перечня — отказ (re.sub входит в счёт
                                     отбора); в skip — проходит (в check не годится: прочитанных образцов ноль)
  skip-read · skip-unread            skip у читаемой (отказ) и у нечитаемой (проходит)
  ci-present · ci-absent             ci при запуске в строке run: ci.yml (проходит) и без него (отказ; имя — только в name:)
  twin-bare · twin-pinned            файл в двух местах без уточнения (отказ) и с «файл=» (проходит)
  scripts-copy                       копия в scripts/ и в другом месте — берётся scripts/<имя> (проходит)
  dot-dir-copy · plain-dir-copy      копия файла в каталоге с точкой в начале имени, в корне и в глубине, — не пакет
                                     (проходит); та же копия в каталоге без точки — отказ остаётся
  own-dot-dirs                       файл в своём каталоге пакета с точкой (.github, .githooks, .claude-plugin)
                                     находится по имени (проходит)
  two-states                         две строки состояния — отказ
  rotten-missing · rotten-found · rotten-nobreak · rotten-nodate · rotten-expired
                                     образца нет (проходит, число напечатано) · снова находится (отказ) · поломки нет
                                     в реестре (отказ) · срока нет (отказ) · срок вышел (проходит, «СРОК ВЫШЕЛ»)
  rotten-skip · rotten-orphan        rotten у приёмки в skip и у приёмки без строки состояния — отказ (по другую
                                     сторону границы — rotten-missing: у приёмки в check проходит)
  rotten-reason                      строка rotten в выводе несёт свою причину из перечня
  times-equal · times-two · times-less · times-more · times-single · times-absent
                                     «раз=ПОЛОМКА:N»: найдено ровно N (проходит, число стоит в итоговой строке) · две
                                     поломки в одном поле (проходит) · найдено меньше N и больше N (отказ) · «раз=» у
                                     поломки с одним вхождением (отказ) · без «раз=» тот же образец в N местах (отказ)
  times-one · times-nan · times-shape · times-unknown · times-rotten · times-dup
                                     N=1, N не число, нет «:N» (отказ) · имя не из прочитанных поломок (отказ) ·
                                     «раз=» вместе со строкой rotten у той же поломки (отказ) · поломка дважды (отказ)
  unread-equal · unread-differ       «не-прочитано=» равно и не равно числу непрочитанных записей
  plain-refused · plain-declared     запись «имя не файл, однострочный образец, замена, случаи»: молча не проходит —
                                     отказ по счёту; с «не-прочитано=1» проходит, число стоит в итоговой строке
  place-ok · place-gone              имя файла с приставкой места «service:helm.py»: образец на месте (проходит)
                                     и испорчен (отказ называет приёмку, поломку и файл)
  triples-ok · triples-gone · triples-chain · triples-bare
                                     список троек «файл, образец, замена»: вложенный — на месте, испорчен, две тройки
                                     одного файла по порядку; запись — сам список троек
  aside-ok · aside-absent · aside-unknown
                                     реестр-карта «поломка → случаи»: с «мимо=» проходит, без него — отказ по счёту;
                                     «мимо=» с именем, которого нет в приёмке, — отказ
  no-table · no-check · no-anchors   перечня нет · строк check ноль · образцов сверено ноль — отказ, не успех
  summary                            итоговая строка с числами
  no-pack                            нет каталога пакета — код 2
 Замены в коде (у случая «в счёт» перечень объявляет «не-прочитано=1» — случай проходит, число стоит в итоге)
  const-ok · const-gone              замена-константа в функции: образец на месте (проходит) и испорчен (отказ, метка —
                                     имя функции)
  nearest-ok · branch-counted        имя по ближайшему присваиванию (проходит; первое присваивание испорчено) · имя,
                                     переприсвоенное в условной ветке выше, — в счёт
  loop-rebound                       замена в теле цикла, имя связано в этом цикле ещё раз — в счёт
  trivial-skipped · trivial-ifexp · nontrivial-read
                                     «\r\n» → «\n» и «\n» → («\r\n» if … else «\n») — не замена; «ONE» → «OFF» (3 знака)
                                     — образец
  os-replace · inner-arg · site-chain
                                     os.replace — не замена · замена внутри аргумента другой — не замена · цепочка
                                     .replace().replace() — одна поломка, вторая пара в правленом тексте
  sub-counted                        re.sub — вид R, только в счёт
  lambda-key-ok · lambda-key-gone    лямбда — значение словаря-реестра: метка — ключ словаря; на месте и испорчена
  helper-ok · helper-gone · helper-unknown · helper-empty
                                     вызов помощника: образец на месте · испорчен (отказ, метка swap#1) · невычислим (в
                                     счёт, --list называет метку) · пустой образец по умолчанию — вызов без поломки
                                     (--list печатает число вызовов без поломки)
  helper-uncalled · helper-uncalled-aside
                                     помощник без единого вызова в модуле — метка в счёт; снят «мимо=» — не в счёте
  helper-transitive-ok · helper-transitive-gone
                                     переходный помощник: функция передаёт свой параметр помощнику
  helper-list-ok · helper-list-gone  помощник с параметром-списком пар: аргумент читается как запись
  usage-ok · usage-gone              реестр по употреблению (имя без BREAK): цикл над ним кормит замену
  aside-area · aside-helper          «мимо=» снимает область и помощника: их невычислимое не в счёте
  fields-ok · fields-gone · fields-missing · fields-none-named · fields-none-unnamed · fields-keys
                                     «поля=»: на месте · испорчено · места нет (в счёт) · None на месте образца назван
                                     в «без-образца=» и не назван (отказ) · ключи словарей dict(…)
  none-named · none-unnamed          запись без образца названа в «без-образца=» (проходит) и не названа (отказ)
  fails-ok · fails-unknown · fails-short
                                     «поломок=»: сходится · имя не из реестра (отказ) · меток меньше записей (отказ)
  none-clean · none-readable · none-noreason
                                     строка none: чистая (проходит, --list печатает причину) · с читаемым образцом
                                     (отказ) · без причины (отказ)
  func-no-replace · func-with-replace
                                     функция по признаку 3 без замены — метка в счёт; с заменой — образец
  sign4-outside                      приёмка с одним помощником замены (четвёртый признак) вне перечня — отказ
  bytes-ok · bytes-bad               байтовый образец читается как UTF-8; не читается — в счёт
  const-used · const-unused          реестр-константа: стоит образцом в замене (прочитан) и нигде (в счёт)
  at-path · at-unknown               «файл=…,ИМЯ@путь»: образцы ИМЯ ищутся в своём пути · имени нет — отказ
  fstring-ok · fstring-conversion · index-ok · index-bad · derived-ok
                                     f-строка без формата вычисляется, с !r — в счёт · ИМЯ[i] вычисляется, вне длины —
                                     в счёт · константа.replace(конст, конст) вычисляется
 Шесть условий правила ближайшего присваивания
  reg-mutated-item · reg-mutated-call
                                     реестр правится после определения (ИМЯ[k] = …, .update в функции) — целиком в счёт
  param-shadow · free-module · local-later
                                     граница функции: параметр с именем модуля — транзит; несвязанное в функции — из
                                     модуля; связанное в функции ниже места — в счёт, модуль не берётся
  loop-over-old · unpack-local · unpack-stmt · loop-uncomputable
                                     заголовок for и распаковка — связывания: над циклом «old = …» не берётся;
                                     источник — локальный список; распаковка кортежа; источник невычислим — в счёт
  default-passed · default-used      значение по умолчанию: при переданном аргументе не читается; без него — читается
  free-once · free-twice · free-loop свободное имя лямбды в момент вызова: связано один раз — значение; дважды и
                                     заголовком цикла — в счёт
  walrus-bound · walrus-free · with-bound · with-free · aug-bound · aug-free · match-bound · match-free
                                     «:=», «with … as», «+=», захват match связывают имя (в счёт) — и не связывают чужое
  except-*, import-*, del-*, def-*, class-*, nonlocal-*, global-* (bound · free) · ann-bound · ann-free
                                     остальные связывания: выше места связывают имя (в счёт), чужое имя — не мешают;
                                     global в функции делает имя модуля невычислимым; присваивание с пометкой типа —
                                     простое присваивание
  reg-append · reg-extend · reg-insert · reg-pop · reg-setdefault · reg-del · reg-aug (и каждая -other)
                                     правка реестра каждой формой — реестр целиком в счёт; та же правка чужого имени —
                                     реестр читается
  star-ok · star-gone · star-trivial · star-unknown
                                     X.replace(*ИМЯ): пара из имени модуля читается (образец на месте — прошло,
                                     испорчен — отказ), тривиальная пара — не замена, звёздочка от параметра — в счёт
  reshape-ok · reshape-loop · reshape-wide · reshape-short · reshape-short-loop · reshape-short-plain
                                     «ИМЯ = ИМЯ.replace(концы строк)» под if и распаковкой в цикле — правка формы,
                                     поиск идёт выше (читается); длинная правка и короткая правка других знаков
                                     («ON» → «GO») — связывание (в счёт); та же короткая правка без условия у
                                     константы вычисляется, и отказ называет настоящий образец
  comp-walrus-bound · comp-walrus-free · comp-walrus-lambda
                                     «:=» внутри включения связывает имя объемлющей области (в счёт); другое имя и
                                     «:=» в лямбде внутри включения его не связывают (образец читается)
  head-def-default · head-def-kwonly · head-lambda-default · head-decorator · head-class-base ·
  head-class-keyword · head-lambda-nested · head-mutation · head-other-name · head-lambda-body ·
  head-method-default
                                     заголовок вложенной def, лямбды или класса исполняется в объемлющей области:
                                     «:=» и правка в значении по умолчанию, декораторе, базе и ключе класса, в
                                     заголовке вложенной туда лямбды — в счёт; другое имя, тело лямбды и значение
                                     по умолчанию метода (исполняется в теле класса) — образец читается
  comp-lambda-default · comp-mutation · comp-mutation-own
                                     включение исполняется на месте: «:=» в заголовке лямбды внутри него и вызов
                                     правящего метода у имени области — в счёт; правка переменной самого
                                     включения — образец читается
  sites-print                        --sites печатает замену: строка, область, вид, метка, образец, сколько найден
 Правки копии службы (приёмка bite-mast.py вне перечня зовёт build_broken_service; исходник — Hull.cs)
  svc-ok · svc-gone · svc-twice      образец стоит в исходнике службы один раз (проходит), ни разу и дважды (отказ:
                                     приёмка со строкой, файл, начало образца)
  svc-chain · svc-own-copies         образец второй правки появляется после первой (проходит) · первая правка стёрла
                                     образец второй, но в исходнике он есть — у каждой своя копия (проходит)
  svc-no-file                        правка называет файл, которого в исходниках службы нет, — отказ
  svc-prefix · svc-star · svc-maker · svc-maker-ok
                                     читаются и отвергаются при испорченном образце: «место:файл», «*ИМЯ» в кортеже,
                                     вызов функции, возвращающей правку; последняя проходит при образце на месте
  svc-unread · svc-unread-row · svc-row-extra · svc-row-reason · svc-row-alien
                                     образец невычислим: без строки service — отказ, со строкой — проходит и
                                     печатает причину; строка при прочитанных правках, строка без причины и строка
                                     у приёмки, которая копию службы не собирает, — отказ
  svc-named · svc-path               файл службы назван, а правки к нему не прочитано — отказ; имя в пути («/») — нет
  svc-nothing                        копия службы собирается, а правок не нашлось ни одной — отказ
  svc-alias                          build_broken_service взята под другим именем — отказ, а не «службу не собирает»
  real-pack                          настоящее дерево пакета — код 0 (отдельный процесс)

НАРОЧНЫЕ ПОЛОМКИ (реестр BREAKS: «файл, список пар, набор случаев»; копия проверки во временном каталоге, образец
обязан лечь ровно один раз — иначе «НЕ ПРОВЕРЕНО» и код 2). Каждая обязана провалить РОВНО названные случаи на
деревьях-подделках; прогон без ключа гоняет и случаи, и все поломки. У каждого правила чтения — своя поломка:
первое присваивание вместо ближайшего, составной оператор не связывает, цикл не проверяется, тривиальность шире или
выключена, os.replace и замена в аргументе читаются, цепочка рвётся, re.sub не в счёте, метка лямбды — область,
вызовы помощников не читаются, переходность и параметр-список выключены, реестр по употреблению не читается, «мимо=»
не снимает область или помощника, «поля=», dict(…), «без-образца=», «поломок=», строка none, метка функции по
признаку 3, отбор только по признакам и отбор без условия, байты, реестр-константа, «ИМЯ@путь», f-строка, индекс,
вычисленная замена, правка
реестра, параметр после модуля, локальное имя, заголовок for, распаковка, невычислимый источник, значение по
умолчанию, свободное имя в момент определения, «:=», «with … as», «+=», захват match, --sites, --list, итоговые числа;
помощник без вызова и «мимо=» у него, число вызовов без поломки в --list, каждый метод правки реестра (.append,
.extend, .insert, .pop, .setdefault), del и += у реестра, связывания «except … as», «import … as», del, global,
nonlocal, def и class того же имени, присваивание с пометкой типа; звёздочка в замене не вычисляется; правка формы
считается связыванием; «:=» внутри включения не связывает, обход включения входит в тело лямбды, граница правки
формы — длина замены, а не концы строк; заголовок вложенной области не разбирается, заголовок лямбды внутри
включения не обходится, правка внутри включения не замечается, правка переменной самого включения считается
правкой имени области; строка rotten печатается без причины; поле «раз=» не читается. Отдельной поломки у четвёртого
признака нет: помощник находится только по замене, параметр которой стоит образцом, а такая замена сама входит в
счёт отбора — выключенный признак ничего не меняет. Правки копии службы: правило выключено, два вхождения считаются за
одно, правки выше не накладываются, исходник не смотрится, нет файла — нет отказа, приставка, звёздочка и функция не
читаются, непрочитанное не сверяется с перечнем, названный файл, сборка без правок и другое имя сборки не замечаются, имя в пути
считается правкой, причина и хозяин строки service не проверяются.

КОДЫ ВЫХОДА: 0 — всё прошло · 1 — есть провал · 2 — провалов нет, но поломка не легла (НЕ ПРОВЕРЕНО).

    python vnext/tools/bite-break-anchors.py
"""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PACK = HERE.parent.parent
sys.path.insert(0, str(PACK / "vnext" / "prototype"))
import mezo_stand  # noqa: E402 — уборка временного каталога, которая называет, чего убрать не смогла
GUARD_NAME = "guard-break-anchors.py"
TOOL = PACK / "vnext" / "tools" / GUARD_NAME
FILL = 'out["unread"].append((name, "site", "функция по признаку 3 без замены текста и вызова помощника"))'
BINDERS = "        elif isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.AsyncFor, ast.NamedExpr)):"
MUT_LINE = ('MUTATORS = frozenset(("update", "append", "extend", "insert", "pop", "setdefault", "clear", "remove", '
            '"popitem"))')
UNCALLED = "            if name not in aside and not self.calls.get(name):"
# случаи правки реестра каждой формой (подделки — REG_FORMS ниже) и связывания имени выше места (NAME_FORMS)
REG_CASES = {f"reg-{form}" for form in ("append", "extend", "insert", "pop", "setdefault", "del", "aug")}
BOUND_CASES = {f"{form}-bound" for form in ("except", "import", "del", "def", "class", "nonlocal", "global")}
# случаи о правках копии службы, у которых вывод проверки зависит от чтения приёмки
SVC_CASES = {f"svc-{name}" for name in ("ok", "gone", "twice", "chain", "own-copies", "no-file", "prefix", "star", "maker",
                                        "maker-ok", "unread", "unread-row", "row-extra", "row-reason", "row-alien", "named",
                                        "path", "nothing", "alias")}


def drop_mutator(method, also=frozenset()):
    """Поломка: метод правки реестра выпадает из перечня правок; also — случаи вне реестра, которые держатся
    на том же методе."""
    return (GUARD_NAME, [(MUT_LINE, MUT_LINE.replace(f'"{method}", ', ""))], {f"reg-{method}"} | set(also),
            f".{method}() у реестра не считается правкой")

# Нарочные поломки проверки: имя → (файл, [(образец, замена)], {случаи, которые обязаны провалиться}, что ломаем)
BREAKS = {
    "at-least-one": (GUARD_NAME, [("                if n is not None and n != need:",
                                   "                if n is not None and n < 1:")],
                     {"count-2", "times-less", "times-more", "times-single", "times-absent"},
                     "≥1 вместо ровно 1 (и вместо ровно N по «раз=»)"),
    "times-unread": (GUARD_NAME, [('        times, errors = parse_times(fields.get("раз", ""))',
                                   "        times, errors = {}, []")],
                     {"times-equal", "times-two", "times-less", "times-more", "times-single", "times-one", "times-nan",
                      "times-shape", "times-unknown", "times-rotten", "times-dup"},
                     "поле «раз=» не читается"),
    "pairs-on-source": (GUARD_NAME, [("                    texts = {r: t.replace(old, new) for r, t in texts.items()}",
                                      "                    pass")],
                        {"chain-ok", "chain-broken", "triples-chain", "site-chain", "helper-list-ok"},
                        "пары одной поломки считаются в исходном тексте"),
    "ci-unchecked": (GUARD_NAME, [("            if runs is None or not re.search(",
                                   "            if False and not re.search(")],
                     {"ci-absent"}, "строка ci не сверяется с ci.yml"),
    "skip-read-passes": (GUARD_NAME, [('            if got["groups"]:', "            if False:")],
                         {"skip-read"}, "skip у читаемой пропускается"),
    "outside-passes": (GUARD_NAME, [('            fail(acc, "—", f"vnext/prototype/{acc}", '
                                     '"приёмка с заменами или признаками поломок не стоит в перечне")',
                                     "            pass")],
                       {"outside-signs", "sign4-outside", "nosign-outside", "sub-only-outside"},
                       "приёмка вне перечня пропускается"),
    "rotten-found-passes": (GUARD_NAME, [("            elif all(c[3] == 1 for c in counts[brk]):",
                                          "            elif False:")],
                            {"rotten-found"}, "найденный rotten пропускается"),
    "empty-passes": (GUARD_NAME, [("                if not old.strip():", "                if False:")],
                     {"empty"}, "пустой образец считается как обычный"),
    "twin-first": (GUARD_NAME, [("        if len(found) == 1:\n            return found, None",
                                 "        if found:\n            return sorted(found)[:1], None")],
                   {"twin-bare", "plain-dir-copy"}, "файл в двух местах — берётся первый"),
    "dot-dirs-walked": (GUARD_NAME, [(" and (not d.startswith(\".\") or d in PACK_DOT_DIRS)]", "]")],
                        {"dot-dir-copy"}, "каталоги с точкой в начале имени снова идут в указатель имён"),
    "own-dot-dirs-dropped": (GUARD_NAME, [("(not d.startswith(\".\") or d in PACK_DOT_DIRS)",
                                           "not d.startswith(\".\")")],
                             {"own-dot-dirs"}, "свои каталоги пакета с точкой отброшены вместе с чужими"),
    "scripts-ignored": (GUARD_NAME, [('        if (self.pack / "scripts" / tail).is_file():', "        if False:")],
                        {"scripts-copy"}, "копия scripts/<имя> не предпочитается"),
    "expired-fails": (GUARD_NAME, [('                late = r["until"] is not None and r["until"] < today',
                                    '                late = r["until"] is not None and r["until"] < today\n'
                                    '                if late:\n'
                                    '                    fail(acc, brk, TABLE_NAME, "срок вышел")')],
                      {"rotten-expired", "summary"}, "вышедший срок rotten роняет проверку"),
    "unread-unchecked": (GUARD_NAME, [('        if len(got["unread"]) != want_unread:', "        if False:")],
                         {"unread-differ", "plain-refused", "aside-absent", "fields-missing"},
                         "«не-прочитано=» не сверяется"),
    "no-table-passes": (GUARD_NAME, [('        fail("—", "—", table_path.as_posix(), "перечня нет — сверять не по чему")',
                                      "        pass")],
                        {"no-table"}, "перечня нет — успех"),
    "zero-check-passes": (GUARD_NAME, [('        fail("—", "—", TABLE_NAME, "строк check ноль — сверять нечего")',
                                        "        pass")],
                          {"no-check"}, "строк check ноль — не отказ"),
    "zero-anchors-passes": (GUARD_NAME, [('        fail("—", "—", TABLE_NAME, "образцов сверено ноль — успехом это не '
                                          'считается")', "        pass")],
                            {"no-anchors"}, "образцов сверено ноль — не отказ"),
    "two-states-pass": (GUARD_NAME, [("        if len(rows) > 1:", "        if False:")],
                        {"two-states"}, "две строки состояния не замечаются"),
    "rotten-nobreak-passes": (GUARD_NAME, [("            if brk not in counts:\n                fail(",
                                            "            if brk not in counts:\n                (lambda *a: None)(")],
                              {"rotten-nobreak"}, "rotten с поломкой не из реестра пропускается"),
    "nodate-passes": (GUARD_NAME, [('            if row["until"] is None:', "            if False:")],
                      {"rotten-nodate"}, "rotten без срока пропускается"),
    "rotten-anywhere": (GUARD_NAME, [('        if r["acc"] and (r["acc"] not in states '
                                      'or states[r["acc"]][0]["state"] != "check"):', "        if False:")],
                        {"rotten-skip", "rotten-orphan"}, "rotten принимается у любой приёмки"),
    "plain-silent": (GUARD_NAME, [('    return ("read", groups) if groups else ("unread", [])',
                                   '    return ("read", groups) if groups else (\n'
                                   '        "unread" if any(isinstance(x, str) and x[:1] == " " for x in rec) '
                                   'else "other", [])')],
                     {"plain-refused", "plain-declared", "aside-absent"}, "запись без кода проходит молча"),
    "place-unread": (GUARD_NAME, [('    name = PLACE_RE.sub("", value, count=1)', "    name = value")],
                     {"place-ok", "place-gone"}, "приставка места не снимается — запись не читается"),
    "nested-triples-unread": (GUARD_NAME, [("        elif is_triple_list(x):", "        elif False:")],
                              {"triples-ok", "triples-gone", "triples-chain"}, "вложенный список троек не читается"),
    "bare-triples-unread": (GUARD_NAME, [("    if is_triple_list(items):", "    if False:")],
                            {"triples-bare"}, "запись — сам список троек — не читается"),
    "aside-ignored": (GUARD_NAME, [("            if name in aside:", "            if False:")],
                      {"aside-ok", "none-clean"}, "поле «мимо=» не снимает реестр"),
    "aside-unknown-passes": (GUARD_NAME, [('            if reg not in got["regs"] and reg not in got["areas"] '
                                          'and reg not in got["helpers"]:', "            if False:")],
                             {"aside-unknown"}, "«мимо=» с именем, которого нет, пропускается"),
    "unread-total-lost": (GUARD_NAME, [('        stat["unread"] += len(records_unread)', "        pass")],
                          {"plain-declared", "summary", "const-unused", "reg-mutated-item", "reg-mutated-call"}
                          | REG_CASES, "число непрочитанных записей не доходит до итоговой строки"),
    # ── замены в коде, вызовы помощников, лямбды ──
    "first-wins": (GUARD_NAME, [("                for sib in reversed(block[:i]):",
                                 "                for sib in block[:i]:")],
                   {"nearest-ok", "unpack-stmt", "branch-counted", "walrus-bound", "with-bound", "aug-bound",
                    "match-bound", "ann-bound", "comp-walrus-bound", "reshape-short-plain"}
                   | BOUND_CASES - {"global-bound"}
                   | {"comp-lambda-default", "comp-mutation", "head-class-base", "head-class-keyword",
                      "head-decorator", "head-def-default", "head-def-kwonly", "head-lambda-default",
                      "head-lambda-nested", "head-mutation"},
                   "первое присваивание выше места вместо ближайшего"),
    "compound-ignored": (GUARD_NAME, [('        return ("unresolved", f"имя связано выше внутри {binder_word(sib)}: '
                                       '{binder_word(owners[-1])}")', "        return None")],
                         {"branch-counted", "walrus-bound", "match-bound", "except-bound", "reshape-wide", "reshape-short",
                          "comp-walrus-bound"}
                         | {"comp-lambda-default", "head-class-base", "head-class-keyword", "head-decorator",
                            "head-def-default", "head-def-kwonly", "head-lambda-default", "head-lambda-nested"},
                         "составной оператор выше места имя не связывает"),
    "loop-check-off": (GUARD_NAME, [('                return "имя связано ещё раз в том же цикле"',
                                     "                return None")],
                       {"loop-rebound", "reshape-short-loop"}, "второе связывание в том же цикле не замечается"),
    "trivial-counted": (GUARD_NAME, [("        return a is not None and b is not None and all(len(x) <= TRIVIAL_LEN "
                                      "for x in a | b)", "        return False")],
                        {"trivial-skipped", "trivial-ifexp", "skip-unread", "summary", "reshape-ok", "reshape-loop"},
                        "тривиальная замена считается поломкой"),
    "trivial-wide": (GUARD_NAME, [("TRIVIAL_LEN = 2 ", "TRIVIAL_LEN = 3 ")],
                     {"nontrivial-read"}, "тривиальной считается замена до 3 знаков"),
    "ifexp-off": (GUARD_NAME, [("        if isinstance(node, ast.IfExp) and depth < 4:", "        if False:")],
                  {"trivial-ifexp", "reshape-loop"}, "«\\r\\n» if … else «\\n» не считается тривиальной"),
    "os-off": (GUARD_NAME, [('                if isinstance(base, ast.Name) and base.id == "os":',
                             "                if False:")],
               {"os-replace"}, "os.replace считается заменой текста"),
    "inner-arg-off": (GUARD_NAME, [("                    return True\n            child, q = q, self.parent.get(q)",
                                    "                    return False\n            child, q = q, self.parent.get(q)")],
                      {"inner-arg"}, "замена внутри аргумента другой считается отдельной поломкой"),
    "chain-split": (GUARD_NAME, [("                while self.is_replace(links[-1].func.value):",
                                  "                while False:")],
                    {"site-chain"}, "цепочка .replace().replace() — только последнее звено"),
    "sub-ignored": (GUARD_NAME, [('c.func.attr in ("sub", "subn")', "c.func.attr in ()")],
                    {"sub-counted", "sub-only-outside"}, "re.sub не входит в счёт"),
    "lambda-label-area": (GUARD_NAME, [("                            key = kv if isinstance(kv, str) else None",
                                        "                            key = None")],
                          {"lambda-key-ok", "lambda-key-gone"}, "метка лямбды-значения словаря — область, не ключ"),
    "calls-unread": (GUARD_NAME, [("        calls = self.helper_calls(helpers)", "        calls = []")],
                     {"helper-ok", "helper-gone", "helper-unknown", "helper-transitive-ok", "helper-transitive-gone",
                      "helper-list-ok", "helper-list-gone", "default-passed", "default-used", "helper-empty",
                      "reshape-ok", "reshape-loop"},
                     "вызовы помощников не читаются"),
    "no-transitive": (GUARD_NAME, [("        changed = True\n        while changed:",
                                    "        changed = False\n        while changed:")],
                      {"helper-transitive-ok", "helper-transitive-gone"}, "переходный помощник не находится"),
    "list-helper-off": (GUARD_NAME, [("                return self.param_spec(res[1], root.id, True)",
                                      '                return {"kind": "U", "why": "поломка"}')],
                        {"helper-list-ok", "helper-list-gone", "reshape-loop"},
                        "параметр-список не делает функцию помощником"),
    "usage-off": (GUARD_NAME, [('                return {"kind": "G", "reg": root.id}',
                                '                return {"kind": "U", "why": "поломка"}')],
                  {"usage-ok", "usage-gone"}, "реестр по употреблению не читается"),
    "aside-area-off": (GUARD_NAME, [('            if s["area"] in aside:', "            if False:")],
                       {"aside-area", "nosign-none-aside"}, "«мимо=» не снимает область"),
    "aside-helper-off": (GUARD_NAME, [('            if c["helper"] in aside:', "            if False:")],
                         {"aside-helper"}, "«мимо=» не снимает помощника"),
    "fields-off": (GUARD_NAME, [("                self.read_records(name, value, stmt.value, fields.get(name), "
                                 "lambda_keys, out, reached)",
                                 "                self.read_records(name, value, stmt.value, None, lambda_keys, out, "
                                 "reached)")],
                   {"fields-ok", "fields-gone", "fields-missing", "fields-none-named", "fields-none-unnamed",
                    "fields-keys"}, "«поля=» не действует"),
    "dict-call-off": (GUARD_NAME, [('            if isinstance(f, ast.Name) and f.id == "dict" and not node.args '
                                    'and all(k.arg for k in node.keywords):', "            if False:")],
                      {"fields-keys"}, "dict(k=v) не вычисляется"),
    "none-unchecked": (GUARD_NAME, [("            if label not in declared and key not in declared:",
                                     "            if False:")],
                       {"none-unnamed", "fields-none-unnamed"}, "запись без образца не обязана стоять в «без-образца="),
    "fails-key-unchecked": (GUARD_NAME, [("                    if name not in keys:", "                    if False:")],
                            {"fails-unknown"}, "имя «без-образца=» не сверяется с реестром «поломок="),
    "fails-count-unchecked": (GUARD_NAME, [("                if len(labels) + len(declared) < count:",
                                            "                if False:")],
                              {"fails-short"}, "меток меньше записей «поломок=» — не отказ"),
    "none-readable-passes": (GUARD_NAME, [("            if any(left):", "            if False:")],
                             {"none-readable", "nosign-none-left"}, "строка none при читаемом образце проходит"),
    "none-reason-optional": (GUARD_NAME, [("            if not words:", "            if False:")],
                             {"none-noreason"}, "строка none без причины проходит"),
    "func-label-off": (GUARD_NAME, [("                " + FILL, "                pass")],
                       {"func-no-replace"}, "функция по признаку 3 без замены не в счёте"),
    "func-label-always": (GUARD_NAME, [("bare.get(fn.name, True) and not any(self.within(n, fn) for n in touched)",
                                        "True")],
                          {"func-with-replace"}, "функция по признаку 3 в счёте и с заменой"),
    "signs-only": (GUARD_NAME, [('if any(r["signs"]) or r["nontrivial"]]', 'if any(r["signs"])]')],
                   {"nosign-outside", "sub-only-outside"},
                   "возвращено условие «судится только приёмка с признаками»"),
    "judge-all": (GUARD_NAME, [('if any(r["signs"]) or r["nontrivial"]]', "if True]")],
                  {"outside-plain", "svc-ok", "svc-chain", "svc-own-copies", "svc-maker", "svc-maker-ok", "svc-unread-row",
                   "svc-path"}, "судится и приёмка без признаков и без замен"),
    "rotten-reason-off": (GUARD_NAME, [(""" + f" · причина: {r['reason']}")""", ")")],
                          {"rotten-reason"}, "строка rotten печатается без причины"),
    "bytes-off": (GUARD_NAME, [('                    return node.value.decode("utf-8"), None',
                                '                    return UNRESOLVED, "поломка"')],
                  {"bytes-ok"}, "байтовый образец не читается"),
    "const-always-unread": (GUARD_NAME, [("            if name not in reached:", "            if True:")],
                            {"const-used"}, "реестр-константа в счёте, даже стоя образцом"),
    "const-ignored": (GUARD_NAME, [("            if name not in reached:", "            if False:")],
                      {"const-unused"}, "неиспользованный реестр-константа не в счёте"),
    "at-ignored": (GUARD_NAME, [("            pinned = [p for n in sorted(names) if n in named for p in named[n]] "
                                 "or plain", "            pinned = plain")],
                   {"at-path"}, "уточнение ИМЯ@путь не действует"),
    "at-unknown-passes": (GUARD_NAME, [('            if not any(name in g[3] for g in got["groups"]):',
                                        "            if False:")],
                          {"at-unknown"}, "ИМЯ@ с неизвестным именем проходит"),
    "fstring-off": (GUARD_NAME, [("        if isinstance(node, ast.JoinedStr):", "        if False:")],
                    {"fstring-ok"}, "f-строка не вычисляется"),
    "fstring-conversion-ignored": (GUARD_NAME, [("part.conversion == -1 and part.format_spec is None", "True")],
                                   {"fstring-conversion"}, "вставка f-строки с !r вычисляется как без него"),
    "index-off": (GUARD_NAME, [("            if isinstance(base, (tuple, list)) and i is not None "
                                "and -len(base) <= i < len(base):", "            if False:")],
                  {"index-ok"}
                  | {"comp-mutation-own"}, "ИМЯ[i] не вычисляется"),
    "derived-off": (GUARD_NAME, [("                if isinstance(recv, str):\n"
                                  "                    args = [self.ev(a)[0] for a in node.args]",
                                  "                if False:\n"
                                  "                    args = [self.ev(a)[0] for a in node.args]")],
                    {"derived-ok", "reshape-short-plain"}, "константа.replace(конст, конст) не вычисляется"),
    "replace-sites-off": (GUARD_NAME, [("        sites = self.collect_sites()", "        sites = []")],
                          {"aside-area", "aside-helper", "at-path", "aug-bound", "aug-free", "branch-counted",
                           "bytes-bad", "const-gone", "const-ok", "const-used", "default-passed", "default-used",
                           "derived-ok", "free-loop", "free-module", "free-once", "free-twice", "fstring-conversion",
                           "fstring-ok", "func-with-replace", "helper-empty", "helper-gone", "helper-list-gone",
                           "helper-list-ok", "helper-ok", "helper-transitive-gone", "helper-transitive-ok",
                           "helper-unknown", "index-bad", "index-ok", "inner-arg", "lambda-key-gone", "lambda-key-ok",
                           "local-later", "loop-over-old", "loop-rebound", "loop-uncomputable", "match-bound",
                           "match-free", "nearest-ok", "nontrivial-read", "reg-mutated-call", "reg-mutated-item",
                           "sign4-outside", "site-chain", "sites-print", "sub-counted", "unpack-local", "unpack-stmt",
                           "usage-gone", "usage-ok", "walrus-bound", "walrus-free", "with-bound",
                           "with-free", "ann-bound", "ann-free", "helper-uncalled", "helper-uncalled-aside",
                           "param-shadow", "reshape-ok", "reshape-loop", "reshape-wide", "star-ok", "star-gone",
                           "star-unknown", "comp-walrus-bound", "comp-walrus-free", "comp-walrus-lambda", "reshape-short",
                           "reshape-short-loop", "reshape-short-plain"} | REG_CASES
                          | {f"{c}-other" for c in REG_CASES} | BOUND_CASES
                          | {c.replace("-bound", "-free") for c in BOUND_CASES}
                          | {"comp-lambda-default", "comp-mutation", "comp-mutation-own", "head-class-base",
                             "head-class-keyword", "head-decorator", "head-def-default", "head-def-kwonly",
                             "head-lambda-body", "head-lambda-default", "head-lambda-nested", "head-method-default",
                             "head-mutation", "head-other-name"}
                          | {"nosign-outside", "nosign-check-ok", "nosign-check-gone", "nosign-none-aside",
                             "nosign-none-left", "sub-only-outside"}, "замены в коде не читаются"),
    "unread-sites-lost": (GUARD_NAME, [('        stat["unread_sites"] += len(got["unread"]) - len(records_unread)',
                                        "        pass")],
                          {"aug-bound", "branch-counted", "bytes-bad", "free-loop", "free-twice", "fstring-conversion",
                           "func-no-replace", "helper-unknown", "index-bad", "local-later", "loop-rebound",
                           "loop-uncomputable", "match-bound", "sub-counted", "walrus-bound", "with-bound",
                           "helper-uncalled", "param-shadow", "reshape-wide", "star-unknown", "comp-walrus-bound",
                           "reshape-short", "reshape-short-loop"} | BOUND_CASES
                          | {"comp-lambda-default", "comp-mutation", "head-class-base", "head-class-keyword",
                             "head-decorator", "head-def-default", "head-def-kwonly", "head-lambda-default",
                             "head-lambda-nested", "head-mutation"},
                          "число непрочитанных замен и вызовов не доходит до итоговой строки"),
    "helper-empty-read": (GUARD_NAME, [('                    if cls["kind"] == "S" and cls["value"] == "":',
                                        "                    if False:")],
                          {"helper-empty"}, "пустой образец помощника считается образцом"),
    "sites-off": (GUARD_NAME, [("(site_lines(pack, table, a.sites) if a.sites else [])", "[]")],
                  {"sites-print"}, "--sites ничего не печатает"),
    "list-unread-off": (GUARD_NAME, [('        listing += [f"           не прочитано: {u[0]} — {u[2]}" '
                                      'for u in got["unread"]]', "        pass")],
                        {"helper-unknown", "func-no-replace", "helper-uncalled"},
                        "--list не называет непрочитанные метки"),
    "list-none-off": (GUARD_NAME, [("            listing.append(f\"  none   {acc}  причина: {row.get('reason', '')}\")",
                                    "            pass")],
                      {"none-clean"}, "--list не печатает причину строки none"),
    # ── шесть условий правила ближайшего присваивания ──
    "mutation-ignored": (GUARD_NAME, [('        if name in self.mutated:\n            return "имя модуля правится '
                                       'после определения"', '        if False:\n            return "поломка"')],
                         {"reg-mutated-item", "reg-mutated-call"} | REG_CASES,
                         "правка реестра после определения не замечается"),
    "params-after-module": (GUARD_NAME, [("        if name in arg_names(fn.args):\n            return (\"param\", fn, name)"
                                          "\n        binds, _ = self.scope_scan(fn)",
                                          "        if name in self.top:\n            return (\"module\",)\n"
                                          "        if name in arg_names(fn.args):\n            return (\"param\", fn, name)"
                                          "\n        binds, _ = self.scope_scan(fn)")],
                            {"param-shadow", "local-later"},
                            "имя модуля берётся раньше параметра и локального имени функции"),
    "free-off": (GUARD_NAME, [('        return ("module",)\n\n    def module_bad',
                               '        return ("unresolved", "поломка")\n\n    def module_bad')],
                 {"free-module", "const-used", "derived-ok", "fstring-ok", "index-ok", "usage-ok", "usage-gone",
                  "global-free", "star-ok", "star-gone", "star-trivial"},
                 "несвязанное в функции имя не берётся из модуля"),
    "local-ignored": (GUARD_NAME, [("        binds, _ = self.scope_scan(fn)\n        if name in binds:",
                                    "        binds, _ = self.scope_scan(fn)\n        if False:")],
                      {"local-later"}, "имя, связанное в функции ниже места, берётся из модуля"),
    "for-header-skipped": (GUARD_NAME, [("            if name in store_names(p.target):\n"
                                         "                if has(p.orelse, cur):",
                                         "            if False:\n                if has(p.orelse, cur):")],
                           {"loop-over-old", "unpack-local", "helper-list-ok", "helper-list-gone", "usage-ok",
                            "usage-gone", "reshape-loop"}, "заголовок for не связывает имя"),
    "unpack-not-binding": (GUARD_NAME, [('            elif unpack_assign(sib, name):\n'
                                         '                found = ("unpack", sib.value, sib)',
                                         "            elif unpack_assign(sib, name):\n                return None")],
                           {"unpack-stmt"}, "распаковка не связывает имя"),
    "loop-uncomputable-silent": (GUARD_NAME, [('        return {"kind": "U", "why": f"источник цикла: '
                                               '{why or describe(src)}"}',
                                               '        return {"kind": "G", "reg": "?"}')],
                                 {"loop-uncomputable"}, "невычислимый источник цикла не в счёте"),
    "default-always": (GUARD_NAME, [("        a = fn.args\n        pos = [x.arg for x in a.posonlyargs + a.args]\n",
                                     "        a = fn.args\n        pos = [x.arg for x in a.posonlyargs + a.args]\n"
                                     "        if pname in pos and pos.index(pname) >= len(pos) - len(a.defaults):\n"
                                     "            return a.defaults[pos.index(pname) - len(pos) + len(a.defaults)], "
                                     "None, \"по умолчанию\"\n")],
                       {"default-passed", "helper-empty"}, "значение по умолчанию читается и при переданном аргументе"),
    "default-off": (GUARD_NAME, [('        if default is not None:\n            return default, None, "по умолчанию"',
                                  '        if False:\n            return default, None, "по умолчанию"')],
                    {"default-used", "helper-empty"}, "значение по умолчанию не читается"),
    "free-at-definition": (GUARD_NAME, [("        scope = self.outer(fn)\n        while scope is not None and not "
                                         "isinstance(scope, ast.Module):",
                                         "        res = self.lookup(name, fn)\n        if res[0] != \"unresolved\":\n"
                                         "            return res\n        scope = self.outer(fn)\n"
                                         "        while scope is not None and not isinstance(scope, ast.Module):")],
                           {"free-twice", "free-loop"}, "свободное имя берётся в момент определения, а не вызова"),
    "free-loop-read": (GUARD_NAME, [('                    return ("unresolved", f"свободное имя связано в объемлющей '
                                     'функции: {binder_word(o)}")',
                                     '                    return ("unpack", o.iter, o) if isinstance(o, ast.For) '
                                     'else ("unresolved", "?")')],
                       {"free-loop"}, "свободное имя из заголовка цикла читается"),
    "walrus-off": (GUARD_NAME, [(BINDERS, BINDERS.replace(", ast.NamedExpr", ""))],
                   {"walrus-bound"}
                   | {"head-class-base", "head-class-keyword", "head-decorator", "head-def-default",
                      "head-def-kwonly", "head-lambda-default", "head-lambda-nested"}, "«:=» не связывает имя"),
    "aug-off": (GUARD_NAME, [(BINDERS, BINDERS.replace("ast.AugAssign, ", ""))],
                {"aug-bound"}, "«+=» не связывает имя"),
    "with-off": (GUARD_NAME, [("                if it.optional_vars is not None:\n"
                               "                    self._target(it.optional_vars, n, binds, muts)",
                               "                if False:\n"
                               "                    self._target(it.optional_vars, n, binds, muts)")],
                 {"with-bound"}, "«with … as» не связывает имя"),
    "match-off": (GUARD_NAME, [("        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:",
                                "        elif False:")],
                  {"match-bound"}, "захват match не связывает имя"),
    # ── замечания второго этапа: помощник без вызова, вызовы без поломки, остальные формы условий 5 и 6 ──
    "uncalled-silent": (GUARD_NAME, [(UNCALLED, "            if False:")],
                        {"helper-uncalled", "param-shadow"}, "помощник без вызова в модуле проходит молча"),
    "uncalled-aside-ignored": (GUARD_NAME, [(UNCALLED, "            if not self.calls.get(name):")],
                               {"helper-uncalled-aside"}, "«мимо=» не снимает помощника без вызова"),
    "list-nobreak-off": (GUARD_NAME, [("                       f\"вызовов без поломки {got['nobreak']}\")",
                                       '                       "")')],
                         {"helper-empty"}, "--list не печатает число вызовов без поломки"),
    "append-off": drop_mutator("append"),
    "extend-off": drop_mutator("extend"),
    "insert-off": drop_mutator("insert", {"comp-mutation", "head-mutation"}),
    "pop-off": drop_mutator("pop"),
    "setdefault-off": drop_mutator("setdefault"),
    "aug-reg-off": (GUARD_NAME, [("                if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name)\n"
                                  "                and isinstance(self.outer(n), ast.Module)}", "                if False}")],
                    {"reg-aug"}, "+= у реестра на верхнем уровне не считается правкой"),
    "del-off": (GUARD_NAME, [("        elif isinstance(n, ast.Delete):", "        elif False:")],
                {"reg-del", "del-bound"}, "del не связывает имя и не правит реестр"),
    "except-off": (GUARD_NAME, [("        elif isinstance(n, ast.ExceptHandler) and n.name:", "        elif False:")],
                   {"except-bound"}, "«except … as» не связывает имя"),
    "import-off": (GUARD_NAME, [("        elif isinstance(n, (ast.Import, ast.ImportFrom)):", "        elif False:")],
                   {"import-bound"}, "«import … as» не связывает имя"),
    "global-off": (GUARD_NAME, [("        self.globals = {n for x in ast.walk(tree) if isinstance(x, ast.Global) "
                                 "for n in x.names}", "        self.globals = set()")],
                   {"global-bound"}, "global в функции не делает имя модуля невычислимым"),
    "nonlocal-off": (GUARD_NAME, [("                binds.setdefault(name, []).append(n)       # nonlocal",
                                   "                pass       # nonlocal")],
                     {"nonlocal-bound"}, "nonlocal во вложенной функции не связывает имя объемлющей"),
    "def-class-off": (GUARD_NAME, [("        if isinstance(n, FUNCS + (ast.ClassDef,)):\n"
                                    "            binds.setdefault(n.name, []).append(n)",
                                    "        if isinstance(n, FUNCS + (ast.ClassDef,)):\n"
                                    '            binds.setdefault("", []).append(n)')],
                      {"def-bound", "class-bound"}, "def и class того же имени не связывают имя"),
    "ann-off": (GUARD_NAME, [("    return (isinstance(stmt, ast.AnnAssign) and stmt.value is not None",
                              "    return (False and stmt.value is not None")],
                {"ann-bound"}, "присваивание с пометкой типа не даёт значения"),
    "star-off": (GUARD_NAME, [("        if len(link.args) != 1 or not isinstance(link.args[0], ast.Starred) "
                               "or link.keywords:\n            return None",
                               "        if True:\n            return None")],
                 {"star-ok", "star-gone", "star-trivial"}, "звёздочка в замене не вычисляется"),
    "reshape-off": (GUARD_NAME, [("        if not isinstance(owner, ast.Assign) or len(owner.targets) != 1 "
                                  "or (id(owner), name) in self._busy:\n            return False",
                                  "        if True:\n            return False")],
                    {"reshape-ok", "reshape-loop"}, "правка формы считается связыванием"),
    "reshape-clash-off": (GUARD_NAME, [("if any(o is not binder and not self.reshapes(o, name) for o in",
                                        "if any(o is not binder for o in")],
                          {"reshape-loop"}, "правка формы в том же цикле делает имя невычислимым"),
    # ── возврат приёмки не автором: «:=» внутри включения и граница правки формы ──
    "comp-walrus-off": (GUARD_NAME, [("            if isinstance(x, ast.NamedExpr):\n"
                                      "                self._target(x.target, x, binds, muts)",
                                      "            if False:\n"
                                      "                self._target(x.target, x, binds, muts)")],
                        {"comp-walrus-bound", "comp-lambda-default"},
                        "«:=» внутри включения не связывает имя объемлющей области"),
    "comp-lambda-entered": (GUARD_NAME, [("                stack.extend(self._head(x))\n                continue",
                                          "                stack.extend(self._head(x))")],
                            {"comp-walrus-lambda"}, "обход включения входит в тело лямбды: её «:=» связывает чужую область"),
    "comp-lambda-head-off": (GUARD_NAME, [("                stack.extend(self._head(x))\n                continue",
                                           "                continue")],
                             {"comp-lambda-default"}, "заголовок лямбды внутри включения не обходится"),
    "comp-mutation-off": (GUARD_NAME, [("            elif isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) "
                                        "and x.func.attr in MUTATORS:", "            elif False:")],
                          {"comp-mutation"}, "правка имени внутри включения не замечается"),
    "comp-own-counted": (GUARD_NAME, [("                if isinstance(base, ast.Name) and base.id not in own:",
                                       "                if isinstance(base, ast.Name):")],
                         {"comp-mutation-own"}, "правка переменной самого включения считается правкой имени области"),
    "head-off": (GUARD_NAME, [("            for e in self._head(n):", "            for e in ():")],
                 {"head-def-default", "head-def-kwonly", "head-lambda-default", "head-decorator", "head-class-base",
                  "head-class-keyword", "head-lambda-nested", "head-mutation"},
                 "заголовок вложенной def, лямбды или класса не разбирается в объемлющей области"),
    "reshape-by-length": (GUARD_NAME, [("all(map(self.eol_only, links))", "all(map(self.trivial, links))")],
                          {"reshape-short", "reshape-short-loop", "reshape-short-plain"},
                          "граница правки формы — длина замены, а не концы строк"),
    "svc-off": (GUARD_NAME, [("        if SERVICE_BUILDER not in self.calls:\n",
                              "        return None\n        if SERVICE_BUILDER not in self.calls:\n")],
                SVC_CASES - {"svc-row-alien", "svc-row-reason"}, "правки копии службы не читаются вовсе"),
    "svc-any-count": (GUARD_NAME, [("            if in_source != 1 and in_chain != 1:", "            if not in_source and not in_chain:")],
                      {"svc-twice"}, "образец, стоящий дважды, проходит"),
    "svc-no-chain": (GUARD_NAME, [("                chained[name] = now.replace(old, new)", "                pass")],
                     {"svc-chain"}, "правка ищется только в исходнике, а не после правок выше"),
    "svc-chain-only": (GUARD_NAME, [("            if in_source != 1 and in_chain != 1:", "            if in_chain != 1:")],
                       {"svc-own-copies"}, "правка ищется только после правок выше, а не в исходнике"),
    "svc-no-file-quiet": (GUARD_NAME, [('                fail(place, "службы", rel, "такого файла в исходниках службы нет")\n', "")],
                          {"svc-no-file"}, "правка несуществующего файла не отвергается"),
    "svc-prefix-off": (GUARD_NAME, [('SERVICE_FILE_RE = re.compile(r"^(?:\\w+:)?(', 'SERVICE_FILE_RE = re.compile(r"^(')],
                       {"svc-prefix"}, "приставка места перед именем файла службы не снимается"),
    "svc-star-off": (GUARD_NAME, [("                out += v if isinstance(v, (tuple, list)) else [UNRESOLVED, UNRESOLVED]",
                                   "                out += [UNRESOLVED, UNRESOLVED]")],
                     {"svc-star"}, "«*ИМЯ» в правке службы не раскрывается"),
    "svc-maker-off": (GUARD_NAME, [("                if used & set(arg_names(fn.args)):", "                if False:")],
                      {"svc-maker", "svc-maker-ok"}, "функция, возвращающая правку, не читается"),
    "svc-unread-quiet": (GUARD_NAME, [('        if len(service["unread"]) != want:', "        if False:")],
                         {"svc-unread", "svc-row-extra", "svc-named", "svc-nothing", "svc-alias"},
                         "число непрочитанных правок службы не сверяется с перечнем"),
    "svc-named-off": (GUARD_NAME, [("            if name and name not in named and not in_path:", "            if False:")],
                      {"svc-named"}, "файл службы, к которому не прочитано ни одной правки, не замечается"),
    "svc-path-counted": (GUARD_NAME, [("            if name and name not in named and not in_path:",
                                       "            if name and name not in named:")],
                         {"svc-path"}, "имя файла службы в пути считается непрочитанной правкой"),
    "svc-nothing-off": (GUARD_NAME, [("        if not edits and not unread:", "        if False:")],
                        {"svc-nothing"}, "сборка копии службы без единой найденной правки не замечается"),
    "svc-alias-off": (GUARD_NAME, [("            return alias and {", "            return None and {")],
                      {"svc-alias"}, "сборка копии службы под другим именем не замечается"),
    "svc-reason-off": (GUARD_NAME, [('            if not m or not row["reason"] or acc in service:', "            if not m or acc in service:")],
                       {"svc-row-reason"}, "строка service без причины проходит"),
    "svc-alien-off": (GUARD_NAME, [('                fail(acc, "службы", f"{TABLE_NAME}:{row[\'line\']}", "строка service, а копию службы '
                                    'приёмка не собирает")', "                pass")],
                      {"svc-row-alien"}, "лишняя строка service проходит"),
}

# ── дерево-подделка пакета: испытуемый файл, приёмки, перечень, ci.yml ──────────────────────────────────────────
HELM = 'ONE = "alpha"\nTWICE = "beta"\nAGAIN = "beta"\n\n\ndef steer(x):\n    return x + 1\n'
ONCE, TWICE, GONE, NEW = 'ONE = "alpha"', '"beta"', "GONE = 1", 'ONE = "x"'
CHECK = "check\tbite-helm.py\n"
OMEGA, RUDDER = "vnext/prototype/bite-omega.py", "vnext/prototype/bite-rudder.py"
KEEL = "vnext/prototype/bite-keel.py"
LAMBDAS = 'MUTANTS = {"m1": ("helm", lambda s: s.replace("a", "b"))}\n'
RUDDER_SRC = '"""Подделка приёмки: нарочная поломка задаётся ключом --break ИМЯ."""\n'
CI_WITH = ("jobs:\n  helm:\n    steps:\n      - name: подделка\n        run: |\n"
           "          python vnext/prototype/bite-rudder.py\n          python vnext/prototype/bite-keel.py\n")
CI_WITHOUT = ("jobs:\n  helm:\n    steps:\n      - name: приёмка bite-rudder.py\n"
              "        run: python vnext/prototype/bite-keel.py\n")
SUMMARY_LINE = ("приёмок с заменами или признаками 3 · check 1 · ci 1 · skip 1 · none 0 · rotten 1 (срок вышел 1) · "
                "поломок с «раз=» 0 · образцов сверено 3 · записей не прочитано 1 · замен и вызовов не прочитано 0 · "
                "поломок без образца по объявлению 1 · копию службы правят приёмок 0: образцов 0, не прочитано 0")
SITES1, RECS1 = "замен и вызовов не прочитано 1 ·", "записей не прочитано 1 ·"


def bite(records, name="BREAKS"):
    return f"# подделка приёмки\n{name} = {records!r}\n"


BASE = bite({"b1": ("helm.py", [(ONCE, NEW)], {"c1"})})


def spec(records=None, table=CHECK, extra=None, ci=CI_WITH, helm_src=None, args=()):
    files = {"scripts/helm.py": HELM,
             "vnext/prototype/bite-helm.py": helm_src or bite(records or {"b1": ("helm.py", [(ONCE, NEW)], {"c1"})})}
    files.update(extra or {})
    return {"files": files, "table": table, "ci": ci, "args": list(args)}


def row(*fields):
    """Строка check подделки с путём испытуемого файла и полями."""
    return "\t".join(("check", "bite-helm.py", "файл=scripts/helm.py") + fields) + "\n"


def code(body, table=None, **kw):
    """Подделка: реестр BREAKS с одной поломкой (образец на месте) и код body после него."""
    return spec(helm_src=BASE + body, table=table or row(), **kw)


HULL = 'First("alpha");\nSecond("beta");\nSecond("beta");\n'      # подделка исходника службы
SVC_ONCE, SVC_GONE = 'First("alpha");', 'First("gone");'
SVC_WHY = "образец берётся атрибутом чужого модуля"


def svc(edits, *lines, builds=True, alias=False):
    """Подделка: приёмка bite-mast.py вне перечня, EDITS = edits, копию службы собирает (builds), alias — под другим
    именем; lines — строки перечня."""
    call = "    return mezo_stand.build_broken_service(tool, EDITS, work)\n" if builds else "    return EDITS\n"
    if alias:
        call = "    build = mezo_stand.build_broken_service\n    return build(tool, EDITS, work)\n"
    return spec(table=CHECK + "".join(line + "\n" for line in lines),
                extra={"vnext/service/GordiWall/Hull.cs": HULL,
                       "vnext/prototype/bite-mast.py": f"# подделка приёмки\nEDITS = {edits}\n\n\ndef run(tool, work):\n{call}"})


def svc_row(count=1, reason=SVC_WHY):
    return f"service\tbite-mast.py\tне-прочитано={count}\t{reason}"


def times_spec(*fields_, rec=None, tail=""):
    """Подделка для «раз=»: по умолчанию образец поломки b1 стоит в helm.py три раза; tail — строки после check."""
    return spec(rec or THRICE_REC, table=row(*fields_) + tail)


def rot(brk="b1", until="до 2999-01-01", reason="причина"):
    return CHECK + "\t".join(["rotten", "bite-helm.py", brk] + ([until] if until else []) + [reason]) + "\n"


GONE_REC = {"b1": ("helm.py", [(GONE, NEW)], {"c1"})}
ONCE_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"})}
THRICE = ' = "'                                          # в HELM стоит ровно три раза
THRICE_REC = {"b1": ("helm.py", [(THRICE, NEW)], {"c1"})}
UNREAD_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("    steer(1)\n",)}
PLAIN_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("place", "def steer(x):", "def steer(y):", {"c2"})}
FAILS_SRC = bite({"b1": ("helm.py", [(ONCE, NEW)], {"c1"})}) + 'BREAK_FAILS = {"b1": ["c1"]}\n'
UNREAD_ONE = "check\tbite-helm.py\tне-прочитано=1\n"
TWIN_REC = {"b1": ("twin.py", [(ONCE, NEW)], {"c1"})}
TWINS = {"vnext/a/twin.py": "X = 0\n", "vnext/b/twin.py": HELM}
# копия файла вне пакета (каталог с точкой — в корне и в глубине) и та же копия в каталоге без точки
SPARE_REC = {"b1": ("spare.py", [(ONCE, NEW)], {"c1"})}
DOT_COPIES = {"vnext/b/spare.py": HELM, ".scratch/spare.py": "X = 0\n", "vnext/.cache/deep/spare.py": "X = 0\n"}
PLAIN_COPIES = {"vnext/b/spare.py": HELM, "scratch/spare.py": "X = 0\n"}
# по одному файлу в каждом своём каталоге пакета с точкой: имя находится без «файл=»
OWN_DOT_REC = {"b1": ("gh.py", [(ONCE, NEW)], {"c1"}), "b2": ("hook.py", [(ONCE, NEW)], {"c1"}),
               "b3": ("plug.py", [(ONCE, NEW)], {"c1"})}
OWN_DOT = {".github/gh.py": HELM, ".githooks/hook.py": HELM, "plugins/kit/.claude-plugin/plug.py": HELM}
NONE_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": (None, None, {"c2"})}
OMEGA_NONE = '"""Подделка приёмки: ключ --break ИМЯ."""\nBREAK_FAILS = {"o1": ["c1"]}\n'

# ── исходники подделок: замены в коде (BASE стоит перед каждым) ──
ONE_LIT, GONE_LIT = repr(ONCE), repr(GONE)
TIDY = "\n\ndef tidy(t):\n    return t.replace(%s, \"x\")\n"
NEAREST = r'''

def tidy(t):
    old = "GONE = 1"
    old = 'ONE = "alpha"'
    return t.replace(old, "x")
'''
BRANCH = r'''

def tidy(t, flag):
    old = 'ONE = "alpha"'
    if flag:
        old = "GONE = 1"
    return t.replace(old, "x")
'''
LOOP_REBOUND = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    for _ in range(2):
        t = t.replace(old, "x")
        old = "GONE = 1"
    return t
'''
TRIVIAL = r'''

def tidy(t):
    return t.replace("\r\n", "\n")
'''
TRIVIAL_IF = r'''

def tidy(t):
    end = "\r\n" if "\r\n" in t else "\n"
    return t.replace("\n", end)
'''
OS_REPLACE = r'''
import os
SRC = os.path.join("a", "b")


def tidy():
    os.replace(SRC, "c")
'''
INNER = r'''

def tidy(t, s):
    return t.replace('ONE = "alpha"', s.replace("left", "right"))
'''
SITE_CHAIN = r'''

def tidy(t):
    return t.replace('ONE = "alpha"', 'ONE = "gamma"').replace('"gamma"', '"delta"')
'''
SUB = r'''
import re


def tidy(t):
    return re.sub("a+", "b", t)
'''
LAMBDA_KEY = "\nMUTANTS = {\"m1\": lambda s: s.replace(%s, 'ONE = \"x\"')}\n"
HELPER = r'''

def swap(t, old, new):
    return t.replace(old, new)


def run(t):
    return swap(t, %s, "x")
'''
TRANSITIVE = r'''

def swap(t, old, new):
    return t.replace(old, new)


def twice(t, a, b):
    return swap(t, a, b)


def run(t):
    return twice(t, %s, "x")
'''
LIST_HELPER = r'''

def plant(t, swaps):
    for old, new in swaps:
        t = t.replace(old, new)
    return t


def run(t):
    return plant(t, %s)
'''
USAGE = r'''
SWAPS = {"k1": (%s, 'ONE = "x"')}


def run(t):
    for key, (old, new) in SWAPS.items():
        t = t.replace(old, new)
    return t
'''
UNKNOWN_AREA = r'''

def tidy(t):
    return t.replace(t.strip(), "x")
'''
FUNC_NO = r'''

def patch_helm(text):
    return text.upper()
'''
FUNC_WITH = r'''

def patch_helm(text):
    return text.replace('ONE = "alpha"', "x")
'''
CONST_USED = r'''
BREAK_OLD = 'ONE = "alpha"'


def tidy(t):
    return t.replace(BREAK_OLD, "x")
'''
BYTES_BAD = r'''

def tidy(t):
    return t.replace(b"\xffONE", b"x")
'''
FSTRING = r'''
P = "alpha"


def tidy(t):
    return t.replace(f'ONE = "{P%s}"', "x")
'''
INDEX = r'''
PAIR = ('ONE = "alpha"', 'ONE = "x"')


def tidy(t):
    return t.replace(PAIR[%s], PAIR[1])
'''
DERIVED = r'''
ANCHOR = 'ONE = "beta"'.replace("beta", "alpha")


def tidy(t):
    return t.replace(ANCHOR, "x")
'''
REG_ITEM = '\nBREAKS["b2"] = ("helm.py", [("GONE = 1", "x")], {"c2"})\n' + TIDY % ONE_LIT
REG_CALL = r'''

def setup():
    BREAKS.update(b2=("helm.py", [("GONE = 1", "x")], {"c2"}))
''' + TIDY % ONE_LIT
PARAM_SHADOW = r'''
old = 'ONE = "alpha"'


def swap(t, old, new):
    return t.replace(old, new)
'''
FREE_MODULE = r'''
OLD = 'ONE = "alpha"'


def tidy(t):
    return t.replace(OLD, "x")
'''
LOCAL_LATER = r'''
OLD = 'ONE = "alpha"'


def tidy(t):
    t = t.replace(OLD, "x")
    OLD = t
    return OLD
'''
LOOP_OVER_OLD = r'''

def tidy(t):
    old = "GONE = 1"
    for old, new in [('ONE = "alpha"', 'ONE = "x"')]:
        t = t.replace(old, new)
    return t
'''
UNPACK_LOCAL = r'''

def tidy(t):
    pairs = [('ONE = "alpha"', 'ONE = "x"')]
    for old, new in pairs:
        t = t.replace(old, new)
    return t
'''
UNPACK_STMT = r'''

def tidy(t):
    old = "GONE = 1"
    old, new = ('ONE = "alpha"', 'ONE = "x"')
    return t.replace(old, new)
'''
LOOP_UNCOMPUTABLE = r'''

def tidy(t):
    for old, new in zip(t, t):
        t = t.replace(old, new)
    return t
'''
DEFAULT = r'''

def swap(t, old="GONE = 1", new="x"):
    return t.replace(old, new)


def run(t):
    return swap(t%s)
'''
EMPTY_DEFAULT = r'''

def swap(t, old="", new=""):
    if old:
        t = t.replace(old, new)
    return t


def run(t):
    return swap(t) + swap(t, 'ONE = "alpha"', "x")
'''
FREE_ONCE = r'''

def run(t):
    old = 'ONE = "alpha"'
    fix = lambda s: s.replace(old, "x")
    return fix(t)
'''
FREE_TWICE = r'''

def run(t):
    old = 'ONE = "alpha"'
    fix = lambda s: s.replace(old, "x")
    old = "GONE = 1"
    return fix(t)
'''
FREE_LOOP = r'''

def run(t):
    fixes = []
    for old in ('ONE = "alpha"', "GONE = 1"):
        fixes.append(lambda s: s.replace(old, "x"))
    return fixes
'''
WALRUS = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    if (%s := t.strip()):
        pass
    return t.replace(old, "x")
'''
WITH = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    with open(t) as %s:
        pass
    return t.replace(old, "x")
'''
AUG = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    other = t
    %s += "\n"
    return t.replace(old, "x")
'''
MATCH = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    match t:
        case str(%s):
            pass
    return t.replace(old, "x")
'''
HELPER_DEF = "\n\ndef swap(t, old, new):\n    return t.replace(old, new)\n"
LIST_REG = bite([("helm.py", [(ONCE, NEW)], {"c1"})])
# форма правки реестра → (реестр — список или словарь, правка с местом для имени, объявление чужого имени)
REG_FORMS = {
    "append": (LIST_REG, '%s.append(("helm.py", [("GONE = 1", "x")], {"c2"}))', "OTHER = []"),
    "extend": (LIST_REG, "%s.extend([])", "OTHER = []"),
    "insert": (LIST_REG, "%s.insert(0, None)", "OTHER = []"),
    "pop": (LIST_REG, "%s.pop()", "OTHER = []"),
    "setdefault": (BASE, '%s.setdefault("b2", None)', "OTHER = {}"),
    "del": (BASE, 'del %s["b1"]', 'OTHER = {"b1": 1}'),
    "aug": (LIST_REG, "%s += []", "OTHER = []"),
}
TIDY_ONE = "\n\ndef tidy(t):\n    return t.replace('ONE = \"alpha\"', \"x\")\n"
# форма связывания имени → исходник с местами для имени (old — связывает, other — чужое имя)
NAME_FORMS = {
    "except": ("\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n    try:\n        t = t.strip()\n"
               "    except ValueError as %s:\n        t = str(t)\n    return t.replace(old, \"x\")\n"),
    "import": "\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n    import os as %s\n    return t.replace(old, \"x\")\n",
    "del": ("\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n    other = t\n    del %s\n"
            "    return t.replace(old, \"x\")\n"),
    "def": ("\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n\n    def %s():\n        return 1\n"
            "    return t.replace(old, \"x\")\n"),
    "class": ("\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n\n    class %s:\n        pass\n"
              "    return t.replace(old, \"x\")\n"),
    "nonlocal": ("\n\ndef tidy(t):\n    old = 'ONE = \"alpha\"'\n    other = t\n\n    def inner():\n"
                 "        nonlocal %s\n        %s = \"GONE = 1\"\n    inner()\n    return t.replace(old, \"x\")\n"),
    "global": ("\nOLD = 'ONE = \"alpha\"'\nOTHER = 1\n\n\ndef setup():\n    global %s\n    %s = \"GONE = 1\"\n\n\n"
               "def tidy(t):\n    return t.replace(OLD, \"x\")\n"),
}
ANN = "\n\ndef tidy(t):\n    old = %s\n    %s: str = %s\n    return t.replace(old, \"x\")\n"
U1 = row("не-прочитано=1")
STAR = '\nPAIR = (%s, "x")\n\n\ndef tidy(t):\n    return t.replace(*PAIR)\n'
STAR_TRIVIAL = '\nPAIR = ("\\r\\n", "\\n")\n\n\ndef tidy(t):\n    return t.replace(*PAIR)\n'
STAR_PARAM = "\n\ndef tidy(t, pair):\n    return t.replace(*pair)\n"
RESHAPE = r'''

def swap(t, old, new):
    if "\r\n" in t:
        old = old.replace("\n", "\r\n")
    return t.replace(old, new)


def run(t):
    return swap(t, %s, "x")
'''
RESHAPE_LOOP = r'''

def plant(t, swaps):
    ending = "\r\n" if "\r\n" in t else "\n"
    for old, new in swaps:
        old, new = old.replace("\n", ending), new.replace("\n", ending)
        t = t.replace(old, new, 1)
    return t


def run(t):
    return plant(t, %s)
'''
RESHAPE_WIDE = r'''

def swap(t, old, new):
    if "\r\n" in t:
        old = old.replace("alpha", "gamma")
    return t.replace(old, new)


def run(t):
    return swap(t, %s, "x")
'''
RESHAPE_SHORT = r'''

def swap(t, old, new):
    if "\r\n" in t:
        old = old.replace("ON", "GO")
    return t.replace(old, new)


def run(t):
    return swap(t, %s, "x")
'''
IN_TIDY = r'''

def tidy(t):
    old = 'ONE = "alpha"'
%s
    return t.replace(old, "x")
'''
PAIR_TIDY = r'''

def tidy(t):
    pair = ['ONE = "alpha"', 'x']
%s
    return t.replace(pair[0], pair[1])
'''
READ2 = ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]
RESHAPE_SHORT_PLAIN = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    old = old.replace("ON", "GO")
    return t.replace(old, "x")
'''
RESHAPE_SHORT_LOOP = r'''

def plant(t, swaps):
    for old, new in swaps:
        old, new = old.replace("ON", "GO"), new.replace("ON", "GO")
        t = t.replace(old, new, 1)
    return t


def run(t):
    return plant(t, %s)
'''
COMP_WALRUS = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    [(%s := x) for x in ["GONE = 1"]]
    return t.replace(old, "x")
'''
COMP_WALRUS_LAMBDA = r'''

def tidy(t):
    old = 'ONE = "alpha"'
    [(lambda: (old := x)) for x in ["GONE = 1"]]
    return t.replace(old, "x")
'''


def reg_cases():
    """Правка реестра каждой формой: у реестра — целиком в счёт; у чужого имени — реестр читается."""
    out = []
    for form, (reg, edit, other) in REG_FORMS.items():
        out.append((f"reg-{form}", f"реестр правится формой «{edit % 'BREAKS'}» — целиком в счёт",
                    spec(helm_src=reg + "\n" + edit % "BREAKS" + "\n" + TIDY_ONE, table=U1), 0,
                    [RECS1, "образцов сверено 1 ·"]))
        out.append((f"reg-{form}-other", "та же форма у чужого имени — реестр читается",
                    spec(helm_src=reg + other + "\n" + edit % "OTHER" + "\n" + TIDY_ONE, table=row()), 0,
                    ["записей не прочитано 0 ·", "образцов сверено 2 ·"]))
    return out


def name_cases():
    """Связывание имени каждой формой: выше места — в счёт; чужого имени — образец читается."""
    out = []
    for form, src in NAME_FORMS.items():
        bound, free = ("OLD", "OTHER") if form == "global" else ("old", "other")
        holes = src.count("%s")
        out.append((f"{form}-bound", f"«{form}» связывает имя выше места — в счёт",
                    code(src % ((bound,) * holes), U1), 0, [SITES1]))
        out.append((f"{form}-free", f"«{form}» связывает чужое имя — образец читается",
                    code(src % ((free,) * holes)), 0, ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]))
    out.append(("ann-bound", "присваивание с пометкой типа ближе к месту — его значение читается",
                code(ANN % (GONE_LIT, "old", ONE_LIT)), 0, ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]))
    out.append(("ann-free", "присваивание с пометкой типа чужого имени — читается своё",
                code(ANN % (ONE_LIT, "other", GONE_LIT)), 0, ["образцов сверено 2 ·"]))
    return out
NONE_TABLE = CHECK + "none\tbite-omega.py\tмимо=BREAK_FAILS\tполомки — не заменой текста\n"
FIELDS = "поля=BREAKS:2,3"


def fields(records, *more):
    return spec(records, table=row(FIELDS, *more))


# подделки приёмки bite-keel.py без признаков (нет реестра, «--break» и функции по признаку 3): только замена текста
KEEL_TIDY, KEEL_GONE = TIDY % ONE_LIT, TIDY % GONE_LIT
KEEL_SPARE = KEEL_TIDY + "\n\ndef spare(t):\n    return t.replace(%s, \"y\")\n" % ONE_LIT
KEEL_SUB = "import re\n\n\ndef tidy(t):\n    return re.sub(r\"a+\", \"b\", t)\n"
KEEL_ROW = "check\tbite-keel.py\tфайл=scripts/helm.py\n"
KEEL_NONE = "none\tbite-keel.py\tмимо=tidy\tпричина\n"

# (имя, что проверяем, дерево, ждём код, слова, которые обязаны быть в выводе)
CASES = [
    ("count-1", "образец найден 1 раз — проходит", spec(), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("count-0", "образец найден 0 раз — отказ называет приёмку, поломку и файл", spec(GONE_REC), 1,
     ["ОТКАЗ bite-helm.py · поломка b1 · scripts/helm.py", "найден 0 раз"]),
    ("count-2", "образец найден 2 раза — отказ", spec({"b1": ("helm.py", [(TWICE, NEW)], {"c1"})}), 1, ["найден 2 раз"]),
    ("chain-ok", "две пары: вторая находится только после первой замены — проходит",
     spec({"b1": ("helm.py", [(ONCE, 'ONE = "gamma"'), ('"gamma"', '"delta"')], {"c1"})}), 0, ["образцов сверено 2"]),
    ("chain-broken", "две пары: первая замена уничтожает образец второй — отказ",
     spec({"b1": ("helm.py", [(ONCE, 'ONE = "z"'), ('"alpha"', '"w"')], {"c1"})}), 1, ["пара 2 из 2", "найден 0 раз"]),
    ("empty", "пустой образец — отказ",
     spec({"b1": ("helm.py", [("", NEW)], {"c1"}), "b2": ("helm.py", [(ONCE, NEW)], {"c2"})}), 1, ["пустой"]),
    ("outside-signs", "приёмка с признаками вне перечня — отказ",
     spec(extra={KEEL: "def patch_keel(text):\n    return text\n"}), 1, ["ОТКАЗ bite-keel.py", "не стоит в перечне"]),
    ("outside-plain", "приёмка без признаков и без нетривиальных замен вне перечня — не судится, проходит",
     spec(extra={KEEL: "print('keel')\n"}), 0, ["приёмок с заменами или признаками 1 "]),
    # ── приёмка без признаков с заменой текста: по обе стороны новой границы отбора ──
    ("nosign-outside", "приёмка без признаков с нетривиальной заменой вне перечня — отказ",
     spec(extra={KEEL: "def tidy(t):\n    return t.replace(\"left\", \"right\")\n"}), 1,
     ["ОТКАЗ bite-keel.py", "не стоит в перечне", "приёмок с заменами или признаками 2 "]),
    ("nosign-check-ok", "она же в check с «файл=»: образец стоит в файле один раз — сверен, проходит",
     spec(table=CHECK + KEEL_ROW, extra={KEEL: KEEL_TIDY}), 0, ["· check 2 ·", "образцов сверено 2 ·"]),
    ("nosign-check-gone", "та же строка, образец найден 0 раз — отказ называет приёмку, метку и файл",
     spec(table=CHECK + KEEL_ROW, extra={KEEL: KEEL_GONE}), 1,
     ["ОТКАЗ bite-keel.py · поломка tidy · scripts/helm.py", "найден 0 раз"]),
    ("nosign-none-aside", "она же в none: замена снята «мимо=» — проходит",
     spec(table=CHECK + KEEL_NONE, extra={KEEL: KEEL_TIDY}), 0, ["· none 1 ·"]),
    ("nosign-none-left", "none, а после «мимо=» осталась другая замена — отказ",
     spec(table=CHECK + KEEL_NONE, extra={KEEL: KEEL_SPARE}), 1,
     ["ОТКАЗ bite-keel.py", "образец читается — строка none не годится"]),
    ("sub-only-outside", "приёмка без признаков только с re.sub вне перечня — отказ: re.sub входит в счёт отбора",
     spec(extra={KEEL: KEEL_SUB}), 1, ["ОТКАЗ bite-keel.py", "не стоит в перечне"]),
    ("sub-only-skip", "она же в skip — проходит (в check не годится: прочитанных образцов у неё ноль)",
     spec(table=CHECK + "skip\tbite-keel.py\tпричина\n", extra={KEEL: KEEL_SUB}), 0, ["· skip 1 ·"]),
    ("skip-read", "skip у читаемой приёмки — отказ",
     spec(table=CHECK + "skip\tbite-omega.py\tпричина\n", extra={OMEGA: bite({"o1": ("helm.py", ONCE, NEW)})}), 1,
     ["ОТКАЗ bite-omega.py", "строка skip"]),
    ("skip-unread", "skip у нечитаемой приёмки (лямбды) — проходит",
     spec(table=CHECK + "skip\tbite-omega.py\tпричина\n", extra={OMEGA: LAMBDAS}), 0, ["· skip 1 ·"]),
    ("ci-present", "ci у приёмки из блока run: ci.yml — проходит",
     spec(table=CHECK + "ci\tbite-rudder.py\tпричина\n", extra={RUDDER: RUDDER_SRC}), 0, ["· ci 1 ·"]),
    ("ci-absent", "ci у приёмки, названной в ci.yml только в name: — отказ",
     spec(table=CHECK + "ci\tbite-rudder.py\tпричина\n", extra={RUDDER: RUDDER_SRC}, ci=CI_WITHOUT), 1,
     ["ОТКАЗ bite-rudder.py", "ci.yml"]),
    ("twin-bare", "файл в двух местах без уточнения — отказ", spec(TWIN_REC, extra=TWINS), 1,
     ["в 2 местах", "уточни путь"]),
    ("twin-pinned", "файл в двух местах с «файл=» — проходит",
     spec(TWIN_REC, table="check\tbite-helm.py\tфайл=vnext/b/twin.py\n", extra=TWINS), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("scripts-copy", "копия в scripts/ и в vnext/prototype/ — берётся scripts/<имя>",
     spec(extra={"vnext/prototype/helm.py": "X = 0\n"}), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("dot-dir-copy", "копия файла в каталоге с точкой, в корне и в глубине, — не пакет, проходит",
     spec(SPARE_REC, extra=DOT_COPIES), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("plain-dir-copy", "та же копия в каталоге без точки — отказ остаётся", spec(SPARE_REC, extra=PLAIN_COPIES), 1,
     ["в 2 местах", "уточни путь"]),
    ("own-dot-dirs", "файл в своём каталоге пакета с точкой находится по имени — проходит",
     spec(OWN_DOT_REC, extra=OWN_DOT), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("two-states", "две строки состояния — отказ", spec(table=CHECK + "skip\tbite-helm.py\tпричина\n"), 1,
     ["две строки состояния"]),
    ("rotten-missing", "rotten: образца нет — проходит, число напечатано", spec(GONE_REC, table=rot()), 0,
     ["rotten 1 (срок вышел 0)", "rotten bite-helm.py · поломка b1"]),
    ("rotten-found", "rotten: образец снова находится — отказ", spec(table=rot()), 1, ["устарела"]),
    ("rotten-nobreak", "rotten: поломки нет в реестре — отказ", spec(table=rot("b9")), 1,
     ["поломка b9", "нет в реестре"]),
    ("rotten-nodate", "rotten: срока нет — отказ", spec(GONE_REC, table=rot(until=None)), 1, ["нет поля срока"]),
    ("rotten-expired", "rotten: срок вышел — проходит со словами «СРОК ВЫШЕЛ»",
     spec(GONE_REC, table=rot(until="до 2000-01-01")), 0, ["СРОК ВЫШЕЛ", "срок вышел 1"]),
    ("rotten-skip", "rotten у приёмки в skip — отказ",
     spec(table=CHECK + "skip\tbite-omega.py\tпричина\nrotten\tbite-omega.py\tm1\tдо 2999-01-01\tпричина\n",
          extra={OMEGA: LAMBDAS}), 1, ["ОТКАЗ bite-omega.py · поломка m1", "только у приёмки в check"]),
    ("rotten-orphan", "rotten у приёмки без строки состояния — отказ",
     spec(table=CHECK + "rotten\tbite-keel.py\tk1\tдо 2999-01-01\tпричина\n", extra={KEEL: "print('keel')\n"}), 1,
     ["ОТКАЗ bite-keel.py · поломка k1", "только у приёмки в check"]),
    ("rotten-reason", "строка rotten в выводе несёт свою причину из перечня",
     spec(GONE_REC, table=rot(reason="образец по замыслу стоит дважды")), 0,
     ["rotten bite-helm.py · поломка b1", "· причина: образец по замыслу стоит дважды"]),
    ("times-equal", "«раз=b1:3»: образец найден ровно 3 раза — проходит, число стоит в итоговой строке",
     times_spec("раз=b1:3"), 0, ["ОБРАЗЦЫ СОШЛИСЬ", "поломок с «раз=» 1 ·"]),
    ("times-two", "«раз=b1:3,b2:2»: две поломки в одном поле, у каждой своё число — проходит",
     times_spec("раз=b1:3,b2:2", rec={**THRICE_REC, "b2": ("helm.py", [(TWICE, NEW)], {"c2"})}), 0,
     ["ОБРАЗЦЫ СОШЛИСЬ", "поломок с «раз=» 2 ·"]),
    ("times-less", "«раз=b1:4», а образец найден 3 раза — отказ называет приёмку, поломку и файл",
     times_spec("раз=b1:4"), 1,
     ["ОТКАЗ bite-helm.py · поломка b1 · scripts/helm.py", "найден 3 раз (ждали ровно 4 по «раз=»)"]),
    ("times-more", "«раз=b1:2», а образец найден 3 раза — отказ", times_spec("раз=b1:2"), 1,
     ["найден 3 раз (ждали ровно 2 по «раз=»)"]),
    ("times-single", "«раз=b1:2» у поломки, образец которой стоит один раз, — отказ",
     times_spec("раз=b1:2", rec=ONCE_REC), 1, ["найден 1 раз (ждали ровно 2 по «раз=»)"]),
    ("times-absent", "без «раз=» образец в трёх местах — по-прежнему отказ", times_spec(), 1,
     ["найден 3 раз (ждали ровно 1)"]),
    ("times-one", "«раз=b1:1» — отказ: одно место — правило по умолчанию", times_spec("раз=b1:1", rec=ONCE_REC), 1,
     ["поломка b1", "число мест '1' — не целое ≥ 2"]),
    ("times-nan", "«раз=b1:три» — отказ: N не число", times_spec("раз=b1:три", rec=ONCE_REC), 1,
     ["поломка b1", "число мест 'три' — не целое ≥ 2"]),
    ("times-shape", "«раз=b1» без числа — отказ", times_spec("раз=b1", rec=ONCE_REC), 1,
     ["«раз=» не читается: 'b1'"]),
    ("times-unknown", "«раз=» называет поломку, которой нет среди прочитанных, — отказ",
     times_spec("раз=b1:3,b9:2"), 1, ["поломка b9", "нет среди прочитанных поломок"]),
    ("times-rotten", "«раз=» и строка rotten у одной поломки — отказ",
     times_spec("раз=b1:3", tail="rotten\tbite-helm.py\tb1\tдо 2999-01-01\tпричина\n"), 1,
     ["поломка b1", "и «раз=», и строка rotten"]),
    ("times-dup", "одна поломка дважды в «раз=» — отказ", times_spec("раз=b1:3,b1:3"), 1,
     ["поломка b1", "называет поломку дважды"]),
    ("unread-equal", "«не-прочитано=» равно числу непрочитанных — проходит",
     spec(UNREAD_REC, table="check\tbite-helm.py\tне-прочитано=1\n"), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("unread-differ", "«не-прочитано=» не равно — отказ", spec(UNREAD_REC), 1, ["не прочитано записей 1"]),
    ("plain-refused", "запись «имя не файл, однострочный образец, замена, случаи» — отказ по счёту, не молчание",
     spec(PLAIN_REC), 1, ["ОТКАЗ bite-helm.py · поломка b2", "не прочитано записей 1"]),
    ("plain-declared", "та же запись с «не-прочитано=1» — проходит, число стоит в итоговой строке",
     spec(PLAIN_REC, table=UNREAD_ONE), 0, [RECS1]),
    ("place-ok", "имя файла с приставкой места «service:helm.py» — образец читается и сверяется",
     spec({"b1": ("service:helm.py", ONCE, NEW, {"c1"})}), 0, ["образцов сверено 1 ·"]),
    ("place-gone", "та же запись, образец испорчен — отказ называет приёмку, поломку и файл",
     spec({"b1": ("service:helm.py", GONE, NEW, {"c1"})}), 1,
     ["ОТКАЗ bite-helm.py · поломка b1 · scripts/helm.py", "найден 0 раз"]),
    ("triples-ok", "вложенный список троек «файл, образец, замена» — читается и сверяется",
     spec({"b1": ("service", [("helm.py", ONCE, NEW)], "описание")}), 0, ["образцов сверено 1 ·"]),
    ("triples-gone", "тот же список, образец испорчен — отказ называет приёмку, поломку и файл",
     spec({"b1": ("service", [("helm.py", GONE, NEW)], "описание")}), 1,
     ["ОТКАЗ bite-helm.py · поломка b1 · scripts/helm.py", "найден 0 раз"]),
    ("triples-chain", "две тройки одного файла: вторая находится только после первой замены — проходит",
     spec({"b1": ("service", [("helm.py", ONCE, 'ONE = "gamma"'), ("helm.py", '"gamma"', '"delta"')], "описание")}), 0,
     ["образцов сверено 2 ·"]),
    ("triples-bare", "запись — сам список троек — читается и сверяется",
     spec({"b1": [("helm.py", ONCE, NEW)]}), 0, ["образцов сверено 1 ·"]),
    ("aside-ok", "реестр-карта «поломка → случаи» снят полем «мимо=» — проходит",
     spec(helm_src=FAILS_SRC, table="check\tbite-helm.py\tмимо=BREAK_FAILS\n"), 0, ["записей не прочитано 0 ·"]),
    ("aside-absent", "тот же реестр без «мимо=» — отказ по счёту, не молчание", spec(helm_src=FAILS_SRC), 1,
     ["ОТКАЗ bite-helm.py · поломка b1", "не прочитано записей 1"]),
    ("aside-unknown", "«мимо=» называет имя, которого нет в приёмке, — отказ",
     spec(table="check\tbite-helm.py\tмимо=NOPE\n"), 1, ["поломка NOPE", "«мимо=» называет реестр"]),
    ("no-table", "перечня нет — отказ", spec(table=None), 1, ["перечня нет"]),
    ("no-check", "строк check ноль — отказ", spec(helm_src=LAMBDAS, table="skip\tbite-helm.py\tпричина\n"), 1,
     ["строк check ноль"]),
    ("no-anchors", "образцов сверено ноль — отказ",
     spec({"b1": (None, None, {"c1"})}, table="check\tbite-helm.py\tбез-образца=b1\n"), 1, ["образцов сверено ноль"]),
    ("summary", "итоговая строка с числами",
     spec({"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("helm.py", "def steer(x):", "def steer(y):"),
           "b3": (None, None, {"c3"}), "b4": ("helm.py", [(GONE, NEW)], {"c4"}), "b5": ("    steer(1)\n",)},
          table="check\tbite-helm.py\tне-прочитано=1\tбез-образца=b3\nskip\tbite-omega.py\tпричина\n"
          "ci\tbite-rudder.py\tпричина\nrotten\tbite-helm.py\tb4\tдо 2000-01-01\tпричина\n",
          extra={OMEGA: LAMBDAS, RUDDER: RUDDER_SRC}), 0, [SUMMARY_LINE]),
    ("no-pack", "нет каталога пакета — код 2", None, 2, ["НЕ НА ЧЕМ МЕРИТЬ"]),
    # ── замены в коде ──
    ("const-ok", "замена-константа в функции: образец на месте — проходит", code(TIDY % ONE_LIT), 0,
     ["образцов сверено 2 ·"]),
    ("const-gone", "замена-константа испорчена — отказ, метка — имя функции", code(TIDY % GONE_LIT), 1,
     ["ОТКАЗ bite-helm.py · поломка tidy · scripts/helm.py", "найден 0 раз"]),
    ("nearest-ok", "имя по ближайшему присваиванию (первое испорчено) — проходит", code(NEAREST), 0,
     ["образцов сверено 2 ·"]),
    ("branch-counted", "имя переприсвоено в условной ветке выше — в счёт", code(BRANCH, U1), 0, [SITES1]),
    ("loop-rebound", "замена в цикле, имя связано в цикле ещё раз — в счёт", code(LOOP_REBOUND, U1), 0, [SITES1]),
    ("trivial-skipped", "«\\r\\n» → «\\n» — не замена", code(TRIVIAL), 0, ["замен и вызовов не прочитано 0 ·"]),
    ("trivial-ifexp", "«\\n» → («\\r\\n» if … else «\\n») — не замена", code(TRIVIAL_IF), 0,
     ["замен и вызовов не прочитано 0 ·"]),
    ("nontrivial-read", "«ONE» → «OFF» (3 знака) — образец", code(TIDY % '"ONE"'), 0, ["образцов сверено 2 ·"]),
    ("os-replace", "os.replace — не замена текста", code(OS_REPLACE), 0, ["замен и вызовов не прочитано 0 ·"]),
    ("inner-arg", "замена внутри аргумента другой — не отдельная поломка", code(INNER), 0, ["образцов сверено 2 ·"]),
    ("site-chain", "цепочка .replace().replace() — одна поломка, вторая пара в правленом тексте", code(SITE_CHAIN), 0,
     ["образцов сверено 3 ·"]),
    ("sub-counted", "re.sub — вид R, в счёт", code(SUB, U1), 0, [SITES1]),
    ("lambda-key-ok", "лямбда — значение словаря: образец на месте", code(LAMBDA_KEY % ONE_LIT), 0,
     ["образцов сверено 2 ·", "записей не прочитано 0 ·"]),
    ("lambda-key-gone", "лямбда — значение словаря: образец испорчен, метка — ключ", code(LAMBDA_KEY % GONE_LIT), 1,
     ["ОТКАЗ bite-helm.py · поломка m1 · scripts/helm.py"]),
    ("helper-ok", "вызов помощника: образец на месте", code(HELPER % ONE_LIT), 0, ["образцов сверено 2 ·"]),
    ("helper-gone", "вызов помощника: образец испорчен — отказ, метка swap#1", code(HELPER % GONE_LIT), 1,
     ["ОТКАЗ bite-helm.py · поломка swap#1 · scripts/helm.py"]),
    ("helper-unknown", "вызов помощника: образец невычислим — в счёт, --list называет метку",
     code(HELPER % "t.strip()", U1, args=["--list"]), 0, [SITES1, "не прочитано: swap#1"]),
    ("helper-empty", "пустой образец по умолчанию — вызов без поломки, --list печатает их число; второй вызов читается",
     code(EMPTY_DEFAULT, args=["--list"]), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·", "вызовов без поломки 1"]),
    ("helper-uncalled", "помощник, которого в модуле никто не зовёт, — метка с его именем в счёт",
     code(HELPER_DEF, U1, args=["--list"]), 0, [SITES1, "не прочитано: swap — помощник замены без вызова"]),
    ("helper-uncalled-aside", "тот же помощник снят «мимо=swap» — не в счёте",
     code(HELPER_DEF, row("мимо=swap")), 0, ["замен и вызовов не прочитано 0 ·"]),
    ("helper-transitive-ok", "переходный помощник: образец на месте", code(TRANSITIVE % ONE_LIT), 0,
     ["образцов сверено 2 ·"]),
    ("helper-transitive-gone", "переходный помощник: образец испорчен — отказ, метка twice#1",
     code(TRANSITIVE % GONE_LIT), 1, ["ОТКАЗ bite-helm.py · поломка twice#1"]),
    ("helper-list-ok", "помощник с параметром-списком: пары читаются по порядку",
     code(LIST_HELPER % repr([(ONCE, 'ONE = "gamma"'), ('"gamma"', '"delta"')])), 0, ["образцов сверено 3 ·"]),
    ("helper-list-gone", "помощник с параметром-списком: образец испорчен — отказ, метка plant#1",
     code(LIST_HELPER % repr([(GONE, NEW)])), 1, ["ОТКАЗ bite-helm.py · поломка plant#1"]),
    ("usage-ok", "реестр по употреблению без BREAK в имени: образец на месте", code(USAGE % ONE_LIT), 0,
     ["образцов сверено 2 ·"]),
    ("usage-gone", "реестр по употреблению: образец испорчен — отказ, метка — ключ", code(USAGE % GONE_LIT), 1,
     ["ОТКАЗ bite-helm.py · поломка k1 · scripts/helm.py"]),
    ("aside-area", "«мимо=» снимает область: её невычислимая замена не в счёте",
     code(UNKNOWN_AREA, row("мимо=tidy")), 0, ["замен и вызовов не прочитано 0 ·"]),
    ("aside-helper", "«мимо=» снимает помощника: его невычислимый вызов не в счёте",
     code(HELPER % "t.strip()", row("мимо=swap")), 0, ["замен и вызовов не прочитано 0 ·"]),
    ("fields-ok", "«поля=BREAKS:2,3»: образец на месте — проходит", fields({"b1": ("t1", ONCE, NEW, "v")}), 0,
     ["образцов сверено 1 ·"]),
    ("fields-gone", "«поля=»: образец испорчен — отказ", fields({"b1": ("t1", GONE, NEW, "v")}), 1,
     ["ОТКАЗ bite-helm.py · поломка b1 · scripts/helm.py", "найден 0 раз"]),
    ("fields-missing", "«поля=»: на месте образца не строка — запись в счёт",
     fields({"b1": ("t1", 5, NEW, "v"), "b2": ("t2", ONCE, NEW, "v")}), 1, ["не прочитано записей 1"]),
    ("fields-none-named", "«поля=»: None на месте образца названо в «без-образца=» — проходит",
     fields({"b1": ("t1", None, None, "v"), "b2": ("t2", ONCE, NEW, "v")}, "без-образца=b1"), 0,
     ["поломок без образца по объявлению 1"]),
    ("fields-none-unnamed", "«поля=»: None на месте образца не названо — отказ",
     fields({"b1": ("t1", None, None, "v"), "b2": ("t2", ONCE, NEW, "v")}), 1,
     ["поломка b1", "запись без образца не названа"]),
    ("fields-keys", "«поля=BREAKS:anchor,broken» у записей dict(…) — проходит",
     spec(helm_src="BREAKS = {\"b1\": dict(anchor=%s, broken='x')}\n" % ONE_LIT,
          table=row("поля=BREAKS:anchor,broken")), 0, ["образцов сверено 1 ·"]),
    ("none-named", "запись без образца названа в «без-образца=» — проходит",
     spec(NONE_REC, table="check\tbite-helm.py\tбез-образца=b2\n"), 0, ["поломок без образца по объявлению 1"]),
    ("none-unnamed", "запись без образца не названа — отказ", spec(NONE_REC), 1,
     ["поломка b2", "запись без образца не названа"]),
    ("fails-ok", "«поломок=BREAKS»: меток и имён без образца столько, сколько записей — проходит",
     spec(NONE_REC, table="check\tbite-helm.py\tбез-образца=b2\tполомок=BREAKS\n"), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("fails-unknown", "«без-образца=» называет поломку не из реестра «поломок=» — отказ",
     spec(NONE_REC, table="check\tbite-helm.py\tбез-образца=b2,b9\tполомок=BREAKS\n"), 1,
     ["поломка b9", "которой нет в реестре BREAKS"]),
    ("fails-short", "меток и имён без образца меньше, чем записей «поломок=» — отказ",
     spec(dict(NONE_REC, b3=("    steer(1)\n",)),
          table="check\tbite-helm.py\tне-прочитано=1\tбез-образца=b2\tполомок=BREAKS\n"), 1,
     ["меньше, чем записей в реестре «поломок=» (3)"]),
    ("none-clean", "строка none, после «мимо=» ничего не осталось — проходит, --list печатает причину",
     spec(table=NONE_TABLE, extra={OMEGA: OMEGA_NONE}, args=["--list"]), 0,
     ["· none 1 ·", "причина: поломки — не заменой текста"]),
    ("none-readable", "строка none у приёмки с читаемым образцом — отказ",
     spec(table=CHECK + "none\tbite-omega.py\tпричина\n", extra={OMEGA: bite({"o1": ("helm.py", ONCE, NEW)})}), 1,
     ["ОТКАЗ bite-omega.py", "образец читается — строка none не годится"]),
    ("none-noreason", "строка none без причины — отказ",
     spec(table=CHECK + "none\tbite-omega.py\tмимо=BREAK_FAILS\n", extra={OMEGA: OMEGA_NONE}), 1,
     ["у строки none нет причины"]),
    ("func-no-replace", "функция по признаку 3 без замены — метка в счёт", code(FUNC_NO, U1, args=["--list"]), 0,
     [SITES1, "не прочитано: patch_helm"]),
    ("func-with-replace", "функция по признаку 3 с заменой — образец, не метка", code(FUNC_WITH), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("sign4-outside", "приёмка с одним четвёртым признаком (помощник замены) вне перечня — отказ",
     spec(extra={KEEL: "def swap(t, old, new):\n    return t.replace(old, new)\n"}), 1,
     ["признаков поломок 4", "ОТКАЗ bite-keel.py", "не стоит в перечне"]),
    ("bytes-ok", "байтовый образец читается как UTF-8",
     spec(helm_src="BREAKS = {\"b1\": (\"helm.py\", [(%s, %s)], {\"c1\"})}\n" % (repr(ONCE.encode()),
                                                                              repr(NEW.encode()))), 0,
     ["образцов сверено 1 ·"]),
    ("bytes-bad", "байтовый образец не читается как UTF-8 — в счёт", code(BYTES_BAD, U1), 0, [SITES1]),
    ("const-used", "реестр-константа стоит образцом в замене — прочитан", code(CONST_USED), 0,
     ["записей не прочитано 0 ·", "образцов сверено 2 ·"]),
    ("const-unused", "реестр-константа не стоит нигде — в счёт",
     code("\nBREAK_OLD = %s\n" % ONE_LIT, U1), 0, [RECS1]),
    ("at-path", "«файл=…,tidy@scripts/rudder.py»: образец tidy ищется в своём пути",
     code(TIDY % '"RUDDER = 1"', row().replace("файл=scripts/helm.py", "файл=scripts/helm.py,tidy@scripts/rudder.py"),
          extra={"scripts/rudder.py": "RUDDER = 1\n"}), 0, ["образцов сверено 2 ·"]),
    ("at-unknown", "«файл=…,nope@…»: имени нет среди прочитанных — отказ",
     code(TIDY % ONE_LIT, row().replace("файл=scripts/helm.py", "файл=scripts/helm.py,nope@scripts/rudder.py"),
          extra={"scripts/rudder.py": "RUDDER = 1\n"}), 1, ["поломка nope", "уточняет nope@"]),
    ("fstring-ok", "f-строка без формата вычисляется", code(FSTRING % ""), 0, ["образцов сверено 2 ·"]),
    ("fstring-conversion", "f-строка с !r — в счёт", code(FSTRING % "!r", U1), 0, [SITES1]),
    ("index-ok", "ИМЯ[i] от вычисленного кортежа", code(INDEX % "0"), 0, ["образцов сверено 2 ·"]),
    ("index-bad", "ИМЯ[i] вне длины кортежа — в счёт", code(INDEX % "5", U1), 0, [SITES1]),
    ("derived-ok", "константа.replace(конст, конст) вычисляется, сама не замена", code(DERIVED), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    # ── шесть условий правила ближайшего присваивания ──
    ("reg-mutated-item", "реестр правится после определения (ИМЯ[k] = …) — целиком в счёт", code(REG_ITEM, U1), 0,
     [RECS1, "образцов сверено 1 ·"]),
    ("reg-mutated-call", "реестр правится в функции (.update) — целиком в счёт", code(REG_CALL, U1), 0,
     [RECS1, "образцов сверено 1 ·"]),
    ("param-shadow", "параметр с именем присваивания модуля выше def — транзит, не образец (помощник без вызова — "
     "в счёт)", code(PARAM_SHADOW, U1), 0, ["образцов сверено 1 ·", SITES1]),
    ("free-module", "имя, не связанное в функции, берётся из модуля", code(FREE_MODULE), 0, ["образцов сверено 2 ·"]),
    ("local-later", "имя связано в функции ниже места — в счёт, модуль не берётся", code(LOCAL_LATER, U1), 0, [SITES1]),
    ("loop-over-old", "над циклом «old = …», а образец — из источника цикла", code(LOOP_OVER_OLD), 0,
     ["образцов сверено 2 ·"]),
    ("unpack-local", "источник цикла — локальный список, вычисленный по тому же правилу", code(UNPACK_LOCAL), 0,
     ["образцов сверено 2 ·"]),
    ("unpack-stmt", "распаковка «old, new = (…)» связывает имя; выше — испорченное присваивание", code(UNPACK_STMT), 0,
     ["образцов сверено 2 ·"]),
    ("loop-uncomputable", "источник цикла невычислим — в счёт", code(LOOP_UNCOMPUTABLE, U1), 0, [SITES1]),
    ("default-passed", "аргумент передан — значение по умолчанию (испорченное) не читается",
     code(DEFAULT % (", " + ONE_LIT)), 0, ["образцов сверено 2 ·"]),
    ("default-used", "аргумента нет — читается значение по умолчанию (испорченное): отказ", code(DEFAULT % ""), 1,
     ["ОТКАЗ bite-helm.py · поломка swap#1 · scripts/helm.py"]),
    ("free-once", "свободное имя лямбды связано в функции один раз — значение", code(FREE_ONCE), 0,
     ["образцов сверено 2 ·"]),
    ("free-twice", "свободное имя лямбды связано дважды — в момент вызова не одно: в счёт", code(FREE_TWICE, U1), 0,
     [SITES1]),
    ("free-loop", "свободное имя лямбды — переменная цикла: в счёт", code(FREE_LOOP, U1), 0, [SITES1]),
    ("walrus-bound", "«:=» выше места связывает имя — в счёт", code(WALRUS % "old", U1), 0, [SITES1]),
    ("walrus-free", "«:=» связывает другое имя — образец читается", code(WALRUS % "other"), 0,
     ["образцов сверено 2 ·"]),
    ("with-bound", "«with … as» выше места связывает имя — в счёт", code(WITH % "old", U1), 0, [SITES1]),
    ("with-free", "«with … as» связывает другое имя — образец читается", code(WITH % "handle"), 0,
     ["образцов сверено 2 ·"]),
    ("aug-bound", "«+=» выше места связывает имя — в счёт", code(AUG % "old", U1), 0, [SITES1]),
    ("aug-free", "«+=» правит другое имя — образец читается", code(AUG % "other"), 0, ["образцов сверено 2 ·"]),
    ("match-bound", "захват match выше места связывает имя — в счёт", code(MATCH % "old", U1), 0, [SITES1]),
    ("match-free", "захват match связывает другое имя — образец читается", code(MATCH % "other"), 0,
     ["образцов сверено 2 ·"]),
    ("sites-print", "--sites печатает замену: строка, область, вид, метка, образец, сколько найден",
     code(TIDY % ONE_LIT, args=["--sites", "bite-helm.py"]), 0,
     ["замены и вызовы помощников bite-helm.py: 1", '· tidy · S · tidy · «ONE = "alpha"» · scripts/helm.py×1']),
    ("star-ok", "X.replace(*ИМЯ): пара из имени модуля, образец на месте", code(STAR % ONE_LIT), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("star-gone", "X.replace(*ИМЯ): образец испорчен — отказ, метка tidy", code(STAR % GONE_LIT), 1,
     ["ОТКАЗ bite-helm.py · поломка tidy · scripts/helm.py"]),
    ("star-trivial", "X.replace(*ИМЯ) с парой «\\r\\n» → «\\n» — не замена", code(STAR_TRIVIAL), 0,
     ["образцов сверено 1 ·", "замен и вызовов не прочитано 0 ·"]),
    ("star-unknown", "X.replace(*параметр) — в счёт", code(STAR_PARAM, U1), 0, [SITES1]),
    ("reshape-ok", "«old = old.replace(«\\n», «\\r\\n»)» под if — правка формы, образец помощника читается",
     code(RESHAPE % ONE_LIT), 0, ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("reshape-loop", "«old, new = old.replace(…), new.replace(…)» в цикле — правка формы, пары читаются",
     code(RESHAPE_LOOP % repr([(ONCE, 'ONE = "gamma"')])), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("reshape-wide", "«old = old.replace(«alpha», «gamma»)» — нетривиальная правка связывает имя, в счёт",
     code(RESHAPE_WIDE % ONE_LIT, U1), 0, [SITES1]),
    ("reshape-short", "«old = old.replace(«ON», «GO»)» — короткая правка других знаков: связывание, в счёт",
     code(RESHAPE_SHORT % ONE_LIT, U1), 0, [SITES1]),
    ("reshape-short-loop", "то же в распаковке в цикле — имя связано в цикле ещё раз, в счёт",
     code(RESHAPE_SHORT_LOOP % repr([(ONCE, 'ONE = "gamma"')]), U1), 0, [SITES1]),
    ("reshape-short-plain", "та же правка без условия у константы — значение вычислено, отказ называет настоящий образец",
     code(RESHAPE_SHORT_PLAIN), 1, ["образец найден 0 раз", "'GOE = \"alpha\"'"]),
    ("comp-walrus-bound", "«:=» внутри включения выше места связывает имя объемлющей области — в счёт",
     code(COMP_WALRUS % "old", U1), 0, [SITES1]),
    ("comp-walrus-free", "«:=» внутри включения связывает другое имя — образец читается", code(COMP_WALRUS % "other"), 0,
     ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("comp-walrus-lambda", "«:=» в лямбде внутри включения связывает имя лямбды, не объемлющей области — читается",
     code(COMP_WALRUS_LAMBDA), 0, ["образцов сверено 2 ·", "замен и вызовов не прочитано 0 ·"]),
    ("head-def-default", "«:=» в значении по умолчанию вложенной def связывает имя объемлющей области — в счёт",
     code(IN_TIDY % '    def g(a=(old := "GONE = 1")): return a', U1), 0, [SITES1]),
    ("head-def-kwonly", "то же у параметра только по ключу — в счёт",
     code(IN_TIDY % '    def g(*, a=(old := "GONE = 1")): return a', U1), 0, [SITES1]),
    ("head-lambda-default", "«:=» в значении по умолчанию лямбды — в счёт",
     code(IN_TIDY % '    f = lambda a=(old := "GONE = 1"): a', U1), 0, [SITES1]),
    ("head-decorator", "«:=» в декораторе вложенной def — в счёт",
     code(IN_TIDY % '    @((old := "GONE = 1") and (lambda f: f))\n    def g(): pass', U1), 0, [SITES1]),
    ("head-class-base", "«:=» в базе вложенного класса — в счёт",
     code(IN_TIDY % '    class K((old := "GONE = 1") and object): pass', U1), 0, [SITES1]),
    ("head-class-keyword", "«:=» в ключе вложенного класса — в счёт",
     code(IN_TIDY % '    class K(metaclass=(old := "GONE = 1") and type): pass', U1), 0, [SITES1]),
    ("head-lambda-nested", "«:=» в заголовке лямбды, стоящей в значении по умолчанию def, — в счёт",
     code(IN_TIDY % '    def g(a=(lambda b=(old := "GONE = 1"): b)): return a', U1), 0, [SITES1]),
    ("head-mutation", "правка имени в значении по умолчанию вложенной def — в счёт",
     code(PAIR_TIDY % "    def g(a=pair.insert(0, 'GONE = 1')): return a", U1), 0, [SITES1]),
    ("head-other-name", "«:=» в заголовке связывает другое имя — образец читается",
     code(IN_TIDY % '    def g(a=(other := "GONE = 1")): return a'), 0, READ2),
    ("head-lambda-body", "«:=» в теле лямбды, стоящей в значении по умолчанию, — её собственная область: читается",
     code(IN_TIDY % '    def g(a=(lambda: (old := "GONE = 1"))): return a'), 0, READ2),
    ("head-method-default", "значение по умолчанию метода исполняется в теле класса, не в функции: читается",
     code(IN_TIDY % '    class K:\n        def m(self, a=(old := "GONE = 1")): return a'), 0, READ2),
    ("comp-lambda-default", "«:=» в заголовке лямбды внутри включения — в счёт",
     code(IN_TIDY % '    [(lambda a=(old := x): a) for x in ["GONE = 1"]]', U1), 0, [SITES1]),
    ("comp-mutation", "правка имени внутри включения — в счёт",
     code(PAIR_TIDY % "    [pair.insert(0, p) for p in ['GONE = 1']]", U1), 0, [SITES1]),
    ("comp-mutation-own", "правка переменной самого включения имя области не трогает — читается",
     code(PAIR_TIDY % "    [pair.insert(0, 'GONE = 1') for pair in [[1]]]"), 0, READ2),
    # ── правки копии службы ──
    ("svc-ok", "правка службы: образец стоит в исходнике один раз — проходит", svc([("Hull.cs", SVC_ONCE, "x")]), 0,
     ["копию службы правят приёмок 1: образцов 1, не прочитано 0"]),
    ("svc-gone", "правка службы: образец сдвинут — отказ называет приёмку, строку, файл и образец",
     svc([("Hull.cs", SVC_GONE, "x")]), 1,
     ["ОТКАЗ bite-mast.py:2 · поломка службы · vnext/service/GordiWall/Hull.cs", "образец найден 0 раз в исходнике", SVC_GONE]),
    ("svc-twice", "правка службы: образец стоит дважды — отказ", svc([("Hull.cs", 'Second("beta");', "x")]), 1,
     ["ОТКАЗ bite-mast.py:2", "образец найден 2 раз в исходнике"]),
    ("svc-chain", "образец второй правки появляется после первой — проходит",
     svc([("Hull.cs", SVC_ONCE, "Third();"), ("Hull.cs", "Third();", "x")]), 0, ["образцов 2, не прочитано 0"]),
    ("svc-own-copies", "первая правка стёрла образец второй, а в исходнике он есть — проходит: копия у каждой своя",
     svc([("Hull.cs", SVC_ONCE, "x"), ("Hull.cs", SVC_ONCE, "y")]), 0, ["образцов 2, не прочитано 0"]),
    ("svc-no-file", "правка называет файл, которого в исходниках службы нет, — отказ", svc([("Deck.cs", SVC_ONCE, "x")]), 1,
     ["ОТКАЗ bite-mast.py:2 · поломка службы · vnext/service/GordiWall/Deck.cs — такого файла в исходниках службы нет"]),
    ("svc-prefix", "«service:Hull.cs» — тот же файл: сдвинутый образец отвергнут", svc([("service:Hull.cs", SVC_GONE, "x")]), 1,
     ["vnext/service/GordiWall/Hull.cs — образец найден 0 раз"]),
    ("svc-star", "«*ИМЯ» в кортеже раскрыто: сдвинутый образец отвергнут",
     svc(f'[]\nPAIR = ({SVC_GONE!r}, "x")\nEDITS = [("Hull.cs", *PAIR)]'), 1, ["vnext/service/GordiWall/Hull.cs — образец найден 0 раз"]),
    ("svc-maker", "правку возвращает функция: отвергнут вызов со сдвинутым образцом",
     svc(f'[swap({SVC_ONCE!r})]\nMORE = [swap({SVC_GONE!r})]\n\n\ndef swap(old):\n    return ("Hull.cs", old, "x")'), 1,
     ["ОТКАЗ bite-mast.py:3 · поломка службы · vnext/service/GordiWall/Hull.cs — образец найден 0 раз", "ОТКАЗОВ 1 "]),
    ("svc-maker-ok", "правку возвращает функция, образец на месте — проходит, сама функция непрочитанной не считается",
     svc(f'[swap({SVC_ONCE!r})]\n\n\ndef swap(old):\n    return ("Hull.cs", old, "x")'), 0, ["образцов 1, не прочитано 0"]),
    ("svc-unread", "образец невычислим, строки service нет — отказ, непрочитанное названо",
     svc('[("Hull.cs", kit.ANCHOR, "x")]'), 1,
     ["не прочитано bite-mast.py:2 · поломка службы · Hull.cs: образец не вычислен", "перечень объявляет строкой service 0"]),
    ("svc-unread-row", "образец невычислим, строка service есть — проходит и печатает причину",
     svc('[("Hull.cs", kit.ANCHOR, "x")]', svc_row()), 0,
     ["не прочитано bite-mast.py:2 · поломка службы", f"причина: {SVC_WHY}", "образцов 0, не прочитано 1"]),
    ("svc-row-extra", "все правки прочитаны, а строка service осталась — отказ", svc([("Hull.cs", SVC_ONCE, "x")], svc_row()), 1,
     ["не прочитано правок копии службы 0, а перечень объявляет строкой service 1"]),
    ("svc-row-reason", "строка service без причины — отказ", svc('[("Hull.cs", kit.ANCHOR, "x")]', svc_row(reason="")), 1,
     ["строка service не читается"]),
    ("svc-row-alien", "строка service у приёмки, которая копию службы не собирает, — отказ",
     svc([("Hull.cs", SVC_ONCE, "x")], svc_row(), builds=False), 1, ["строка service, а копию службы приёмка не собирает"]),
    ("svc-named", "файл службы назван, а правки к нему не прочитано — отказ",
     svc('[("Hull.cs", ' + repr(SVC_ONCE) + ', "x"), make("Deck.cs")]'), 1, ["Deck.cs: файл назван, а правки к нему не прочитано"]),
    ("svc-path", "имя файла службы в пути («/») — не правка: проходит",
     svc('[("Hull.cs", ' + repr(SVC_ONCE) + ', "x")]\nSRC = ROOT / "Deck.cs"'), 0, ["образцов 1, не прочитано 0"]),
    ("svc-nothing", "копия службы собирается, а правок не нашлось — отказ", svc("make()"), 1, ["правки не найдены вовсе"]),
    ("svc-alias", "сборка копии службы взята под другим именем — отказ называет строку",
     svc([("Hull.cs", SVC_GONE, "x")], alias=True), 1,
     ["не прочитано bite-mast.py:6 · поломка службы · build_broken_service взята под другим именем"]),
] + reg_cases() + name_cases()


def build(root: Path, tree: dict) -> Path:
    for rel, text in tree["files"].items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    if tree["table"] is not None:
        (root / "vnext" / "tools").mkdir(parents=True, exist_ok=True)
        (root / "vnext" / "tools" / "break-anchors.tsv").write_text(tree["table"], encoding="utf-8", newline="\n")
    (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (root / ".github" / "workflows" / "ci.yml").write_text(tree["ci"], encoding="utf-8", newline="\n")
    return root


def load(path: Path, name: str):
    spec_ = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(mod)
    return mod


def run_guard(mod, pack: Path, args=()):
    """Проверка (или её поломанная копия) с ключом --pack в этом же процессе: (код, вывод)."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code_ = mod.main(["--pack", str(pack), *args])
    except SystemExit as e:
        code_ = e.code if isinstance(e.code, int) else 2
    except Exception as e:                       # поломанная копия упала — это тоже «случай не прошёл»
        code_ = f"сбой {e.__class__.__name__}: {e}"
    return code_, buf.getvalue()


def judge_cases(mod, packs: dict) -> dict:
    """{имя случая: (прошёл ли, код, недостающие слова)}."""
    out = {}
    for name, _title, tree, want, words in CASES:
        code_, text = run_guard(mod, packs[name], (tree or {}).get("args", ()))
        missing = [w for w in words if w not in text]
        out[name] = (code_ == want and not missing, code_, missing)
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not TOOL.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет проверки {TOOL.as_posix()} — мерить нечем")
        return 2
    names = [c[0] for c in CASES]
    twice = sorted({n for n in names if names.count(n) > 1})
    strange = sorted({c for _f, _p, cases, _w in BREAKS.values() for c in cases} - set(names))
    if twice or strange:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: имена случаев дважды {twice} · поломки называют случаи, которых нет {strange}")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="bite-break-anchors-"))
    failed, unchecked, caught = 0, 0, 0
    try:
        packs = {name: (build(tmp / "packs" / name, tree) if tree else tmp / "packs" / "nowhere")
                 for name, _t, tree, _w, _s in CASES}
        clean = judge_cases(load(TOOL, "guard_break_anchors_clean"), packs)
        for name, title, _tree, want, words in CASES:
            ok, code_, missing = clean[name]
            failed += not ok
            print(f"{'✅' if ok else '🔴'} {name} {title}\n   код {code_} (ждали {want})"
                  + (f"; нет слов: {missing}" if missing else f"; слова на месте: {words}"))

        # настоящее дерево пакета — отдельным процессом, как в CI
        done = subprocess.run([sys.executable, "-X", "utf8", str(TOOL)], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=300)
        out = (done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines()
        ok = done.returncode == 0 and bool(out) and out[-1].startswith("✅ ОБРАЗЦЫ СОШЛИСЬ")
        failed += not ok
        print(f"{'✅' if ok else '🔴'} real-pack настоящее дерево пакета — код 0\n   код {done.returncode}; "
              f"итог: {out[-1].lstrip('✅🔴 ') if out else 'вывода нет'}")       # без знака: счёт знаков — приёмки
        if not ok:
            print("\n".join("   " + line for line in out[-15:]))

        # нарочные поломки — в копиях проверки; каждая обязана провалить ровно названные случаи
        src = TOOL.read_text(encoding="utf-8")
        for name, (_file, pairs, cases, what) in BREAKS.items():
            text = src
            for old, new in pairs:
                n = text.count(old)
                if n != 1:
                    print(f"⛔ {name} НЕ ПРОВЕРЕНО: образец поломки найден {n} раз (ждали 1): {old.strip()[:70]!r}")
                    unchecked += 1
                    break
                text = text.replace(old, new)
            else:
                copy = tmp / "breaks" / name / GUARD_NAME
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_text(text, encoding="utf-8", newline="\n")
                got = judge_cases(load(copy, "guard_break_" + name.replace("-", "_")), packs)
                fell = {c for c, (ok, _code, _m) in got.items() if not ok}
                exact = fell == cases
                caught += exact
                failed += not exact
                print(f"{'✅' if exact else '🔴'} {name} ({what}) проваливает ровно: {', '.join(sorted(cases))}"
                      + ("" if exact else f"\n   а провалились: {', '.join(sorted(fell)) or 'ни одного'}"))
    finally:
        mezo_stand.remove_tree(tmp)        # только свой каталог из tempfile.mkdtemp; не убрался — скажет
    total = len(CASES) + 1
    ok = failed == 0 and unchecked == 0
    word = ("✅ ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ ПРИНЯТА" if ok else "🔴 ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ НЕ ПРИНЯТА" if failed
            else "⛔ ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ: провалов нет, но НЕ ПРОВЕРЕНО поломок " + str(unchecked))
    print(f"\n{word} — случаев {total}, нарочных поломок поймано {caught} из {len(BREAKS)}")
    return 1 if failed else 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(main())
