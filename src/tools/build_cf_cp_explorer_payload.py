#!/usr/bin/env python3
"""Project the owner-pinned MORAD bundle into the CF/CP explorer payload (#5917, WP-6).

The payload is the data contract shared by the Quarto article and the
self-hosted OJS/JS explorer. Every value comes from the one bundle the #5915
ingestion gate accepts: bytes that pass ``scripts.verify_reproducibility_bundle.py``
*and* an identity match against the owner approval pin. A verifier-clean bundle
that is not the approved one therefore yields no payload at all, so no unapproved
number can reach a published route. The only derived quantity is the arithmetic
difference between a paired CF and CP declared result.

``assert_explorer_payload`` is the executable contract of that document: it is
the Python counterpart of the JS consumer's ``assertExplorerPayload``, run as a
postcondition here and available to the WP-6 article gate before it renders an
embedded payload. ``serialize_payload`` emits strict JSON only, so the document
the explorer embeds is always accepted by ``JSON.parse``.

The command-line wrapper lives in ``scripts/build_cf_cp_explorer_payload.py``.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, cast

from scripts.verify_reproducibility_bundle import BundleVerificationError
from src.tools.morad_cf_cp_bundle import (
    DEFAULT_BUNDLE_ROOT,
    DEFAULT_PIN_PATH,
    BundleNotIngestedError,
    DeclaredResult,
    MoradCfCpFacts,
    MoradIngestError,
    ingest_bundle,
)
from src.tools.utils.logging_utils import setup_logging

EXPLORER_SCHEMA = "affinedrift/cf-cp-explorer/v1"
CF_PREFIX = "cf_"
CP_PREFIX = "cp_"
RESULT_FIELDS = ("name", "value", "absolute_tolerance", "unit")
FLOAT_REL_TOL = 1e-12


class ExplorerPayloadError(RuntimeError):
    """Raised when the approved bundle cannot be projected into explorer rows."""


def _require_mapping(value: object, label: str) -> dict[str, Any]:
    """Return a string-keyed object, or refuse the document."""
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ExplorerPayloadError(f"{label} must be an object with string keys")
    return cast("dict[str, Any]", value)


def _require_array(value: object, label: str) -> list[Any]:
    """Return a JSON array, or refuse the document."""
    if not isinstance(value, list):
        raise ExplorerPayloadError(f"{label} must be an array")
    return value


def _require_text(value: object, label: str) -> str:
    """Return a non-empty string, or refuse the document."""
    if not isinstance(value, str) or not value:
        raise ExplorerPayloadError(f"{label} must be a non-empty string")
    return value


def _require_number(value: object, label: str) -> float:
    """Return a finite JSON number; booleans are not numbers here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExplorerPayloadError(f"{label} must be a number")
    try:
        number = float(value)
    except OverflowError as error:
        raise ExplorerPayloadError(f"{label} must be finite: integer exceeds float64") from error
    if not math.isfinite(number):
        raise ExplorerPayloadError(f"{label} must be finite")
    return number


def _require_tolerance(value: object, label: str) -> float:
    """Return a finite, non-negative declared tolerance."""
    tolerance = _require_number(value, label)
    if tolerance < 0:
        raise ExplorerPayloadError(f"{label} must be non-negative")
    return tolerance


def _assert_result(entry: object) -> tuple[str, float, float, str]:
    """Validate one declared result entry and return its (name, value, tolerance, unit)."""
    result = _require_mapping(entry, "declared result")
    name = _require_text(result.get("name"), "declared result name")
    value = _require_number(result.get("value"), f"value for {name!r}")
    tolerance = _require_tolerance(result.get("absolute_tolerance"), f"tolerance for {name!r}")
    unit = _require_text(result.get("unit"), f"unit for {name!r}")
    return name, value, tolerance, unit


