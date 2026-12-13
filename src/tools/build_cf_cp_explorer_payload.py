#!/usr/bin/env python3
"""Project a verified reproducibility bundle into the CF/CP explorer payload (#5917, WP-6).

The payload is the data contract shared by the Quarto article and the
self-hosted OJS/JS explorer. Every value comes from a bundle that passed
``scripts.verify_reproducibility_bundle.py``; the only derived quantity is the
arithmetic difference between a paired CF and CP declared result.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict

from scripts.verify_reproducibility_bundle import load_manifest, verify_bundle_dir

EXPLORER_SCHEMA = "affinedrift/cf-cp-explorer/v1"
CF_PREFIX = "cf_"
CP_PREFIX = "cp_"


class ExplorerPayloadError(RuntimeError):
    """Raised when a verified bundle cannot be projected into explorer rows."""


class DeclaredResult(TypedDict):
    """One declared bundle result, as written by the bundle author."""

    name: str
    value: float
    absolute_tolerance: float
    unit: str


def _text(value: object, label: str) -> str:
    """Return a non-empty string field, or raise for a malformed one."""
    if not isinstance(value, str) or not value:
        raise ExplorerPayloadError(f"{label} must be a non-empty string")
    return value


def _number(value: object, label: str) -> float:
    """Return a numeric field as float, rejecting booleans and non-numbers."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExplorerPayloadError(f"{label} must be a number")
    return float(value)


def load_declared_results(manifest: dict[str, Any]) -> list[DeclaredResult]:
    """Read declared results, rejecting names that would make pairing ambiguous."""
    entries = manifest.get("declared_results")
    if not isinstance(entries, list):
        raise ExplorerPayloadError("declared_results must be an array")
    results: list[DeclaredResult] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ExplorerPayloadError("declared result must be an object")
        name = _text(entry.get("name"), "declared result name")
        results.append(
            {
                "name": name,
                "value": _number(entry.get("value"), f"value for {name}"),
                "absolute_tolerance": _number(entry.get("absolute_tolerance"), f"tolerance {name}"),
                "unit": _text(entry.get("unit"), f"unit for {name}"),
            }
        )
    names = [result["name"] for result in results]
    if len(set(names)) != len(names):
        raise ExplorerPayloadError(f"duplicate declared result names: {sorted(names)}")
    return sorted(results, key=lambda result: result["name"])


def _declared_summary(result: DeclaredResult) -> dict[str, Any]:
    """Keep only the declared fields the explorer displays."""
    return {
        "name": result["name"],
        "value": result["value"],
        "absolute_tolerance": result["absolute_tolerance"],
    }


def _comparison(metric: str, cf: DeclaredResult, cp: DeclaredResult) -> dict[str, Any]:
    """Build one CF/CP comparison row, rejecting pairs with different units."""
    if cf["unit"] != cp["unit"]:
        raise ExplorerPayloadError(f"metric '{metric}' pairs different units")
    difference = cf["value"] - cp["value"]
    return {
        "metric": metric,
        "cf": _declared_summary(cf),
        "cp": _declared_summary(cp),
        "unit": cf["unit"],
        "difference": difference,
        "relative_difference": None if cp["value"] == 0 else difference / abs(cp["value"]),
    }


def build_comparisons(results: list[DeclaredResult]) -> list[dict[str, Any]]:
    """Pair ``cf_<metric>`` with ``cp_<metric>``; unpaired results stay uncompared."""
    paired: dict[str, dict[str, DeclaredResult]] = {}
    for result in results:
        for prefix, regime in ((CF_PREFIX, "cf"), (CP_PREFIX, "cp")):
            metric = result["name"].removeprefix(prefix)
            if metric and metric != result["name"]:
                paired.setdefault(metric, {})[regime] = result
    return [
        _comparison(metric, pair["cf"], pair["cp"])
        for metric, pair in sorted(paired.items())
        if {"cf", "cp"} <= pair.keys()
    ]


def build_explorer_payload(bundle_root: Path) -> dict[str, Any]:
    """Verify the bundle, then project it; a failed verification projects nothing."""
    report = verify_bundle_dir(bundle_root)
    manifest = load_manifest(bundle_root)
    source = manifest.get("source")
    if not isinstance(source, dict):
        raise ExplorerPayloadError("source must be an object")
    results = load_declared_results(manifest)
    return {
        "schema": EXPLORER_SCHEMA,
        "bundle_id": report.bundle_id,
        "protocol_id": _text(manifest.get("protocol_id"), "protocol_id"),
        "source": {
            "repository": _text(source.get("repository"), "source repository"),
            "commit": _text(source.get("commit"), "source commit"),
        },
        "results": results,
        "comparisons": build_comparisons(results),
    }


def write_explorer_payload(bundle_root: Path, output_path: Path) -> dict[str, Any]:
    """Write the payload only after it is fully built, so failures leave no partial file."""
    payload = build_explorer_payload(bundle_root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload
