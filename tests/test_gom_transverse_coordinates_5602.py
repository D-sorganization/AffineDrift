"""Transverse-coordinate shape check for #5602 (gom-e F4).

The reduced transverse coordinate is ``z = E^T delta x`` with
``E in R^{n x (n-1)}``, so ``z`` lies in ``R^{n-1}``. The ``n x n``
projector ``P = E E^T`` maps back into ``R^n`` and is not ``z`` itself.
No maintained source may state the legacy ``z = P(t) delta x`` form.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

LEGACY_FORMS = (
    r"$z = P(t)\delta x \in \mathbb{R}^{n-1}$",
    r"$\dot{z} = (\dot{P}(t) + P(t)A(t))\delta x + P(t)B(t)\delta u$",
)

MAINTAINED_SOURCES = (
    REPO_ROOT / "NOTATION.md",
    REPO_ROOT / "books" / "control-is-motion.qmd",
    REPO_ROOT / "docs" / "development" / "DEVELOPMENT_LOG.md",
    REPO_ROOT / "docs" / "development" / "HANDOFF.md",
)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def test_landing_page_defines_z_with_rectangular_frame() -> None:
    text = _read(REPO_ROOT / "books" / "control-is-motion.qmd")
    assert r"$E(t)\in\mathbb{R}^{n\times(n-1)}$" in text
    assert r"with $z = E(t)^T\delta x$" in text
    assert r"$P(t)=E(t)E(t)^T$ is the accompanying $n\times n$ projector, not $z$ itself" in text
    assert (
        r"\dot{z} = \left(\dot{E}(t)^T + E(t)^T A(t)\right) \delta x + E(t)^T B(t) \delta u" in text
    )


def test_notation_md_defines_reduced_transverse_coordinates() -> None:
    text = _read(REPO_ROOT / "NOTATION.md")
    section = text[text.index("### Volume II: Transverse Coordinates") :][:900]
    assert r"$E(\tau)\in\mathbb{R}^{n\times(n-1)}$" in section
    assert r"$z=E(\tau)^T\delta x\in\mathbb{R}^{n-1}$" in section
    assert r"$P\delta x\in\mathbb{R}^n$ is not" in section


def test_no_maintained_source_uses_legacy_projector_form() -> None:
    for path in MAINTAINED_SOURCES:
        text = _read(path)
        for legacy in LEGACY_FORMS:
            assert legacy not in text, f"{legacy} still stated in {path.name}"
