"""Regression checks for Ch. 21 and Ch. 32 gravitational-acceleration notation (Refs #5597).

``NOTATION.md`` reserves bare ``g`` for the gravity generalized-force vector
``g(q)`` and requires ``g_0`` for the scalar gravitational acceleration
magnitude. The spine chapter (body-weight scale, pendulum gravity moment) and
the putting chapter (slip, rolling, break and pendulum stroke) still wrote the
scalar as bare ``g``, so the notation gate carried all four files (web and
print) in its baseline. This module pins the harmonised form and the
tightened baseline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
BASELINE = ROOT / "config" / "notation-baseline.json"
# Scalar gravitational acceleration as both chapters print it.
GRAVITY_M_S2 = 9.81
G0_LITERAL = f"g_0={GRAVITY_M_S2}"

CH21 = (
    POG / "quarto" / "ch21_spine_modeling.qmd",
    POG / "chapters" / "ch21_spine_modeling.tex",
)
CH32 = (
    POG / "quarto" / "ch32_putting.qmd",
    POG / "chapters" / "ch32_putting.tex",
)

SCALAR_GRAVITY = re.compile(r"(?<![A-Za-z_\\])g\s*=\s*9\.81")
CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
MATH_SPAN = re.compile(
    r"\$\$.*?\$\$|\$[^$]*\$|\\\[.*?\\\]|\\begin\{(equation|align|gather)\*?\}.*?\\end\{\1\*?\}",
    re.DOTALL,
)
# Bare scalar ``g``: not part of a word or macro, not a subscript, not ``g_0``/``g(q)``.
# A brace alone does not make ``g`` a subscript: ``\frac{g...}`` and ``\sqrt{g/L}``
# are scalar uses, so only ``_{`` is excluded.
BARE_G = re.compile(r"(?<![A-Za-z\\_])(?<!_\{)g(?![A-Za-z_(])")
# Scalar ``g`` glued to a mass or coefficient (``mg``, ``m_bg``, ``m_agd``, ``\mu_k g``,
# ``c_rg``); a following letter such as the ``d`` of ``m_agd`` does not clear it.
GLUED_G = re.compile(r"(?:m_a|m_b|\\mu_k|c_r|(?<![A-Za-z\\])m)\s*g(?!_0|\()")


def _math_spans(path: Path) -> list[str]:
    """Return every inline and display math span outside code fences.

    Precondition: ``path`` is an existing chapter source file.
    """
    if not path.is_file():
        raise FileNotFoundError(f"chapter source missing: {path}")
    text = CODE_FENCE.sub("", path.read_text(encoding="utf-8"))
    return [match.group(0) for match in MATH_SPAN.finditer(text)]


@pytest.mark.parametrize("path", CH21 + CH32, ids=lambda p: p.name)
def test_no_bare_scalar_gravity_in_math(path: Path) -> None:
    """Neither chapter uses g(q), so every bare g in its math is the scalar."""
    offenders = [span for span in _math_spans(path) if BARE_G.search(span) or GLUED_G.search(span)]
    assert offenders == []
    assert SCALAR_GRAVITY.search(path.read_text(encoding="utf-8")) is None


@pytest.mark.parametrize("path", CH21, ids=lambda p: p.name)
def test_ch21_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """Body-weight scale and the pendulum gravity moment use g_0."""
    text = path.read_text(encoding="utf-8")
    for expression in (
        G0_LITERAL + r"\,\mathrm{m/s^2}",
        r"V_g=-mg_0\ell\cos\theta",
        r"\tau_g=-mg_0\ell\sin\theta",
    ):
        assert expression in text, expression
    assert text.count(G0_LITERAL) == 2


@pytest.mark.parametrize("path", CH32, ids=lambda p: p.name)
def test_ch32_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """Slip, rolling, break and pendulum-stroke formulas use g_0."""
    text = path.read_text(encoding="utf-8")
    for expression in (
        r"-\mu_k g_0\,\operatorname{sgn}(s)",
        r"\frac{\mu_k g_0}{\kappa R}",
        r"(1+\kappa)\mu_k g_0}",
        r"\frac12\mu_k g_0\,\operatorname{sgn}(s_0)",
        r"\frac{c_rg_0}{1+\kappa}",
        r"(5/7)g_0\sin\alpha",
        r"y\simeq g_0\sin\alpha",
        r"\sqrt{L_{\mathrm{eff}}/g_0}",
        r"\frac{2g_0}{L_{\mathrm{eff}}}",
        G0_LITERAL,
        r"\dot E=-\mu_km_bg_0|s|",
        r"N=m_bg_0\cos\alpha",
        r"\frac{g_0\sin\alpha}{1+\kappa}",
        r"\frac{g_0\sin\alpha}{2(1+\kappa)}",
        r"\frac{a_0}{g_0}",
        r"m_ag_0d\sin\theta",
        r"\sqrt{g_0/L_{\mathrm{eff}}}",
    ):
        assert expression in text, expression


def test_notation_baseline_no_longer_permits_scalar_g_in_ch21_ch32() -> None:
    """Fixing the chapters must tighten the gate, not leave stale permits."""
    entries = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        entry
        for entry in entries
        for path in CH21 + CH32
        if entry.startswith(f"{path.relative_to(ROOT).as_posix()}::")
    ]
    assert stale == []
