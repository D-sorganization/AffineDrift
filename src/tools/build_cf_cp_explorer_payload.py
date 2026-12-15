#!/usr/bin/env python3
"""Project the owner-pinned MORAD bundle into the CF/CP explorer payload (#5917, WP-6).

The payload is the data contract shared by the Quarto article and the
self-hosted OJS/JS explorer. Every value comes from the one bundle the #5915
ingestion gate accepts: bytes that pass ``scripts.verify_reproducibility_bundle.py``
*and* an identity match against the owner approval pin. A verifier-clean bundle
that is not the approved one therefore yields no payload at all, so no unapproved
number can reach a published route. The only derived quantity is the arithmetic
difference between a paired CF and CP declared result.

The command-line wrapper lives in ``scripts/build_cf_cp_explorer_payload.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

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


class ExplorerPayloadError(RuntimeError):
    """Raised when the approved bundle cannot be projected into explorer rows."""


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
    """Build one CF/CP comparison row, rejecting pairs with different units."""
    if cf.unit != cp.unit:
        raise ExplorerPayloadError(f"metric '{metric}' pairs different units")
    difference = cf.value - cp.value
    return {
        "metric": metric,
        "cf": _row_summary(cf),
        "cp": _row_summary(cp),
        "unit": cf.unit,
        "difference": difference,
        "relative_difference": None if cp.value == 0 else difference / abs(cp.value),
    }


def build_comparisons(results: Sequence[DeclaredResult]) -> list[dict[str, Any]]:
    """Pair ``cf_<metric>`` with ``cp_<metric>``; unpaired results stay uncompared."""
    paired: dict[str, dict[str, DeclaredResult]] = {}
    for result in results:
        for prefix, regime in ((CF_PREFIX, "cf"), (CP_PREFIX, "cp")):
            metric = result.name.removeprefix(prefix)
            if metric and metric != result.name:
                paired.setdefault(metric, {})[regime] = result
    return [
        _comparison(metric, pair["cf"], pair["cp"])
        for metric, pair in sorted(paired.items())
        if {"cf", "cp"} <= pair.keys()
    ]


def project_payload(facts: MoradCfCpFacts) -> dict[str, Any]:
    """Project approved ingestion facts into the explorer payload.

    Pre: ``facts`` were returned by ``ingest_bundle``, so every value is both
    verifier-checked and owner-pinned. Raises ``ExplorerPayloadError`` when the
    facts cannot be paired into unambiguous explorer rows.
    """
    results = sorted(facts.declared_results, key=lambda result: result.name)
    _require_unique_names(results)
    return {
        "schema": EXPLORER_SCHEMA,
        "bundle_id": facts.bundle_id,
        "protocol_id": facts.protocol_id,
        "source": {"repository": facts.source_repository, "commit": facts.source_commit},
        "results": [_payload_result(result) for result in results],
        "comparisons": build_comparisons(results),
    }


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
    """Render the payload bytes the explorer embeds, deterministically."""
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def write_payload_text(payload: dict[str, Any], output_path: Path) -> None:
    """Write an already-built payload so a failure can never leave a partial file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(serialize_payload(payload), encoding="utf-8")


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
