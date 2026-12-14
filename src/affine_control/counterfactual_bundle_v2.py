"""Fail-closed JSON Schema gate for ``affinedrift.counterfactual-bundle/v2`` payloads.

The schema fixes the bundle's shape, operand signatures and provenance; the
semantic energy and matched-input invariants live in
``src.affine_control.rollout_ledger_conservation``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, cast

from jsonschema import Draft202012Validator

__all__ = [
    "CounterfactualBundleSchemaError",
    "SCHEMA_PATH",
    "validate_counterfactual_bundle",
]

SCHEMA_PATH: Final[Path] = (
    Path(__file__).resolve().parents[2] / "data" / "ztcf" / "counterfactual_bundle_v2.schema.json"
)
_MAX_REPORTED_ERRORS: Final[int] = 5


class CounterfactualBundleSchemaError(ValueError):
    """Raised when a v2 bundle violates the normative JSON Schema."""


@lru_cache(maxsize=1)
def _load_schema() -> Mapping[str, Any]:
    """Read the normative schema from disk and reject a malformed document."""
    raw: object = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise CounterfactualBundleSchemaError("schema root must be a JSON object")
    Draft202012Validator.check_schema(raw)
    return cast("Mapping[str, Any]", raw)


def validate_counterfactual_bundle(payload: Mapping[str, object]) -> None:
    """Validate one v2 bundle, failing closed on any schema breach.

    Raises:
        CounterfactualBundleSchemaError: if *payload* is not a mapping or violates
            the schema; the message lists up to five sorted error paths.
    """
    if not isinstance(payload, Mapping):
        raise CounterfactualBundleSchemaError("bundle must be a mapping")
    validator = Draft202012Validator(_load_schema())
    errors = sorted(
        validator.iter_errors(payload),
        key=lambda error: [str(part) for part in error.absolute_path],
    )
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors[:_MAX_REPORTED_ERRORS]
        )
        raise CounterfactualBundleSchemaError(details)
