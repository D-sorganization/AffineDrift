"""Trust-boundary contract for the report-only closes-link workflow (#6174)."""

from pathlib import Path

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
    assert "ref: ${{ github.event.pull_request.base.sha }}" in text
    assert "github.event.pull_request.head.sha" not in text
    assert "github.event.pull_request.head.ref" not in text


def test_workflow_merge_group_remains_noop():
    """merge_group runs stay a no-op success (#6174)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "merge_group:" in text
    assert "github.event_name == 'merge_group'" in text
