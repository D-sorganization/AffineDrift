"""The GRF article states what its cited code computes (Epic #5968).

Each test recomputes a number or reads a behaviour from the shipped code and
holds one sentence of ``articles/grf-observability-and-loop-decoupling.qmd`` to
it: the leg-joint threshold, the ``F_z`` threshold, the contact gates that
exist, and the command that regenerates the evidence.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.lower_loop import lower_loop_account
from src.affinedrift.grf.cop_bounds import VerticalGRFPositivityError, compute_cop
from src.affinedrift.grf.free_moment import check_free_moment

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLE = REPO_ROOT / "articles" / "grf-observability-and-loop-decoupling.qmd"
GATE_DIR = REPO_ROOT / "src" / "affinedrift" / "grf"
COP_ANCHOR = "{#sec-grf-cop-bounds}"
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six")
MIN_FZ_N = 1e-6


@pytest.fixture(scope="module")
def body() -> str:
    """Article source text."""
    return ARTICLE.read_text(encoding="utf-8")


def _section(body: str, anchor: str) -> str:
    start = body.index(anchor)
    end = body.find("\n#", start + len(anchor))
    return body[start : end if end != -1 else len(body)]


def _joints_for_full_family(frame: str) -> int:
    """Fewest joints per leg at which the whole foot family loads a joint."""
    for joints in range(len(NUMBER_WORDS)):
        row = lower_loop_account(frame, joints)
        if row.torque_nullity == row.rank_base:
            return joints
    raise AssertionError(f"no joint count resolves the full family in {frame}")


def test_leg_joint_threshold_matches_the_exact_model(body: str) -> None:
    spatial = NUMBER_WORDS[_joints_for_full_family("3d")]
    planar = NUMBER_WORDS[_joints_for_full_family("planar")]
    assert f"{spatial} or more joints per leg in 3D" in body
    assert f"{planar} or more in the plane" in body
    assert "six or more joints per leg" not in body


def test_fz_threshold_wording_matches_compute_cop(body: str) -> None:
    at_threshold = np.array([0.0, 0.0, MIN_FZ_N, 0.0, 0.0, 0.0])
    assert compute_cop(at_threshold, min_fz_n=MIN_FZ_N).shape == (2,)
    with pytest.raises(VerticalGRFPositivityError):
        compute_cop(0.5 * at_threshold, min_fz_n=MIN_FZ_N)
    section = _section(body, COP_ANCHOR)
    assert "at or below threshold" not in section
    assert "exactly at the threshold passes" in section
    assert "at or below" not in (VerticalGRFPositivityError.__doc__ or "")


def test_article_names_every_shipped_contact_gate(body: str) -> None:
    gates = sorted(p.name for p in GATE_DIR.glob("*.py") if p.name != "__init__.py")
    assert gates, "no contact gate modules found"
    missing = [name for name in gates if f"`{name}`" not in body and f"/{name}`" not in body]
    assert not missing, f"{ARTICLE.name} must name every module in src/affinedrift/grf: {missing}"


def test_article_says_all_four_foot_inequalities_have_gates(body: str) -> None:
    section = _section(body, COP_ANCHOR)
    assert "All four foot inequalities above have executable gates" in section
    assert "has no gate" not in section
    assert "`check_free_moment`" in section
    assert "necessary, not sufficient" in section


def test_free_moment_worked_number_matches_the_gate(body: str) -> None:
    patch = [[-0.13, -0.05], [0.13, -0.05], [0.13, 0.05], [-0.13, 0.05]]
    radius = check_free_moment([0.0, 0.0, 700.0, 0.0, 0.0, 0.0], patch, 0.6).effective_radius_m
    assert f"the half-diagonal, {radius:.3f} m" in _section(body, COP_ANCHOR)


def test_evidence_ledger_states_the_regeneration_command(body: str) -> None:
    ledger = body[body.index("On evidence") :]
    assert "`python3 -m scripts.grf_observability`" in ledger
    assert (REPO_ROOT / "scripts" / "grf_observability" / "__main__.py").is_file()
