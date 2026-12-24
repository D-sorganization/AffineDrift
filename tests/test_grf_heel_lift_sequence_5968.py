"""Exact rank account of the trail heel lift, one contact model per foot (Epic #5968).

The lead foot keeps a full wrench while the trail foot passes from a full
wrench to two contact points (heel lift), one contact point (toe) and no
contact. This is a mixed configuration, so the symmetric rows of
@tbl-grf-foot-models do not describe it; the article's @tbl-grf-heel-lift does.
The float64 contact-phase gate is the independent oracle for the 3D sequence.
"""

from __future__ import annotations

import numpy as np
import pytest

from scripts.grf_observability.constants import FRAME_3D, FRAME_PLANAR, FRAMES
from scripts.grf_observability.contact_phase_transition_gate import (
    evaluate_contact_phase,
    transport_block,
    verify_contact_phase_progression,
)
from scripts.grf_observability.contacts import (
    CONTACT_MODELS,
    FULL_WRENCH,
    HEEL_LIFT_PROGRESSION,
    LIFTED,
    ONE_POINT,
    TWO_POINT,
    contact_account,
    contact_basis,
    contact_table,
    heel_lift_sequence,
)
from scripts.grf_observability.frames import foot_point
from tests.test_grf_observability_cross_links import ARTICLE, _row

# frame -> (trail model, lead components, trail components, balance rank, nullity) per phase.
_EXPECTED = {
    FRAME_3D: (
        (FULL_WRENCH, 6, 6, 6, 6),
        (TWO_POINT, 6, 5, 6, 5),
        (ONE_POINT, 6, 3, 6, 3),
        (LIFTED, 6, 0, 6, 0),
    ),
    FRAME_PLANAR: (
        (FULL_WRENCH, 3, 3, 3, 3),
        (TWO_POINT, 3, 3, 3, 3),
        (ONE_POINT, 3, 2, 3, 2),
        (LIFTED, 3, 0, 3, 0),
    ),
}
# The symmetric rows that existed before per-foot models, unchanged.
_SYMMETRIC = (
    ("3d", "full_wrench", 6, 6, 6, 6),
    ("3d", "two_point", 5, 5, 6, 4),
    ("3d", "one_point", 3, 3, 5, 1),
    ("planar", "full_wrench", 3, 3, 3, 3),
    ("planar", "two_point", 3, 3, 3, 3),
    ("planar", "one_point", 2, 2, 3, 1),
)
# Article @tbl-grf-heel-lift row label -> trail-foot model, in table order.
HEEL_LIFT_ROWS = {
    "Full wrench, both heels down": FULL_WRENCH,
    "Two contact points, trail heel lifted": TWO_POINT,
    "One contact point, trail toe only": ONE_POINT,
    "No contact, trail foot lifted": LIFTED,
}
_TABLE_ID = "{#tbl-grf-heel-lift}"
_GATE_SCRIPT = "scripts/grf_observability/contact_phase_transition_gate.py"


def _summary(frame: str) -> tuple[tuple[str, int, int, int, int], ...]:
    return tuple(
        (row.trail_model, row.lead_components, row.trail_components, row.balance_rank, row.nullity)
        for row in heel_lift_sequence(frame)
    )


def _gate_block(model: str, foot: str) -> np.ndarray:
    """The exact foot-centre basis in float64, transported by the gate's own map."""
    basis = np.array(contact_basis(FRAME_3D, model).tolist(), dtype=np.float64).reshape(6, -1)
    centre = tuple(float(value) for value in foot_point(foot))
    return transport_block(basis, centre) if basis.shape[1] else np.zeros((6, 0))


@pytest.mark.parametrize("frame", FRAMES)
def test_heel_lift_sequence_pins_the_exact_rows(frame: str) -> None:
    assert _summary(frame) == _EXPECTED[frame]
    assert tuple(row.trail_model for row in heel_lift_sequence(frame)) == HEEL_LIFT_PROGRESSION
    assert all(row.model == FULL_WRENCH for row in heel_lift_sequence(frame))


def test_symmetric_contact_table_rows_are_unchanged() -> None:
    rows = tuple(
        (r.frame, r.model, r.lead_components, r.trail_components, r.balance_rank, r.nullity)
        for r in contact_table()
    )
    assert rows == _SYMMETRIC
    assert all(row.trail_model == row.model for row in contact_table())


