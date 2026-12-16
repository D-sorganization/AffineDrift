"""GoM ch02 and ch03 must bridge to pinned UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PINS = ROOT / "data/companion/pins.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
GOM = "articles/The_Geometry_of_Motion/quarto"
INCLUDES = "articles/_includes/upstream-implementation"


@dataclass(frozen=True)
class Bridge:
    """Expected bridge contract for one chapter."""

    bridge_id: str
    chapter: str
    paths: tuple[str, ...]
    entry_points: tuple[str, ...]
    unimplemented: tuple[str, ...]

    @property
    def include(self) -> str:
        return f"{INCLUDES}/{self.bridge_id}.qmd"

    @property
    def route(self) -> str:
        return "/" + self.chapter.removesuffix(".qmd") + ".html"


BRIDGES = (
    Bridge(
        bridge_id="gom-ch02-variational",
        chapter=f"{GOM}/ch02_variational.qmd",
        paths=(
            "src/engines/pendulum_models/python/double_pendulum_model/physics/_rk4.py",
            "src/tools/contraction/verifier.py",
            "src/shared/python/analysis/nonlinear_dynamics.py",
            "src/shared/python/physics/energy_monitor.py",
        ),
        entry_points=(
            "rk4_step",
            "compute_floquet_multipliers",
            "linear_system_floquet_multipliers",
            "ContractionVerifier",
            "estimate_lyapunov_exponent",
            "compute_local_divergence_rate",
            "ConservationMonitor",
            "project_to_energy_manifold",
        ),
        # At this pin no routine propagates a state transition matrix, solves
        # an adjoint, forms a controllability Gramian or runs a symplectic or
        # variational integrator for the rigid-body models.
        unimplemented=(
            "state transition matrix",
            "adjoint",
            "Gramian",
            "symplectic",
            "variational integrator",
        ),
    ),
    Bridge(
        bridge_id="gom-ch03-superposition",
        chapter=f"{GOM}/ch03_superposition.qmd",
        paths=(
            "src/shared/python/simulation_backends/ztcf_zvcf.py",
            "src/shared/python/analysis/affine_drift_coupling.py",
            "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/drift_control.py",
            "src/shared/python/analysis/power_work_metrics.py",
        ),
        entry_points=(
            "ztcf_acceleration",
            "drift_and_control_split",
            "couple_trace_to_affine_drift",
            "affine_control_matrix",
            "DriftControlDecomposer",
            "compute_joint_power_metrics",
        ),
        unimplemented=(
            "Lie bracket",
            "port-Hamiltonian",
            "feedback linearization",
        ),
    ),
)
IDS = [bridge.bridge_id for bridge in BRIDGES]


def _ledger_entry(bridge_id: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    bridges: list[dict[str, Any]] = document["bridges"]
    entries = {str(entry["id"]): entry for entry in bridges}
    assert bridge_id in entries, f"ledger lacks {bridge_id}"
    return entries[bridge_id]


def _include_text(bridge: Bridge) -> str:
    path = ROOT / bridge.include
    assert path.is_file(), f"missing include {bridge.include}"
    return path.read_text(encoding="utf-8")


@pytest.mark.unit
@pytest.mark.parametrize("bridge", BRIDGES, ids=IDS)
def test_chapter_includes_its_upstream_bridge(bridge: Bridge) -> None:
    text = (ROOT / bridge.chapter).read_text(encoding="utf-8")
    assert f"_includes/upstream-implementation/{bridge.bridge_id}.qmd" in text


@pytest.mark.unit
@pytest.mark.parametrize("bridge", BRIDGES, ids=IDS)
def test_ledger_registers_bridge_at_the_pin(bridge: Bridge) -> None:
    entry = _ledger_entry(bridge.bridge_id)
    assert entry["chapter"] == bridge.chapter
    assert entry["include"] == bridge.include
    assert entry["commit"] == PIN
    assert tuple(entry["paths"]) == bridge.paths


@pytest.mark.unit
@pytest.mark.parametrize("bridge", BRIDGES, ids=IDS)
def test_route_is_registered_under_the_pin(bridge: Bridge) -> None:
    document: dict[str, Any] = json.loads(PINS.read_text(encoding="utf-8"))
    routes = {route for pin in document["pins"] if pin["commit"] == PIN for route in pin["routes"]}
    assert bridge.route in routes


@pytest.mark.unit
@pytest.mark.parametrize("bridge", BRIDGES, ids=IDS)
def test_bridge_pins_every_link_and_path(bridge: Bridge) -> None:
    text = _include_text(bridge)
    pins = re.findall(r"UpstreamDrift/(?:blob|tree|commit)/([0-9a-fA-F]{7,40})", text)
    assert pins
    assert all(pin == PIN for pin in pins)
    for path in bridge.paths:
        assert f"UpstreamDrift/blob/{PIN}/{path}" in text, f"no link to {path}"


@pytest.mark.unit
@pytest.mark.parametrize("bridge", BRIDGES, ids=IDS)
def test_bridge_names_entry_points_and_gaps(bridge: Bridge) -> None:
    text = _include_text(bridge)
    for symbol in bridge.entry_points:
        assert f"`{symbol}" in text, f"bridge missing {symbol}"
    assert "**Convention note" in text
    assert "**What is not implemented at this pin:**" in text
    for domain in bridge.unimplemented:
        assert domain in text, f"bridge omits the unimplemented {domain}"
