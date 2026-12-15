"""Contracts for UpstreamDrift implementation bridge ledger (#5601)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import check_upstream_implementation_links as bridge_cli
from src.tools import upstream_implementation_bridge as bridge

REPO_ROOT = Path(__file__).resolve().parents[1]
LEDGER = REPO_ROOT / "data/companion/upstream_implementation_links.json"


@pytest.mark.unit
def test_ledger_loads_with_expected_schema() -> None:
    document = bridge.load_ledger(LEDGER)
    assert document["schema_version"] == bridge.SCHEMA
    assert len(document["bridges"]) >= 14


@pytest.mark.unit
def test_ledger_lists_pog_ch27_and_ch31_ztcf_bridges() -> None:
    document = bridge.load_ledger(LEDGER)
    ids = {entry["id"] for entry in document["bridges"]}
    assert {"pog-ch27-ztcf", "pog-ch31-ztcf"}.issubset(ids)


@pytest.mark.unit
def test_ledger_bridges_pog_ch16_ch29_and_ch30() -> None:
    document = bridge.load_ledger(LEDGER)
    ids = {entry["id"] for entry in document["bridges"]}
    assert {"pog-ch16-muscle", "pog-ch29-damping", "pog-ch30-chain"}.issubset(ids)


@pytest.mark.unit
def test_ledger_bridges_pog_ch18_inverse_dynamics() -> None:
    document = bridge.load_ledger(LEDGER)
    entries = {entry["id"]: entry for entry in document["bridges"]}
    entry = entries["pog-ch18-inverse-dynamics"]
    assert entry["chapter"].endswith("ch18_inverse_dynamics_parallel.qmd")
    assert any(path.endswith("rigid_body_dynamics/rnea.py") for path in entry["paths"])


@pytest.mark.unit
def test_ledger_bridges_gom_foundational_chapters() -> None:
    document = bridge.load_ledger(LEDGER)
    ids = {entry["id"] for entry in document["bridges"]}
    assert {
        "gom-vol0-ch01-linalg",
        "gom-vol0-ch03-configuration",
        "gom-vol0-ch04-rotations",
        "gom-vol0-ch05-screw",
        "gom-vol0-ch06-exponential",
    }.issubset(ids)


@pytest.mark.unit
def test_repository_bridges_pass_verification() -> None:
    document = bridge.load_ledger(LEDGER)
    findings = bridge.verify_document(document, REPO_ROOT)
    assert findings == [], "\n".join(findings)


@pytest.mark.unit
def test_checker_cli_reports_success() -> None:
    assert (
        bridge_cli.main(["--root", str(REPO_ROOT), "--ledger", str(LEDGER), "--skip-remote"]) == 0
    )


@pytest.mark.unit
def test_missing_remote_path_is_reported() -> None:
    document = bridge.load_ledger(LEDGER)

    def boom(_commit: str, _path: str) -> None:
        raise FileNotFoundError("missing")

    findings = bridge.verify_remote_paths(document, fetch_path=boom)
    assert findings
    assert any("missing remote path" in line for line in findings)


@pytest.mark.integration
def test_ledger_remote_paths_exist_at_pin() -> None:
    document = bridge.load_ledger(LEDGER)
    findings = bridge.verify_remote_paths(document)
    assert findings == [], "\n".join(findings)


@pytest.mark.unit
def test_missing_include_is_reported(tmp_path: Path) -> None:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    ledger["bridges"] = [ledger["bridges"][0]]
    ledger["bridges"][0]["include"] = "articles/_includes/upstream-implementation/missing.qmd"
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps(ledger), encoding="utf-8")
    document = bridge.load_ledger(path)
    findings = bridge.verify_document(document, REPO_ROOT)
    assert any("missing include" in line for line in findings)


@pytest.mark.unit
def test_unregistered_include_is_reported(tmp_path: Path) -> None:
    include_dir = tmp_path / "articles/_includes/upstream-implementation"
    include_dir.mkdir(parents=True)
    (include_dir / "orphan.qmd").write_text("```\n```\n", encoding="utf-8")
    findings = bridge.verify_unregistered_includes({"bridges": []}, tmp_path)
    assert findings == [
        "articles/_includes/upstream-implementation/orphan.qmd: "
        "bridge include is not registered in the ledger"
    ]


@pytest.mark.unit
def test_repository_bridge_includes_are_all_registered() -> None:
    document = bridge.load_ledger(LEDGER)
    assert bridge.verify_unregistered_includes(document, REPO_ROOT) == []


@pytest.mark.unit
def test_ledger_bridges_gom_ch02_state_space() -> None:
    document = bridge.load_ledger(LEDGER)
    entries = {entry["id"]: entry for entry in document["bridges"]}
    entry = entries["gom-vol0-ch02-state-space"]
    assert entry["chapter"].endswith("vol0_ch02_state_space.qmd")
    assert any(path.endswith("engine_core/_simulation_interface.py") for path in entry["paths"])