@pytest.mark.parametrize("model", CONTACT_MODELS)
def test_explicit_same_trail_model_equals_the_symmetric_row(model: str) -> None:
    assert contact_account(FRAME_3D, model, model) == contact_account(FRAME_3D, model)


def test_exact_3d_sequence_agrees_with_the_float64_gate() -> None:
    reports = [
        evaluate_contact_phase(model, _gate_block(FULL_WRENCH, "lead"), _gate_block(model, "trail"))
        for model in HEEL_LIFT_PROGRESSION
    ]
    exact = heel_lift_sequence(FRAME_3D)
    for report, row in zip(reports, exact, strict=True):
        assert (report.lead_components, report.trail_components) == (
            row.lead_components,
            row.trail_components,
        )
        assert (report.balance_rank, report.nullity) == (row.balance_rank, row.nullity)
    nullities = tuple(row.nullity for row in exact)
    progression = verify_contact_phase_progression(reports, expected_nullities=nullities)
    assert progression.monotonic_nonincreasing is True
    assert nullities == (6, 5, 3, 0)


def test_symmetric_two_point_row_is_not_a_heel_lift_phase() -> None:
    """The epic's 6 -> 4 -> 3 -> 0 reads the symmetric row; only the trail foot changes."""
    assert contact_account(FRAME_3D, TWO_POINT).nullity == 4
    nullities = [row.nullity for row in heel_lift_sequence(FRAME_3D)]
    assert 4 not in nullities
    assert nullities != [6, 4, 3, 0]


def test_lifted_foot_transmits_nothing() -> None:
    for frame in FRAMES:
        assert contact_basis(frame, LIFTED).shape[1] == 0


@pytest.mark.parametrize(
    "call",
    [
        lambda: heel_lift_sequence("bogus"),
        lambda: contact_account("bogus", FULL_WRENCH, LIFTED),
        lambda: contact_account(FRAME_3D, FULL_WRENCH, "bogus"),
        lambda: contact_account(FRAME_3D, "bogus", LIFTED),
        lambda: contact_account(FRAME_3D, FULL_WRENCH, True),
        lambda: contact_account(FRAME_3D, True),
        lambda: contact_account(FRAME_3D, None),
        lambda: contact_basis(FRAME_3D, None),
        lambda: contact_account(FRAME_3D, LIFTED),
        lambda: contact_account(FRAME_3D, LIFTED, LIFTED),
    ],
)
def test_bad_frame_or_model_is_refused(call: object) -> None:
    with pytest.raises(ValueError):
        call()  # type: ignore[operator]


@pytest.fixture(scope="module")
def article() -> str:
    return ARTICLE.read_text(encoding="utf-8")


@pytest.mark.parametrize("label", tuple(HEEL_LIFT_ROWS))
def test_article_heel_lift_rows_match_the_module(article: str, label: str) -> None:
    rows = {row.trail_model: row for row in heel_lift_sequence(FRAME_3D)}
    row = rows[HEEL_LIFT_ROWS[label]]
    cells = _row(article, label)
    assert int(cells[1]) == row.lead_components + row.trail_components
    assert int(cells[2]) == row.balance_rank
    assert int(cells[3]) == row.nullity


def test_article_heel_lift_table_has_one_row_per_phase_in_order(article: str) -> None:
    block = article[: article.index(_TABLE_ID)]
    block = block[block.rindex("| Trail-Foot Contact |") :]
    rows = [line for line in block.splitlines()[2:] if line.startswith("|")]
    labels = [line.strip("|").split("|")[0].strip() for line in rows]
    assert labels == list(HEEL_LIFT_ROWS)
    assert list(HEEL_LIFT_ROWS.values()) == list(HEEL_LIFT_PROGRESSION)


def test_article_points_the_heel_lift_at_the_new_table_and_the_gate(article: str) -> None:
    section = article[article.index("{#sec-verification}") :]
    heel = next(line for line in section.splitlines() if "steps through 6, 5 and 3" in line)
    assert "@tbl-grf-heel-lift" in heel
    assert "reaches 0 only if the trail foot leaves the ground" in heel
    assert "two-point row of @tbl-grf-foot-models does not apply" in heel
    assert "only the trail foot changes" in heel
    assert "the same steps give 3, 3, 2 and 0" in section
    assert f"`{_GATE_SCRIPT}`" in article
