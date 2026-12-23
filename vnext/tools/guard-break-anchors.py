#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-break-anchors — проверка по тексту: каждая замена текста в приёмке сверена с испытуемым файлом или снята поимённо.

    python vnext/tools/guard-break-anchors.py                    # дерево пакета (корень — каталог выше vnext/tools)
    python vnext/tools/guard-break-anchors.py --pack <корень>    # другое дерево (приёмка гоняет подделку)
    python vnext/tools/guard-break-anchors.py --table <файл>     # другой перечень
    python vnext/tools/guard-break-anchors.py --list             # состояния приёмок и непрочитанное поимённо
    python vnext/tools/guard-break-anchors.py --sites <приёмка>  # каждая замена и каждый вызов помощника приёмки

ПРЕДМЕТ. Нарочная поломка приёмки находит место вставки по образцу — дословному куску кода испытуемого файла. Правка
файла меняет кусок: поломка перестаёт вкладываться, а приёмка без поломок проходит — снаружи всё выглядит исправным.
Проверка ловит это по тексту: приёмки НЕ запускаются и НЕ импортируются, исходник читается разбором (ast). Только чтение.
ПРИНЦИП: каждая нетривиальная замена текста в приёмке — образец поломки, пока её поимённо не сняли в перечне. Списка
«поломочных» имён функций для чтения нет: читается всё.

ПРИЗНАКИ «у приёмки vnext/prototype/bite-*.py есть нарочные поломки» — SIGNS, их четыре: строка «--break» в исходнике ·
  присваивание уровня модуля с именем, содержащим BREAK или MUTANT · функция с именем на patch, break_, apply_break,
  mutat, broken, anchored · помощник замены (функция, параметр которой стоит образцом). Судится приёмка с признаками
  ИЛИ хотя бы с одной нетривиальной заменой текста (в счёт входят и невычислимые замены — re.sub и прочие): она обязана
  стоять в перечне. Приёмка без признаков и без нетривиальных замен не судится и в --list не печатается.

ВЫЧИСЛЕНИЕ (общее для всех правил). Вычисляются: строки; байты — как UTF-8 (не читаются как UTF-8 — невычислимы);
  склейка «+»; кортежи, списки, словари и dict(k=v, …); множество — набор случаев; f-строка, все вставки которой
  вычисляются в строки без формата и без преобразования; ИМЯ[i] от вычисленного кортежа или списка;
  константа.replace(конст, конст[, n]) и цепочки таких вызовов. Остальное (вызовы, атрибуты, включения, лямбды) —
  невычислимо.
  Имя — по БЛИЖАЙШЕМУ ПРЕДШЕСТВУЮЩЕМУ связыванию: от места употребления вверх по блокам; в каждом блоке смотрятся
  предыдущие операторы-соседи; ближайший сосед, внутри которого имя связывается или правится, решает: простое
  присваивание «имя = выражение» → значение выражения; распаковка «a, b = источник» → переменная распаковки; любое
  другое → невычислимо. Связывания — полный перечень: присваивание, присваивание с пометкой типа, += и прочие
  составные присваивания, := (в том числе внутри включения или генератора: там оно связывает имя объемлющей
  области), with … as, except … as, import … as и from … import, del, захват в match, def и class
  (заголовок вложенной def, лямбды или класса — декораторы, значения по умолчанию, базы и ключи класса —
  исполняется в объемлющей области: «:=» и правка в нём считаются здесь же, в том числе в заголовке лямбды,
  стоящей внутри включения или другого заголовка; тело вложенной области — её собственное)
  того же имени, заголовок for, распаковка, global и nonlocal (nonlocal во вложенной функции связывает имя в
  объемлющей — связывателем считается сам def); правка — ИМЯ[k] = …, .update, .append, .extend, .insert, .pop,
  .setdefault, .clear, .remove, .popitem, del ИМЯ[…], а у имени модуля и += на верхнем уровне; вызов правящего
  метода считается и внутри включения или генератора — включение исполняется на месте, генератор считается так
  же, хотя исполнится только при переборе (переменные включений этого выражения — не имена области). Составные
  операторы — if, for, while, try и try/except*, with, match. Заголовок for над местом употребления — переменная
  цикла (поиск выше него не идёт); части составного оператора, исполняемые раньше места (условие if и while, тело try
  перед except/else/finally, тело цикла перед else, захват и условие case, выражения with), — тоже связывания. Замена
  в теле цикла, а имя связано или правится в этом цикле где-то ещё, — невычислимо.
  ПРАВКА ФОРМЫ — не связывание: «ИМЯ = ИМЯ.replace(…)[.replace(…)…]», где каждая замена меняет только концы строк
  (и образец, и замена — непустые строки из одних знаков CR и LF), и то же в распаковке
  «a, b = a.replace(…), b.replace(…)». Поиск идёт мимо неё выше, как будто её нет; образец сверяется в тексте ДО
  правки формы (файлы пакета хранятся с LF). Замена любых других знаков, даже короткая («ON» → «GO»), меняет сам
  образец — это связывание: значение вычисляется по общим правилам (у константы получается новый образец, и
  сверяется уже он), а где вычислить нельзя, имя невычислимо и замена входит в счёт.
  Граница функции: имя, связанное где угодно в функции, — локальное во ВСЕЙ функции, поиск не переходит за def и
  значение модуля для него не берётся никогда. Не найдено выше места: параметр → транзит (у вызова без аргумента —
  значение по умолчанию); связано ниже или в другой ветке → невычислимо; не связано в функции нигде — свободное.
  Свободное имя вложенной функции или лямбды берётся в момент ВЫЗОВА: в объемлющей функции связано ровно один раз
  простым присваиванием → его значение; распаковкой → переменная распаковки; только параметром → транзит; больше
  одного раза, заголовком цикла или иначе → невычислимо; не связано — ищется дальше наружу. Имя модуля из функции
  вычисляется, только если связано в модуле ровно один раз простым присваиванием на верхнем уровне, нигде не правится
  и ни одна функция не объявляет его global. «Первое присваивание побеждает» не применяется нигде.

ЗАМЕНА — вызов X.replace(a, b[, n]) с двумя и более позиционными аргументами (или со звёздочкой), КРОМЕ: тривиальной
  (a и b вычисляются в строки не длиннее 2 знаков каждая: "\\r\\n" → "\\n"); os.replace(…); замены с вычисленным
  получателем (это вычисление новой строки); замены внутри аргументов другой замены. Цепочка
  X.replace(a1, b1).replace(a2, b2) — одна поломка из пар по порядку, вторая считается в уже правленом тексте.
  X.replace(*ИМЯ), где ИМЯ вычисляется в кортеж или список «образец, замена[, число]» из строк, — та же замена вида S
  с этой парой (тривиальна — по тем же двум строкам); звёздочка, которая так не вычисляется, — U.
  Замена по шаблону — re.sub, re.subn, <x>.sub, <x>.subn с двумя и более позиционными аргументами — вид R: образец из
  неё не читается никогда, она только входит в счёт. Область замены — имя ближайшей объемлющей функции; лямбда в
  присваивании уровня модуля ИМЯ = … → область ИМЯ; код уровня модуля → «модуль».
  Вид — по первому аргументу a. S — a вычислен в строку: это образец; метка — область, если замена видов S, U, R в
  ней одна, иначе область#k (k — номер по тексту); у лямбды-значения словаря уровня модуля — ключ словаря (запись
  реестра с этим ключом читается своей лямбдой). T (транзит) — образец приходит извне: a — параметр объемлющей
  функции (функция — помощник замены); a — переменная цикла или распаковки (в том числе ИМЯ[i] от неё), чей источник
  сводится к одному имени: параметр → помощник с параметром-списком записей; имя модуля → реестр по употреблению
  (читается как реестр, даже без BREAK и MUTANT в имени); литерал или локальное имя, вычисленное в список записей, →
  реестр с меткой области. U — всё остальное: невычислимо, входит в счёт.
  Помощник переходный: функция, передающая СВОЙ параметр на место образца в вызове помощника, сама помощник.
ВЫЗОВ ПОМОЩНИКА — helper(…) или что-то.helper(…) в любом месте модуля; метка helper#k (k — номер вызова по тексту).
  Аргумент на месте параметра образца (позиционный, по имени или из вычисленной звёздочки; не передан — значение по
  умолчанию): вычислен в строку → образец, замена — аргумент на месте параметра замены; None или пустая строка →
  вызов без поломки (их число у приёмки печатает --list); транзит (параметр вызывающего, переменная цикла над
  реестром или параметром) → не образец; иное, невычислимая звёздочка, нет аргумента и нет значения по умолчанию →
  в счёт. У помощника с параметром-списком аргумент читается как запись по Ч1–Ч4. Помощник, которого в модуле не
  зовёт ни один вызов (например, передан как значение), — непрочитанная метка с его именем.

РЕЕСТР — присваивание верхнего уровня модуля с именем, содержащим BREAK или MUTANT, и всякий реестр по употреблению;
  читается по КАЖДОМУ своему присваиванию. Реестр, который правится после определения или объявлен global, невычислим
  целиком: непрочитанная запись с его именем. Запись — значение словаря или элемент списка; реестр, который сам имеет
  форму записи, — одна запись. Образец в записи:
    Ч1 вложенный список, где КАЖДЫЙ элемент — пара строк «образец, замена»: пары одной поломки кладутся по порядку на
       копию текста, каждая считается в УЖЕ правленом тексте (так их кладёт сама приёмка);
    Ч2 запись-пара «образец, замена» (допустим третий элемент — набор случаев);
    Ч3 строка сразу за строкой-именем файла: «файл, образец[, замена…]»; за именем файла может стоять список пар (Ч1).
       Имя файла может нести приставку места «слово:» (service:Body.cs) — файлом считается часть за ней;
    Ч4 список, где КАЖДЫЙ элемент — тройка строк «файл, образец, замена» (запись сама или вложенный список): тройки
       одного файла кладутся на его копию по порядку, как пары Ч1.
  Запись из одних None и набора случаев — запись без образца: обязана стоять в «без-образца=». ЛЮБАЯ другая запись,
  из которой не прочитан ни один образец, — непрочитанная и входит в счёт: третьего состояния нет. Невычислимый
  реестр, который ссылается только на другие реестры, — вспомогательный: образцов не несёт. Реестр-константа (строка
  или байты) прочитан, если его имя стоит образцом или заменой хотя бы в одной прочитанной замене, вызове или записи;
  иначе — непрочитанная запись. Функция с именем по признаку 3, в которой нет ни замены, ни вызова помощника и которая
  сама не помощник, — непрочитанная метка с её именем: её поломка делается не заменой текста.
  Файл образца — имя из записи, иначе поле «файл=» строки перечня (путей несколько — образец обязан встретиться ровно
  один раз во всех них вместе). «ИМЯ@путь» в «файл=»: образцы с меткой ИМЯ… (реестр, область, помощник, метка)
  ищутся в названном пути, остальные — в путях без «@». Имя файла из записи разрешается: путь из перечня ·
  scripts/<имя> (приёмка берёт копию scripts) · единственный файл пакета с таким именем · иначе отказ «уточни путь в
  перечне». CRLF → LF перед счётом.

ПРАВКИ КОПИИ СЛУЖБЫ — у приёмки, которая зовёт build_broken_service (mezo_stand: копия исходников службы с правками и её
  сборка). Судятся у КАЖДОЙ такой приёмки: в любом состоянии перечня и вне его, — её саму часто гоняет только набор вне CI.
  Правка — кортеж или список из трёх и более элементов «файл, образец, замена, …», файл — имя *.cs, *.csproj или
  *.manifest (приставка места «слово:» снимается, «*ИМЯ» от вычисленного кортежа раскрывается); либо вызов функции
  модуля, последний оператор которой — return такого кортежа: её параметры заменяются аргументами вызова. Образец
  обязан стоять в vnext/service/GordiWall/<файл> ровно один раз — в исходнике ИЛИ в тексте, на который по порядку легли
  правки этой приёмки, стоящие выше: одни приёмки вкладывают все правки в одну копию, другие собирают копию на каждую.
  Строка rotten такую правку не откладывает: образец чинится.
  Не прочитано: правка, чей образец невычислим; файл службы, названный строкой не в пути (не через «/»), к которому не
  прочитано ни одной правки; сборка копии, у которой не нашлось ничего; build_broken_service, взятая под другим именем
  (import … as, присваивание, передача значением) без единого прямого вызова. Непрочитанное печатается всегда и обязано
  стоять в перечне строкой service с причиной.

