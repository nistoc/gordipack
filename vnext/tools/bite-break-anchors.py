# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ НАРОЧНЫХ ПОЛОМОК: vnext/tools/guard-break-anchors.py.

ЧТО ПРОВЕРЯЕТ. Проверка без запуска приёмок сверяет: образец каждой нарочной поломки стоит в испытуемом файле ровно
один раз, а каждая приёмка с признаками поломок стоит в перечне vnext/tools/break-anchors.tsv одной строкой состояния.
Приёмка строит маленькие деревья-подделки пакета во временном каталоге (tempfile.mkdtemp; после себя убирает только
его) и гоняет проверку ключом --pack: по одному случаю с каждой стороны каждой границы. Последний случай — на НАСТОЯЩЕМ
дереве пакета, отдельным процессом. Службу не зовёт и не требует.

ГДЕ ЖИВЁТ. В vnext/tools, рядом с проверкой: это инструмент самого пакета, в контур он не ставится. Проверка судит
приёмки vnext/prototype, поэтому образцы своих поломок эта приёмка сверяет сама — каждым прогоном, без ключа.

СЛУЧАИ (имя — как в наборах случаев реестра BREAKS ниже)
  count-0 · count-1 · count-2        образец найден 0 (отказ), 1 (проходит), 2 раза (отказ)
  chain-ok · chain-broken            две пары одной поломки: вторая находится только после первой замены (проходит);
                                     первая замена уничтожает образец второй (отказ)
  empty                              пустой образец — отказ
  outside-signs · outside-plain      приёмка вне перечня: с признаками (отказ), без признаков (проходит)
  skip-read · skip-unread            skip у читаемой (отказ) и у нечитаемой (проходит)
  ci-present · ci-absent             ci при запуске в строке run: ci.yml (проходит) и без него (отказ; имя — только в name:)
  twin-bare · twin-pinned            файл в двух местах без уточнения (отказ) и с «файл=» (проходит)
  scripts-copy                       копия в scripts/ и в другом месте — берётся scripts/<имя> (проходит)
  two-states                         две строки состояния — отказ
  rotten-missing · rotten-found · rotten-nobreak · rotten-nodate · rotten-expired
                                     образца нет (проходит, число напечатано) · снова находится (отказ) · поломки нет
                                     в реестре (отказ) · срока нет (отказ) · срок вышел (проходит, «СРОК ВЫШЕЛ»)
  rotten-skip · rotten-orphan        rotten у приёмки в skip и у приёмки без строки состояния — отказ (по другую
                                     сторону границы — rotten-missing: у приёмки в check проходит)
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
                                     «мимо=» с реестром, которого нет в приёмке, — отказ
  no-table · no-check · no-anchors   перечня нет · строк check ноль · образцов сверено ноль — отказ, не успех
  summary                            итоговая строка с числами
  no-pack                            нет каталога пакета — код 2
  real-pack                          настоящее дерево пакета — код 0 (отдельный процесс)

НАРОЧНЫЕ ПОЛОМКИ (реестр BREAKS: «файл, список пар, набор случаев»; копия проверки во временном каталоге, образец
обязан лечь ровно один раз — иначе «НЕ ПРОВЕРЕНО» и код 2). Каждая обязана провалить РОВНО названные случаи на
деревьях-подделках; прогон без ключа гоняет и случаи, и все поломки.

КОДЫ ВЫХОДА: 0 — всё прошло · 1 — есть провал · 2 — провалов нет, но поломка не легла (НЕ ПРОВЕРЕНО).

    python vnext/tools/bite-break-anchors.py
