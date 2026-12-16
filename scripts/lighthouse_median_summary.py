"""Summarize repeated Lighthouse JSON reports as per-page, per-preset medians.

A single Lighthouse run is noisy, especially under simulated mobile throttling,
so before/after comparisons are recorded as the median of several runs. Reports
are read from one directory whose files are named ``<page>__<preset>__<run>.json``.
Usage: ``python3 -m scripts.lighthouse_median_summary <reports_dir> <summary.jsonl>``.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

MS_PER_S = 1000.0
BYTES_PER_KIB = 1024.0
FILE_NAME_PARTS = 3

CATEGORY_KEYS = {
    "perf": "performance",
    "a11y": "accessibility",
    "bp": "best-practices",
    "seo": "seo",
}
SECONDS_AUDITS = {
    "fcp_s": "first-contentful-paint",
    "lcp_s": "largest-contentful-paint",
    "si_s": "speed-index",
}


def _numeric(audits: dict[str, Any], audit_id: str) -> float:
    return float(audits[audit_id]["numericValue"])


def extract_metrics(report: dict[str, Any]) -> dict[str, float]:
    """Return the headline metrics of one Lighthouse report.

    Preconditions: ``report`` has ``audits`` and ``categories`` mappings.
    Postcondition: scores are 0-100, times in seconds (TBT in ms), weight in KiB.
    """
    if "audits" not in report or "categories" not in report:
        raise ValueError("Lighthouse report must contain 'audits' and 'categories'")
    audits, categories = report["audits"], report["categories"]
    metrics = {key: round(categories[cat]["score"] * 100) for key, cat in CATEGORY_KEYS.items()}
    for key, audit_id in SECONDS_AUDITS.items():
        metrics[key] = _numeric(audits, audit_id) / MS_PER_S
    metrics["tbt_ms"] = _numeric(audits, "total-blocking-time")
    metrics["cls"] = _numeric(audits, "cumulative-layout-shift")
    metrics["transfer_kib"] = _numeric(audits, "total-byte-weight") / BYTES_PER_KIB
    metrics["requests"] = len(audits["network-requests"]["details"]["items"])
    metrics["dom"] = _numeric(audits, "dom-size")
    return metrics


def median_metrics(runs: list[dict[str, float]]) -> dict[str, float]:
    """Return the per-metric median across runs that share the same keys."""
    if not runs:
        raise ValueError("median_metrics needs at least one run")
    keys = runs[0].keys()
    if any(run.keys() != keys for run in runs):
        raise ValueError("All runs must report the same metric keys")
    return {key: statistics.median(run[key] for run in runs) for key in keys}


def _group_key(path: Path) -> tuple[str, str]:
    parts = path.stem.split("__")
    if len(parts) != FILE_NAME_PARTS:
        raise ValueError(f"{path.name}: expected file name page__preset__run.json")
    return parts[0], parts[1]


def summarize_dir(reports_dir: Path) -> list[dict[str, Any]]:
    """Group the reports in ``reports_dir`` by (page, preset) and take medians."""
    groups: dict[tuple[str, str], list[dict[str, float]]] = {}
    for path in sorted(reports_dir.glob("*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        groups.setdefault(_group_key(path), []).append(extract_metrics(report))
    return [
        {"page": page, "preset": preset, "runs": len(runs), "median": median_metrics(runs)}
        for (page, preset), runs in groups.items()
    ]


def main(argv: list[str] | None = None) -> int:
    """Write one JSON line per (page, preset) median."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reports_dir", type=Path)
    parser.add_argument("summary_jsonl", type=Path)
    args = parser.parse_args(argv)
    rows = summarize_dir(args.reports_dir)
    lines = "".join(json.dumps(row) + "\n" for row in rows)
    args.summary_jsonl.write_text(lines, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