def _assert_relative(value: object, metric: str, difference: float, cp_value: float) -> None:
    """Refuse a relative difference the row's own numbers do not support."""
    if cp_value == 0:
        if value is not None:
            raise ExplorerPayloadError(
                f"metric {metric!r} must have a null relative difference when cp is zero"
            )
        return
    relative = _require_number(value, f"relative difference for metric {metric!r}")
    expected = difference / abs(cp_value)
    if not math.isfinite(expected):
        raise ExplorerPayloadError(f"metric {metric!r} expected relative difference is not finite")
    if not math.isclose(relative, expected, rel_tol=FLOAT_REL_TOL):
        raise ExplorerPayloadError(
            f"metric {metric!r} relative difference {relative} contradicts {expected}"
        )


def _assert_difference(
    metric: str,
    difference: float,
    values: dict[str, float],
    tolerances: dict[str, float],
) -> None:
    """Refuse a difference that overflows float64 or exceeds a finite combined tolerance."""
    expected = values["cf"] - values["cp"]
    if not math.isfinite(expected):
        raise ExplorerPayloadError(f"metric {metric!r} expected cf-cp is not finite")
    combined_tolerance = tolerances["cf"] + tolerances["cp"]
    if not math.isfinite(combined_tolerance):
        raise ExplorerPayloadError(f"metric {metric!r} combined tolerance is not finite")
    gap = abs(difference - expected)
    if not math.isfinite(gap) or gap > combined_tolerance:
        raise ExplorerPayloadError(
            f"metric {metric!r} difference {difference} contradicts cf-cp {expected}"
        )


def _assert_comparison(entry: object, declared: dict[str, tuple[float, float, str]]) -> str:
    """Validate one comparison row against the declared results; return its metric."""
    row = _require_mapping(entry, "comparison")
    metric = _require_text(row.get("metric"), "comparison metric")
    unit = _require_text(row.get("unit"), f"unit for metric {metric!r}")
    values: dict[str, float] = {}
    tolerances: dict[str, float] = {}
    for regime in ("cf", "cp"):
        label = f"comparison {regime} summary for metric {metric!r}"
        summary = _require_mapping(row.get(regime), label)
        name = _require_text(summary.get("name"), f"{label} name")
        expected_name = f"{CF_PREFIX if regime == 'cf' else CP_PREFIX}{metric}"
        if name != expected_name:
            raise ExplorerPayloadError(f"{label} must cite {expected_name!r}, got {name!r}")
        if name not in declared:
            raise ExplorerPayloadError(f"comparison {metric!r} cites undeclared result {name!r}")
        value, tolerance, declared_unit = declared[name]
        if _require_number(summary.get("value"), f"{label} value") != value:
            raise ExplorerPayloadError(f"{label} diverges from declared result {name!r}")
        if _require_tolerance(summary.get("absolute_tolerance"), f"{label} tolerance") != tolerance:
            raise ExplorerPayloadError(f"{label} tolerance diverges from declared result {name!r}")
        if unit != declared_unit:
            raise ExplorerPayloadError(
                f"unit for metric {metric!r} is {unit!r}, but {name!r} declares {declared_unit!r}"
            )
        values[regime], tolerances[regime] = value, tolerance
    difference = _require_number(row.get("difference"), f"difference for metric {metric!r}")
    _assert_difference(metric, difference, values, tolerances)
    _assert_relative(row.get("relative_difference"), metric, difference, values["cp"])
    return metric