"""
import contextlib
import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PACK = HERE.parent.parent
GUARD_NAME = "guard-break-anchors.py"
TOOL = PACK / "vnext" / "tools" / GUARD_NAME

# Нарочные поломки проверки: имя → (файл, [(образец, замена)], {случаи, которые обязаны провалиться}, что ломаем)
BREAKS = {
    "at-least-one": (GUARD_NAME, [("                if n is not None and n != 1:",
                                   "                if n is not None and n < 1:")],
                     {"count-2"}, "≥1 вместо ровно 1"),
    "pairs-on-source": (GUARD_NAME, [("                    texts = {r: t.replace(old, new) for r, t in texts.items()}",
                                      "                    pass")],
                        {"chain-ok", "chain-broken", "triples-chain"}, "пары одной поломки считаются в исходном тексте"),
    "ci-unchecked": (GUARD_NAME, [("            if runs is None or not re.search(",
                                   "            if False and not re.search(")],
                     {"ci-absent"}, "строка ci не сверяется с ci.yml"),
    "skip-read-passes": (GUARD_NAME, [('            if got["groups"]:', "            if False:")],
                         {"skip-read"}, "skip у читаемой пропускается"),
    "outside-passes": (GUARD_NAME, [('            fail(acc, "—", f"vnext/prototype/{acc}", '
                                     '"приёмка с признаками поломок не стоит в перечне")', "            pass")],
                       {"outside-signs"}, "приёмка вне перечня пропускается"),
    "rotten-found-passes": (GUARD_NAME, [("            elif all(c[3] == 1 for c in counts[brk]):",
                                          "            elif False:")],
                            {"rotten-found"}, "найденный rotten пропускается"),
    "empty-passes": (GUARD_NAME, [("                if not old.strip():", "                if False:")],
                     {"empty"}, "пустой образец считается как обычный"),
    "twin-first": (GUARD_NAME, [("        if len(found) == 1:\n            return found, None",
                                 "        if found:\n            return sorted(found)[:1], None")],
                   {"twin-bare"}, "файл в двух местах — берётся первый"),
    "scripts-ignored": (GUARD_NAME, [('        if (self.pack / "scripts" / tail).is_file():', "        if False:")],
                        {"scripts-copy"}, "копия scripts/<имя> не предпочитается"),
    "expired-fails": (GUARD_NAME, [('                late = r["until"] is not None and r["until"] < today',
                                    '                late = r["until"] is not None and r["until"] < today\n'
                                    '                if late:\n'
                                    '                    fail(acc, brk, TABLE_NAME, "срок вышел")')],
                      {"rotten-expired", "summary"}, "вышедший срок rotten роняет проверку"),
    "unread-unchecked": (GUARD_NAME, [('        if len(got["unread"]) != want_unread:', "        if False:")],
                         {"unread-differ", "plain-refused", "aside-absent"}, "«не-прочитано=» не сверяется"),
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
                      {"aside-ok"}, "поле «мимо=» не действует"),
    "aside-unknown-passes": (GUARD_NAME, [('            if reg not in parsed[acc]["regs"]:', "            if False:")],
                             {"aside-unknown"}, "«мимо=» с реестром, которого нет, пропускается"),
    "unread-total-lost": (GUARD_NAME, [('        stat["unread"] += len(got["unread"])', "        pass")],
                          {"plain-declared", "summary"}, "число непрочитанных записей не доходит до итоговой строки"),
}

# ── дерево-подделка пакета: испытуемый файл, приёмки, перечень, ci.yml ──────────────────────────────────────────
HELM = 'ONE = "alpha"\nTWICE = "beta"\nAGAIN = "beta"\n\n\ndef steer(x):\n    return x + 1\n'
ONCE, TWICE, GONE, NEW = 'ONE = "alpha"', '"beta"', "GONE = 1", 'ONE = "x"'
CHECK = "check\tbite-helm.py\n"
OMEGA, RUDDER = "vnext/prototype/bite-omega.py", "vnext/prototype/bite-rudder.py"
LAMBDAS = 'MUTANTS = {"m1": ("helm", lambda s: s.replace("a", "b"))}\n'
RUDDER_SRC = '"""Подделка приёмки: нарочная поломка задаётся ключом --break ИМЯ."""\n'
CI_WITH = ("jobs:\n  helm:\n    steps:\n      - name: подделка\n        run: |\n"
           "          python vnext/prototype/bite-rudder.py\n          python vnext/prototype/bite-keel.py\n")
CI_WITHOUT = ("jobs:\n  helm:\n    steps:\n      - name: приёмка bite-rudder.py\n"
              "        run: python vnext/prototype/bite-keel.py\n")
SUMMARY_LINE = ("приёмок с признаками 3 · check 1 · ci 1 · skip 1 · rotten 1 (срок вышел 1) · образцов сверено 3 · "
                "записей не прочитано 1 · поломок без образца по объявлению 1")


def bite(records, name="BREAKS"):
    return f"# подделка приёмки\n{name} = {records!r}\n"


def spec(records=None, table=CHECK, extra=None, ci=CI_WITH, helm_src=None):
    files = {"scripts/helm.py": HELM,
             "vnext/prototype/bite-helm.py": helm_src or bite(records or {"b1": ("helm.py", [(ONCE, NEW)], {"c1"})})}
    files.update(extra or {})
    return {"files": files, "table": table, "ci": ci}


def rot(brk="b1", until="до 2999-01-01"):
    return CHECK + "\t".join(["rotten", "bite-helm.py", brk] + ([until] if until else []) + ["причина"]) + "\n"


GONE_REC = {"b1": ("helm.py", [(GONE, NEW)], {"c1"})}
UNREAD_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("    steer(1)\n",)}
PLAIN_REC = {"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("place", "def steer(x):", "def steer(y):", {"c2"})}
FAILS_SRC = bite({"b1": ("helm.py", [(ONCE, NEW)], {"c1"})}) + 'BREAK_FAILS = {"b1": ["c1"]}\n'
UNREAD_ONE = "check\tbite-helm.py\tне-прочитано=1\n"
TWIN_REC = {"b1": ("twin.py", [(ONCE, NEW)], {"c1"})}
TWINS = {"vnext/a/twin.py": "X = 0\n", "vnext/b/twin.py": HELM}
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
     spec(extra={"vnext/prototype/bite-keel.py": "def patch_keel(text):\n    return text\n"}), 1,
     ["ОТКАЗ bite-keel.py", "не стоит в перечне"]),
    ("outside-plain", "приёмка без признаков вне перечня — проходит",
     spec(extra={"vnext/prototype/bite-keel.py": "print('keel')\n"}), 0, ["приёмок с признаками 1 "]),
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
     spec(table=CHECK + "rotten\tbite-keel.py\tk1\tдо 2999-01-01\tпричина\n",
          extra={"vnext/prototype/bite-keel.py": "print('keel')\n"}), 1,
     ["ОТКАЗ bite-keel.py · поломка k1", "только у приёмки в check"]),
    ("unread-equal", "«не-прочитано=» равно числу непрочитанных — проходит",
     spec(UNREAD_REC, table="check\tbite-helm.py\tне-прочитано=1\n"), 0, ["ОБРАЗЦЫ СОШЛИСЬ"]),
    ("unread-differ", "«не-прочитано=» не равно — отказ", spec(UNREAD_REC), 1, ["не прочитано записей 1"]),
    ("plain-refused", "запись «имя не файл, однострочный образец, замена, случаи» — отказ по счёту, не молчание",
     spec(PLAIN_REC), 1, ["ОТКАЗ bite-helm.py · поломка b2", "не прочитано записей 1"]),
    ("plain-declared", "та же запись с «не-прочитано=1» — проходит, число стоит в итоговой строке",
     spec(PLAIN_REC, table=UNREAD_ONE), 0, ["записей не прочитано 1 ·"]),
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
    ("aside-unknown", "«мимо=» называет реестр, которого нет в приёмке, — отказ",
     spec(table="check\tbite-helm.py\tмимо=NOPE\n"), 1, ["поломка NOPE", "«мимо=» называет реестр"]),
    ("no-table", "перечня нет — отказ", spec(table=None), 1, ["перечня нет"]),
    ("no-check", "строк check ноль — отказ", spec(helm_src=LAMBDAS, table="skip\tbite-helm.py\tпричина\n"), 1,
     ["строк check ноль"]),
    ("no-anchors", "образцов сверено ноль — отказ", spec({"b1": (None, None, {"c1"})}), 1, ["образцов сверено ноль"]),
    ("summary", "итоговая строка с числами",
     spec({"b1": ("helm.py", [(ONCE, NEW)], {"c1"}), "b2": ("helm.py", "def steer(x):", "def steer(y):"),
           "b3": (None, None, {"c3"}), "b4": ("helm.py", [(GONE, NEW)], {"c4"}), "b5": ("    steer(1)\n",)},
          table=UNREAD_ONE + "skip\tbite-omega.py\tпричина\nci\tbite-rudder.py\tпричина\n"
          "rotten\tbite-helm.py\tb4\tдо 2000-01-01\tпричина\n",
          extra={OMEGA: LAMBDAS, RUDDER: RUDDER_SRC}), 0, [SUMMARY_LINE]),
    ("no-pack", "нет каталога пакета — код 2", None, 2, ["НЕ НА ЧЕМ МЕРИТЬ"]),
]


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


def run_guard(mod, pack: Path):
    """Проверка (или её поломанная копия) с ключом --pack в этом же процессе: (код, вывод)."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = mod.main(["--pack", str(pack)])
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 2
    except Exception as e:                       # поломанная копия упала — это тоже «случай не прошёл»
        code = f"сбой {e.__class__.__name__}: {e}"
    return code, buf.getvalue()


