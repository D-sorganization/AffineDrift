"""Discrete-contraction symbols in Chapter 4 stay distinct (#5602, gom-c F13).

The CCM multiplier keeps ``\\rho(x)`` and the linear state-transition matrix
keeps ``\\Phi(t,s)``. The discrete certificate must not reuse either letter:
its map is ``\\psi_k`` and its factor in ``(0, 1)`` is ``\\varrho``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"
EDITIONS = [
    GOM / "quarto" / "ch04_contraction.qmd",
    GOM / "Volume_I" / "chapters" / "ch04_contraction.tex",
]


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _discrete_section(text: str) -> str:
    start = text.index("Discrete-Time Contraction")
    end = text.index("Numerical Example: Van der Pol Oscillator", start)
    return text[start:end]


@pytest.mark.parametrize("path", EDITIONS, ids=lambda p: p.suffix)
def test_discrete_section_uses_psi_k_and_varrho(path: Path) -> None:
    section = _discrete_section(_read(path))
    assert r"x_{k+1}=\psi_k(x_k),\qquad J_k=D_x\psi_k" in section
    assert r"J_k(x)^TM_{k+1}(\psi_k(x))J_k(x)\preceq\varrho^2M_k(x),\qquad0<\varrho<1" in section
    assert r"\leq\varrho^k d_{M_0}" in section
    assert r"c_{k+1}(s)=\psi_k(c_k(s))" in section
    assert r"shrinks by at least $\varrho$" in section
    assert r"-\log\varrho/\Delta t" in section
    assert r"(1-\varrho^2)P" in section
    for legacy in (r"\Phi_k", r"0<\rho<1", r"\rho^2M_k", r"\rho^k", r"\log\rho", r"(1-\rho^2)"):
        assert legacy not in section


@pytest.mark.parametrize("path", EDITIONS, ids=lambda p: p.suffix)
def test_discrete_section_is_free_of_phi(path: Path) -> None:
    """``\\Phi`` is reserved for the state-transition matrix, so the discrete
    certificate must not use it for its map even without a step index."""
    section = _discrete_section(_read(path))
    assert r"\Phi" not in section
    assert r"\psi(x)=\tfrac12\tanh x" in section


@pytest.mark.parametrize("path", EDITIONS, ids=lambda p: p.suffix)
def test_note_separates_discrete_symbols_from_ccm_and_transition(path: Path) -> None:
    text = _read(path)
    assert r"$\varrho$ is the discrete contraction factor" in text
    assert r"$\psi_k$ denotes the nonlinear discrete map" in text
    assert r"whereas $\Phi(t,s)$ denotes the linear state-transition matrix" in text
    assert r"$\rho(x)$ is the CCM multiplier" in text
    assert r"0<\rho<1$ in the discrete certificate" not in text
    assert r"$\Phi_k$ denotes" not in text
