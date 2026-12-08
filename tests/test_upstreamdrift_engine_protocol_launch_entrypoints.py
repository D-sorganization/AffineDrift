"""Documented CLI launch entrypoints for the pinned UpstreamDrift engines (#5620)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "pages" / "upstreamdrift-engine-protocol.qmd"
PIN = "ca9d8887f2ed46de484b64615dd4a50148e07bd0"

LAUNCH_HEADING = "### Launching an Engine From the CLI {#engine-launch}"
NEXT_HEADING = "### Where UpstreamDrift's Own Guides Disagree"
STALE_GAP = "- UpstreamDrift tile IDs and CLI flags for launching each engine were not read."


def normalized(text: str) -> str:
    """Collapse all whitespace so sentence assertions survive prose reflow."""
    return re.sub(r"\s+", " ", text)


def launch_section() -> str:
    """Return the body of the CLI-launch subsection, up to the next H3."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert LAUNCH_HEADING in text, "CLI-launch subsection was removed"
    return text.split(LAUNCH_HEADING, 1)[1].split(NEXT_HEADING, 1)[0]


@pytest.mark.content_lint
def test_launch_subsection_documents_where_engine_names_come_from() -> None:
    """The subsection must explain the argparse choices versus direct-launch mapping."""
    body = normalized(launch_section())
    assert "`--engine`" in body
    assert "EngineType" in body
    assert "ENGINE_MODULES" in body
    # argparse choices are derived from the enum, not from ENGINE_MODULES.
    assert "`choices`" in body or "choices=" in body


@pytest.mark.content_lint
def test_launch_subsection_records_myosim_myosuite_mismatch() -> None:
    """The myosim (accepted) versus myosuite (module key) mismatch must be explicit."""
    body = normalized(launch_section())
    assert "`myosim`" in body
    assert "`myosuite`" in body
    assert "not directly launchable" in body or "exits" in body


@pytest.mark.content_lint
def test_launch_subsection_lists_engines_that_cannot_direct_launch() -> None:
    """Engines accepted by argparse but missing from ENGINE_MODULES must be named."""
    body = normalized(launch_section())
    for engine in ("`jaxsim`", "`golf_swing_pendulum`", "`putting_green`"):
        assert engine in body


@pytest.mark.content_lint
def test_launch_subsection_documents_web_only_and_unified_options() -> None:
    """matlab_* route to the web UI; --port/--no-browser belong to the launcher, not getting-started."""
    body = normalized(launch_section())
    assert "`matlab_2d`" in body and "`matlab_3d`" in body
    assert "web UI" in body
    assert "`--port`" in body or "`--no-browser`" in body
    assert "`--classic`" in body or "`--api-only`" in body


@pytest.mark.content_lint
def test_launch_subsection_cites_the_pinned_sources() -> None:
    """Every claim must resolve through a [ref] pinned to the recorded commit."""
    text = PROTOCOL.read_text(encoding="utf-8")
    for ref in ("launch-ep", "launch-args", "engine-type", "launch-modules", "launch-web-only"):
        match = re.search(rf"^\[{re.escape(ref)}\]: (\S+)$", text, re.MULTILINE)
        assert match is not None, f"[{ref}] reference definition is missing"
        assert f"/blob/{PIN}/" in match.group(1), f"[{ref}] is not pinned to {PIN}"


@pytest.mark.content_lint
def test_stale_launch_gap_bullet_is_replaced() -> None:
    """The 'tile IDs and CLI flags ... were not read' bullet must not survive."""
    text = PROTOCOL.read_text(encoding="utf-8")
    assert STALE_GAP not in text
    not_verified = text.split("## Not Defined or Not Verified", 1)[1].split("\n## ", 1)[0]
    assert "tile IDs" in not_verified
    assert "CLI flags" not in normalized(not_verified)
