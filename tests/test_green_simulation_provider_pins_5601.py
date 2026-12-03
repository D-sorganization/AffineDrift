"""Contract tests for the Tools pins cited by green-simulation.qmd (#5601)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import check_green_simulation_provider_pins as pin_cli
from src.tools.green_simulation_provider_pins import (
    GREEN_SIMULATION_TOOLS_PINS,
    SourcePin,
    article_pin_findings,
    verify_source_pins,
)

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles/green-simulation.qmd"
TOOLS_COMMIT = "96ab281ef0af185640e93571dd4bf2b94ff761a5"


def _text_for(pin: SourcePin) -> str:
    return "\n".join(pin.needles)


@pytest.mark.unit
def test_missing_needle_names_the_pinned_path() -> None:
    pin = GREEN_SIMULATION_TOOLS_PINS[0]
    findings = verify_source_pins((pin,), fetch=lambda _pin: "")
    assert findings
    assert all(pin.path in finding for finding in findings)
    assert all(pin.commit in finding for finding in findings)
    assert any("_STOP_SPEED_MPS = 0.005" in finding for finding in findings)


@pytest.mark.unit
def test_sourced_needles_pass() -> None:
    findings = verify_source_pins(GREEN_SIMULATION_TOOLS_PINS, fetch=_text_for)
    assert findings == []


@pytest.mark.unit
def test_short_commit_fails_before_fetch() -> None:
    pin = SourcePin(
        repository="Tools",
        commit="96ab281e",
        path="src/shared/python/swing_sim/putting/green.py",
        needles=("_DT_S = 0.002",),
    )

    def _forbid(_pin: SourcePin) -> str:
        raise AssertionError("fetch ran before the commit contract")

    with pytest.raises(ValueError, match="40-character"):
        verify_source_pins((pin,), fetch=_forbid)


@pytest.mark.unit
def test_parent_path_fails_before_fetch() -> None:
    pin = SourcePin(
        repository="Tools",
        commit=TOOLS_COMMIT,
        path="../green.py",
        needles=("_DT_S = 0.002",),
    )

    def _forbid(_pin: SourcePin) -> str:
        raise AssertionError("fetch ran before the path contract")

    with pytest.raises(ValueError, match="relative"):
        verify_source_pins((pin,), fetch=_forbid)


@pytest.mark.unit
def test_article_cites_the_governed_tools_commit() -> None:
    findings = article_pin_findings(
        ARTICLE.read_text(encoding="utf-8"), GREEN_SIMULATION_TOOLS_PINS
    )
    assert findings == []


@pytest.mark.unit
def test_cli_skip_remote_accepts_the_article() -> None:
    assert pin_cli.main(["--skip-remote", "--root", str(ROOT)]) == 0


@pytest.mark.unit
def test_cli_verifies_remote_pins_offline_with_injected_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise the default (non---skip-remote) CLI path without live network I/O."""
    monkeypatch.setattr(
        pin_cli,
        "verify_source_pins",
        lambda pins: verify_source_pins(pins, fetch=_text_for),
    )
    assert pin_cli.main(["--root", str(ROOT)]) == 0


@pytest.mark.unit
def test_cli_returns_nonzero_when_remote_needle_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        pin_cli,
        "verify_source_pins",
        lambda pins: verify_source_pins(pins, fetch=lambda _pin: ""),
    )
    assert pin_cli.main(["--root", str(ROOT)]) == 1


@pytest.mark.integration
@pytest.mark.requires_network
def test_pinned_tools_sources_contain_the_cited_constants() -> None:
    assert pin_cli.main(["--root", str(ROOT)]) == 0
