"""Instantaneous-Ledger view projection of a v2 teaching bundle (#5911 WP-3).

Maps a gated ``affinedrift.counterfactual-bundle/v2`` payload onto the ledger-only
input of ``validateLedgerViewV2`` in ``js/counterfactual-ledger-rollout.js``. The
bundle carries no branch rollouts, so the view never contains a ``rollouts`` key.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from src.affine_control.counterfactual_bundle_v2 import validate_counterfactual_bundle
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_GENERATOR,
    TEACHING_SOURCE_KIND,
)
from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    RolloutLedgerError,
    energy_closure_residuals_J,
    power_rate_residuals_W,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import PlanarShaftFlexPlant
from src.affine_control.shaft_flex_ledger_parity import (
    COORDINATE_FRAME,
    ENERGY_CLOSURE_TOL_J,
    OPERATOR_TOL,
    POWER_RESIDUAL_TOL_W,
    VIEWER_FLAGS,
)
from src.affine_control.shaft_flex_plant import GENERALIZED_ACCELERATION_UNIT

__all__ = ["LedgerViewProjectionError", "project_ledger_view"]

_HEADER_FIELDS: Final[tuple[str, ...]] = (
    *("schema_version", "source_kind", "contact_convention", "operator_signatures"),
    *("switch_time_s", "initial_preload_J", "additive_stacking_allowed"),
)


class LedgerViewProjectionError(ValueError):
    """Raised when a bundle cannot be shown as an Instantaneous Ledger."""


def _require_teaching_source(bundle: Mapping[str, Any]) -> None:
    """Accept only the teaching builder, whose frame and intent flag are known."""
    if bundle["source_kind"] != TEACHING_SOURCE_KIND:
        raise LedgerViewProjectionError(f"source_kind must be {TEACHING_SOURCE_KIND!r}")
    if bundle["provenance"]["generator"] != TEACHING_GENERATOR:
        raise LedgerViewProjectionError(f"provenance.generator must be {TEACHING_GENERATOR!r}")


def _gated_residuals(
    bundle: Mapping[str, Any], plant: PlanarShaftFlexPlant
) -> tuple[list[float], list[float]]:
    """Run every bundle gate, then return the power [W] and energy [J] residual series."""
    try:
        validate_counterfactual_bundle(bundle)
        _require_teaching_source(bundle)
        if not all(bundle["a_total"]):
            raise LedgerViewProjectionError("a_total rows must be non-empty")
        verify_rollout_ledger_conservation(bundle, plant=plant)
        return power_rate_residuals_W(bundle), energy_closure_residuals_J(bundle, plant=plant)
    except LedgerViewProjectionError:
        raise
    except (ValueError, IndexError, RolloutLedgerError) as error:
        raise LedgerViewProjectionError(f"bundle failed its gates: {error}") from error


def _operator_gap(bundle: Mapping[str, Any], total: object, left: str) -> NDArray[np.float64]:
    """Return ``||total - (left + zvcf)||_inf`` per sample, as the browser computes it."""
    channels = bundle["ledger_components"]
    closed = np.add(channels[left], channels["zvcf"])
    return np.asarray(np.max(np.abs(np.subtract(np.asarray(total), closed)), axis=1))


def _require_closed(label: str, residuals: object, tolerance: float) -> None:
    """Refuse the first row whose residual is not within *tolerance* (NaN included)."""
    outside = np.flatnonzero(~(np.abs(np.asarray(residuals, dtype=np.float64)) <= tolerance))
    if len(outside):
        raise LedgerViewProjectionError(f"row {outside[0]}: {label} residual exceeds {tolerance}")


def project_ledger_view(
    bundle: Mapping[str, object], *, plant: PlanarShaftFlexPlant
) -> dict[str, object]:
    """Return the detached, JSON-ready ledger-only view of one teaching bundle.

    *plant* must be the one that generated *bundle*, which is never mutated.

    Raises:
        LedgerViewProjectionError: if *plant* is not a plant, the bundle fails its schema
            or conservation gate, its source is not the teaching builder, or any row
            exceeds a ledger tolerance. A failed gate is chained as the cause.
    """
    if not isinstance(plant, PlanarShaftFlexPlant):
        raise LedgerViewProjectionError("plant must be a PlanarShaftFlexPlant")
    power, energy = _gated_residuals(bundle, plant)
    source: dict[str, Any] = copy.deepcopy(dict(bundle))
    channels = source["ledger_components"]
    _require_closed("acceleration", _operator_gap(source, source["a_total"], "ztcf"), OPERATOR_TOL)
    _require_closed("zvcp", _operator_gap(source, channels["zvcp"], "zvbl"), OPERATOR_TOL)
    _require_closed("power", power, POWER_RESIDUAL_TOL_W)
    _require_closed("energy", energy, ENERGY_CLOSURE_TOL_J)
    rows = [
        {
            "frame_idx": k,
            "time_s": time_s,
            **{name: channels[name][k] for name in CANONICAL_OPERATOR_SIGNATURES},
            "a_total": source["a_total"][k],
            "power_residual_W": power[k],
            "energy_closure_residual_J": energy[k],
        }
        for k, time_s in enumerate(source["t"])
    ]
    return {
        **{name: source[name] for name in _HEADER_FIELDS},
        "coordinate_frame": COORDINATE_FRAME,
        "acceleration_unit": GENERALIZED_ACCELERATION_UNIT,
        "claims_muscle_intent": VIEWER_FLAGS["claims_muscle_intent"],
        "time_s": source["t"],
        "ledger_rows": rows,
    }
