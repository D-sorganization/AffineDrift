"""Engine-protocol disambiguation for UpstreamDrift counterfactual method names (#5626 G1)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "pages" / "upstreamdrift-engine-protocol.qmd"
# Recorded JaxSim free-fall component on the protocol page, in m/s^2.
GRAVITY_M_S2 = 9.81
COUNTERFACTUAL_SECTION = "## PhysicsEngine Counterfactual Names Versus AffineDrift Notation"


def counterfactual_section() -> str:
    """Return the body of the counterfactual-naming section, up to the next H2."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert COUNTERFACTUAL_SECTION in text, "counterfactual-naming section was removed"
    return text.split(COUNTERFACTUAL_SECTION, 1)[1].split("\n## ", 1)[0]


@pytest.mark.content_lint
def test_engine_protocol_disambiguates_compute_zvcf_from_site_zvcf() -> None:
    """Readers must not equate PhysicsEngine.compute_zvcf with AffineDrift ZVCF."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert "## PhysicsEngine Counterfactual Names Versus AffineDrift Notation" in text
    assert "compute_control_acceleration" in text
    assert "simulation_backends" in text and "ztcf_zvcf" in text
    assert "zero-velocity baseline" in text.lower()
    assert "must not be called ZVCF on this site" in text or "do not call ZVCF" in text


@pytest.mark.parametrize("torque", [[0.0, 0.0], [0.0, 3.0]])
def test_active_constraint_need_not_change_every_control_increment(torque: list[float]) -> None:
    """An active holonomic constraint preserves constraint-tangent inputs."""
    mass = np.diag([2.0, 3.0])
    jacobian = np.array([[1.0, 0.0]])
    free = np.linalg.solve(mass, torque)
    weighted = np.linalg.solve(mass, jacobian.T)
    constrained = free - weighted @ np.linalg.solve(jacobian @ weighted, jacobian @ free)
    np.testing.assert_allclose(constrained, free)
    text = " ".join(PROTOCOL.read_text(encoding="utf-8").split())
    assert "does not force a difference for every input" in text


def test_protocol_keeps_unconstrained_control_and_full_baselines_distinct() -> None:
    """Passive forces and legacy forward baselines must not be erased in prose."""
    text = " ".join(PROTOCOL.read_text(encoding="utf-8").split())
    assert "passive forces absent from `h`" in text
    assert "only when its drift equals `-M^-1 h`" in text
    assert "not necessarily gravity-only" in text


@pytest.mark.content_lint
def test_protocol_cross_checks_upstreamdrift_selection_guides() -> None:
    """#5620 criterion 4: upstream's own guides are reconciled, not waved away as unverified."""
    text = " ".join(PROTOCOL.read_text(encoding="utf-8").split())
    assert "were not re-verified line by line" not in text
    assert "### Where UpstreamDrift's Own Guides Disagree" in text
    assert "engine_capability_matrix.json" in text
    assert "advertises Simscape" in text


@pytest.mark.content_lint
def test_protocol_states_that_shared_p3_tolerances_agree() -> None:
    """The doc-side and code-side tolerance lists must be reconciled metric by metric."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert "Only the code's ten keys are enforced" in text


@pytest.mark.content_lint
def test_protocol_keeps_pinned_jaxsim_drift_method() -> None:
    """Pinned JaxSim drift is cited, and the free-body example is a recorded run.

    UpstreamDrift ca9d8887 implements ``compute_drift_acceleration`` at
    ``jaxsim_backend.py`` L390-L395. Criterion 1 needs that call executed.
    """
    text = " ".join(PROTOCOL.read_text(encoding="utf-8").split())
    denied = "but Simscape and JaxSim implements `compute_drift_acceleration`"
    cited = (
        "every engine but Simscape implements `compute_drift_acceleration` "
        "([MuJoCo][mj-drift], [Drake][drake-drift], [Pinocchio][pin-drift], "
        "[OpenSim][os-drift], [MyoSuite][myo-drift], [JaxSim][jax-dyn])"
    )
    assert denied not in text
    assert cited in text
    assert "has no recorded run at this pin" not in text
    assert "### JaxSim Free Body (Run)" in text
    assert "jaxsim==0.9.0" in text
    assert f"-{GRAVITY_M_S2}" in text


@pytest.mark.content_lint
def test_counterfactual_table_uses_adr_0062_versioned_identifiers() -> None:
    """Redline A1: ZVCF is canonical `zvcf/2` at the held state, never bare `M^-1 tau`.

    NOTATION.md binds the ADR-0062 identifiers `ztcf/1`, `zvcf/2`, `zvbl/1` and `zvcp/1`
    plus the read-only legacy alias `zvcf/1`. Naming the same-state control operand
    `M^-1 tau` without the constraint projector teaches the constrained case wrong.
    """
    section = counterfactual_section()
    assert "`zvcf/2`" in section
    assert "`zvbl/1`" in section
    assert r"$a(q,v,\tau) - a(q,v,0)$" in section
    assert r"**ZVCF** ($M^{-1}\tau$)" not in section


@pytest.mark.content_lint
def test_counterfactual_section_scopes_identity_to_the_engine_tier_contract() -> None:
    """Redline A1: state which engines the pointwise affine split is comparable across."""
    section = counterfactual_section().lower()
    assert "cross-engine-mathematical-equivalency-tiers" in section
    assert "three-tier" in section
