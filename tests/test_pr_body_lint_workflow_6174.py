"""Trust-boundary contract for the report-only closes-link workflow (#6174)."""

import json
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


def _check_script(event_name: str = "pull_request") -> str:
    """Return the shell body of the closes-link step, with the event name bound."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["closes-link"]["steps"]
    (step,) = [s for s in steps if s.get("name") == "Check closes-link (report-only)"]
    return step["run"].replace("${{ github.event_name }}", event_name)


def test_workflow_runs_event_payload_cli_report_only() -> None:
    """The workflow invokes the bounded event-payload CLI in report-only mode."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'python3 "$CHECKER" --event-path "$GITHUB_EVENT_PATH"' in text
    assert '--target-repo "D-sorganization/AffineDrift" --report-only' in text
    assert "scripts/check_pr_closes_link.py" in text
    assert "src/tools/pr_closes_link_check.py" in text
    assert "PR_BODY" not in text


def _run_check(
    cwd: Path,
    event_dir: Path,
    payload: dict[str, object] | None = None,
    event_name: str = "pull_request",
) -> subprocess.CompletedProcess[str]:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is unavailable")
    probe = subprocess.run(
        [bash, "-c", "CHECKER=scripts/check_pr_closes_link.py\necho $CHECKER"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if probe.returncode != 0 or "scripts/check_pr_closes_link.py" not in probe.stdout:
        pytest.skip("bash is a non-functional stub on this host")
    event_payload: dict[str, object] = (
        payload
        if payload is not None
        else {
            "pull_request": {
                "number": 1,
                "title": "fix: example",
                "body": "Closes #6292",
                "head": {"ref": "fix/example"},
                "user": {"login": "someone"},
                "labels": [],
            }
        }
    )
    event_path = event_dir / "event.json"
    event_path.write_text(json.dumps(event_payload), encoding="utf-8")
    env = {
        "PATH": os.environ["PATH"],
        "GITHUB_EVENT_PATH": str(event_path),
    }
    return subprocess.run(
        [bash, "-c", _check_script(event_name)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_missing_oracle_fails_with_explicit_message(tmp_path: Path) -> None:
    """An absent checker is an infrastructure error, not a body violation (#6292)."""
    result = _run_check(tmp_path, tmp_path)
    assert result.returncode == 1
    assert "::error title=Closes-Link Oracle Unavailable::" in result.stdout
    assert "not a PR body violation" in result.stdout


def test_present_oracle_still_evaluates_body(tmp_path: Path) -> None:
    """The availability guard must not swallow the real verdict (#6292)."""
    result = _run_check(WORKFLOW.parents[2], tmp_path)
    assert result.returncode == 0, result.stderr
    assert '"reason": "CLOSING_LINK_PRESENT"' in result.stdout


def test_workflow_binds_event_name_for_cli() -> None:
    """The workflow passes github.event_name explicitly and stays report-only."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["closes-link"]["steps"]
    (step,) = [s for s in steps if s.get("name") == "Check closes-link (report-only)"]
    run_script = step["run"]
    assert '--event-name "${{ github.event_name }}"' in run_script
    assert "--report-only" in run_script
    assert "--enforce" not in run_script


def test_workflow_merge_group_excludes_pr_evaluation_steps() -> None:
    """Every non-noop step must exclude merge_group runs structurally (#6174)."""
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow.get("on") if "on" in workflow else workflow.get(True)
    assert "pull_request" in triggers
    assert "merge_group" in triggers
    steps = workflow["jobs"]["closes-link"]["steps"]
    merge_group_steps = [s for s in steps if s.get("if") == "github.event_name == 'merge_group'"]
    assert len(merge_group_steps) == 1
    assert "check_pr_closes_link.py" not in merge_group_steps[0].get("run", "")
    assert "uses" not in merge_group_steps[0]
    non_noop_steps = [s for s in steps if s not in merge_group_steps]
    assert non_noop_steps
    for step in non_noop_steps:
        assert step.get("if") == "github.event_name != 'merge_group'", step


def test_workflow_cli_merge_group_event_is_noop(tmp_path: Path) -> None:
    """The CLI invoked by the workflow treats merge_group as a no-op success."""
    result = _run_check(
        WORKFLOW.parents[2],
        tmp_path,
        payload={"merge_group": {"head_sha": "0" * 40}},
        event_name="merge_group",
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    record = json.loads(result.stdout)
    assert record["passed"] is True
    assert record["skipped_event"] is True
    assert record["reason"] == "MERGE_GROUP_NOOP"


@pytest.mark.parametrize(
    ("title", "body"),
    [
        ("chore: bump pin", ""),
        ("chore(deps): sync pins", "No issue link\r\n"),
        ("docs: clarify rollout", "Plain docs edit"),
        ("docs(guide): fix typo", ""),
        ("ci: keep report-only check", "Workflow update\r\n"),
        ("meta: board update", ""),
    ],
)
def test_workflow_exempt_titles_pass_without_link(tmp_path: Path, title: str, body: str) -> None:
    """chore, docs, ci, and meta titles pass without a closing link or warning."""
    payload: dict[str, object] = {
        "pull_request": {
            "number": 42,
            "title": title,
            "body": body,
            "head": {"ref": "chore/test"},
            "user": {"login": "someone"},
            "labels": [],
        }
    }
    result = _run_check(WORKFLOW.parents[2], tmp_path, payload=payload)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    record = json.loads(result.stdout)
    assert record["passed"] is True
    assert record["exempt"] is True
    assert record["reason"] == "EXEMPT_PREFIX"


def test_workflow_feat_without_link_warns_without_blocking(tmp_path: Path) -> None:
    """A feat PR without an issue link emits a non-blocking report-only warning."""
    payload: dict[str, object] = {
        "pull_request": {
            "number": 77,
            "title": "feat: missing link",
            "body": "Summary only\r\n",
            "head": {"ref": "feat/no-link"},
            "user": {"login": "someone"},
            "labels": [],
        }
    }
    result = _run_check(WORKFLOW.parents[2], tmp_path, payload=payload)
    assert result.returncode == 0
    record = json.loads(result.stdout)
    assert record["passed"] is False
    assert record["reason"] == "MISSING_CLOSES_LINK"
    assert "::warning title=Closes-Link Check (Report-Only)::MISSING_CLOSES_LINK" in result.stderr