def judge_cases(mod, packs: dict) -> dict:
    """{имя случая: (прошёл ли, код, недостающие слова)}."""
    out = {}
    for name, _title, _tree, want, words in CASES:
        code, text = run_guard(mod, packs[name])
        missing = [w for w in words if w not in text]
        out[name] = (code == want and not missing, code, missing)
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not TOOL.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет проверки {TOOL.as_posix()} — мерить нечем")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="bite-break-anchors-"))
    failed, unchecked, caught = 0, 0, 0
    try:
        packs = {name: (build(tmp / "packs" / name, tree) if tree else tmp / "packs" / "nowhere")
                 for name, _t, tree, _w, _s in CASES}
        clean = judge_cases(load(TOOL, "guard_break_anchors_clean"), packs)
        for name, title, _tree, want, words in CASES:
            ok, code, missing = clean[name]
            failed += not ok
            print(f"{'✅' if ok else '🔴'} {name} {title}\n   код {code} (ждали {want})"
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
        shutil.rmtree(tmp, ignore_errors=True)        # только свой каталог из tempfile.mkdtemp
    total = len(CASES) + 1
    ok = failed == 0 and unchecked == 0
    word = ("✅ ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ ПРИНЯТА" if ok else "🔴 ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ НЕ ПРИНЯТА" if failed
            else "⛔ ПРИЁМКА ПРОВЕРКИ ОБРАЗЦОВ: провалов нет, но НЕ ПРОВЕРЕНО поломок " + str(unchecked))
    print(f"\n{word} — случаев {total}, нарочных поломок поймано {caught} из {len(BREAKS)}")
    return 1 if failed else 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(main())
