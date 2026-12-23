"""Trust-boundary contract for the report-only closes-link workflow (#6174)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "pr-body-lint.yml"


def test_workflow_runs_only_trusted_base_script():
    """The checker must run the base-branch script, never PR-head code."""
    text = WORKFLOW.read_text(encoding="utf-8")
    # GitHub blocks pull_request_target on public repos (#6287).
    assert "\n  pull_request:\n" in text
    assert "\n  pull_request_target:" not in text
    assert "permissions:\n  contents: read\n  pull-requests: read\n" in text
    assert ": write" not in text
    assert "secrets." not in text
    assert "ref: ${{ github.event.repository.default_branch }}" in text
    # base.sha is frozen on older PRs and can predate the script (#6292).
    assert "ref: ${{ github.event.pull_request.base.sha }}" not in text
    assert "github.event.pull_request.head.sha" not in text
    assert "github.event.pull_request.head.ref" not in text


def test_workflow_merge_group_remains_noop():
    """merge_group runs stay a no-op success (#6174)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "merge_group:" in text
    assert "github.event_name == 'merge_group'" in text


def _check_script() -> str:
    """Return the shell body of the closes-link step, with the event name bound."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["closes-link"]["steps"]
    (step,) = [s for s in steps if s.get("name") == "Check closes-link (report-only)"]
    return step["run"].replace("${{ github.event_name }}", "pull_request")


def _run_check(cwd: Path) -> subprocess.CompletedProcess[str]:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is unavailable")
    env = {
        "PATH": os.environ["PATH"],
        "PR_TITLE": "fix: example",
        "PR_BODY": "Closes #6292",
        "PR_AUTHOR": "someone",
        "PR_LABELS": "",
    }
    return subprocess.run(
        [bash, "-c", _check_script()],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_missing_oracle_fails_with_explicit_message(tmp_path):
    """An absent checker is an infrastructure error, not a body violation (#6292)."""
    result = _run_check(tmp_path)
    assert result.returncode == 1
    assert "::error title=Closes-Link Oracle Unavailable::" in result.stdout
    assert "not a PR body violation" in result.stdout


def test_present_oracle_still_evaluates_body():
    """The availability guard must not swallow the real verdict (#6292)."""
    result = _run_check(WORKFLOW.parents[2])
    assert result.returncode == 0, result.stderr
    assert "reason=closing_link_present" in result.stderr
