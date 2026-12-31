"""Tests for scripts/lighthouse_median_summary.py (AffineDrift #5171 close-out)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lighthouse_median_summary import (
    extract_metrics,
    main,
    median_metrics,
    summarize_dir,
)


def _report(perf: float, lcp_ms: float, requests: int = 3) -> dict:
    """Build the minimal Lighthouse report shape the summarizer reads."""
    values = {
        "first-contentful-paint": 1000.0, "largest-contentful-paint": lcp_ms,
        "total-blocking-time": 50.0, "cumulative-layout-shift": 0.01, "speed-index": 2000.0,
        "total-byte-weight": 2048.0, "dom-size": 500.0,
    }  # fmt: skip
    audits: dict = {key: {"numericValue": value} for key, value in values.items()}
    audits["network-requests"] = {"details": {"items": [{}] * requests}}
    scores = {"performance": perf, "accessibility": 1.0, "best-practices": 1.0, "seo": 1.0}
    return {"audits": audits, "categories": {k: {"score": v} for k, v in scores.items()}}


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


def test_median_metrics_rejects_an_extra_metric_in_a_later_run() -> None:
    with pytest.raises(ValueError, match="same metric keys"):
        median_metrics([{"perf": 80.0}, {"perf": 90.0, "seo": 100.0}])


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


def test_main_writes_one_json_line_per_group(tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "home__mobile__1.json").write_text(json.dumps(_report(0.5, 1.0)), encoding="utf-8")
    out = tmp_path / "summary.jsonl"
    assert main([str(reports), str(out)]) == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["page"] == "home"
