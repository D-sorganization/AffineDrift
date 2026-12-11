"""Contract: ci-standard.yml must not re-run its lanes on post-merge main pushes.

The merge queue already gates the exact merge commit through ``merge_group``,
and deployment, release, and Quarto cache seeding are separate workflows with
their own ``push`` triggers. Re-running every ci-standard lane after a merge
only duplicates work (th_4a45cb84153f, Option A). ``pull_request`` and
``merge_group`` must stay intact because together they produce the required
``quality-gate`` context.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci-standard.yml"


def _triggers() -> dict[str, Any]:
    """Return ci-standard.yml's trigger block.

    PyYAML parses a bare ``on:`` key as boolean ``True`` (YAML 1.1), so the
    lookup mirrors tests/test_workflow_required_checks.py.
    """
    data = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "ci-standard.yml is not a YAML mapping"
    triggers = data.get("on", data.get(True))
    assert isinstance(triggers, dict), "ci-standard.yml has no trigger mapping"
    return triggers


def test_push_to_main_no_longer_reruns_ci_standard() -> None:
    """Post-merge main pushes must not re-run the PR/merge-queue lanes."""
    assert "push" not in _triggers()


def test_pull_request_trigger_remains_intact() -> None:
    """The PR trigger and its filters still produce the required checks."""
    pull_request = _triggers().get("pull_request")
    assert isinstance(pull_request, dict)
    assert pull_request["types"] == ["opened", "synchronize", "reopened", "ready_for_review"]
    assert pull_request["paths-ignore"] == ["LICENSE", ".gitignore"]
    assert "paths" not in pull_request


def test_merge_group_trigger_remains() -> None:
    """Required checks must keep reporting on the merge queue's merge commit."""
    assert "merge_group" in _triggers()
