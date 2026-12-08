"""GMB01: the printed fixed-base ABA gravity sign must match the solver."""

from __future__ import annotations

from pathlib import Path

CHAPTER = (
    Path(__file__).resolve().parents[1]
    / "articles"
    / "The_Geometry_of_Motion"
    / "quarto"
    / "vol0_ch10_articulated_body_algorithm.qmd"
)

_REQUIRED = (
    r"a_0=-\mathbf{g}_{\mathrm{phys}}",
    r"a^{\mathrm{phys}}=a+\mathbf{g}_{\mathrm{phys}}",
    r"a_0^{\mathrm{phys}}=a_0+\mathbf{g}_{\mathrm{phys}}",
    "DynamicsLoads.gravity",
    "for a fixed root and a floating root",
)
_FORBIDDEN = (
    r"Set the algorithmic root acceleration to $a_0=\mathbf{g}$",
    "not passed through this recovery formula",
    "does not use this recovery",
    r"do not add $\mathbf{g}$ again",
    r"a_0^{\mathrm{phys}}=a_0+(0,-g)",
)


def assert_fixed_base_gravity_contract(text: str) -> None:
    """Fail when fixed-base gravity is reversed or physical recovery is skipped."""
    missing = [phrase for phrase in _REQUIRED if phrase not in text]
    present = [phrase for phrase in _FORBIDDEN if phrase in text]
    assert not missing, missing
    assert not present, present


def test_printed_fixed_base_acceleration_opposes_physical_gravity() -> None:
    assert_fixed_base_gravity_contract(CHAPTER.read_text(encoding="utf-8"))
