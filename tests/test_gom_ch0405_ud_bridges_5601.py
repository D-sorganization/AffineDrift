"""GoM ch04 and ch05 must bridge to pinned UpstreamDrift modules (#5601).

Findings gom-b F5 and gom-c recorded that no Geometry of Motion main-volume
chapter named the UpstreamDrift code implementing its algorithms. These guards
pin the contraction (ch04) and optimal-control (ch05) bridges to the governed
commit and require each bridge to name verified entry points and to declare the
domains the suite does not implement at this pin.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"

SPECS: tuple[dict[str, Any], ...] = (
    {
        "id": "gom-ch04-contraction",
        "chapter": "articles/The_Geometry_of_Motion/quarto/ch04_contraction.qmd",
        "include": "articles/_includes/upstream-implementation/gom-ch04-contraction.qmd",
        "paths": (
            "src/tools/contraction/verifier.py",
            "src/api/routes/analysis_tools.py",
            "src/reinforcement_learning/trajectory_funnel_benchmark.py",
        ),
        "entry_points": (
            "ContractionVerifier",
            "ContractionResult",
            "estimated_rate",
            "is_contracting",
            "compute_floquet_multipliers",
            "linear_system_floquet_multipliers",
            "TrajectoryFunnelBenchmark",
        ),
        # Finding gom-b F5 / rubric: domains without an UpstreamDrift counterpart
        # must be named so the bridge does not imply metric certification exists.
        "unimplemented": (
            "sum-of-squares",
            "LMI",
            "matrix measure",
        ),
        "conventions": ("Floquet", "log"),
    },
    {
        "id": "gom-ch05-optimal-control",
        "chapter": "articles/The_Geometry_of_Motion/quarto/ch05_optimal_control.qmd",
        "include": "articles/_includes/upstream-implementation/gom-ch05-optimal-control.qmd",
        "paths": (
            "src/research/mpc/controller.py",
            "src/research/mpc/specialized.py",
            "src/shared/python/optimization/crocoddyl_backend.py",
            "src/shared/python/optimization/casadi_backend.py",
        ),
        "entry_points": (
            "ModelPredictiveController",
            "_backward_pass",
            "_solve_backward_pass_gains",
            "get_first_control",
            "CostFunction",
            "CentroidalMPC",
            "WholeBodyMPC",
            "solve_swing_ddp",
        ),
        # The chapter's exact Riccati recursion, its indirect Pontryagin route,
        # and its terminal-set stability argument have no UD counterpart at the pin.
        "unimplemented": (
            "Riccati",
            "Pontryagin",
            "terminal set",
        ),
        "conventions": ("Cholesky", "regularization"),
    },
)


def _ledger_entries() -> dict[str, dict[str, Any]]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    bridges: list[dict[str, Any]] = document["bridges"]
    return {str(entry["id"]): entry for entry in bridges}


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_chapter_includes_its_upstream_bridge(spec: dict[str, Any]) -> None:
    text = (ROOT / str(spec["chapter"])).read_text(encoding="utf-8")
    include_name = str(spec["include"]).split("upstream-implementation/")[-1]
    assert include_name in text


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_ledger_registers_bridge_at_the_pin(spec: dict[str, Any]) -> None:
    entry = _ledger_entries()[str(spec["id"])]
    assert entry["chapter"] == spec["chapter"]
    assert entry["include"] == spec["include"]
    assert entry["commit"] == PIN
    for path in spec["paths"]:
        assert path in entry["paths"]


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_bridge_include_pins_every_blob_link(spec: dict[str, Any]) -> None:
    text = (ROOT / str(spec["include"])).read_text(encoding="utf-8")
    pins = re.findall(r"UpstreamDrift/(?:blob|tree)/([0-9a-fA-F]{7,40})/", text)
    assert pins
    assert all(pin == PIN for pin in pins)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_bridge_links_every_ledger_path(spec: dict[str, Any]) -> None:
    entry = _ledger_entries()[str(spec["id"])]
    text = (ROOT / str(spec["include"])).read_text(encoding="utf-8")
    for path in entry["paths"]:
        assert f"UpstreamDrift/blob/{PIN}/{path}" in text, f"bridge does not link {path}"


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_bridge_names_verified_entry_points(spec: dict[str, Any]) -> None:
    text = (ROOT / str(spec["include"])).read_text(encoding="utf-8")
    for symbol in spec["entry_points"]:
        assert symbol in text, f"bridge missing {symbol}"


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_bridge_declares_domains_without_an_upstream_counterpart(spec: dict[str, Any]) -> None:
    text = (ROOT / str(spec["include"])).read_text(encoding="utf-8")
    for domain in spec["unimplemented"]:
        assert domain in text, f"bridge omits the unimplemented {domain} domain"


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: str(s["id"]))
@pytest.mark.unit
def test_bridge_states_the_convention_notes(spec: dict[str, Any]) -> None:
    text = (ROOT / str(spec["include"])).read_text(encoding="utf-8")
    for convention in spec["conventions"]:
        assert convention in text, f"bridge omits the {convention} convention note"
