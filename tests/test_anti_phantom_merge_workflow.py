"""Anti-phantom-merge rule 4 reads commits from the API, never a checkout (RM#1989)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "anti-phantom-merge.yml"

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]


def _steps() -> list[dict[str, Any]]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return list(data["jobs"]["guard"]["steps"])


def test_rule_4_reads_pr_commits_from_rest_api() -> None:
    script = "\n".join(str(s.get("run", "")) for s in _steps())
    assert "pulls/$PR/commits" in script
    assert "--paginate" in script
    assert not re.search(r"\bgit\s+(log|fetch|rev-list)\b", script)


def test_no_step_checks_out_a_repository_tree() -> None:
    """Both events behave identically: no head or base checkout is needed."""
    uses = [str(s.get("uses", "")) for s in _steps()]
    assert not [u for u in uses if u.startswith("actions/checkout")]


def test_no_step_references_pr_head_under_pull_request_target() -> None:
    text = yaml.safe_dump(_steps())
    assert "pull_request.head" not in text


def test_run_blocks_do_not_interpolate_untrusted_expressions() -> None:
    for step in _steps():
        run = str(step.get("run", ""))
        assert "github.event.pull_request" not in run
        assert "head_ref" not in run


# --- Rule 3 must see every changed file (AD#4935) ---------------------------


def _guard_script() -> str:
    run = "\n".join(str(s.get("run", "")) for s in _steps())
    return run.replace("${{ github.actor }}", "tester")

    script = _guard_script()
    assert re.search(r'gh api --paginate "repos/\$REPO/pulls/\$PR/files"', script)


def test_no_gh_pr_view_json_files_remains() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert not re.search(r"gh pr view[^\n]*--json\s+files\b", text)


def test_rule_3_truncation_at_rest_cap_is_handled_explicitly() -> None:
    script = _guard_script()
    assert "3000" in script or "3,000" in script


# --- Rule 2 must gate on whole words only (AD#6002) -------------------------

_RULE_2_GREP = re.compile(r"grep -qiE '([^']+)'")


def _rule_2_pattern() -> str:
    """Return the Rule 2 title regex exactly as the guard shell uses it."""
    match = _RULE_2_GREP.search(_guard_script())
    assert match, "Rule 2 keyword pattern is no longer a single-quoted grep -qiE"
    return match.group(1)


@pytest.mark.parametrize(
    ("title", "claims_feature"),
    [
        # Dependabot's group title only contains "system" inside "ecosystems".
        (
            'chore(deps)(deps): Bump the "weekly-deps" group with 3 updates across multiple ecosystems',
            False,
        ),
        ("chore(deps): refresh the ecosystem lockfiles", False),
        ("docs: notes on the trade-off framework vs. an engine", True),
        ("feat(cli): add the reporting system", True),
        ("feat: add swing optimizer", True),
        ("feat(deps): bump packages", True),
        ("Implement the ball-flight model", True),
        ("fix(rounding): align approximate output", False),
    ],
)
def test_rule_2_matches_feature_claims_on_whole_words_only(
    title: str, claims_feature: bool
) -> None:
    matched = re.search(_rule_2_pattern(), title, re.IGNORECASE) is not None
    assert matched == claims_feature, f"Rule 2 gate disagreed for title {title!r}"