def assert_explorer_payload(payload: object) -> None:
    """Validate the CF/CP explorer document shared by the article and the explorer.

    Pre: ``payload`` is the JSON document emitted by ``project_payload`` (or an
    embedded copy of it). Post: returns None iff the schema, provenance,
    declared facts, referential integrity, and arithmetic are self-consistent;
    every contradiction raises ``ExplorerPayloadError`` so a gate can block a
    render instead of displaying an unsupported number.
    """
    document = _require_mapping(payload, "explorer payload")
    if document.get("schema") != EXPLORER_SCHEMA:
        raise ExplorerPayloadError(f"schema must be {EXPLORER_SCHEMA!r}")
    _require_text(document.get("bundle_id"), "bundle_id")
    _require_text(document.get("protocol_id"), "protocol_id")
    source = _require_mapping(document.get("source"), "source")
    _require_text(source.get("repository"), "source repository")
    _require_text(source.get("commit"), "source commit")
    declared: dict[str, tuple[float, float, str]] = {}
    for entry in _require_array(document.get("results"), "results"):
        name, value, tolerance, unit = _assert_result(entry)
        if name in declared:
            raise ExplorerPayloadError(f"duplicate declared result name: {name!r}")
        declared[name] = (value, tolerance, unit)
    metrics: set[str] = set()
    for entry in _require_array(document.get("comparisons"), "comparisons"):
        metric = _assert_comparison(entry, declared)
        if metric in metrics:
            raise ExplorerPayloadError(f"duplicate comparison metric: {metric!r}")
        metrics.add(metric)
    missing = _paired_metric_names(declared) - metrics
    if missing:
        raise ExplorerPayloadError(f"comparisons are missing paired metric(s): {sorted(missing)}")


def _payload_result(result: DeclaredResult) -> dict[str, Any]:
    """Keep only the declared fields the article and explorer are allowed to display."""
    return {field: getattr(result, field) for field in RESULT_FIELDS}


def _row_summary(result: DeclaredResult) -> dict[str, Any]:
    """Keep only the declared fields repeated inside a comparison row."""
    return {
        "name": result.name,
        "value": result.value,
        "absolute_tolerance": result.absolute_tolerance,
    }


def _require_unique_names(results: Sequence[DeclaredResult]) -> None:
    """Reject names that would make CF/CP pairing ambiguous."""
    names = [result.name for result in results]
    if len(set(names)) != len(names):
        raise ExplorerPayloadError(f"duplicate declared result names: {sorted(names)}")


def _comparison(metric: str, cf: DeclaredResult, cp: DeclaredResult) -> dict[str, Any]:
    """Build one CF/CP comparison row, rejecting mismatched units or float64 overflow."""
    if cf.unit != cp.unit:
        raise ExplorerPayloadError(f"metric '{metric}' pairs different units")
    if not math.isfinite(cf.absolute_tolerance + cp.absolute_tolerance):
        raise ExplorerPayloadError(f"metric '{metric}' combined tolerance is not finite")
    difference = cf.value - cp.value
    if not math.isfinite(difference):
        raise ExplorerPayloadError(f"metric '{metric}' difference is not finite")
    relative = None if cp.value == 0 else difference / abs(cp.value)
    if relative is not None and not math.isfinite(relative):
        raise ExplorerPayloadError(f"metric '{metric}' relative difference is not finite")
    return {
        "metric": metric,
        "cf": _row_summary(cf),
        "cp": _row_summary(cp),
        "unit": cf.unit,
        "difference": difference,
        "relative_difference": relative,
    }


def _split_regime_name(name: str) -> tuple[str, str] | None:
    """Return (regime, metric) for a ``cf_``/``cp_`` prefixed name, else None."""
    for prefix, regime in ((CF_PREFIX, "cf"), (CP_PREFIX, "cp")):
        metric = name.removeprefix(prefix)
        if metric and metric != name:
            return regime, metric
    return None


def _paired_metric_names(names: Iterable[str]) -> set[str]:
    """Return the metrics whose ``cf_`` and ``cp_`` results are both declared."""
    regimes: dict[str, set[str]] = {}
    for name in names:
        split = _split_regime_name(name)
        if split is not None:
            regime, metric = split
            regimes.setdefault(metric, set()).add(regime)
    return {metric for metric, seen in regimes.items() if {"cf", "cp"} <= seen}


