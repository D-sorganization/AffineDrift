"""Row-order and closed-loop provider evidence on the pinned engine-protocol page (#5620)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "pages" / "upstreamdrift-engine-protocol.qmd"
PIN = "ca9d8887f2ed46de484b64615dd4a50148e07bd0"
NOT_VERIFIED_HEADING = "## Not Defined or Not Verified"
NEW_REFS = {
    "drake-jac": "src/engines/physics_engines/drake/python/drake_physics_engine.py#L597-L617",
    "os-jac": "src/engines/physics_engines/opensim/python/opensim_physics_engine.py#L527-L548",
    "jax-jac": "src/engines/physics_engines/jaxsim/jaxsim_backend.py#L369-L388",
    "constrained-adapter": "src/shared/python/loop_nullspace/adapter_derivatives.py#L150-L150",
    "constrained-planar": "src/shared/python/loop_nullspace/planar_model.py#L232-L232",
    "constrained-provider": "src/shared/python/loop_nullspace/provider.py#L70-L119",
    "constrained-replay": "src/shared/python/loop_nullspace/replay.py#L233-L233",
    "constrained-spatial": "src/shared/python/loop_nullspace/spatial_fixture.py#L96-L96",
    "os-parity": "src/engines/physics_engines/opensim/python/full_body_parity.py#L376-L376",
    "drake-full-body": "src/engines/physics_engines/drake/python/full_body_model.py#L928-L928",
}


def normalized(text: str) -> str:
    """Collapse all whitespace so sentence assertions survive prose reflow."""
    return re.sub(r"\s+", " ", text)


def protocol_text() -> str:
    """Return the protocol page source."""
    return PROTOCOL.read_text(encoding="utf-8")


def not_verified_section() -> str:
    """Return the Not Defined or Not Verified section, up to the next H2."""
    text = protocol_text()
    assert NOT_VERIFIED_HEADING in text, "Not Defined or Not Verified section was removed"
    return text.split(NOT_VERIFIED_HEADING, 1)[1].split("\n## ", 1)[0]


def reference_target(name: str) -> str:
    """Return the URL defined for a Markdown reference label."""
    pattern = rf"^\[{re.escape(name)}\]: (\S+)$"
    match = re.search(pattern, protocol_text(), re.MULTILINE)
    assert match is not None, f"[{name}] reference definition is missing"
    return match.group(1)


@pytest.mark.content_lint
def test_spatial_jacobian_row_order_is_recorded_per_engine() -> None:
    """Criterion 1: every engine's spatial Jacobian is [angular; linear]."""
    text = normalized(protocol_text())
    assert "Drake returns rows 0-2 as angular and 3-5 as linear" in text
    assert "OpenSim documents `[angular; linear]`" in text
    assert "JaxSim returns `angular = spatial[:3]`" in text


@pytest.mark.content_lint
def test_spatial_jacobian_sources_are_pinned() -> None:
    """Each row-order claim resolves through a reference at the pinned commit."""
    for name in ("drake-jac", "os-jac", "jax-jac"):
        target = reference_target(name)
        assert target.startswith(
            f"https://github.com/D-sorganization/UpstreamDrift/blob/{PIN}/"
        ), name
        assert NEW_REFS[name] in target, name


@pytest.mark.content_lint
def test_closed_loop_provider_inventory_names_both_engine_side_classes() -> None:
    """Criterion 2: the constrained-provider question is answered, not deferred."""
    text = normalized(protocol_text())
    for class_name in (
        "AdapterClosedLoopModel",
        "PlanarGolferProvider",
        "AdapterConstrainedProvider",
        "ReorderedProvider",
        "_StabilisedProvider",
        "_Spatial",
        "OpenSimFullBodyParityAdapter",
    ):
        assert class_name in text, class_name
    assert "FullBodyDrakeModel" in text
    assert "`closure_jacobian_and_drift`" in text


@pytest.mark.content_lint
def test_closed_loop_provider_sources_are_pinned() -> None:
    """The provider enumeration is backed by pinned source links."""
    for name in (
        "constrained-adapter",
        "constrained-planar",
        "constrained-provider",
        "constrained-replay",
        "constrained-spatial",
        "os-parity",
        "drake-full-body",
    ):
        target = reference_target(name)
        assert target.startswith(
            f"https://github.com/D-sorganization/UpstreamDrift/blob/{PIN}/"
        ), name
        assert NEW_REFS[name] in target, name


@pytest.mark.content_lint
def test_opensim_drift_row_records_that_controls_are_not_zeroed() -> None:
    """Criterion 2: the drift docstring promises zeroed activations; the code does not."""
    row = next(line for line in protocol_text().splitlines() if line.startswith("| **OpenSim** |"))
    assert "Not separated" in row
    assert "never changes `u`" in row
    assert "[os-drift]" in row and "[os-bias]" in row


@pytest.mark.content_lint
def test_resolved_gaps_left_the_not_verified_list() -> None:
    """A resolved item must be removed from the unverified list, not duplicated."""
    section = normalized(not_verified_section())
    assert "spatial-Jacobian row order was not read" not in section
    assert "JaxSim's Jacobian order was not verified" not in section
    assert "Whether OpenSim drift" not in section
    assert "Which providers implement" not in section
    assert "JaxSim drift on a model with collisions was not determined" in section
