"""Contracts for UpstreamDrift implementation bridge ledger (#5601)."""

from __future__ import annotations

import json
import os
import urllib.error
from email.message import Message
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
@pytest.mark.requires_network
def test_ledger_remote_paths_exist_at_pin() -> None:
    # Live network by design; opt-in only (Refs #6355). In the standard
    # suite a throttled raw.githubusercontent.com host turned this into a
    # 120s timeout flake (AD 6348 attempt 1). The checker CLI
    # (scripts/check_upstream_implementation_links.py) is the live gate.
    if os.environ.get("AFFINEDRIFT_LIVE_REMOTE_TESTS") != "1":
        pytest.skip("live remote check; set AFFINEDRIFT_LIVE_REMOTE_TESTS=1 to run")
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


def _single_bridge_document() -> dict[str, object]:
    return {"bridges": [{"id": "flaky", "commit": "a" * 40, "paths": ["src/x.py"]}]}


@pytest.mark.unit
def test_transient_connection_reset_is_retried_not_reported() -> None:
    """A reset like the CI 'Connection reset by peer' is retried, not called missing."""
    calls: list[str] = []

    def flaky(_commit: str, path: str) -> None:
        calls.append(path)
        if len(calls) == 1:
            raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))

    findings = bridge.verify_remote_paths(
        _single_bridge_document(), fetch_path=flaky, retry_delay=0.0
    )
    assert findings == []
    assert len(calls) == 2


@pytest.mark.unit
def test_persistent_transport_failure_is_still_reported() -> None:
    calls: list[str] = []

    def down(_commit: str, path: str) -> None:
        calls.append(path)
        raise TimeoutError("timed out")

    findings = bridge.verify_remote_paths(
        _single_bridge_document(), fetch_path=down, retry_delay=0.0
    )
    assert len(calls) == bridge.REMOTE_FETCH_ATTEMPTS
    assert len(findings) == 1 and "unreachable" in findings[0]


@pytest.mark.unit
def test_http_404_is_reported_without_retry() -> None:
    calls: list[str] = []

    def not_found(_commit: str, path: str) -> None:
        calls.append(path)
        raise urllib.error.HTTPError(path, 404, "Not Found", Message(), None)

    findings = bridge.verify_remote_paths(
        _single_bridge_document(), fetch_path=not_found, retry_delay=0.0
    )
    assert len(calls) == 1
    assert len(findings) == 1 and "missing remote path" in findings[0]


@pytest.mark.unit
def test_a_rate_limited_fetch_is_retried_not_called_missing() -> None:
    """A 429 from raw.githubusercontent.com is transient, not a missing path."""
    calls: list[str] = []

    def throttled(_commit: str, path: str) -> None:
        calls.append(path)
        if len(calls) == 1:
            raise urllib.error.HTTPError(path, 429, "Too Many Requests", Message(), None)

    findings = bridge.verify_remote_paths(
        _single_bridge_document(), fetch_path=throttled, retry_delay=0.0
    )
    assert findings == []
    assert len(calls) == 2


@pytest.mark.unit
def test_persistent_rate_limit_is_reported_as_unreachable_not_missing() -> None:
    """A 503 that never clears exhausts the budget and never reads as absent."""
    calls: list[str] = []

    def unavailable(_commit: str, path: str) -> None:
        calls.append(path)
        raise urllib.error.HTTPError(path, 503, "Service Unavailable", Message(), None)

    findings = bridge.verify_remote_paths(
        _single_bridge_document(), fetch_path=unavailable, retry_delay=0.0
    )
    assert len(calls) == bridge.REMOTE_FETCH_ATTEMPTS
    assert len(findings) == 1
    assert "unreachable" in findings[0]
    assert "missing remote path" not in findings[0]


@pytest.mark.unit
def test_persistent_throttle_stops_after_bounded_unreachable_streak() -> None:
    """Refs #6355: a throttled host must not cost attempts x every ledger path.

    AD 6348 attempt 1 (run 51684759680) slept through the 120s pytest timeout
    retrying dozens of 503 paths one by one. The streak breaker bounds the
    total requests and says so in the findings instead of listing each path.
    """
    document = {
        "bridges": [
            {
                "id": "throttled",
                "commit": "a" * 40,
                "paths": [f"src/p{i}.py" for i in range(20)],
            }
        ]
    }
    calls: list[str] = []

    def unavailable(_commit: str, path: str) -> None:
        calls.append(path)
        raise urllib.error.HTTPError(path, 503, "Service Unavailable", Message(), None)

    findings = bridge.verify_remote_paths(document, fetch_path=unavailable, retry_delay=0.0)

    assert len(calls) == bridge.REMOTE_FETCH_ATTEMPTS * bridge.REMOTE_UNREACHABLE_LIMIT
    assert len(findings) == bridge.REMOTE_UNREACHABLE_LIMIT + 1
    assert "stopped" in findings[-1]


@pytest.mark.unit
@pytest.mark.parametrize("status", [429, 503])
def test_default_fetch_does_not_nest_retries(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    """A persistent throttle costs one request per attempt, not attempts squared."""
    calls: list[str] = []

    def throttled(url: str, timeout: float) -> None:
        calls.append(url)
        raise urllib.error.HTTPError(url, status, "error", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", throttled)
    monkeypatch.setattr("time.sleep", lambda _delay: None)

    findings = bridge.verify_remote_paths(_single_bridge_document(), retry_delay=0.0)

    assert len(calls) == bridge.REMOTE_FETCH_ATTEMPTS
    assert len(findings) == 1 and "unreachable" in findings[0]
