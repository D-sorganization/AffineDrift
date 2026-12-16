"""Tests for scripts/lighthouse_median_summary.py (AffineDrift #5171 close-out)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lighthouse_median_summary import (
    extract_metrics,
    median_metrics,
    render_markdown,
    summarize_dir,
)


def _report(perf: float, lcp_ms: float, requests: int = 3) -> dict:
    """Build the minimal Lighthouse report shape the summarizer reads."""
    audits = {
        "first-contentful-paint": {"numericValue": 1000.0},
        "largest-contentful-paint": {"numericValue": lcp_ms},
        "total-blocking-time": {"numericValue": 50.0},
        "cumulative-layout-shift": {"numericValue": 0.01},
        "speed-index": {"numericValue": 2000.0},
        "total-byte-weight": {"numericValue": 2048.0},
        "dom-size": {"numericValue": 500.0},
        "network-requests": {"details": {"items": [{}] * requests}},
    }
    categories = {
        "performance": {"score": perf},
        "accessibility": {"score": 1.0},
        "best-practices": {"score": 1.0},
        "seo": {"score": 1.0},
    }
    return {"audits": audits, "categories": categories}


def test_extract_metrics_converts_scores_and_units() -> None:
    metrics = extract_metrics(_report(perf=0.57, lcp_ms=4200.0, requests=7))
    assert metrics["perf"] == 57
    assert metrics["lcp_s"] == pytest.approx(4.2)
    assert metrics["transfer_kib"] == pytest.approx(2.0)
    assert metrics["requests"] == 7
    assert metrics["dom"] == 500


def test_extract_metrics_rejects_report_without_audits() -> None:
    with pytest.raises(ValueError, match="audits"):
        extract_metrics({"categories": {}})


def test_median_metrics_takes_per_metric_median() -> None:
    runs = [extract_metrics(_report(p, lcp)) for p, lcp in ((0.4, 9000), (0.6, 5000), (0.5, 7000))]
    median = median_metrics(runs)
    assert median["perf"] == 50
    assert median["lcp_s"] == pytest.approx(7.0)


def test_median_metrics_requires_runs() -> None:
    with pytest.raises(ValueError, match="at least one"):
        median_metrics([])


def test_summarize_dir_groups_by_page_and_preset(tmp_path: Path) -> None:
    for run, perf in enumerate((0.4, 0.6, 0.5), start=1):
        path = tmp_path / f"home__mobile__{run}.json"
        path.write_text(json.dumps(_report(perf, 5000.0)), encoding="utf-8")
    (tmp_path / "home__desktop__1.json").write_text(
        json.dumps(_report(0.99, 800.0)), encoding="utf-8"
    )
    rows = summarize_dir(tmp_path)
    by_key = {(row["page"], row["preset"]): row for row in rows}
    assert by_key[("home", "mobile")]["runs"] == 3
    assert by_key[("home", "mobile")]["median"]["perf"] == 50
    assert by_key[("home", "desktop")]["runs"] == 1


def test_summarize_dir_rejects_malformed_file_name(tmp_path: Path) -> None:
    (tmp_path / "home-mobile.json").write_text(json.dumps(_report(0.5, 1.0)), encoding="utf-8")
    with pytest.raises(ValueError, match="page__preset__run"):
        summarize_dir(tmp_path)


def test_render_markdown_has_one_row_per_group() -> None:
    rows = [
        {"page": "home", "preset": "mobile", "runs": 3, "median": extract_metrics(_report(0.5, 1))},
    ]
    table = render_markdown(rows)
    lines = table.strip().splitlines()
    assert lines[0].startswith("| Page | Preset | Runs | Perf")
    assert len(lines) == 3
    assert "| home | mobile | 3 | 50 |" in lines[2]
