# -*- coding: utf-8 -*-
"""Задание Python в .github/workflows/ci.yml поделено на части (matrix.part).

Контракт: шаг с условием «if: matrix.part == N» называет часть из списка matrix, и у каждой части такой шаг есть.
Иначе шаг не исполнится ни в одной части, а CI пройдёт: пропущенный шаг GitHub провалом не считает.
"""

import re
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml"


def python_job() -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    return re.search(r"^  python:\n(?:(?:    .*|\s*)\n)+", text, re.M).group(0)


def test_every_step_names_an_existing_part():
    job = python_job()
    parts = {int(n) for n in re.search(r"^ +part: \[([\d, ]+)\]", job, re.M).group(1).split(",")}
    conditions = re.findall(r"^        if: (.*matrix\.part.*)$", job, re.M)
    named = [re.fullmatch(r"matrix\.part == (\d+)", c) for c in conditions]
    assert all(named), [c for c, m in zip(conditions, named) if not m]
    assert {int(m.group(1)) for m in named} == parts


def test_steps_without_a_part_are_only_the_common_ones():
    steps = re.split(r"^      - ", python_job(), flags=re.M)[1:]
    common = [s.splitlines()[0] for s in steps if "run:" in s and "matrix.part ==" not in s]
    assert len(common) == 4, common
