"""Regression tests for the Physics of Golf glossary definitions."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

ROOT = Path(__file__).resolve().parents[1]
GLOSSARY_QMD = ROOT / "articles" / "The_Physics_of_Golf" / "quarto" / "glossary.qmd"
GLOSSARY_TEX = ROOT / "articles" / "The_Physics_of_Golf" / "chapters" / "glossary.tex"
ZERO_TORQUE_CHAPTER = (
    ROOT / "articles" / "The_Physics_of_Golf" / "quarto" / "ch06_zero_torque_counterfactual.qmd"
)
ZERO_TORQUE_CHAPTER_TEX = (
    ROOT / "articles" / "The_Physics_of_Golf" / "chapters" / "ch06_zero_torque_counterfactual.tex"
)
VELOCITY_RESET_NOT_ABBREVIATED_AS_ZVCF = (
    "Do not abbreviate either velocity-reset diagnostic as ZVCF"
)


def test_glossary_uses_canonical_capacity_based_dcr() -> None:
    """DCR must compare drift with bounded control in a declared common space."""
    glossary_text = GLOSSARY_QMD.read_text(encoding="utf-8")
    assert "same acceleration or task-projected space" in glossary_text
    assert "weighting matrix" in glossary_text
    assert "admissible control set" in glossary_text
    assert "regularizer" in glossary_text
    assert "passive to active torques" not in glossary_text
    assert "drift / (drift + control)" in glossary_text
    assert "ranging from 0 (pure control) to 1 (pure drift)" in glossary_text


def test_committed_glossary_matches_canonical_usage() -> None:
    """The LaTeX glossary and chapter must use the capacity-based definition."""
    glossary_text = GLOSSARY_TEX.read_text(encoding="utf-8")
    chapter_text = ZERO_TORQUE_CHAPTER.read_text(encoding="utf-8")

    assert "same acceleration or task-projected space" in glossary_text
    assert "admissible control set" in glossary_text
    assert "drift / (drift + control)" in glossary_text
    assert "admissible input set" in chapter_text
    assert r"\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2" in chapter_text
    assert "ratio of passive to active torques" not in chapter_text


def test_counterfactuals_do_not_claim_zero_control_means_zero_muscle() -> None:
    """The chapter must not infer physiology from a declared control channel."""
    chapter_text = ZERO_TORQUE_CHAPTER.read_text(encoding="utf-8")
    forbidden = (
        "all muscle torques are set to zero",
        "muscles produce no torque whatsoever",
        "every muscle in your body freezes",
        "No muscles. Physics takes over.",
    )
    for phrase in forbidden:
        assert phrase not in chapter_text
    assert "does not automatically reset activation" in chapter_text
    assert "Zero generalized torque can coexist with substantial antagonistic muscle forces" in (
        chapter_text
    )


def test_zvcf_is_an_instantaneous_zero_control_acceleration() -> None:
    """ZVCF keeps its control-operand formula, and neither velocity-reset diagnostic is ZVCF."""
    chapter_text = ZERO_TORQUE_CHAPTER.read_text(encoding="utf-8")
    chapter_tex = ZERO_TORQUE_CHAPTER_TEX.read_text(encoding="utf-8")
    assert "instantaneous Zero-Velocity Counterfactual (ZVCF)" in chapter_text
    assert "control operand" in chapter_text
    assert r"a_{\mathrm{ZVCF}}(q,z,p;\tau)=M(q)^{-1}B(q)\tau" in chapter_text
    assert VELOCITY_RESET_NOT_ABBREVIATED_AS_ZVCF in chapter_text
    assert VELOCITY_RESET_NOT_ABBREVIATED_AS_ZVCF in chapter_tex
    assert "first check that the reset is feasible" in chapter_text
    assert "then release" not in chapter_text


def test_ecrb_anatomical_expansion_and_grf_units() -> None:
    """Verify ECRB is expanded as brevis and ground reaction forces use consistent SI units."""
    ch17_qmd = (
        ROOT / "articles" / "The_Physics_of_Golf" / "quarto" / "ch17_muscle_force_generation.qmd"
    )
    ch07_qmd = ROOT / "articles" / "The_Physics_of_Golf" / "quarto" / "ch07_constraint_forces.qmd"

    assert "extensor carpi radialis brevis (ECRB)" in ch17_qmd.read_text(encoding="utf-8")
    assert "extensor carpi radialis longus (ECRB)" not in ch17_qmd.read_text(encoding="utf-8")
    constraint_text = ch07_qmd.read_text(encoding="utf-8")
    assert "Ground reaction forces are measured in newtons" in constraint_text
    assert "944.8" in constraint_text
    assert "not a typical golfer value" in constraint_text
    assert "ground reaction forces ($1300$--$1800$ N)" not in constraint_text
