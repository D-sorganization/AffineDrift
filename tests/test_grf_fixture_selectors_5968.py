"""Exact re-derivation of @tbl-grf-fixture and its derived ``12-4=8`` (Epic #5968).

Every "Removed" cell of the lower-body fixture table is recomputed as
``rank(E_x N)`` over the rationals, and the "Nullity Left" cells as the free
nullity minus that rank. The parallel-foot-line layout is the discriminating
negative: it shows the two-point column depends on non-parallel foot lines.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.grf_observability.contacts import TWO_POINT, contact_account
from scripts.grf_observability.fixture_selectors import (
    FIXTURE_LAYOUT,
    FIXTURE_SELECTORS,
    PARALLEL_LAYOUT,
    WRENCH_PER_FOOT,
    free_nullity,
    removed,
)

ARTICLE = (
    Path(__file__).resolve().parent.parent / "articles/grf-observability-and-loop-decoupling.qmd"
)
HEADER = re.compile(r"\| Selector \| Removed \(One Point per Foot\) \| Nullity Left of (\d+) \|")


def _fixture_table() -> tuple[tuple[int, int], dict[str, tuple[int, ...]]]:
    """Header nullities and ``selector -> (removed 1, left 1, removed 2, left 2)``."""
    lines = ARTICLE.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if HEADER.match(line))
    header = [cell.strip() for cell in lines[start].strip("|").split("|")]
    totals = tuple(int(cell.rsplit(" ", 1)[1]) for cell in (header[2], header[4]))
    rows: dict[str, tuple[int, ...]] = {}
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows[cells[0].strip("`")] = tuple(int(cell) for cell in cells[1:])
    return (totals[0], totals[1]), rows


def test_table_lists_exactly_the_modelled_selectors() -> None:
    _totals, rows = _fixture_table()
    assert tuple(rows) == FIXTURE_SELECTORS


def test_header_nullities_are_the_computed_free_nullities() -> None:
    totals, _rows = _fixture_table()
    assert totals == (free_nullity(1), free_nullity(2)) == (7, 12)


@pytest.mark.parametrize("selector", FIXTURE_SELECTORS)
def test_every_fixture_row_is_the_exact_rank(selector: str) -> None:
    _totals, rows = _fixture_table()
    one, left_one, two, left_two = rows[selector]
    assert (one, two) == (removed(selector, 1), removed(selector, 2))
    assert left_one == free_nullity(1) - one
    assert left_two == free_nullity(2) - two


def test_derived_per_foot_plate_count_is_computed_not_tabled() -> None:
    plate = removed(WRENCH_PER_FOOT, 2)
    assert plate == contact_account("3d", TWO_POINT).nullity == 4
    text = ARTICLE.read_text(encoding="utf-8")
    assert f"leaves a nullity of ${free_nullity(2)}-{plate}={free_nullity(2) - plate}$" in text
    assert WRENCH_PER_FOOT not in _fixture_table()[1]


def test_no_selector_reaches_below_the_grip_loop() -> None:
    for points in (1, 2):
        assert removed("all_point_forces", points) == free_nullity(points) - 6


def test_parallel_foot_lines_lose_the_normal_and_force_rows() -> None:
    assert removed("normal_load_per_foot", 2, PARALLEL_LAYOUT) == 0
    assert removed("force_per_foot", 2, PARALLEL_LAYOUT) == 2
    assert removed("normal_load_per_foot", 2, FIXTURE_LAYOUT) == 1
    assert removed("force_per_foot", 2, FIXTURE_LAYOUT) == 3


def test_one_point_feet_do_not_depend_on_the_second_offset() -> None:
    for selector in FIXTURE_SELECTORS:
        assert removed(selector, 1, PARALLEL_LAYOUT) == removed(selector, 1)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("bogus", 1), "selector"),
        (("net_wrench", 3), "points_per_foot"),
        (("net_wrench", True), "points_per_foot"),
        (("net_wrench", 2, "bogus"), "layout"),
    ],
)
def test_unknown_inputs_are_refused(args: tuple, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        removed(*args)
