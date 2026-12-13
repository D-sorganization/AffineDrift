"""Contract: the pinned UpstreamDrift link check runs with network on a schedule (#5601).

``scripts/check_upstream_pinned_links.py`` verifies every pinned UpstreamDrift
permalink in prose, but a check that nothing calls is a broken window: the
links can rot silently. The remote half must run from the weekly link-checker
schedule, without ``--skip-remote``, so a moved upstream path surfaces as a
failing job instead of a dead link on the site.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
LINK_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "link-checker.yml"
CHECKER = "scripts/check_upstream_pinned_links.py"


def _workflow() -> dict[str, Any]:
    """Return the parsed link-checker workflow."""
    data = yaml.safe_load(LINK_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "link-checker.yml is not a YAML mapping"
    return data


def _triggers() -> dict[str, Any]:
    """Return the workflow trigger block (PyYAML parses bare ``on:`` as ``True``)."""
    triggers = _workflow().get("on", _workflow().get(True))
    assert isinstance(triggers, dict), "link-checker.yml has no trigger mapping"
    return triggers


def _checker_jobs() -> list[dict[str, Any]]:
    """Return every job whose steps invoke the pinned UpstreamDrift link checker."""
    jobs: list[dict[str, Any]] = []
    for job in _workflow()["jobs"].values():
        if any(CHECKER in str(step.get("run", "")) for step in job.get("steps", [])):
            jobs.append(job)
    return jobs


@pytest.mark.unit
def test_weekly_schedule_remains() -> None:
    """The remote check rides the existing weekly schedule."""
    assert "schedule" in _triggers()


@pytest.mark.unit
def test_pinned_link_check_runs_without_skip_remote() -> None:
    """Exactly one step runs the checker, and it verifies remote paths."""
    commands = [
        str(step.get("run", ""))
        for job in _checker_jobs()
        for step in job.get("steps", [])
        if CHECKER in str(step.get("run", ""))
    ]
    assert len(commands) == 1, "expected exactly one pinned UpstreamDrift link check step"
    assert "--skip-remote" not in commands[0], "the scheduled run must verify remote paths"


@pytest.mark.unit
def test_pinned_link_check_is_gated_to_schedule_and_dispatch() -> None:
    """The checker must not add a network-bound step to every pull request."""
    jobs = _checker_jobs()
    assert len(jobs) == 1
    condition = str(jobs[0].get("if", ""))
    assert "schedule" in condition
    assert "workflow_dispatch" in condition
