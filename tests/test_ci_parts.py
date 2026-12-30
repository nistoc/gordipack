# -*- coding: utf-8 -*-
"""Задания в .github/workflows/ci.yml: деление заданий python и windows на части (matrix.part) и контур для задания windows.

Контракт: шаг с условием «if: matrix.part == N» называет часть из списка matrix, и у каждой части такой шаг есть.
Иначе шаг не исполнится ни в одной части, а CI пройдёт: пропущенный шаг GitHub провалом не считает.
В задании windows контура рядом с пакетом нет: приёмке, которая берёт испытуемые программы из контура (mezo_target), шаг
называет его переменной MEZO_CONTAINER — без неё приёмка отказывается мерить, и видно это только на GitHub.
"""

import re
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent
WORKFLOW = PACK / ".github" / "workflows" / "ci.yml"
COMMON = {"python": 4, "windows": 1}                # сколько шагов с командой идёт во всех частях задания
WITHOUT_CONTOUR = {"bite-read-session.py", "bite-session-start.py"}        # контура нет — берут программы и схему из пакета


def job_text(name: str) -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    return re.search(rf"^  {name}:\n(?:(?:    .*|\s*)\n)+", text, re.M).group(0)


@pytest.mark.parametrize("name", COMMON)
def test_every_step_names_an_existing_part(name):
    job = job_text(name)
    parts = {int(n) for n in re.search(r"^ +part: \[([\d, ]+)\]", job, re.M).group(1).split(",")}
    conditions = re.findall(r"^        if: (.*matrix\.part.*)$", job, re.M)
    named = [re.fullmatch(r"matrix\.part == (\d+)", c) for c in conditions]
    assert all(named), [c for c, m in zip(conditions, named) if not m]
    assert {int(m.group(1)) for m in named} == parts


@pytest.mark.parametrize("name", COMMON)
def test_steps_without_a_part_are_only_the_common_ones(name):
    steps = re.split(r"^      - ", job_text(name), flags=re.M)[1:]
    common = [s.splitlines()[0] for s in steps if "run:" in s and "matrix.part ==" not in s]
    assert len(common) == COMMON[name], common


def test_contour_is_built_in_the_part_that_uses_it():
    steps = re.split(r"^      - ", job_text("windows"), flags=re.M)[1:]
    part = lambda step: re.search(r"matrix\.part == (\d+)", step).group(1)
    built = [part(s) for s in steps if "scripts/init-group.py" in s]
    used = {part(s) for s in steps if "MEZO_CONTAINER:" in s}
    assert len(built) == 1 and used == set(built)


def test_windows_step_names_the_contour_for_acceptances_that_need_it():
    steps = re.split(r"^      - ", job_text("windows"), flags=re.M)[1:]
    named = {name: step for step in steps for name in re.findall(r"vnext/prototype/(bite-[\w-]+\.py)", step)}
    need = [name for name in named if name not in WITHOUT_CONTOUR
            and "mezo_target" in (PACK / "vnext" / "prototype" / name).read_text(encoding="utf-8")]
    assert need, "ни одной такой приёмки в задании не найдено — разбор шагов сломан"
    assert [name for name in need if "MEZO_CONTAINER:" not in named[name]] == []