def build_comparisons(results: Sequence[DeclaredResult]) -> list[dict[str, Any]]:
    """Pair ``cf_<metric>`` with ``cp_<metric>``; unpaired results stay uncompared."""
    paired: dict[str, dict[str, DeclaredResult]] = {}
    for result in results:
        split = _split_regime_name(result.name)
        if split is not None:
            regime, metric = split
            paired.setdefault(metric, {})[regime] = result
    return [
        _comparison(metric, pair["cf"], pair["cp"])
        for metric, pair in sorted(paired.items())
        if {"cf", "cp"} <= pair.keys()
    ]


def project_payload(facts: MoradCfCpFacts) -> dict[str, Any]:
    """Project approved ingestion facts into the explorer payload.

    Pre: ``facts`` were returned by ``ingest_bundle``, so every value is both
    verifier-checked and owner-pinned. Post: the returned document satisfies
    ``assert_explorer_payload``. Raises ``ExplorerPayloadError`` when the facts
    cannot be paired into unambiguous explorer rows.
    """
    results = sorted(facts.declared_results, key=lambda result: result.name)
    _require_unique_names(results)
    payload = {
        "schema": EXPLORER_SCHEMA,
        "bundle_id": facts.bundle_id,
        "protocol_id": facts.protocol_id,
        "source": {"repository": facts.source_repository, "commit": facts.source_commit},
        "results": [_payload_result(result) for result in results],
        "comparisons": build_comparisons(results),
    }
    assert_explorer_payload(payload)
    return payload


def build_explorer_payload(
    bundle_root: Path, *, pin_path: Path = DEFAULT_PIN_PATH
) -> dict[str, Any]:
    """Return the payload for the pinned bundle, or fail closed.

    Raises ``BundleNotIngestedError`` when nothing is staged,
    ``ProvenanceMismatchError`` for a clean bundle that is not the approved one,
    and ``BundleVerificationError`` for divergent bundle bytes.
    """
    return project_payload(ingest_bundle(bundle_root, pin_path=pin_path))


def serialize_payload(payload: dict[str, Any]) -> str:
    """Render the payload bytes the explorer embeds, deterministically and strictly.

    Pre: ``payload`` satisfies ``assert_explorer_payload`` (checked here).
    Post: the text is standard JSON with no ``NaN``/``Infinity`` extension, so
    the explorer's ``JSON.parse`` always accepts it.
    """
    assert_explorer_payload(payload)
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def write_payload_text(payload: dict[str, Any], output_path: Path) -> None:
    """Write an already-built payload so a failure can never leave a partial file."""
    text = serialize_payload(payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=output_path.parent, prefix=f".{output_path.name}.", suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temp_path, output_path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def write_explorer_payload(
    bundle_root: Path, output_path: Path, *, pin_path: Path = DEFAULT_PIN_PATH
) -> dict[str, Any]:
    """Write the payload for the pinned bundle and return it."""
    payload = build_explorer_payload(bundle_root, pin_path=pin_path)
    write_payload_text(payload, output_path)
    return payload


def main(argv: list[str] | None = None) -> int:
    """Emit the embeddable explorer payload; 0 on facts, 1 on refusal, 2 before ingestion."""
    logger = setup_logging(__name__)
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--bundle-dir", type=Path, default=DEFAULT_BUNDLE_ROOT)
    parser.add_argument("--pin-file", type=Path, default=DEFAULT_PIN_PATH)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="payload JSON embedded by the CF/CP article and explorer",
    )
    args = parser.parse_args(argv)
    try:
        payload = build_explorer_payload(args.bundle_dir, pin_path=args.pin_file)
    except BundleNotIngestedError as error:
        logger.error("NOT INGESTED: %s", error)
        return 2
    except (MoradIngestError, BundleVerificationError, ExplorerPayloadError, OSError) as error:
        logger.error("ERROR: %s", error)
        return 1
    write_payload_text(payload, args.out)
    logger.info(
        "CF/CP explorer payload written to %s: %d result(s), %d comparison(s).",
        args.out,
        len(payload["results"]),
        len(payload["comparisons"]),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
