"""ch30b names where UpstreamDrift computes the constrained IAA operator (#5601 pog-d).

ch30b derives the constrained induced-acceleration operator
``H_M = M^-1 - M^-1 J_c^T K_c^-1 J_c M^-1`` and the curvature baseline
``a_c = M^-1 J_c^T K_c^-1 b``. UpstreamDrift implements the same operator as
``kkt_projector`` and the closure-consistent solve as
``constrained_acceleration`` in ``src/shared/python/loop_nullspace/
constrained_dynamics.py``. These tests require the chapter, its bridge include
and the shared induced-acceleration contract to say so with a pinned link, and
check that the chapter's sign convention matches the module's.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.tools import upstream_implementation_bridge as bridge

REPO_ROOT = Path(__file__).resolve().parents[1]
LEDGER = REPO_ROOT / "data/companion/upstream_implementation_links.json"
CHAPTER = REPO_ROOT / "articles/The_Physics_of_Golf/quarto/ch30b_induced_acceleration.qmd"
BRIDGE_INCLUDE = REPO_ROOT / "articles/_includes/upstream-implementation/pog-ch30b.qmd"
CONTRACT_INCLUDE = REPO_ROOT / "_includes/induced-acceleration-attribution-contract.qmd"
MODULE = "src/shared/python/loop_nullspace/constrained_dynamics.py"
ENTRY_POINTS = ("kkt_projector", "constrained_acceleration")
NOTE = "In UpstreamDrift"


def _entry() -> dict[str, object]:
    document = bridge.load_ledger(LEDGER)
    return {entry["id"]: entry for entry in document["bridges"]}["pog-ch30b-iaa"]


def _pinned_module_links(text: str) -> set[str]:
    return {commit for commit, path in bridge._blob_links(text) if path == MODULE}


@pytest.mark.unit
def test_ledger_bridges_ch30b_to_constrained_dynamics_module() -> None:
    entry = _entry()
    assert MODULE in entry["paths"]
    assert bridge.verify_bridge(entry, REPO_ROOT) == []


@pytest.mark.unit
@pytest.mark.parametrize("path", (CHAPTER, BRIDGE_INCLUDE, CONTRACT_INCLUDE), ids=lambda p: p.name)
def test_note_names_module_and_entry_points_at_the_ledger_pin(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert NOTE in text, f"{path.name}: no '{NOTE}' note"
    for name in ENTRY_POINTS:
        assert f"`{name}`" in text, f"{path.name}: entry point {name} not named"
    assert _pinned_module_links(text) == {
        _entry()["commit"]
    }, f"{path.name}: needs one pinned blob link to {MODULE} at the ledger commit"


@pytest.mark.unit
def test_chapter_operator_matches_the_module_sign_convention() -> None:
    """ch30b's ``H_M`` and ``a_c`` with ``b = -Jdot v`` equal the module's forms.

    The module writes ``P_c = M^-1 (I - J^T Lambda_c J M^-1)`` and the
    baseline ``-M^-1 J^T Lambda_c Jdot_v`` with reactions entering as
    ``+J^T lambda``; the chapter writes ``H_M`` and ``a_c = M^-1 J^T K_c^-1 b``.
    """
    rng = np.random.default_rng(5601)
    root = rng.normal(size=(5, 5))
    mass = root @ root.T + 5.0 * np.eye(5)
    jac = rng.normal(size=(2, 5))
    jdot_v = rng.normal(size=2)
    load = rng.normal(size=5)

    minv = np.linalg.inv(mass)
    k_c = jac @ minv @ jac.T
    h_m = minv - minv @ jac.T @ np.linalg.solve(k_c, jac @ minv)
    a_c = minv @ jac.T @ np.linalg.solve(k_c, -jdot_v)
    p_c = minv @ (np.eye(5) - jac.T @ np.linalg.pinv(k_c) @ jac @ minv)
    baseline = -minv @ jac.T @ np.linalg.pinv(k_c) @ jdot_v

    np.testing.assert_allclose(h_m, p_c, atol=1e-12)
    np.testing.assert_allclose(a_c, baseline, atol=1e-12)
    np.testing.assert_allclose(jac @ (h_m @ load), 0.0, atol=1e-12)
    np.testing.assert_allclose(jac @ (h_m @ load + a_c), -jdot_v, atol=1e-12)
