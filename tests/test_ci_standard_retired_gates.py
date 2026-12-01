"""Contract tests for the Wave-1 CI gate retirement (RM#3125 Day-3 audit).

Steps retired because each is structurally incapable of ever failing the
required `quality-gate` context, or duplicates a kept step in the same
workflow run:

- ``Verify frontend asset sync`` and ``Verify Site Health (Broken Links
  Blocking)`` are guarded on ``_site/`` HTML that is never committed
  (issue #1419 / #4597), so they always take their skip branch; the real
  enforcement lives in deploy-website.yml after Quarto renders the site.
- ``MATLAB Quality Check`` / ``Upload MATLAB Report`` are advisory
  (``continue-on-error``) and the commented-out ``matlab-tests`` job needs
  a license CI never has; no MATLAB code path is guarded by them.
- ``Reject Raw Merge Conflict Markers`` in ``e2e-tests`` was a
  byte-identical duplicate of the kept ``static-checks`` copy.

These tests pin the retired state so the dead steps cannot creep back, and
pin the surviving enforcement so a future "cleanup" cannot delete the real
gates.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

ROOT_DIR = Path(__file__).resolve().parent.parent
CI_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "ci-standard.yml"
DEPLOY_WORKFLOW_PATH = ROOT_DIR / ".github" / "workflows" / "deploy-website.yml"

RETIRED_STEP_NAMES = (
    "Verify frontend asset sync",
    "Verify Site Health (Broken Links Blocking)",
    "MATLAB Quality Check",
    "Upload MATLAB Report",
)


def _ci_text() -> str:
    return CI_WORKFLOW_PATH.read_text(encoding="utf-8")


@pytest.mark.parametrize("step_name", RETIRED_STEP_NAMES)
def test_dead_static_step_is_retired_from_ci_standard(step_name: str) -> None:
    assert f"- name: {step_name}\n" not in _ci_text(), (
        f"retired step {step_name!r} must not run in CI Standard; it can never "
        "fail the build (always-skip guard or continue-on-error)"
    )


def test_matlab_commented_job_block_is_removed() -> None:
    text = _ci_text()
    assert "matlab-tests" not in text, "commented-out matlab-tests block is dead code"
    assert "matlab-actions" not in text


def test_merge_conflict_marker_guard_runs_exactly_once() -> None:
    assert _ci_text().count("Reject Raw Merge Conflict Markers") == 1, (
        "the grep guard belongs to the static-checks lane only; the e2e copy "
        "was a byte-identical duplicate (DRY, AGENTS.md §5a)"
    )


def test_static_checks_still_rejects_raw_conflict_markers() -> None:
    text = _ci_text()
    static_lane = text.split("  tests:", maxsplit=1)[0]
    assert "Reject Raw Merge Conflict Markers" in static_lane


def test_real_frontend_and_site_health_enforcement_stays_in_deploy() -> None:
    deploy = DEPLOY_WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "scripts/sync_frontend_assets.py --check" in deploy, (
        "deploy-website.yml is the only real frontend-asset-sync gate once the "
        "always-skip ci-standard copy is retired"
    )
    assert "src.tools.check_site_health --fail-on broken" in deploy


def test_quality_gate_lane_contract_is_untouched() -> None:
    text = _ci_text()
    assert "needs: [pick-runner, static-checks, tests, js-tests, e2e-tests]" in text
    assert (
        "scripts/sync_frontend_assets.py" in text
    ), "the e2e Sync Frontend Assets build step must remain"
