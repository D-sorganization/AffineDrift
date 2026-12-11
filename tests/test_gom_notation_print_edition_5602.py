"""Print-edition parity for the #5602 per-chapter notation notes.

The Quarto (web) Volume 0 chapters 4-12 include the canonical notation notes
from ``_includes/gom_*_notation_note.qmd``.  The LaTeX (print) chapters did
not carry the equivalent paragraph, so print readers still met the historical
symbol collisions that the web edition resolves.  These checks pair each web
include with its print note so the two editions cannot drift apart again.

The print book has no Markdown path to link to, so it refers to the book's
Notation reference exactly as Chapters 1 and 2 already do.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
QUARTO = REPO_ROOT / "articles" / "The_Geometry_of_Motion" / "quarto"
PRINT = REPO_ROOT / "articles" / "The_Geometry_of_Motion" / "Volume_0" / "chapters"

ROTATION_INCLUDE = "gom_rotation_notation_note.qmd"
SPATIAL_INCLUDE = "gom_spatial_algebra_notation_note.qmd"

ROTATION_CHAPTERS = (
    "vol0_ch04_rotations_se3",
    "vol0_ch05_screw_axes",
    "vol0_ch06_exponential_coordinates",
)

SPATIAL_CHAPTERS = (
    "vol0_ch07_recursive_algorithms",
    "vol0_ch08_spatial_algebra",
    "vol0_ch09_product_of_exponentials",
    "vol0_ch10_articulated_body_algorithm",
    "vol0_ch11_lagrangian_mechanics",
    "vol0_ch12_machine_learning",
)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _print_path(stem: str) -> Path:
    """Map ``vol0_ch04_rotations_se3`` to the print file ``ch04_rotations_se3.tex``."""
    return PRINT / f"{stem.removeprefix('vol0_')}.tex"


def _note(text: str) -> str:
    assert "Notation Note." in text, "chapter has no Notation Note"
    return text[text.index("Notation Note.") :][:900]


@pytest.mark.parametrize("stem", ROTATION_CHAPTERS)
def test_rotation_web_include_is_paired_with_a_print_note(stem: str) -> None:
    assert ROTATION_INCLUDE in _read(QUARTO / f"{stem}.qmd")
    note = _note(_read(_print_path(stem)))
    # ``\boldsymbol{\phi}`` is written in math mode as ``$\boldsymbol{\phi}=\hat{n}\theta$``,
    # so the assertion stops at the macro rather than requiring a closing ``$``.
    for canonical in (
        r"$\hat{n}$",
        r"$\theta$",
        r"$\boldsymbol{\phi}",
        "R_{sb}",
        "SLERP fraction",
        "Euler roll angle",
        "integrated exponential coordinate",
    ):
        assert canonical in note
    assert "Notation reference" in note


@pytest.mark.parametrize("stem", SPATIAL_CHAPTERS)
def test_spatial_web_include_is_paired_with_a_print_note(stem: str) -> None:
    assert SPATIAL_INCLUDE in _read(QUARTO / f"{stem}.qmd")
    note = _note(_read(_print_path(stem)))
    for canonical in (
        r"\mathcal{V}",
        r"\mathcal{F}",
        r"\lambda(i)",
        "S_i",
        r"h(q,\dot q)",
        "J_c",
    ):
        assert canonical in note
    assert "Notation reference" in note


VOLUME_II_PRINT = REPO_ROOT / "articles" / "The_Geometry_of_Motion" / "Volume_II" / "chapters"

# Print twins of the Volume II passages already harmonised in volume2_content.qmd.
# Each row pairs the canonical strings the print file must carry with the
# lowercase input-map spellings the web edition no longer uses.
INPUT_MAP_PARITY = (
    (
        "ch01_throwing_away_the_target.tex",
        (r"\dot x=Ax+Gu", r"G=\begin{pmatrix}0\\0\\1\\0\end{pmatrix}", r"[G,AG,A^2G,A^3G]"),
        (r"\dot x=Ax+gu", r"[g,Ag,A^2g,A^3g]"),
    ),
    (
        "ch02_curves_in_state_space.tex",
        (r"[G_i,G_j]=DG_j\,G_i-DG_i\,G_j",),
        (r"[g_i,g_j]=Dg_j\,g_i-Dg_i\,g_j",),
    ),
    (
        "ch05_underactuation_and_passive_dyn.tex",
        (r"\dot x=\sum_i G_i(x)u_i", r"\dot x=f(x)+\sum_i G_i(x)u_i"),
        (r"\sum_i g_i(x)u_i",),
    ),
)


@pytest.mark.parametrize(
    ("relative", "canonical", "legacy"), INPUT_MAP_PARITY, ids=[row[0] for row in INPUT_MAP_PARITY]
)
def test_volume2_print_twin_uses_the_web_input_map_notation(
    relative: str, canonical: tuple[str, ...], legacy: tuple[str, ...]
) -> None:
    """Precondition: the web source already writes uppercase G.

    Postcondition: its print twin carries every canonical spelling and none of
    the lowercase input-map spellings, so the two editions cannot drift apart.
    """
    text = _read(VOLUME_II_PRINT / relative)
    for item in canonical:
        assert item in text
    for item in legacy:
        assert item not in text


VOLUME_II_INTRO = VOLUME_II_PRINT / "ch01_throwing_away_the_target.tex"


def test_volume2_print_intro_carries_the_control_affine_notation_note() -> None:
    """gom-e F5/F6: the web Volume II note has a print twin in the intro chapter.

    Precondition: ``gom_volume2_control_affine_notation_note.qmd`` is included
    from ``volume2.qmd``. Postcondition: the print intro declares the same
    input-column, diffusion and bias symbols, so neither edition hides a reuse.
    """
    note = _note(_read(VOLUME_II_INTRO))
    for canonical in (
        r"G_j=G(x)e_j",
        r"\sigma_j",
        r"h_{\mathrm{dyn}}",
        "b_y",
        r"g(q)",
        r"h(q,v)=c(q,v)+g(q)",
        "Christoffel",
    ):
        assert canonical in note
    assert "Notation reference" in note
