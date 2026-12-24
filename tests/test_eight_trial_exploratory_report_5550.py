"""Tests for the owner-approved 8-trial exploratory report (#5550)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from src.affine_control.option_a_comparison import run_option_a_comparison
from src.option_a.eight_trial_exploratory_report import (
    EXPLORATORY_TRIAL_COUNT,
    build_exploratory_report,
    render_exploratory_markdown,
)
from src.option_a.ic_grid_a4_thresholds import MIN_IC_COUNT

ROOT = Path(__file__).resolve().parents[1]
REPORT_MD = ROOT / "docs/development/option-a-eight-trial-exploratory-report-2026-12-22.md"


def test_exploratory_report_has_visible_trial_count_and_label() -> None:
    report = build_exploratory_report(run_option_a_comparison())
    assert report.trial_count == EXPLORATORY_TRIAL_COUNT == 8
    markdown = render_exploratory_markdown(report)
    assert "n = 8" in markdown
    assert "exploratory" in markdown.casefold()
    assert "not confirmatory" in markdown.casefold()


def test_exploratory_report_is_per_trial_and_matches_fixture() -> None:
    result = run_option_a_comparison()
    report = build_exploratory_report(result)
    assert len(report.trials) == 8
    for row, source in zip(report.trials, result.trials, strict=True):
        assert row.outcome == source.outcome
        assert row.control_effort == pytest.approx(source.control_effort, rel=1e-12)
        assert row.indeterminate_steps == source.indeterminate_steps
    markdown = render_exploratory_markdown(report)
    for index in range(8):
        assert f"| {index} |" in markdown


def test_exploratory_report_rejects_non_eight_trial_bundles() -> None:
    result = run_option_a_comparison()
    truncated = replace(result, trials=result.trials[:7])
    with pytest.raises(ValueError, match="exactly 8"):
        build_exploratory_report(truncated)


def test_min_ic_count_untouched_by_exploratory_scope() -> None:
    assert MIN_IC_COUNT == 10


def test_committed_exploratory_report_matches_committed_fixture() -> None:
    expected = render_exploratory_markdown(build_exploratory_report(run_option_a_comparison()))
    assert REPORT_MD.read_text(encoding="utf-8") == expected