ПЕРЕЧЕНЬ vnext/tools/break-anchors.tsv (табуляция; «#» — комментарий). Строка состояния у приёмки ровно одна:
  check  приёмка [файл=путь[,путь][,ИМЯ@путь]] [мимо=ИМЯ,…] [не-прочитано=N] [поля=РЕЕСТР:i,j[,k][;…]]
         [без-образца=ИМЯ,…] [поломок=РЕЕСТР] [раз=ПОЛОМКА:N,…] — образцы сверяет эта проверка.
         мимо= — реестр, область или помощник, которые не читаются: замены снятой области и вызовы снятого помощника
           не читаются и в счёт не входят; всякий новый реестр, область, помощник читается сам;
         не-прочитано= — число непрочитанных меток: записей, замен U и R, невычислимых вызовов, функций по признаку 3
           без замены (по умолчанию 0);
         поля=РЕЕСТР:i,j[,k] — в каждой записи образец на месте i, замена на месте j, имя файла на месте k (места с 1;
           у записей-словарей — ключи); поля=РЕЕСТР:i — на месте i пара или список пар (Ч1–Ч2), либо None — запись
           без образца. РЕЕСТР — имя реестра или область литерала. Названное читается ТОЛЬКО этим правилом; запись
           без строки на названном месте — непрочитанная;
         без-образца= — поломки, которые делаются не заменой текста;
         поломок=РЕЕСТР — реестр, перечисляющий поломки приёмки (может стоять и в «мимо=»): тогда каждое имя
           «без-образца=» — его ключ (у списка — первый элемент записи), и прочитанных меток вместе с этими именами
           не меньше, чем в нём записей;
         раз=ПОЛОМКА:N[,ПОЛОМКА:N…] — у названной поломки образец по замыслу стоит ровно N раз, а не один (N —
           целое ≥ 2; ПОЛОМКА — метка из строк rotten и вывода --sites; у поломки из нескольких пар — каждая пара);
  none   приёмка [мимо=ИМЯ,…] причина — в приёмке нет ни одной поломки заменой текста: после «мимо=» не осталось ни
         образца, ни непрочитанной метки, ни записи;
  ci     приёмка причина — образцы всех поломок сверяет сам прогон приёмки без ключа, и она стоит в ci.yml;
  skip   приёмка причина — не покрыта;
  rotten приёмка поломка до ГГГГ-ММ-ДД причина — образец устарел, ещё не починен (только у check). Строка rotten
         в выводе несёт свою причину из перечня. Срок в прошлом проверку не роняет: строка печатается со словами
         «СРОК ВЫШЕЛ» и входит в итог отдельным числом;
  service приёмка не-прочитано=N причина — N правок копии службы не читаются; строка — сверх строки состояния.
ОТКАЗ (код 1; строка называет приёмку, поломку и файл): образец найден не ровно один раз без строки rotten · образец
пустой · приёмка с заменами или признаками вне перечня · две строки состояния · перечень называет приёмку, файл,
реестр, область, помощника, поломку или ИМЯ@, которых нет · у check ноль образцов или непрочитанных меток не
столько, сколько «не-прочитано=» · запись без образца не названа в «без-образца=» · имя «без-образца=» не из
реестра «поломок=» или меток меньше записей · строка none, а образец, метка или запись остались · у none, ci, skip,
rotten нет причины · skip у читаемой · ci у приёмки не из строк run: ci.yml · имя файла в нескольких местах без
уточнения (каталог с точкой в начале имени местом не считается, кроме своих каталогов пакета .github, .githooks
и .claude-plugin: черновой каталог рядом с пакетом отказа не даёт) · rotten снова находится, без срока или не у приёмки в check · у поломки из «раз=» образец найден не
ровно N раз · в «раз=» N не целое ≥ 2, поломка не из прочитанных, одна поломка дважды или та же поломка и в строке
rotten · перечня нет, строк check ноль, образцов ноль · образец правки службы не стоит ровно один раз ни в исходнике, ни
после правок выше (строка называет приёмку с номером строки, файл и начало образца) · файла правки нет в исходниках
службы · непрочитанных правок не столько, сколько в строке service. Код 2 — нет каталога пакета.
ГРАНИЦА, названная вслух: судятся приёмки vnext/prototype/bite-*.py; приёмки в scripts/ и vnext/tools/ — нет.
ЧЕГО ПРОВЕРКА НЕ ВИДИТ: поломка, сделанная не заменой текста и не названная в «без-образца=» (видна только функция по
признаку 3 без замены); приёмка без признаков и без единой нетривиальной замены текста (поломка записью файла,
срезом, удалением строки) — она не судится и не считается; проверка сверяет, что образец стоит в названном файле, а
не что замена в прогоне идёт по тексту именно этого файла; замена, снятая «мимо=» (область, помощник, реестр не
читаются вовсе); строка ci держится на чтении приёмки человеком; строка skip не сверяет ничего;
«раз=» сверяет число мест, а не то, какое из них правит поломка; у замены первого из N то, что поломка даёт отказ,
доказывает только прогон самой приёмки;
правка службы, у которой не вычислилось имя файла, видна, только если к этому файлу не прочитано ни одной правки; одна
копия у правок или у каждой своя, проверка не различает и пропустит: образец, который в исходнике есть, а предыдущей
правкой той же копии стёрт; образец, которого в исходнике нет, но он совпал с текстом замены из другой копии; образец,
который стоит в исходнике дважды, а правка другой копии одно место убрала, — их отвергнет сама приёмка; функция,
возвращающая правку, читается по последнему return: если она меняет свой параметр раньше, сверен не тот образец;
копия службы, собранная без build_broken_service, не судится: так делают vnext/service/acceptance/check-wall.py (сверяет
образцы своим прогоном) и vnext/prototype/bite-wall-guard.py (поломки П6 и П11; она стоит в ci.yml);
образцы непрочитанных меток не сверяются — их число стоит в итоговой строке; вызов помощника с None или пустой
строкой на месте образца считается вызовом без поломки (их число печатает --list); тривиальная замена (образец и
замена — строки не длиннее 2 знаков, в том числе условное выражение из таких констант) не читается вовсе; судится
«образец на месте», а не «поломка проваливает ровно свои случаи» — второе по-прежнему видно только прогоном приёмки
с ключом; образец с правкой формы сверяется в тексте ДО неё — ложатся ли концы строк на файл в прогоне, проверка
не судит; связывание и правка читаются только в коде самой области (её операторы, включения и заголовки
вложенных областей) и только из перечня выше — правка в теле вложенной def, лямбды или класса (кроме nonlocal),
правка вызванной функцией (в том числе лямбдой, вызванной на месте), правка через другое имя того же объекта и
правка методом не из перечня (.sort, .reverse, .__setitem__) не видны: образец читается прежним; имя,
совпадающее с переменной любого включения в том же выражении (в том числе вложенного включения и включения в теле
лямбды), считается переменной включения — даже в первом итерируемом, которое исполняется снаружи: правка такого
имени не видна; пометки типа параметров и возврата вложенной def не читаются — до Python 3.14 они исполняются при
def в объемлющей области, и «:=» или правка в них не видны, с 3.14 они не исполняются.
"""
import argparse
import ast
import builtins
import copy
import datetime as dt
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE_NAME = "break-anchors.tsv"
SIGNS = ("строка «--break» в исходнике",
         "присваивание уровня модуля с именем, содержащим BREAK или MUTANT",
         "функция с именем на patch, break_, apply_break, mutat, broken, anchored",
         "помощник замены: функция, параметр которой стоит образцом")
BREAK_KEY = "--break"
REGISTRY_RE = re.compile(r"BREAK|MUTANT")
FUNC_PREFIXES = ("patch", "break_", "apply_break", "mutat", "broken", "anchored")
FILE_RE = re.compile(r"^[\w\-./\\]+\.(?:py|cs|sql|md|txt|json|yml|yaml|sh|ps1|toml|csproj|tsv|js|mjs|html)$")
CODE_RE = re.compile(r"\n|^[ \t]|[=(){}\[\]:.,\"'#<>/\\]")     # «похоже на код»: перевод строки, отступ, знак кода
DATE_RE = re.compile(r"^до (\d{4}-\d{2}-\d{2})$")
RUN_RE = re.compile(r"^(\s*)(?:-\s+)?run:\s*(.*)$")
SKIP_DIRS = {".git", "__pycache__", "bin", "obj", "node_modules", "wall-build", ".venv"}
# Свои каталоги пакета с точкой в начале имени. Любой другой такой каталог — не пакет (черновой каталог, каталог
# редактора, копия рабочего дерева): его файлы в указатель имён не идут. Файл оттуда достаётся только «файл=».
PACK_DOT_DIRS = {".github", ".githooks", ".claude-plugin"}
PLACE_RE = re.compile(r"^\w+:(?=[^/\\])")                      # приставка места перед именем файла: «service:Body.cs»
SERVICE_BUILDER = "build_broken_service"                        # mezo_stand: копия исходников службы с правками и сборка
SERVICE_DIR = "vnext/service/GordiWall"
SERVICE_FILE_RE = re.compile(r"^(?:\w+:)?([\w.\-]+\.(?:cs|csproj|manifest))$")
CHECK_FIELDS = ("файл", "мимо", "не-прочитано", "поля", "без-образца", "поломок", "раз")
UNRESOLVED = object()     # невычислимый кусок: вызов, атрибут, включение, лямбда
CASES = object()          # набор случаев {"R1", …}: не образец и не файл
MODULE_AREA = "модуль"    # область замены в коде уровня модуля
TRIVIAL_LEN = 2           # «\r\n» → «\n», «\\» → «/»: правка формы, не поломка
MUTATORS = frozenset(("update", "append", "extend", "insert", "pop", "setdefault", "clear", "remove", "popitem"))
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
LOOPS = (ast.For, ast.AsyncFor, ast.While)
SCOPE_EDGES = FUNCS + (ast.Lambda, ast.Module, ast.ClassDef)
TRIES = tuple(t for t in (getattr(ast, "Try", None), getattr(ast, "TryStar", None)) if t is not None)
TYPE_ALIAS = getattr(ast, "TypeAlias", None)
PEEL_METHODS = ("items", "values", "get", "copy")
PEEL_CALLS = ("sorted", "list", "tuple", "enumerate", "reversed", "iter")
BINDER_WORDS = {"If": "if", "For": "for", "AsyncFor": "for", "While": "while", "Try": "try", "TryStar": "try/except*",
                "With": "with … as", "AsyncWith": "with … as", "Match": "match", "match_case": "case",
                "FunctionDef": "def", "AsyncFunctionDef": "def", "ClassDef": "class", "Import": "import",
                "ImportFrom": "from … import", "AugAssign": "составное присваивание (+= …)", "NamedExpr": ":=",
                "Global": "global", "Nonlocal": "nonlocal", "Delete": "del", "ExceptHandler": "except … as",
                "Assign": "присваивание", "AnnAssign": "присваивание", "MatchAs": "захват match",
                "MatchStar": "захват match", "MatchMapping": "захват match", "Call": "правка методом",
                "Expr": "выражение", "TypeAlias": "type"}


# ── записи реестров: правила Ч1–Ч4 ─────────────────────────────────────────────────────────────────────────────
def file_part(value):
    """Имя файла из строки записи: само имя либо часть за приставкой места «слово:» (service:Body.cs); иначе None."""
    if not isinstance(value, str) or " " in value:
        return None
    name = PLACE_RE.sub("", value, count=1)
    return name if FILE_RE.match(name) else None


def names_file(value):
    return file_part(value) is not None


def service_file(value):
    """Имя файла исходников службы (приставка места снята) или None."""
    m = SERVICE_FILE_RE.match(value) if isinstance(value, str) else None
    return m.group(1) if m else None


def looks_like_anchor(value):
    """Первая строка пары: не имя файла и похожа на код (пустая тоже — её отвергнет сверка)."""
    return isinstance(value, str) and not names_file(value) and (not value.strip() or bool(CODE_RE.search(value)))


def is_pair(items):
    """Ч2: (образец, замена) или (образец, замена, набор случаев)."""
    return (isinstance(items, (list, tuple)) and len(items) in (2, 3) and (len(items) == 2 or items[2] is CASES)
            and looks_like_anchor(items[0]) and isinstance(items[1], str))


def is_pair_list(items):
    """Ч1: непустой список, где КАЖДЫЙ элемент — пара из двух строк."""
    return (isinstance(items, (list, tuple)) and bool(items)
            and all(isinstance(p, (list, tuple)) and len(p) == 2 and looks_like_anchor(p[0]) and isinstance(p[1], str)
                    for p in items))


def is_triple_list(items):
    """Ч4: непустой список, где КАЖДЫЙ элемент — тройка строк «файл, образец, замена»."""
    return (isinstance(items, (list, tuple)) and bool(items)
            and all(isinstance(t, (list, tuple)) and len(t) == 3 and names_file(t[0]) and isinstance(t[1], str)
                    and not names_file(t[1]) and isinstance(t[2], str) for t in items))


def triple_groups(items):
    """Тройки — по файлам, порядок сохранён: пары одного файла кладутся на его копию по очереди."""
    groups = {}
    for name, old, new in items:
        groups.setdefault(file_part(name), []).append((old, new))
    return list(groups.items())


def declared_none(items):
    return isinstance(items, (list, tuple)) and None in items and all(x is None or x is CASES for x in items)


def anchors_of(items):
    """Образцы записи по правилам Ч1–Ч4: [(файл или None, [(образец, замена), …])]; пусто — образец не прочитан."""
    if is_pair(items):
        return [(None, [(items[0], items[1])])]
    if is_pair_list(items):                         # Ч1: запись — сам список пар одной поломки
        return [(None, [tuple(p) for p in items])]
    if is_triple_list(items):                       # Ч4: запись — сам список троек
        return triple_groups(items)
    at = next((i for i, x in enumerate(items) if names_file(x)), None)
    file_name = file_part(items[at]) if at is not None else None
    groups = []
    if at is not None and at + 1 < len(items) and isinstance(items[at + 1], str) and not names_file(items[at + 1]):
        new = items[at + 2] if at + 2 < len(items) and isinstance(items[at + 2], str) else None
        groups.append((file_name, [(items[at + 1], new)]))
    for x in items:
        if is_pair_list(x):
            groups.append((file_name, [tuple(p) for p in x]))
        elif is_triple_list(x):
            groups += triple_groups(x)
    return groups


def read_record(rec):
    """('none' | 'read' | 'unread', образцы). Третьего не дано: запись без образца и без объявления — в счёт."""
    if declared_none(rec):
        return "none", []
    groups = anchors_of(list(rec)) if isinstance(rec, (list, tuple)) else []
    return ("read", groups) if groups else ("unread", [])


def records_of(name, value):
    if isinstance(value, dict):
        return list(value.items())
    if (isinstance(value, (list, tuple)) and value and not is_pair(value) and not declared_none(value)
            and not any(names_file(x) for x in value)):
        return [(f"{name}[{i + 1}]", v) for i, v in enumerate(value)]
    return [(name, value)]


def field_records(name, value):
    """Записи реестра для правила «поля=»: значения словаря · элементы списка записей · сам реестр — одна запись."""
    if isinstance(value, dict):
        return list(value.items())
    if isinstance(value, (list, tuple)) and value and all(isinstance(x, (list, tuple, dict)) for x in value):
        return [(f"{name}[{i + 1}]", v) for i, v in enumerate(value)]
    return [(name, value)]


def read_by_fields(rec, places):
    """Запись по полю «поля=»: на месте i образец, на месте j замена, на месте k имя файла; одно место — пара (Ч1–Ч2)."""
    def at(place):
        if isinstance(rec, dict) and not place.isdigit():
            return rec.get(place, UNRESOLVED)
        if isinstance(rec, (list, tuple)) and place.isdigit() and 1 <= int(place) <= len(rec):
            return rec[int(place) - 1]
        return UNRESOLVED
    if len(places) == 1:
        x = at(places[0])
        if x is None:
            return "none", []
        if is_pair(x):
            return "read", [(None, [(x[0], x[1])])]
        if is_pair_list(x):
            return "read", [(None, [tuple(p) for p in x])]
        return "unread", []
    old, new = at(places[0]), at(places[1])
    if old is None:
        return "none", []
    if not isinstance(old, str) or not isinstance(new, str):
        return "unread", []
    file_name = None
    if len(places) > 2:
        where = at(places[2])
        if not isinstance(where, str):
            return "unread", []
        file_name = file_part(where) or where
    return "read", [(file_name, [(old, new)])]


def record_key(label, rec):
    """Ключ записи для «без-образца=» и «поломок=»: ключ словаря (это метка) или первая строка записи-списка."""
    if isinstance(rec, (list, tuple)) and rec and isinstance(rec[0], str):
        return rec[0]
    return label


def refs_only_registries(node, registries):
    """Невычислимое выражение ссылается только на другие реестры (встроенные имена и свои переменные не в счёт)."""
    bound = {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}
    for comp in (n for n in ast.walk(node) if isinstance(n, ast.comprehension)):
        bound |= {t.id for t in ast.walk(comp.target) if isinstance(t, ast.Name)}
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return all(x in registries for x in used - bound - set(dir(builtins)))


# ── узлы разбора ─────────────────────────────────────────────────────────────────────────────────────────────
def has(seq, node):
    return isinstance(seq, list) and any(x is node for x in seq)


def block_of(p, cur):
    """Блок операторов p, в котором стоит cur (тело, else, finally), или None."""
    for field in ("body", "orelse", "finalbody"):
        seq = getattr(p, field, None)
        if has(seq, cur):
            return seq
    return None


def arg_names(args):
    names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]
    return names + [a.arg for a in (args.vararg, args.kwarg) if a is not None]


def store_names(target):
    return {n.id for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def simple_assign(stmt, name):
    """«имя = выражение» (в том числе a = b = …, с пометкой типа)."""
    if isinstance(stmt, ast.Assign):
        return any(isinstance(t, ast.Name) and t.id == name for t in stmt.targets)
    return (isinstance(stmt, ast.AnnAssign) and stmt.value is not None and isinstance(stmt.target, ast.Name)
            and stmt.target.id == name)


def unpack_assign(stmt, name):
    """«a, b = источник»: имя — переменная распаковки."""
    return (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], (ast.Tuple, ast.List))
            and name in store_names(stmt.targets[0]))


def binder_word(node):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return f"правка .{node.func.attr}()"
    return BINDER_WORDS.get(type(node).__name__, type(node).__name__)


def describe(node):
    """Вид невычислимого выражения — для счёта и для --sites."""
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Attribute):
            return f"вызов .{f.attr}()"
        return f"вызов {f.id}()" if isinstance(f, ast.Name) else "вызов"
    if isinstance(node, ast.Attribute):
        return f"атрибут .{node.attr}"
    if isinstance(node, ast.BinOp):
        return f"операция {type(node.op).__name__}"
    words = {"Lambda": "лямбда", "IfExp": "условное выражение", "BoolOp": "логическое выражение",
             "Compare": "сравнение", "Subscript": "индекс", "Starred": "звёздочка", "NamedExpr": ":=",
             "UnaryOp": "унарная операция", "Await": "await", "ListComp": "включение", "SetComp": "включение",
             "DictComp": "включение", "GeneratorExp": "включение"}
    return words.get(type(node).__name__, type(node).__name__)


def int_index(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant)
            and type(node.operand.value) is int):
        return -node.operand.value
    return None


def peel(node):
    """Источник цикла, сведённый к своему имени: X[k], X.items(), sorted(X), enumerate(X) → X."""
    while True:
        if isinstance(node, ast.Subscript):
            node = node.value
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in PEEL_METHODS:
            node = node.func.value
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in PEEL_CALLS
              and node.args and not isinstance(node.args[0], ast.Starred)):
            node = node.args[0]
        else:
            return node


def assign_target(stmt):
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
        return stmt.targets[0].id
    if isinstance(stmt, ast.AnnAssign) and stmt.value is not None and isinstance(stmt.target, ast.Name):
        return stmt.target.id
    return None


def label_base(label):
    return re.split(r"[#\[]", label, maxsplit=1)[0]


class Script:
    """Разбор одной приёмки: родители узлов, связывания имён, вычисление, замены, помощники и их вызовы."""

    def __init__(self, tree, src):
        self.tree, self.src = tree, src
        self.parent = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                self.parent[child] = node
        self._scan, self._scope, self._ev, self._look, self._busy = {}, {}, {}, {}, set()
        self.globals = {n for x in ast.walk(tree) if isinstance(x, ast.Global) for n in x.names}
        self.top = {}                                       # имя → [простые присваивания верхнего уровня]
        for n in tree.body:
            if isinstance(n, ast.Assign):
                names = [t.id for t in n.targets if isinstance(t, ast.Name)]
            elif isinstance(n, ast.AnnAssign) and n.value is not None and isinstance(n.target, ast.Name):
                names = [n.target.id]
            else:
                continue
            for name in names:
                self.top.setdefault(name, []).append(n)
        self.mutated = self._mutated()
        self.calls = {}                                     # имя вызываемого → [вызовы по тексту]
        for c in sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)), key=lambda n: (n.lineno, n.col_offset)):
            name = c.func.id if isinstance(c.func, ast.Name) else c.func.attr if isinstance(c.func, ast.Attribute) else None
            if name:
                self.calls.setdefault(name, []).append(c)

    # ── связывания ──
    def scan(self, node):
        """Связывания и правки имён внутри узла в его области: ({имя: [связыватель]}, {имя: [правка]}).
        Вложенные def и class дают своё имя и всё, что связывает или правит их заголовок; лямбды — только
        заголовок; включения и генераторы — цели «:=», вызовы правящих методов у имён области и заголовки
        лямбд внутри них."""
        key = id(node)
        if key not in self._scan:
            binds, muts = {}, {}
            self._visit(node, binds, muts)
            self._scan[key] = (binds, muts)
        return self._scan[key]

    def _target(self, t, owner, binds, muts):
        if isinstance(t, ast.Name):
            binds.setdefault(t.id, []).append(owner)
        elif isinstance(t, (ast.Tuple, ast.List)):
            for e in t.elts:
                self._target(e, owner, binds, muts)
        elif isinstance(t, ast.Starred):
            self._target(t.value, owner, binds, muts)
        elif isinstance(t, (ast.Subscript, ast.Attribute)):
            base = t
            while isinstance(base, (ast.Subscript, ast.Attribute)):
                base = base.value
            if isinstance(base, ast.Name):
                muts.setdefault(base.id, []).append(owner)

    @staticmethod
    def _head(n):
        """Выражения заголовка вложенной def, лямбды или класса: декораторы, значения по умолчанию, базы и ключи
        класса. Исполняются в ОБЪЕМЛЮЩЕЙ области — там же, где сам оператор или сама лямбда."""
        if isinstance(n, ast.ClassDef):
            return n.decorator_list + n.bases + [k.value for k in n.keywords]
        return getattr(n, "decorator_list", []) + n.args.defaults + [d for d in n.args.kw_defaults if d is not None]

    def _comp_effects(self, comp, binds, muts):
        """Что включение или генератор comp делает с именами ОБЪЕМЛЮЩЕЙ области, исполняясь на месте: цель «:=» —
        связывание (PEP 572), вызов правящего метода у имени — правка. own — переменные ВСЕХ включений этого
        выражения (и вложенных, и в телах лямбд): имя из own не считается именем области нигде, даже в первом
        итерируемом, которое исполняется снаружи, — граница названа в шапке. В тело вложенной лямбды обход не
        идёт (своя область, свой час исполнения), в её заголовок — идёт: он исполняется во включении."""
        own = {x for c in ast.walk(comp) if isinstance(c, COMPS) for g in c.generators for x in store_names(g.target)}
        stack = list(ast.iter_child_nodes(comp))
        while stack:
            x = stack.pop()
            if isinstance(x, ast.Lambda):
                stack.extend(self._head(x))
                continue
            if isinstance(x, ast.NamedExpr):
                self._target(x.target, x, binds, muts)
            elif isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr in MUTATORS:
                base = x.func.value
                while isinstance(base, (ast.Subscript, ast.Attribute)):
                    base = base.value
                if isinstance(base, ast.Name) and base.id not in own:
                    muts.setdefault(base.id, []).append(x)
            stack.extend(ast.iter_child_nodes(x))

    def _visit(self, n, binds, muts):
        if isinstance(n, FUNCS + (ast.ClassDef, ast.Lambda)):
            for e in self._head(n):                        # заголовок исполняется в объемлющей области
                self._visit(e, binds, muts)
        if isinstance(n, FUNCS + (ast.ClassDef,)):
            binds.setdefault(n.name, []).append(n)
            for name in (x for inner in ast.walk(n) if isinstance(inner, ast.Nonlocal) for x in inner.names):
                binds.setdefault(name, []).append(n)       # nonlocal внутри — def связывает имя объемлющей функции
            return
        if isinstance(n, COMPS):
            self._comp_effects(n, binds, muts)
            return
        if isinstance(n, ast.Lambda):
            return
        if isinstance(n, ast.Assign):
            for t in n.targets:
                self._target(t, n, binds, muts)
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.AsyncFor, ast.NamedExpr)):
            self._target(n.target, n, binds, muts)
        elif isinstance(n, (ast.With, ast.AsyncWith)):
            for it in n.items:
                if it.optional_vars is not None:
                    self._target(it.optional_vars, n, binds, muts)
        elif isinstance(n, ast.Delete):
            for t in n.targets:
                self._target(t, n, binds, muts)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                if a.name != "*":
                    binds.setdefault((a.asname or a.name).split(".")[0], []).append(n)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            for x in n.names:
                binds.setdefault(x, []).append(n)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            binds.setdefault(n.name, []).append(n)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            binds.setdefault(n.name, []).append(n)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            binds.setdefault(n.rest, []).append(n)
        elif TYPE_ALIAS is not None and isinstance(n, TYPE_ALIAS) and isinstance(n.name, ast.Name):
            binds.setdefault(n.name.id, []).append(n)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTATORS:
            base = n.func.value
            while isinstance(base, (ast.Subscript, ast.Attribute)):
                base = base.value
            if isinstance(base, ast.Name):
                muts.setdefault(base.id, []).append(n)
        for c in ast.iter_child_nodes(n):
            self._visit(c, binds, muts)

    def scope_scan(self, scope):
        """Связывания и правки во всей области функции, лямбды или модуля (параметры — отдельно)."""
        key = id(scope)
        if key not in self._scope:
            binds, muts = {}, {}
            for stmt in ([scope.body] if isinstance(scope, ast.Lambda) else scope.body):
                b, m = self.scan(stmt)
                for k, v in b.items():
                    binds.setdefault(k, []).extend(v)
                for k, v in m.items():
                    muts.setdefault(k, []).extend(v)
            self._scope[key] = (binds, muts)
        return self._scope[key]

    def _mutated(self):
        """Имена модуля, которые правятся после определения: на уровне модуля и в функциях, где имя не локальное."""
        _, muts = self.scope_scan(self.tree)
        out = set(muts)
        out |= {n.target.id for n in ast.walk(self.tree)       # += у имени модуля на верхнем уровне — правка
                if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name)
                and isinstance(self.outer(n), ast.Module)}
        for f in ast.walk(self.tree):
            if isinstance(f, FUNCS + (ast.Lambda,)):
                fb, fm = self.scope_scan(f)
                out |= {x for x in fm if x not in fb and x not in arg_names(f.args)}
        return out

    def outer(self, node):
        """Объемлющая область (функция, лямбда, модуль); тело класса функциям не видно — пропускается."""
        q = self.parent.get(node)
        while q is not None and not isinstance(q, FUNCS + (ast.Lambda, ast.Module)):
            q = self.parent.get(q)
        return q

    def enclosing_loops(self, at):
        out, n = [], at
        while True:
            q = self.parent.get(n)
            if q is None or isinstance(q, SCOPE_EDGES):
                return out
            if isinstance(q, LOOPS) and (has(q.body, n) or has(q.orelse, n)):
                out.append(q)
            n = q

    def clash(self, name, binder, at):
        """Место в теле цикла, а имя связано или правится в этом цикле ещё где-то — значение не одно."""
        for loop in self.enclosing_loops(at):
            binds, muts = self.scan(loop)
            if any(o is not binder and not self.reshapes(o, name) for o in binds.get(name, []) + muts.get(name, [])):
                return "имя связано ещё раз в том же цикле"
        return None

    def reshapes(self, owner, name):
        """owner переписывает имя его же значением через одни замены концов строк («\\n» → «\\r\\n» у образца под
        концы строк файла): правка формы, не новое связывание — поиск идёт выше. ИМЯ = ИМЯ.replace(…)[.replace(…)] и
        распаковка a, b = a.replace(…), b.replace(…). Граница — eol_only, а не длина замены."""
        if not isinstance(owner, ast.Assign) or len(owner.targets) != 1 or (id(owner), name) in self._busy:
            return False
        target, value = owner.targets[0], owner.value
        pairs = [(target, value)]
        if isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) \
                and len(target.elts) == len(value.elts):
            pairs = list(zip(target.elts, value.elts))
        self._busy.add((id(owner), name))
        try:
            for t, v in pairs:
                if isinstance(t, ast.Name) and t.id == name:
                    links = []
                    while self.is_replace(v):
                        links.append(v)
                        v = v.func.value
                    return bool(links) and isinstance(v, ast.Name) and v.id == name and all(map(self.eol_only, links))
            return False
        finally:
            self._busy.discard((id(owner), name))

    def lookup(self, name, at):
        """Где связано имя, употреблённое в узле at: ('assign', оператор) · ('unpack', источник, связыватель) ·
        ('param', функция, имя) · ('module',) — свободное имя функции · ('unresolved', почему)."""
        key = (name, id(at))
        if key not in self._look:
            self._look[key] = self._lookup(name, at)
        return self._look[key]

    def _lookup(self, name, at):
        cur = at
        while True:
            p = self.parent.get(cur)
            if p is None:
                return ("unresolved", "имя не связано до употребления")
            if isinstance(p, ast.comprehension) and cur is p.iter:
                comp = self.parent.get(p)
                for g in comp.generators:
                    if g is p:
                        break
                    if name in store_names(g.target):
                        return ("unpack", g.iter, g)
                cur = comp
                continue
            if isinstance(p, COMPS):
                for g in p.generators:
                    if name in store_names(g.target):
                        return ("unpack", g.iter, g)
            block = block_of(p, cur)
            if block is not None:
                i = next(k for k, s in enumerate(block) if s is cur)
                for sib in reversed(block[:i]):
                    res = self.decide(name, sib, at)
                    if res is not None:
                        return res
            if isinstance(p, ast.Lambda) and cur is p.body or isinstance(p, FUNCS) and has(p.body, cur):
                return self.scope_top(name, p)
            res = self.header(name, p, cur, at)
            if res is not None:
                return res
            cur = p

    def decide(self, name, sib, at):
        """Сосед выше места: None — имя в нём не связано; иначе — решение по ближайшему связыванию."""
        binds, muts = self.scan(sib)
        if name in muts:
            return ("unresolved", f"имя правится выше: {binder_word(muts[name][0])}")
        owners = [o for o in binds.get(name, []) if not self.reshapes(o, name)]
        if not owners:
            return None
        if len(owners) == 1 and owners[0] is sib:
            if simple_assign(sib, name):
                found = ("assign", sib)
            elif unpack_assign(sib, name):
                found = ("unpack", sib.value, sib)
            else:
                return ("unresolved", f"имя связано выше: {binder_word(sib)}")
            why = self.clash(name, sib, at)
            return ("unresolved", why) if why else found
        if all(o is sib for o in owners):
            return ("unresolved", f"имя связано выше: {binder_word(sib)}")
        return ("unresolved", f"имя связано выше внутри {binder_word(sib)}: {binder_word(owners[-1])}")

    def header(self, name, p, cur, at):
        """Части составного оператора p, исполняемые раньше места cur (cur — в блоке p или его обработчик/case)."""
        if block_of(p, cur) is None and not isinstance(cur, (ast.ExceptHandler, ast.match_case)):
            return None
        parts = []
        if isinstance(p, ast.If):
            parts = [p.test]
        elif isinstance(p, (ast.For, ast.AsyncFor)):
            if name in store_names(p.target):
                if has(p.orelse, cur):
                    return ("unresolved", "переменная цикла после конца цикла")
                why = self.clash(name, p, at)
                return ("unresolved", why) if why else ("unpack", p.iter, p)
            parts = [p.iter] + (list(p.body) if has(p.orelse, cur) else [])
        elif isinstance(p, ast.While):
            parts = [p.test] + (list(p.body) if has(p.orelse, cur) else [])
        elif isinstance(p, (ast.With, ast.AsyncWith)):
            for it in p.items:
                if it.optional_vars is not None and name in store_names(it.optional_vars):
                    return ("unresolved", "имя связано выше: with … as")
            parts = [it.context_expr for it in p.items]
        elif TRIES and isinstance(p, TRIES):
            if isinstance(cur, ast.ExceptHandler) or has(p.orelse, cur):
                parts = list(p.body)
            elif has(p.finalbody, cur):
                parts = list(p.body) + list(p.handlers) + list(p.orelse)
        elif isinstance(p, ast.ExceptHandler):
            if p.name == name:
                return ("unresolved", "имя связано выше: except … as")
            parts = [p.type] if p.type is not None else []
        elif isinstance(p, ast.Match):
            parts = [p.subject]
        elif isinstance(p, ast.match_case):
            parts = [p.pattern] + ([p.guard] if p.guard is not None else [])
        for part in parts:
            binds, muts = self.scan(part)
            if name in binds or name in muts:
                return ("unresolved", f"имя связано выше в заголовке {binder_word(p)}")
        return None

    def scope_top(self, name, fn):
        """Поиск дошёл до верха функции или лямбды fn: граница функции."""
        if name in arg_names(fn.args):
            return ("param", fn, name)
        binds, _ = self.scope_scan(fn)
        if name in binds:
            return ("unresolved", f"имя связано в функции ниже места или в другой ветке: {binder_word(binds[name][0])}")
        return self.free(name, fn)

    def free(self, name, fn):
        """Свободное имя вложенной функции или лямбды: значение в момент вызова, а не определения."""
        scope = self.outer(fn)
        while scope is not None and not isinstance(scope, ast.Module):
            params = arg_names(scope.args)
            binds, muts = self.scope_scan(scope)
            owners = binds.get(name, [])
            if name in params or owners:
                if name in muts:
                    return ("unresolved", "свободное имя правится в объемлющей функции")
                if not owners:
                    return ("param", scope, name)
                if len(owners) == 1 and name not in params:
                    o = owners[0]
                    if simple_assign(o, name):
                        return ("assign", o)
                    if unpack_assign(o, name):
                        return ("unpack", o.value, o)
                    return ("unresolved", f"свободное имя связано в объемлющей функции: {binder_word(o)}")
                return ("unresolved", "свободное имя связано в объемлющей функции больше одного раза")
            scope = self.outer(scope)
        return ("module",)

    def module_bad(self, name):
        if name in self.globals:
            return "имя модуля объявлено global в функции"
        if name in self.mutated:
            return "имя модуля правится после определения"
        return None

    def module_value(self, name):
        """Имя модуля из функции: связано в модуле ровно один раз простым присваиванием на верхнем уровне."""
        bad = self.module_bad(name)
        if bad:
            return UNRESOLVED, bad
        binds, _ = self.scope_scan(self.tree)
        owners = binds.get(name, [])
        if not owners:
            return UNRESOLVED, "имя не связано в модуле"
        if len(owners) > 1:
            return UNRESOLVED, "имя модуля связано больше одного раза"
        o = owners[0]
        if self.parent.get(o) is not self.tree or not simple_assign(o, name):
            return UNRESOLVED, f"имя модуля связано не простым присваиванием: {binder_word(o)}"
        return self.stmt_value(o)

    def module_binder(self, name):
        binds, _ = self.scope_scan(self.tree)
        owners = binds.get(name, [])
        return owners[0] if len(owners) == 1 and simple_assign(owners[0], name) else None

    # ── вычисление ──
    def stmt_value(self, stmt):
        key = id(stmt)
        if key in self._busy:
            return UNRESOLVED, "круговая ссылка"
        self._busy.add(key)
        try:
            return self.ev(stmt.value)
        finally:
            self._busy.discard(key)

    def name_value(self, node):
        res = self.lookup(node.id, node)
        if res[0] == "assign":
            if isinstance(self.outer(res[1]), ast.Module):
                bad = self.module_bad(node.id)
                if bad:
                    return UNRESOLVED, bad
            return self.stmt_value(res[1])
        if res[0] == "module":
            return self.module_value(node.id)
        if res[0] == "param":
            return UNRESOLVED, "параметр функции"
        if res[0] == "unpack":
            return UNRESOLVED, "переменная цикла или распаковки"
        return UNRESOLVED, res[1]

    def ev(self, node):
        """(значение, почему невычислимо): значение — строка, число, None, кортеж, список, словарь, CASES; иначе
        UNRESOLVED. Контейнер вычисляется всегда, невычислимые части в нём — UNRESOLVED."""
        key = id(node)
        if key not in self._ev:
            self._ev[key] = self._evaluate(node)
        return self._ev[key]

    def _evaluate(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bytes):
                try:
                    return node.value.decode("utf-8"), None
                except UnicodeDecodeError:
                    return UNRESOLVED, "байтовая строка не читается как UTF-8"
            return node.value, None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            (a, wa), (b, wb) = self.ev(node.left), self.ev(node.right)
            if isinstance(a, (str, list, tuple)) and type(a) is type(b):
                return a + b, None
            return UNRESOLVED, wa or wb or "склейка разных видов"
        if isinstance(node, ast.Name):
            return self.name_value(node)
        if isinstance(node, (ast.Tuple, ast.List)):
            items = [UNRESOLVED if isinstance(e, ast.Starred) else self.ev(e)[0] for e in node.elts]
            return (tuple(items) if isinstance(node, ast.Tuple) else items), None
        if isinstance(node, ast.Set):
            return CASES, None
        if isinstance(node, ast.Dict):
            if any(k is None for k in node.keys):                   # {**ДРУГОЙ} — включение, не литерал
                return UNRESOLVED, "словарь с включением **"
            keys = [self.ev(k)[0] for k in node.keys]
            return ({k if isinstance(k, str) else f"[{i + 1}]": self.ev(v)[0]
                     for i, (k, v) in enumerate(zip(keys, node.values))}, None)
        if isinstance(node, ast.JoinedStr):
            out = []
            for part in node.values:
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    out.append(part.value)
                elif isinstance(part, ast.FormattedValue) and part.conversion == -1 and part.format_spec is None:
                    v, why = self.ev(part.value)
                    if not isinstance(v, str):
                        return UNRESOLVED, why or "вставка f-строки — не строка"
                    out.append(v)
                else:
                    return UNRESOLVED, "f-строка с форматом или преобразованием"
            return "".join(out), None
        if isinstance(node, ast.Subscript):
            base, why = self.ev(node.value)
            if base is UNRESOLVED:
                return UNRESOLVED, why
            i = int_index(node.slice)
            if isinstance(base, (tuple, list)) and i is not None and -len(base) <= i < len(base):
                return (base[i], None) if base[i] is not UNRESOLVED else (UNRESOLVED, "элемент невычислим")
            return UNRESOLVED, "индекс не номером кортежа или списка"
        if isinstance(node, ast.Call):
            f = node.func
            if (isinstance(f, ast.Attribute) and f.attr == "replace" and not node.keywords and 2 <= len(node.args) <= 3
                    and not any(isinstance(a, ast.Starred) for a in node.args)):
                recv, why = self.ev(f.value)
                if isinstance(recv, str):
                    args = [self.ev(a)[0] for a in node.args]
                    if isinstance(args[0], str) and isinstance(args[1], str) and (len(args) == 2 or type(args[2]) is int):
                        return recv.replace(*args), None
                    return UNRESOLVED, "аргументы замены над вычисленной строкой невычислимы"
                return UNRESOLVED, describe(node)
            if isinstance(f, ast.Name) and f.id == "dict" and not node.args and all(k.arg for k in node.keywords):
                return {k.arg: self.ev(k.value)[0] for k in node.keywords}, None
        return UNRESOLVED, describe(node)

    # ── замены ──
    @staticmethod
    def is_replace(c):
        return (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "replace"
                and (len(c.args) >= 2 or any(isinstance(a, ast.Starred) for a in c.args)))

    @staticmethod
    def is_sub(c):
        return (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in ("sub", "subn")
                and (len(c.args) >= 2 or any(isinstance(a, ast.Starred) for a in c.args)))

    def is_link(self, c):
        """c — получатель другой замены: звено цепочки, а не отдельная замена."""
        f = self.parent.get(c)
        outer = self.parent.get(f)
        return isinstance(f, ast.Attribute) and f.value is c and self.is_replace(outer) and outer.func is f

    def in_args(self, c):
        """c стоит внутри аргументов другой замены (кроме получателя и разбираемого текста у sub): вычисляет строку."""
        child, q = c, self.parent.get(c)
        while q is not None:
            if (self.is_replace(q) or self.is_sub(q)) and child is not q.func:
                subject = None
                if self.is_sub(q):
                    subject = 2 if isinstance(q.func.value, ast.Name) and q.func.value.id == "re" else 1
                if not (subject is not None and subject < len(q.args) and q.args[subject] is child):
                    return True
            child, q = q, self.parent.get(q)
        return False

    def options(self, node, depth=0):
        """Возможные строки выражения для признака тривиальности: константа · условное выражение из констант ·
        имя, связанное простым присваиванием такого выражения; иначе None."""
        if isinstance(node, ast.IfExp) and depth < 4:
            a, b = self.options(node.body, depth + 1), self.options(node.orelse, depth + 1)
            return a | b if a is not None and b is not None else None
        if isinstance(node, ast.Name) and depth < 4:
            res = self.lookup(node.id, node)
            if res[0] == "assign" and isinstance(res[1].value, ast.IfExp):
                return self.options(res[1].value, depth + 1)
        v = self.ev(node)[0]
        return {v} if isinstance(v, str) else None

    def star_pair(self, link):
        """X.replace(*ИМЯ): звёздочка вычисляется в кортеж или список «образец, замена[, число]» → (образец, замена);
        иначе None."""
        if len(link.args) != 1 or not isinstance(link.args[0], ast.Starred) or link.keywords:
            return None
        v = self.ev(link.args[0].value)[0]
        if (isinstance(v, (tuple, list)) and len(v) in (2, 3) and all(isinstance(x, str) for x in v[:2])
                and (len(v) == 2 or type(v[2]) is int)):
            return v[0], v[1]
        return None

    def trivial(self, link):
        """Тривиальная замена: и образец, и замена — строки не длиннее 2 знаков (в том числе «\\r\\n» if … else «\\n»)."""
        sp = self.star_pair(link)
        if sp is not None:
            return all(len(x) <= TRIVIAL_LEN for x in sp)
        if len(link.args) < 2 or any(isinstance(a, ast.Starred) for a in link.args[:2]):
            return False
        a, b = self.options(link.args[0]), self.options(link.args[1])
        return a is not None and b is not None and all(len(x) <= TRIVIAL_LEN for x in a | b)

    def eol_only(self, link):
        """Замена концов строк: и образец, и замена — непустые строки из одних знаков CR и LF (в том числе условное
        выражение из таких констант и вычисленная звёздочка). Только она — правка формы: короткая замена других
        знаков («ON» → «GO») меняет сам образец, поэтому длина здесь не граница."""
        sp = self.star_pair(link)
        if sp is not None:
            vals = set(sp)
        else:
            if len(link.args) < 2 or any(isinstance(a, ast.Starred) for a in link.args[:2]):
                return False
            a, b = self.options(link.args[0]), self.options(link.args[1])
            if a is None or b is None:
                return False
            vals = a | b
        return all(x and set(x) <= {"\r", "\n"} for x in vals)

    def area_of(self, node):
        """(область, ключ словаря или None): имя ближайшей функции · ИМЯ присваивания модуля с лямбдой · «модуль»."""
        chain, n = [node], node
        while True:
            q = self.parent.get(n)
            if q is None:
                return MODULE_AREA, None
            if isinstance(q, FUNCS):
                return q.name, None
            if isinstance(q, ast.Module):
                target = assign_target(n)
                if target is None or not any(isinstance(x, ast.Lambda) for x in chain):
                    return MODULE_AREA, None
                key = None
                if isinstance(n.value, ast.Dict):
                    for k, v in zip(n.value.keys, n.value.values):
                        if k is not None and any(x is v for x in chain):
                            kv = self.ev(k)[0]
                            key = kv if isinstance(kv, str) else None
                return target, key
            chain.append(q)
            n = q

    def helper_name(self, fn):
        if isinstance(fn, FUNCS):
            return fn.name
        q = self.parent.get(fn)
        return assign_target(q) if isinstance(q, (ast.Assign, ast.AnnAssign)) and q.value is fn else None

    def param_spec(self, fn, name, is_list):
        helper = self.helper_name(fn)
        if helper is None:
            return {"kind": "U", "why": "образец — параметр безымянной лямбды"}
        return {"kind": "P", "fn": fn, "param": name, "list": is_list, "helper": helper}

    def source_spec(self, src, depth=0):
        """Источник переменной цикла или распаковки: параметр · имя модуля · литерал или локальное имя · невычислимо."""
        root = peel(src)
        if isinstance(root, ast.Name):
            res = self.lookup(root.id, root)
            if res[0] == "param":
                return self.param_spec(res[1], root.id, True)
            if res[0] == "module" or res[0] == "assign" and self.parent.get(res[1]) is self.tree:
                if root.id not in self.top:
                    return {"kind": "U", "why": "источник цикла — имя модуля без присваивания на верхнем уровне"}
                return {"kind": "G", "reg": root.id}
            if res[0] == "assign":
                v, why = self.stmt_value(res[1])
                if isinstance(v, (list, tuple, dict)):
                    return {"kind": "L", "value": v, "node": res[1].value}
                return {"kind": "U", "why": why or "источник цикла — не список записей"}
            if res[0] == "unpack" and depth < 4:
                return self.source_spec(res[1], depth + 1)
            return {"kind": "U", "why": res[1] if res[0] == "unresolved" else "источник цикла невычислим"}
        v, why = self.ev(src)
        if isinstance(v, (list, tuple, dict)):
            return {"kind": "L", "value": v, "node": src}
        return {"kind": "U", "why": f"источник цикла: {why or describe(src)}"}

    def classify(self, x):
        """Вид образца: S (строка) · N (None) · P (параметр — помощник) · G (реестр по употреблению) ·
        L (литерал на месте) · U (невычислимо)."""
        v, why = self.ev(x)
        if isinstance(v, str):
            return {"kind": "S", "value": v}
        if v is None:
            return {"kind": "N"}
        if v is not UNRESOLVED:
            return {"kind": "U", "why": "образец — не строка"}
        base, sub = x, False
        while isinstance(base, ast.Subscript):
            base, sub = base.value, True
        if isinstance(base, ast.Name):
            res = self.lookup(base.id, base)
            if res[0] == "param":
                return self.param_spec(res[1], base.id, sub)
            if res[0] == "unpack":
                return self.source_spec(res[1])
        return {"kind": "U", "why": why or describe(x)}

    def replace_site(self, c, links):
        area, key = self.area_of(c)
        site = {"node": c, "line": c.lineno, "area": area, "key": key, "pairs": [], "specs": [], "why": None,
                "nodes": [], "label": None, "helper": None}
        for link in links:
            sp = self.star_pair(link)
            if sp is not None:
                site["pairs"].append(sp)
                site["nodes"].append(link.args[0].value)
                continue
            if len(link.args) < 2 or any(isinstance(a, ast.Starred) for a in link.args[:2]):
                site["why"] = site["why"] or "звёздочка в аргументах замены"
                continue
            cls = self.classify(link.args[0])
            if cls["kind"] == "S":
                rv = self.ev(link.args[1])[0]
                site["pairs"].append((cls["value"], rv if isinstance(rv, str) else None))
                site["nodes"] += link.args[:2]
            elif cls["kind"] in ("U", "N"):
                site["why"] = site["why"] or cls.get("why", "образец — None")
            else:
                if cls["kind"] == "P" and isinstance(link.args[1], ast.Name):
                    rb = self.lookup(link.args[1].id, link.args[1])
                    if rb[0] == "param" and rb[1] is cls["fn"]:
                        cls["rep"] = link.args[1].id
                site["specs"].append(cls)
        if site["why"] is None and site["pairs"] and site["specs"]:
            site["why"] = "цепочка из образца и транзита"
        site["kind"] = "U" if site["why"] else "S" if site["pairs"] else "T"
        return site

    def collect_sites(self):
        """Все замены приёмки по тексту (тривиальные, os.replace, над вычисленным, внутри аргументов — не замены)."""
        sites = []
        for c in (x for xs in self.calls.values() for x in xs):
            if self.is_replace(c):
                if self.is_link(c) or self.in_args(c):
                    continue
                links = [c]
                while self.is_replace(links[-1].func.value):
                    links.append(links[-1].func.value)
                links.reverse()
                base = links[0].func.value
                if isinstance(base, ast.Name) and base.id == "os":
                    continue
                if self.ev(base)[0] is not UNRESOLVED:
                    continue
                real = [link for link in links if not self.trivial(link)]
                if real:
                    sites.append(self.replace_site(c, real))
            elif self.is_sub(c) and not self.in_args(c):
                area, key = self.area_of(c)
                sites.append({"node": c, "line": c.lineno, "area": area, "key": key, "kind": "R", "pairs": [],
                              "specs": [], "why": "замена по шаблону (re.sub)", "nodes": [], "label": None,
                              "helper": None})
        sites.sort(key=lambda s: (s["line"], s["node"].col_offset))
        groups = {}
        for s in sites:
            if s["kind"] in ("S", "U", "R"):
                groups.setdefault((s["area"], s["key"]), []).append(s)
        for (area, key), seq in groups.items():
            base = key if key is not None else area
            for k, s in enumerate(seq, 1):
                s["label"] = base if len(seq) == 1 else f"{base}#{k}"
        for s in sites:
            if s["kind"] == "T":
                s["label"] = f"{s['area']} (транзит)"
        return sites

    # ── помощники ──
    def add_helper(self, helpers, spec, rep=None, force_list=False):
        h = helpers.setdefault(spec["helper"], {"fn": spec["fn"], "pats": [], "lists": []})
        if spec["list"] or force_list:
            if spec["param"] in h["lists"]:
                return False
            h["lists"].append(spec["param"])
            return True
        if any(p == spec["param"] for p, _ in h["pats"]):
            return False
        h["pats"].append((spec["param"], rep))
        return True

    def arg_of(self, call, fn, pname):
        """(узел, значение, как): аргумент вызова на месте параметра; из вычисленной звёздочки — значение;
        не передан — значение по умолчанию; (None, None, почему) — нет."""
        a = fn.args
        pos = [x.arg for x in a.posonlyargs + a.args]
        static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in getattr(fn, "decorator_list", []))
        shift = (1 if isinstance(self.parent.get(fn), ast.ClassDef) and not static and pos and pos[0] in ("self", "cls")
                 and isinstance(call.func, ast.Attribute) else 0)
        if pname in pos and pos.index(pname) - shift >= 0:
            want, i = pos.index(pname) - shift, 0
            for x in call.args:
                if isinstance(x, ast.Starred):
                    v = self.ev(x.value)[0]
                    if not isinstance(v, (tuple, list)):
                        return None, None, "невычислимая звёздочка в вызове"
                    if want < i + len(v):
                        return x, v[want - i], "из звёздочки"
                    i += len(v)
                    continue
                if i == want:
                    return x, None, "аргумент"
                i += 1
        for kw in call.keywords:
            if kw.arg == pname:
                return kw.value, None, "аргумент"
        if any(kw.arg is None for kw in call.keywords):
            return None, None, "невычислимая звёздочка ** в вызове"
        default = None
        if pname in pos:
            k = pos.index(pname) - (len(pos) - len(a.defaults))
            default = a.defaults[k] if k >= 0 else None
        elif pname in [x.arg for x in a.kwonlyargs]:
            default = a.kw_defaults[[x.arg for x in a.kwonlyargs].index(pname)]
        if default is not None:
            return default, None, "по умолчанию"
        return None, None, "нет аргумента и значения по умолчанию"

    def find_helpers(self, sites):
        """Помощники замены: функции, чей параметр стоит образцом; переходно — до неподвижной точки."""
        helpers = {}
        for s in sites:
            if s["kind"] == "T":
                for spec in s["specs"]:
                    if spec["kind"] == "P":
                        self.add_helper(helpers, spec, spec.get("rep"))
        changed = True
        while changed:
            changed = False
            for name in list(helpers):
                h = helpers[name]
                for c in self.calls.get(name, []):
                    for p, r in list(h["pats"]):
                        x, _v, _how = self.arg_of(c, h["fn"], p)
                        if x is None or _v is not None:
                            continue
                        cls = self.classify(x)
                        if cls["kind"] != "P":
                            continue
                        rep = None
                        if r is not None:
                            xr, _vr, _hr = self.arg_of(c, h["fn"], r)
                            if isinstance(xr, ast.Name):
                                rr = self.lookup(xr.id, xr)
                                rep = xr.id if rr[0] == "param" and rr[1] is cls["fn"] else None
                        changed |= self.add_helper(helpers, cls, rep)
                    for lst in list(h["lists"]):
                        x, _v, _how = self.arg_of(c, h["fn"], lst)
                        if x is None or _v is not None:
                            continue
                        cls = self.classify(x)
                        if cls["kind"] == "P":
                            changed |= self.add_helper(helpers, cls, None, force_list=True)
        return helpers

    def helper_calls(self, helpers):
        """Каждый вызов каждого помощника: образец · без поломки · транзит · невычислимо (в счёт)."""
        out = []
        for name, h in helpers.items():
            for k, c in enumerate(self.calls.get(name, []), 1):
                area, _key = self.area_of(c)
                item = {"node": c, "line": c.lineno, "area": area, "key": None, "helper": name, "label": f"{name}#{k}",
                        "pairs": [], "groups": [], "specs": [], "why": None, "nodes": [], "none": False}
                for p, r in h["pats"]:
                    x, v, how = self.arg_of(c, h["fn"], p)
                    if x is None:
                        item["why"] = how
                        break
                    if how == "из звёздочки":
                        cls = ({"kind": "S", "value": v} if isinstance(v, str) else {"kind": "N"} if v is None
                               else {"kind": "U", "why": "элемент звёздочки — не строка"})
                    else:
                        cls = self.classify(x)
                    if cls["kind"] == "S" and cls["value"] == "":     # пустой образец у помощника — «без поломки»
                        cls = {"kind": "N"}
                    if cls["kind"] == "S":
                        rep = None
                        if r is not None:
                            xr, vr, hr = self.arg_of(c, h["fn"], r)
                            rv = vr if hr == "из звёздочки" else self.ev(xr)[0] if xr is not None else None
                            rep = rv if isinstance(rv, str) else None
                            item["nodes"] += [xr] if xr is not None else []
                        item["pairs"].append((cls["value"], rep))
                        item["nodes"].append(x)
                    elif cls["kind"] == "N":
                        item["none"] = True
                    elif cls["kind"] == "U":
                        item["why"] = f"{how}: {cls['why']}"
                        break
                    else:
                        item["specs"].append(cls)
                for lst in ([] if item["why"] else h["lists"]):
                    x, v, how = self.arg_of(c, h["fn"], lst)
                    if x is None:
                        item["why"] = how
                        break
                    value = v if how == "из звёздочки" else self.ev(x)[0]
                    if value is None:
                        item["none"] = True
                    elif value is not UNRESOLVED:
                        kind, groups = read_record(value)
                        if kind == "read":
                            item["groups"] += groups
                            item["nodes"].append(x)
                        elif kind == "none":
                            item["none"] = True
                        else:
                            item["why"] = "аргумент-список не читается правилами Ч1–Ч4"
                            break
                    else:
                        cls = self.classify(x)
                        if cls["kind"] == "U":
                            item["why"] = f"{how}: {cls['why']}"
                            break
                        item["specs"].append(cls)
                item["kind"] = ("U" if item["why"] else "S" if item["pairs"] or item["groups"]
                                else "N" if item["none"] else "T")
                out.append(item)
        return sorted(out, key=lambda i: (i["line"], i["node"].col_offset))

    # ── чтение ──
    def reach(self, node, acc, seen=None):
        """Имена, до которых доходит выражение: сами и через присваивания (для реестров-констант)."""
        seen = set() if seen is None else seen
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                acc.add(n.id)
                res = self.lookup(n.id, n)
                stmt = res[1] if res[0] == "assign" else self.module_binder(n.id) if res[0] == "module" else None
                if stmt is not None and id(stmt) not in seen:
                    seen.add(id(stmt))
                    self.reach(stmt.value, acc, seen)

    def record_nodes(self, name, node, value):
        """Метка записи → узел её выражения (для реестров-констант, до которых доходит запись)."""
        out = {}
        if isinstance(node, ast.Dict) and isinstance(value, dict):
            for i, (k, v) in enumerate(zip(node.keys, node.values)):
                kv = self.ev(k)[0] if k is not None else None
                out[kv if isinstance(kv, str) else f"[{i + 1}]"] = v
        elif isinstance(node, ast.Call) and isinstance(value, dict):
            out = {k.arg: k.value for k in node.keywords if k.arg}
        elif isinstance(node, (ast.List, ast.Tuple)):
            out = {f"{name}[{i + 1}]": e for i, e in enumerate(node.elts)}
        return out

    def read_records(self, name, value, node, places, lambda_keys, out, reached):
        recs = field_records(name, value) if places else records_of(name, value)
        nodes = self.record_nodes(name, node, value)
        for label, rec in recs:
            if (name, label) in lambda_keys:                  # запись читается своей лямбдой (меткой-ключом)
                continue
            out["records"] += 1
            kind, groups = read_by_fields(rec, places) if places else read_record(rec)
            if kind == "none":
                out["none"].append((label, record_key(label, rec)))
            elif kind == "unread":
                why = "«поля=»: на названном месте нет строки" if places else "запись не читается правилами Ч1–Ч4"
                out["unread"].append((label, "record", why))
            else:
                out["groups"] += [(label, f, pairs, {label, name}) for f, pairs in groups]
                self.reach(nodes.get(label, node), reached)

    def registry_keys(self, name):
        """Ключи записей реестра и их число — для «поломок=» (реестр может стоять и в «мимо=»)."""
        keys, count = set(), 0
        for stmt in self.top.get(name, []):
            value, _ = self.stmt_value(stmt)
            if value is UNRESOLVED:
                continue
            for label, rec in records_of(name, value):
                count += 1
                keys |= {label, record_key(label, rec)}
        return keys, count

    def read(self, aside, fields):
        out = {"groups": [], "unread": [], "none": [], "records": 0, "keys": {}, "sites": [], "areas": set(),
               "helpers": [], "usage": [], "nontrivial": 0, "literal": set()}
        break_regs = [name for name in self.top if REGISTRY_RE.search(name)]
        sites = self.collect_sites()
        helpers = self.find_helpers(sites)
        calls = self.helper_calls(helpers)
        reached, lambda_keys, usage, literal = set(), set(), [], []
        out["nontrivial"] = len(sites)
        out["helpers"] = list(helpers)

        def transit(specs, area):
            for spec in specs:
                if spec["kind"] == "G":
                    usage.append(spec["reg"])
                elif spec["kind"] == "L":
                    literal.append((area, spec["value"], spec["node"]))

        for s in sites:
            out["areas"].add(s["area"])
            if s["key"] is not None:
                lambda_keys.add((s["area"], s["key"]))
            if s["area"] in aside:
                continue
            if s["kind"] == "S":
                out["groups"].append((s["label"], None, s["pairs"], {s["label"], label_base(s["label"]), s["area"]}))
                for n in s["nodes"]:
                    self.reach(n, reached)
            elif s["kind"] in ("U", "R"):
                out["unread"].append((s["label"], "site", s["why"]))
            else:
                transit(s["specs"], s["area"])
        for name in helpers:
            if name not in aside and not self.calls.get(name):
                out["unread"].append((name, "site", "помощник замены без вызова в модуле"))
        out["nobreak"] = sum(c["kind"] == "N" and c["helper"] not in aside for c in calls)
        for c in calls:
            if c["helper"] in aside:
                continue
            names = {c["label"], c["helper"]}
            if c["kind"] == "U":
                out["unread"].append((c["label"], "site", c["why"]))
                continue
            if c["pairs"]:
                out["groups"].append((c["label"], None, c["pairs"], names))
            out["groups"] += [(c["label"], f, pairs, names) for f, pairs in c["groups"]]
            for n in c["nodes"]:
                self.reach(n, reached)
            transit(c["specs"], c["area"])
        regs = break_regs + [u for u in dict.fromkeys(usage) if u not in break_regs]
        out["regs"], out["usage"] = regs, [u for u in dict.fromkeys(usage) if u not in break_regs]
        constants = []
        for name in regs:
            out["keys"][name] = self.registry_keys(name)
            if name in aside:
                continue
            bad = self.module_bad(name)
            if bad:
                out["unread"].append((name, "record", f"реестр невычислим целиком: {bad}"))
                continue
            for stmt in self.top.get(name, []):
                value, why = self.stmt_value(stmt)
                if value is UNRESOLVED:
                    if not refs_only_registries(stmt.value, set(regs) - {name}):
                        out["unread"].append((name, "record", why or "реестр невычислим"))
                    continue
                if isinstance(value, str) and name in break_regs and name not in fields:
                    constants.append(name)
                    continue
                self.read_records(name, value, stmt.value, fields.get(name), lambda_keys, out, reached)
        sources = {}                                      # литерал на месте: один узел читается один раз
        for area, value, node in literal:
            sources.setdefault(area, {}).setdefault(id(node), (value, node))
        for area, found in sources.items():
            for k, (value, node) in enumerate(found.values(), 1):
                label = area if len(found) == 1 else f"{area}#{k}"
                out["literal"].add(label)
                if area not in aside:
                    self.read_records(label, value, node, fields.get(label), set(), out, reached)
        for name in dict.fromkeys(constants):
            if name not in reached:
                out["unread"].append((name, "record", "реестр-константа не стоит образцом или заменой ни в одной "
                                                      "прочитанной замене, вызове или записи"))
        touched = [s["node"] for s in sites] + [c["node"] for c in calls]
        prefixed = [f for f in ast.walk(self.tree) if isinstance(f, FUNCS) and f.name.startswith(FUNC_PREFIXES)]
        bare = {}
        for fn in prefixed:
            if fn.name not in helpers:
                bare[fn.name] = bare.get(fn.name, True) and not any(self.within(n, fn) for n in touched)
        for name, empty in bare.items():
            if empty:
                out["unread"].append((name, "site", "функция по признаку 3 без замены текста и вызова помощника"))
        out["sites"] = sorted(sites + calls, key=lambda i: (i["line"], i["node"].col_offset))
        out["signs"] = (BREAK_KEY in self.src, bool(break_regs), bool(prefixed), bool(helpers))
        out["service"] = self.service_edits()
        return out

    # ── правки копии службы ──
    def elements(self, node):
        """Значения элементов кортежа или списка; «*ИМЯ» от вычисленного кортежа раскрыто, от прочего — невычислимо."""
        out = []
        for e in node.elts:
            if isinstance(e, ast.Starred):
                v = self.ev(e.value)[0]
                out += v if isinstance(v, (tuple, list)) else [UNRESOLVED, UNRESOLVED]
            else:
                out.append(self.ev(e)[0])
        return out

    def returned(self, call, fn):
        """Кортеж, который fn вернёт на этом вызове: копия её «return (…)», где параметры заменены аргументами вызова.
        Узлы копии получают родителей: имена модуля в ней ищутся так же, как в самой функции."""
        given = {}
        for name in arg_names(fn.args):
            node, value, _how = self.arg_of(call, fn, name)
            if node is not None:
                given[name] = node if value is None else ast.Constant(value)

        class Bind(ast.NodeTransformer):
            def visit_Name(self, n):
                return given.get(n.id, n)

        stmt = fn.body[-1]
        bound = Bind().visit(copy.deepcopy(stmt.value))
        self.parent[bound] = stmt
        for node in ast.walk(bound):
            for child in ast.iter_child_nodes(node):
                self.parent.setdefault(child, node)            # у аргумента вызова родитель уже есть — место вызова
        return bound

    def service_edits(self):
        """Правки копии исходников службы: {"edits": [(строка, файл, образец, замена или None)], "unread": [(строка,
        почему)]} по порядку текста; None — приёмка копию службы не собирает."""
        if SERVICE_BUILDER not in self.calls:
            alias = next((n.lineno for n in ast.walk(self.tree)
                          if SERVICE_BUILDER in (getattr(n, "attr", None), getattr(n, "id", None))
                          or isinstance(n, ast.alias) and n.name == SERVICE_BUILDER and n.asname), None)
            return alias and {"edits": [], "unread": [(alias, f"{SERVICE_BUILDER} взята под другим именем")]}
        makers = {}                                         # функция модуля, которая возвращает правку из своих параметров
        for fn in (f for f in self.tree.body if isinstance(f, FUNCS) and f.name in self.calls):
            last = fn.body[-1]
            if isinstance(last, ast.Return) and isinstance(last.value, (ast.Tuple, ast.List)):
                used = {n.id for e in last.value.elts[:2] for n in ast.walk(e) if isinstance(n, ast.Name)}
                if used & set(arg_names(fn.args)):
                    makers[fn.name] = fn
        own = [fn.body[-1].value for fn in makers.values()]
        found = [(n, n) for n in ast.walk(self.tree) if isinstance(n, (ast.Tuple, ast.List)) and not has(own, n)]
        found += [(c, self.returned(c, fn)) for name, fn in makers.items() for c in self.calls[name]]
        edits, unread, named = [], [], set()
        for place, node in sorted(found, key=lambda f: (f[0].lineno, f[0].col_offset)):
            values = self.elements(node)
            name = service_file(values[0]) if len(values) >= 3 else None
            if name is None:
                continue
            named.add(name)
            if isinstance(values[1], str):
                edits.append((place.lineno, name, values[1], values[2] if isinstance(values[2], str) else None))
            else:
                why = self.ev(node.elts[min(1, len(node.elts) - 1)])[1]
                unread.append((place.lineno, f"{name}: образец не вычислен ({why})"))
        for n in (n for n in ast.walk(self.tree) if isinstance(n, ast.Constant)):
            up, name = self.parent.get(n), service_file(n.value)
            in_path = isinstance(up, ast.BinOp) and isinstance(up.op, ast.Div)
            if name and name not in named and not in_path:
                named.add(name)
                unread.append((n.lineno, f"{name}: файл назван, а правки к нему не прочитано"))
        if not edits and not unread:
            unread.append((self.calls[SERVICE_BUILDER][0].lineno, "правки не найдены вовсе"))
        return {"edits": edits, "unread": unread}

    def within(self, node, fn):
        while node is not None:
            if node is fn:
                return True
            node = self.parent.get(node)
        return False


def read_acceptance(path, aside=(), fields=None):
    """Признаки, реестры, замены, вызовы помощников и записи приёмки; aside — поле «мимо=», fields — «поля=»."""
    src = path.read_text(encoding="utf-8")
    return Script(ast.parse(src), src).read(set(aside), fields or {})


def ci_runs(pack):
    """Текст всех строк run: из .github/workflows/ci.yml (блоки «run: |» — целиком); None — файла нет."""
    path = pack / ".github" / "workflows" / "ci.yml"
    if not path.is_file():
        return None
    lines, out, i = path.read_text(encoding="utf-8").splitlines(), [], 0
    while i < len(lines):
        m = RUN_RE.match(lines[i])
        i += 1
        if not m:
            continue
        if m.group(2).strip()[:1] in ("|", ">"):
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(m.group(1))):
                out.append(lines[i])
                i += 1
        else:
            out.append(m.group(2))
    return "\n".join(out)


def read_table(path, fail):
    """{приёмка: [строки состояния]}, [строки rotten], {приёмка: строка service}."""
    states, rotten, service = {}, [], {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        cells = [c.strip() for c in raw.split("\t")]
        kind, acc, where = cells[0], (cells[1] if len(cells) > 1 else ""), f"{TABLE_NAME}:{n}"
        row = {"state": kind, "line": n, "acc": acc}
        if not acc:
            fail("—", "—", where, "у строки перечня нет имени приёмки")
        elif kind in ("ci", "skip"):
            if len(cells) < 3 or not cells[2]:
                fail(acc, "—", where, f"у строки {kind} нет причины")
            states.setdefault(acc, []).append(row)
        elif kind == "none":
            row["fields"], words = {}, []
            for c in cells[2:]:
                key, eq, val = c.partition("=")
                if eq and key == "мимо":
                    if "мимо" in row["fields"] or not val:
                        fail(acc, "—", where, f"поле строки none не читается: {c!r}")
                    row["fields"]["мимо"] = val
                elif c:
                    words.append(c)
            if not words:
                fail(acc, "—", where, "у строки none нет причины")
            row["reason"] = " ".join(words)
            states.setdefault(acc, []).append(row)
        elif kind == "check":
            row["fields"] = {}
            for c in cells[2:]:
                key, eq, val = c.partition("=")
                if not eq or key not in CHECK_FIELDS or key in row["fields"] or not val:
                    fail(acc, "—", where, f"поле строки check не читается: {c!r} (поля: {', '.join(CHECK_FIELDS)})")
                elif key == "не-прочитано" and not val.isdigit():
                    fail(acc, "—", where, f"«не-прочитано=» — не число: {val!r}")
                else:
                    row["fields"][key] = val
            states.setdefault(acc, []).append(row)
        elif kind == "rotten":
            row["brk"] = cells[2] if len(cells) > 2 else ""
            dates = [m.group(1) for m in (DATE_RE.match(c) for c in cells[3:]) if m]
            row["until"] = None
            try:
                row["until"] = dt.date.fromisoformat(dates[0]) if dates else None
            except ValueError:
                pass
            if not row["brk"]:
                fail(acc, "—", where, "у строки rotten нет имени поломки")
            if row["until"] is None:
                fail(acc, row["brk"] or "—", where, "у строки rotten нет поля срока в виде «до ГГГГ-ММ-ДД»")
            row["reason"] = " ".join(c for c in cells[3:] if c and not DATE_RE.match(c))
            if not row["reason"]:
                fail(acc, row["brk"] or "—", where, "у строки rotten нет причины")
            rotten.append(row)
        elif kind == "service":
            m = re.fullmatch(r"не-прочитано=([1-9][0-9]*)", cells[2] if len(cells) > 2 else "")
            row["want"], row["reason"] = int(m.group(1)) if m else 0, " ".join(c for c in cells[3:] if c)
            if not m or not row["reason"] or acc in service:
                fail(acc, "службы", where, "строка service не читается: ждали одну на приёмку, «не-прочитано=N» (N ≥ 1) "
                                           "и причину")
            service.setdefault(acc, row)
        else:
            fail(acc, "—", where, f"состояние {kind!r} не из check · none · ci · skip · rotten · service")
    return states, rotten, service


def split_names(value):
    return [x.strip() for x in value.split(",") if x.strip()]


def parse_files(value):
    """«файл=путь,путь,ИМЯ@путь» → ([пути без @], {ИМЯ: [пути]})."""
    plain, named = [], {}
    for x in split_names(value):
        name, at, rel = x.partition("@")
        if at:
            named.setdefault(name.strip(), []).append(rel.strip())
        else:
            plain.append(x)
    return plain, named


def parse_fields(value):
    """«поля=РЕЕСТР:i,j[,k];…» → ({РЕЕСТР: [места]}, [ошибки])."""
    places, errors = {}, []
    for part in (x.strip() for x in value.split(";") if x.strip()):
        name, colon, spots = part.partition(":")
        spots = split_names(spots)
        numeric = {s.isdigit() for s in spots}
        if not colon or not name.strip() or not 1 <= len(spots) <= 3 or len(numeric) != 1 \
                or (True in numeric and any(int(s) < 1 for s in spots)):
            errors.append(f"«поля=» не читается: {part!r} (ждали РЕЕСТР:i,j[,k] — номера с 1 или ключи)")
            continue
        places[name.strip()] = spots
    return places, errors


def parse_times(value):
    """«раз=ПОЛОМКА:N[,ПОЛОМКА:N…]» → ({поломка: N}, [(поломка, ошибка)]): у названной поломки образец стоит ровно N
    раз. Поломка, названная дважды или с N не целым ≥ 2, в словарь не входит — её образец ждётся ровно один раз."""
    times, errors, seen = {}, [], set()
    for part in split_names(value):
        name, colon, n = (x.strip() for x in part.rpartition(":"))
        if not colon or not name:
            errors.append(("—", f"«раз=» не читается: {part!r} (ждали ПОЛОМКА:N)"))
        elif name in seen:
            errors.append((name, "«раз=» называет поломку дважды"))
            times.pop(name, None)
        elif not re.fullmatch(r"[0-9]+", n) or int(n) < 2:
            errors.append((name, f"в «раз=» число мест {n!r} — не целое ≥ 2 (одно место — правило по умолчанию)"))
        else:
            times[name] = int(n)
        seen.add(name)
    return times, errors


class Files:
    """Тексты файлов пакета (CRLF → LF) и разрешение имени файла из записи."""

    def __init__(self, pack):
        self.pack, self.texts, self.index = pack, {}, {}
        for root, dirs, files in os.walk(pack):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and (not d.startswith(".") or d in PACK_DOT_DIRS)]
            for f in files:
                self.index.setdefault(f, []).append(Path(root, f).relative_to(pack).as_posix())

    def resolve(self, name, pinned):
        """([пути от корня], None) или (None, причина отказа). Запись без имени файла берёт ВСЕ пути «файл=»:
        образец обязан встретиться ровно один раз во всех них вместе (так считает приёмка, правящая два файла)."""
        if name is None:
            if pinned:
                return pinned, None
            return None, "запись не называет файл, а «файл=» в перечне нет — уточни путь в перечне"
        tail = name.replace("\\", "/")
        tail = tail[2:] if tail.startswith("./") else tail
        for p in pinned:
            if p == tail or p.endswith("/" + tail):
                return [p], None
        if (self.pack / "scripts" / tail).is_file():
            return ["scripts/" + tail], None
        found = [p for p in self.index.get(tail.rsplit("/", 1)[-1], []) if p == tail or p.endswith("/" + tail)]
        if len(found) == 1:
            return found, None
        if not found:
            return None, f"файла {name} нет в пакете — уточни путь в перечне"
        return None, f"файл {name} лежит в {len(found)} местах ({', '.join(sorted(found)[:3])}) — уточни путь в перечне"

    def text(self, rel):
        if rel not in self.texts:
            try:
                self.texts[rel] = (self.pack / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError):
                self.texts[rel] = None
        return self.texts[rel]

    def package_texts(self):
        """Все читаемые тексты пакета, кроме самих приёмок vnext/prototype/bite-*.py."""
        rels = sorted(r for rs in self.index.values() for r in rs
                      if not re.match(r"^vnext/prototype/bite-[^/]*\.py$", r))
        return {r: t for r in rels if (t := self.text(r)) is not None}


def judge_service(files, parsed, rows, fail, stat, notes, listing):
    """Правки копии службы у каждой приёмки, которая её собирает: образец стоит ровно один раз в исходнике службы или в
    тексте после правок выше; непрочитанных правок — сколько объявлено строкой service (rows)."""
    for acc, got in sorted(parsed.items()):
        row, service = rows.get(acc), got["service"]
        if service is None:
            if row:
                fail(acc, "службы", f"{TABLE_NAME}:{row['line']}", "строка service, а копию службы приёмка не собирает")
            continue
        stat["service"] += 1
        stat["service_edits"] += len(service["edits"])
        stat["service_unread"] += len(service["unread"])
        listing.append(f"  служба {acc}  правок {len(service['edits'])} · не прочитано {len(service['unread'])}")
        chained = {}                                 # файл → его текст, на который легли правки выше
        for line, name, old, new in service["edits"]:
            rel, place = f"{SERVICE_DIR}/{name}", f"{acc}:{line}"
            source = files.text(rel)
            if source is None:
                fail(place, "службы", rel, "такого файла в исходниках службы нет")
                continue
            now = chained.get(name, source)
            in_source, in_chain = source.count(old), now.count(old)
            if in_chain == 1 and new is not None:
                chained[name] = now.replace(old, new)
            if in_source != 1 and in_chain != 1:
                fail(place, "службы", rel, f"образец найден {in_source} раз в исходнике и {in_chain} после правок выше "
                                           f"(ждали ровно 1): {old.strip()[:70]!r}")
        reason = row["reason"] if row else "в перечне не названо"
        notes += [f"не прочитано {acc}:{line} · поломка службы · {why} · причина: {reason}" for line, why in service["unread"]]
        want = row["want"] if row else 0
        if len(service["unread"]) != want:
            fail(acc, "службы", f"vnext/prototype/{acc}", f"не прочитано правок копии службы {len(service['unread'])}, а "
                                                          f"перечень объявляет строкой service {want}")


def judge(pack, table_path):
    """(отказы, строки rotten, строки --list, числа итога, приёмок с заменами или признаками)."""
    fails, notes, listing = [], [], []
    stat = {"check": 0, "ci": 0, "skip": 0, "none": 0, "rotten": 0, "expired": 0, "checked": 0, "declared": 0,
            "unread": 0, "unread_sites": 0, "times": 0, "service": 0, "service_edits": 0, "service_unread": 0}

    def fail(acc, brk, where, why):
        fails.append(f"ОТКАЗ {acc} · поломка {brk} · {where} — {why}")

    bites = pack / "vnext" / "prototype"
    parsed = {}
    for p in sorted(bites.glob("bite-*.py")):
        try:
            parsed[p.name] = read_acceptance(p)
        except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError) as e:
            fail(p.name, "—", f"vnext/prototype/{p.name}", f"приёмка не разобрана ({e.__class__.__name__})")
    # судится приёмка с признаками поломок ИЛИ хотя бы с одной нетривиальной заменой текста (в счёт входят и
    # невычислимые: re.sub и прочие); без признаков и без замен — не судится и не печатается
    judged = [n for n, r in parsed.items() if any(r["signs"]) or r["nontrivial"]]
    if not table_path.is_file():
        fail("—", "—", table_path.as_posix(), "перечня нет — сверять не по чему")
        return fails, notes, listing, stat, len(judged)
    states, rotten, service_rows = read_table(table_path, fail)
    files, runs = Files(pack), ci_runs(pack)
    today = dt.datetime.now(dt.timezone.utc).date()
    for acc in sorted(set(states) | set(service_rows) | {r["acc"] for r in rotten if r["acc"]}):
        if not (bites / acc).is_file():
            fail(acc, "—", TABLE_NAME, "строка перечня называет приёмку, которой нет в vnext/prototype")
    for acc in judged:
        if acc not in states:
            listing.append(f"  —      {acc}  (вне перечня)")
            fail(acc, "—", f"vnext/prototype/{acc}", "приёмка с заменами или признаками поломок не стоит в перечне")
    for acc, rows in sorted(states.items()):
        if len(rows) > 1:
            fail(acc, "—", TABLE_NAME + ":" + ",".join(str(r["line"]) for r in rows),
                 "у приёмки две строки состояния (" + " и ".join(r["state"] for r in rows) + ")")
        if acc not in parsed:
            continue
        row, path = rows[0], bites / acc
        stat[row["state"]] += 1
        if row["state"] == "ci":
            if runs is None or not re.search(r"(?<![\w.-])" + re.escape(acc) + r"(?![\w.-])", runs):
                fail(acc, "—", ".github/workflows/ci.yml", "строка ci, а приёмки нет среди запусков run: в ci.yml")
            listing.append(f"  ci     {acc}")
            continue
        if row["state"] == "skip":
            got = parsed[acc]
            if got["groups"]:
                fail(acc, got["groups"][0][0], f"vnext/prototype/{acc}",
                     f"строка skip, а проверка читает из приёмки образцов {sum(len(g[2]) for g in got['groups'])}")
            listing.append(f"  skip   {acc}  (образцов читается {sum(len(g[2]) for g in got['groups'])}, "
                           f"непрочитанных меток {len(got['unread'])})")
            continue
        fields = row.get("fields", {})
        where = f"{TABLE_NAME}:{row['line']}"
        aside = split_names(fields.get("мимо", ""))
        places, errors = parse_fields(fields.get("поля", ""))
        for e in errors:
            fail(acc, "—", where, e)
        times, errors = parse_times(fields.get("раз", ""))
        for brk, e in errors:
            fail(acc, brk, where, e)
        got = read_acceptance(path, set(aside), places)
        for reg in aside:
            if reg not in got["regs"] and reg not in got["areas"] and reg not in got["helpers"]:
                fail(acc, reg, where, "«мимо=» называет реестр, область или помощника, которых нет в приёмке")
        if row["state"] == "none":
            left = (sum(len(g[2]) for g in got["groups"]), len(got["unread"]), got["records"])
            if any(left):
                fail(acc, (got["groups"] and got["groups"][0][0]) or (got["unread"] and got["unread"][0][0]) or "—",
                     f"vnext/prototype/{acc}", f"образец читается — строка none не годится (образцов {left[0]}, "
                                               f"непрочитанных меток {left[1]}, записей {left[2]})")
            listing.append(f"  none   {acc}  причина: {row.get('reason', '')}")
            continue
        for reg in places:
            if reg not in got["regs"] and reg not in got["literal"]:
                fail(acc, reg, where, "«поля=» называет реестр, которого нет в приёмке")
        plain, named = parse_files(fields.get("файл", ""))
        for p in plain + [p for ps in named.values() for p in ps]:
            if not (pack / p).is_file():
                fail(acc, "—", where, f"«файл=» называет файл, которого нет: {p}")
        for name in named:
            if not any(name in g[3] for g in got["groups"]):
                fail(acc, name, where, f"«файл=» уточняет {name}@, а такой метки, реестра, области или помощника "
                                       f"среди прочитанных нет")
        records_unread = [u for u in got["unread"] if u[1] == "record"]
        stat["unread"] += len(records_unread)
        stat["unread_sites"] += len(got["unread"]) - len(records_unread)
        want_unread = int(fields.get("не-прочитано", "0"))
        if not got["groups"]:
            fail(acc, "—", f"vnext/prototype/{acc}", "строка check, а не прочитано ни одного образца")
        if len(got["unread"]) != want_unread:
            fail(acc, ",".join(u[0] for u in got["unread"][:4]) or "—", f"vnext/prototype/{acc}",
                 f"не прочитано записей {len(records_unread)} и замен и вызовов "
                 f"{len(got['unread']) - len(records_unread)}, а перечень объявляет «не-прочитано={want_unread}»")
        declared = split_names(fields.get("без-образца", ""))
        stat["declared"] += len(declared)
        for label, key in got["none"]:
            if label not in declared and key not in declared:
                fail(acc, label, f"vnext/prototype/{acc}", "запись без образца не названа в «без-образца=»")
        if "поломок" in fields:
            reg = fields["поломок"]
            if reg not in got["keys"]:
                fail(acc, reg, where, "«поломок=» называет реестр, которого нет в приёмке")
            else:
                keys, count = got["keys"][reg]
                for name in declared:
                    if name not in keys:
                        fail(acc, name, where, f"«без-образца=» называет поломку, которой нет в реестре {reg}")
                labels = {g[0] for g in got["groups"]}
                if len(labels) + len(declared) < count:
                    fail(acc, reg, where, f"прочитано меток {len(labels)} и без образца {len(declared)} — меньше, "
                                          f"чем записей в реестре «поломок=» ({count})")
        counts = {}                                  # поломка → [(файл, № пары, всего пар, найдено, образец)]
        for label, file_name, pairs, names in got["groups"]:
            pinned = [p for n in sorted(names) if n in named for p in named[n]] or plain
            rels, why = files.resolve(file_name, pinned)
            if rels is None:
                fail(acc, label, file_name or "файл не назван", why)
                continue
            texts, where = {r: files.text(r) for r in rels}, ",".join(rels)
            if None in texts.values():
                fail(acc, label, where, "файл не читается как UTF-8")
                continue
            for i, (old, new) in enumerate(pairs, 1):
                if not old.strip():
                    fail(acc, label, where, "образец пустой или из одних пробелов")
                    counts.setdefault(label, []).append((where, i, len(pairs), None, old))
                    continue
                found = sum(t.count(old) for t in texts.values())
                stat["checked"] += 1
                counts.setdefault(label, []).append((where, i, len(pairs), found, old))
                if isinstance(new, str):         # следующая пара той же поломки ищется в уже правленом тексте
                    texts = {r: t.replace(old, new) for r, t in texts.items()}
        listing.append(f"  check  {acc}  образцов {sum(len(v) for v in counts.values())} · "
                       f"не прочитано {len(got['unread'])} · без образца {len(got['none'])} · "
                       f"вызовов без поломки {got['nobreak']}")
        listing += [f"           не прочитано: {u[0]} — {u[2]}" for u in got["unread"]]
        mine = {r["brk"]: r for r in rotten if r["acc"] == acc}
        for brk in times:
            if brk in mine:
                fail(acc, brk, f"{TABLE_NAME}:{row['line']}", f"у поломки и «раз=», и строка rotten "
                                                              f"({TABLE_NAME}:{mine[brk]['line']}) — оставь одно")
            elif brk not in counts:
                fail(acc, brk, f"{TABLE_NAME}:{row['line']}",
                     "«раз=» называет поломку, которой нет среди прочитанных поломок приёмки")
            else:
                stat["times"] += 1
        for brk, r in mine.items():
            if brk not in counts:
                fail(acc, brk, f"{TABLE_NAME}:{r['line']}", "строка rotten называет поломку, которой нет в реестре")
            elif all(c[3] == 1 for c in counts[brk]):
                fail(acc, brk, counts[brk][0][0], "строка rotten устарела — образец снова находится ровно один раз, "
                                                  "убери её")
            else:
                late = r["until"] is not None and r["until"] < today
                stat["rotten"] += 1
                stat["expired"] += late
                notes.append(f"rotten {acc} · поломка {brk} · {counts[brk][0][0]} — образец найден "
                             f"{'/'.join(str(c[3]) for c in counts[brk])} раз; до {r['until']}"
                             + (" · СРОК ВЫШЕЛ" if late else "") + f" · причина: {r['reason']}")
        for brk, found in counts.items():
            need = times.get(brk, 1)                 # «раз=ПОЛОМКА:N» — ровно N мест, иначе ровно одно
            for rel, i, total, n, old in ([] if brk in mine else found):
                if n is not None and n != need:
                    step = f"пара {i} из {total}, счёт в тексте после пар 1–{i - 1}; " if i > 1 else ""
                    by = f"ждали ровно {need} по «раз=»" if brk in times else "ждали ровно 1"
                    fail(acc, brk, rel, f"{step}образец найден {n} раз ({by}): {old.strip()[:70]!r}")
    for r in rotten:
        if r["acc"] and (r["acc"] not in states or states[r["acc"]][0]["state"] != "check"):
            fail(r["acc"], r["brk"] or "—", f"{TABLE_NAME}:{r['line']}", "строка rotten — только у приёмки в check")
    judge_service(files, parsed, service_rows, fail, stat, notes, listing)
    if not stat["check"]:
        fail("—", "—", TABLE_NAME, "строк check ноль — сверять нечего")
    if not stat["checked"]:
        fail("—", "—", TABLE_NAME, "образцов сверено ноль — успехом это не считается")
    return fails, notes, listing, stat, len(judged)


def site_lines(pack, table, acc):
    """--sites: каждая замена и каждый вызов помощника приёмки — строка, область, вид, метка, образец, где найден."""
    path = pack / "vnext" / "prototype" / acc
    if not path.is_file():
        return [f"⛔ --sites: приёмки {acc} нет в vnext/prototype"]
    fields = {}
    if table.is_file():
        states, _, _ = read_table(table, lambda *a: None)
        fields = (states.get(acc) or [{}])[0].get("fields", {})
    places, _ = parse_fields(fields.get("поля", ""))
    got = read_acceptance(path, set(split_names(fields.get("мимо", ""))), places)
    files = Files(pack)
    plain, named = parse_files(fields.get("файл", ""))
    package = files.package_texts()
    out = [f"замены и вызовы помощников {acc}: {len(got['sites'])} (строка · область · вид · метка · образец · "
           f"найден в «файл=» · в пакете вне приёмок)"]
    for s in got["sites"]:
        kind = ("вызов " if "helper" in s and s.get("helper") else "") + s["kind"]
        head = f"  строка {s['line']} · {s['area']} · {kind} · {s['label']}"
        if s["kind"] in ("U", "R"):
            out.append(f"{head} · невычислимо: {s['why']}")
            continue
        if s["kind"] in ("T", "N"):
            what = "; ".join(f"помощник {x['helper']}, параметр {x['param']}" if x["kind"] == "P" else
                             f"реестр по употреблению {x['reg']}" if x["kind"] == "G" else
                             f"литерал на месте → метки {s['area']}…" for x in s["specs"]) or "вызов без поломки"
            out.append(f"{head} · транзит: {what}")
            continue
        names = {s["label"], label_base(s["label"]), s["area"], s.get("helper") or s["area"]}
        pinned = [p for n in sorted(names) if n in named for p in named[n]] or plain
        pairs = list(s["pairs"]) + [p for _f, ps in s.get("groups", []) for p in ps]
        for old, _new in pairs:
            here = ", ".join(f"{r}×{(files.text(r) or '').count(old)}" for r in pinned) or "«файл=» нет"
            seen = [(r, t.count(old)) for r, t in package.items() if old and old in t]
            where = ", ".join(f"{r}×{n}" for r, n in seen[:4]) + (f" и ещё {len(seen) - 4}" if len(seen) > 4 else "")
            out.append(f"{head} · «{old.strip()[:50]}» · {here} · {where or 'нигде'}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Каждая замена текста в приёмке сверена с испытуемым файлом или снята поимённо",
                                 epilog="Код выхода: 0 — всё сошлось; 1 — есть отказы; 2 — нет каталога пакета.")
    ap.add_argument("--pack", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — выше vnext/tools)")
    ap.add_argument("--table", default=None, help=f"перечень (по умолчанию — vnext/tools/{TABLE_NAME} пакета)")
    ap.add_argument("--list", action="store_true", dest="show", help="распечатать состояния приёмок поимённо")
    ap.add_argument("--sites", default=None, metavar="ПРИЁМКА",
                    help="распечатать каждую замену и каждый вызов помощника приёмки (на код выхода не влияет)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    pack = Path(a.pack).resolve()
    print(f"проверка образцов нарочных поломок · признаков поломок {len(SIGNS)}: " + " · ".join(SIGNS))
    if not (pack / "vnext" / "prototype").is_dir():
        print(f"⛔ НЕ НА ЧЕМ МЕРИТЬ: нет каталога пакета {(pack / 'vnext' / 'prototype').as_posix()}")
        return 2
    table = Path(a.table) if a.table else pack / "vnext" / "tools" / TABLE_NAME
    fails, notes, listing, s, n_judged = judge(pack, table)
    for line in (listing if a.show else []) + (site_lines(pack, table, a.sites) if a.sites else []) + notes + fails:
        print(line)
    summary = (f"приёмок с заменами или признаками {n_judged} · check {s['check']} · ci {s['ci']} · skip {s['skip']} · "
               f"none {s['none']} · rotten {s['rotten']} (срок вышел {s['expired']}) · поломок с «раз=» {s['times']} · "
               f"образцов сверено {s['checked']} · "
               f"записей не прочитано {s['unread']} · замен и вызовов не прочитано {s['unread_sites']} · "
               f"поломок без образца по объявлению {s['declared']} · копию службы правят приёмок {s['service']}: образцов "
               f"{s['service_edits']}, не прочитано {s['service_unread']}")
    print(("✅ ОБРАЗЦЫ СОШЛИСЬ — " if not fails else f"🔴 ОТКАЗОВ {len(fails)} — ") + summary)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
