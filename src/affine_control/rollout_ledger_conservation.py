"""Fail-closed float64 energy-ledger verifier for the #5911 matched rollout views.

Checks an ``affinedrift.counterfactual-bundle/v2`` rollout against
REQ/INV/ENS-5911-E1..E3: instantaneous ztcf/1 + zvcf/2 ledger closure,
single-gravity-count parity, cumulative work-energy and passivity, and the
matched-input anti-stacking rule.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

_Channels = Mapping[str, NDArray[np.float64]]

SCHEMA_VERSION: Final[str] = "affinedrift.counterfactual-bundle/v2"
LEGACY_ZVCF_SIGNATURE: Final[str] = "zvcf/1"
SOURCE_KINDS: Final[tuple[str, str]] = ("teaching", "upstreamdrift")
CONTACTS: Final[tuple[str, str]] = ("frozen_reaction", "resolved_contact")
CANONICAL_OPERATOR_SIGNATURES: Final[Mapping[str, str]] = {
    "ztcf": "ztcf/1",
    "zvcf": "zvcf/2",
    "zvbl": "zvbl/1",
    "zvcp": "zvcp/1",
}
_LEDGER_FIELDS: Final[tuple[str, ...]] = tuple(CANONICAL_OPERATOR_SIGNATURES)
_SERIES_FIELDS: Final[tuple[str, ...]] = ("t", "E_mech", "E_dot", "P_joint", "P_diss", "P_ext")
_KINEMATIC_FIELDS: Final[tuple[str, ...]] = ("q", "v", "a_total", "a_zv_full")
_STATE_FIELDS: Final[tuple[str, ...]] = _KINEMATIC_FIELDS + _LEDGER_FIELDS
_INITIAL_FIELDS: Final[tuple[str, ...]] = ("x_ref_0", "x_rollout_0")
# A channel naming both rollout branches is a summed superposition, not a matched input.
_STACKED_CHANNEL_TOKENS: Final[tuple[str, str, str]] = ("rollout", "ztcf", "zvcf")
_MIN_SAMPLES: Final[int] = 2
_ACCEL_CLOSURE_TOL: Final[float] = 1e-11
_GRAVITY_PARITY_TOL: Final[float] = 1e-12
_POWER_RATE_TOL: Final[float] = 1e-11
_MIN_DISSIPATION_W: Final[float] = -1e-14
_WORK_ENERGY_TOL: Final[float] = 1e-9
_LOSSLESS_DRIFT_TOL: Final[float] = 1e-11


class RolloutLedgerError(RuntimeError):
    """Base class for every fail-closed #5911 rollout-ledger rejection."""


class RolloutContractError(RolloutLedgerError):
    """Raised when a REQ-5911-E1/E2 precondition on the bundle is violated."""


class LegacyWriteForbiddenError(RolloutContractError):
    """Raised when a payload stamps or emits the read-only ``zvcf/1`` operand."""


class EnergyConservationError(RolloutLedgerError):
    """Raised when an INV-5911-E1/E2 residual exceeds its declared tolerance."""


class RolloutStackingError(RolloutLedgerError):
    """Raised when a rollout violates the INV-5911-E3 matched-input contract."""


@dataclass(frozen=True)
class RolloutEnergyReport:
    """Immutable residuals of a verified rollout ledger (ENS-5911-E1).

    ``ok`` is ``True`` only when every contract closed; violations raise instead.
    The acceleration residual is the worst of the additive-ledger closure and the
    single-gravity-count parity; drift is reported always but bounded only when the
    bundle declares itself lossless.
    """

    ok: bool
    max_accel_closure_err: float
    max_power_rate_err_W: float
    max_energy_work_err_J: float
    max_lossless_drift_J: float
    max_u_diff: float


def _require(payload: Mapping[str, object], name: str) -> object:
    """Return ``payload[name]``, failing closed when a REQ-5911 precondition omits it.

    Args:
        payload: the rollout bundle under verification.
        name: the required top-level channel name.
    Returns:
        object: the raw declared value, unvalidated.
    Raises:
        RolloutContractError: if *name* is absent from *payload*.
    """
    if name not in payload:
        raise RolloutContractError(f"{name} is required by the v2 rollout ledger")
    return payload[name]


def _flag(payload: Mapping[str, object], name: str) -> bool:
    """Return a declared boolean flag, rejecting non-bool values.

    Args:
        payload: the rollout bundle under verification.
        name: the required boolean channel name.
    Returns:
        bool: the validated flag value.
    Raises:
        RolloutContractError: if the channel is missing or is not a bool.
    """
    declared = _require(payload, name)
    if not isinstance(declared, (bool, np.bool_)):
        raise RolloutContractError(f"{name} must be a bool")
    return bool(declared)


def _float_array(name: str, value: object) -> NDArray[np.float64]:
    """Coerce *value* to a finite float64 array, rejecting bool, complex and ragged data."""
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError) as exc:  # ragged or non-coercible input
        raise RolloutContractError(f"{name} must be a numeric array") from exc
    if raw.dtype.kind not in "fiu":
        raise RolloutContractError(f"{name} must be real numeric data, not bool or complex")
    array = np.asarray(raw, dtype=np.float64)
    if not bool(np.all(np.isfinite(array))):
        raise RolloutContractError(f"{name} must be finite")
    return array


def _peak(array: NDArray[np.float64]) -> float:
    """Return the largest absolute residual in *array* as an infinity norm.

    Args:
        array: a non-empty finite float64 residual array.
    Returns:
        float: ``max(abs(array))``.
    """
    return float(np.max(np.abs(array)))


def _validate_header(payload: Mapping[str, object]) -> None:
    """Enforce the REQ-5911-E2 identity, enum and canonical-signature preconditions."""
    if _require(payload, "schema_version") != SCHEMA_VERSION:
        raise RolloutContractError(f"schema_version must be {SCHEMA_VERSION}")
    for name, allowed in (("source_kind", SOURCE_KINDS), ("contact_convention", CONTACTS)):
        declared = _require(payload, name)
        if not isinstance(declared, str) or declared not in allowed:
            raise RolloutContractError(f"{name} must be one of {sorted(allowed)}")
    signatures = _require(payload, "operator_signatures")
    declared_map = dict(signatures) if isinstance(signatures, Mapping) else {}
    stamps = [v for v in (*payload.values(), *declared_map.values()) if isinstance(v, str)]
    if any(LEGACY_ZVCF_SIGNATURE in stamp for stamp in stamps):
        raise LegacyWriteForbiddenError("zvcf/1 is read-only; canonical bundles emit zvcf/2")
    if declared_map != dict(CANONICAL_OPERATOR_SIGNATURES):
        raise RolloutContractError("operator_signatures must be the canonical v2 ledger map")


def _validate_shapes(samples: int, fields: _Channels) -> None:
    """Enforce REQ-5911-E1 shapes so no closure check can close by broadcasting."""
    state = fields["a_total"].shape
    if len(state) != 2 or state[0] != samples:
        raise RolloutContractError("a_total must be a (samples, degrees-of-freedom) array")
    expected = [(n, state) for n in _STATE_FIELDS] + [(n, (samples,)) for n in _SERIES_FIELDS]
    expected += [(n, (2 * state[1],)) for n in _INITIAL_FIELDS]
    for name, shape in expected:
        if fields[name].shape != shape:
            raise RolloutContractError(f"{name} must have shape {shape}")
    inputs = fields["u_ref"]
    if inputs.ndim != 2 or fields["u_rollout"].shape != inputs.shape or inputs.shape[0] != samples:
        raise RolloutContractError("u_ref and u_rollout must be matched (samples, channel) arrays")


def _load_bundle(payload: Mapping[str, object]) -> dict[str, NDArray[np.float64]]:
    """Coerce every declared channel and enforce the REQ-5911-E1 preconditions."""
    names = _SERIES_FIELDS + _KINEMATIC_FIELDS + ("u_ref", "u_rollout") + _INITIAL_FIELDS
    fields = {name: _float_array(name, _require(payload, name)) for name in names}
    components = _require(payload, "ledger_components")
    if not isinstance(components, Mapping):
        raise RolloutContractError("ledger_components must map each operator to an array")
    for key in _LEDGER_FIELDS:
        if key not in components:
            raise RolloutContractError(f"ledger_components.{key} is required")
        fields[key] = _float_array(f"ledger_components.{key}", components[key])
    grid = fields["t"]
    if grid.ndim != 1 or grid.shape[0] < _MIN_SAMPLES:
        raise RolloutContractError(f"t must be a 1-D grid of at least {_MIN_SAMPLES} samples")
    if not bool(np.all(np.diff(grid) > 0.0)):
        raise RolloutContractError("t must be strictly increasing")
    switch_time = _float_array("switch_time_s", _require(payload, "switch_time_s"))
    preload = _float_array("initial_preload_J", _require(payload, "initial_preload_J"))
    if switch_time.ndim != 0 or preload.ndim != 0:
        raise RolloutContractError("switch_time_s and initial_preload_J must be scalars")
    if not grid[0] <= float(switch_time) <= grid[-1]:
        raise RolloutContractError("switch_time_s must lie inside the sampled time grid")
    if float(preload) < 0.0:
        raise RolloutContractError("initial_preload_J must be non-negative")
    _validate_shapes(len(grid), fields)
    return fields


def _check_anti_stacking(payload: Mapping[str, object], fields: _Channels) -> float:
    """Enforce INV-5911-E3 and return the matched-input residual."""
    if _flag(payload, "additive_stacking_allowed"):
        raise RolloutStackingError("additive_stacking_allowed must be False: stacking forbidden")
    derived = sorted(key for key in payload if all(t in key for t in _STACKED_CHANNEL_TOKENS))
    if derived:
        raise RolloutStackingError(f"derived stacking channels {derived} are forbidden")
    input_diff = _peak(fields["u_rollout"] - fields["u_ref"])
    if input_diff != 0.0:
        raise RolloutStackingError(f"matched-input violation: u differs by {input_diff}")
    if not np.array_equal(fields["x_rollout_0"], fields["x_ref_0"]):
        raise RolloutStackingError("matched-input violation: initial states differ")
    return input_diff


def _check_instantaneous(fields: _Channels) -> tuple[float, float]:
    """Enforce INV-5911-E1 and passivity; return the worst closure and rate residuals."""
    closure = _peak(fields["a_total"] - (fields["ztcf"] + fields["zvcf"]))
    if closure > _ACCEL_CLOSURE_TOL:
        raise EnergyConservationError(f"zvcf/2 ledger closure failed: residual {closure} rad/s^2")
    parity = _peak(fields["zvcf"] - (fields["a_zv_full"] - fields["zvbl"]))
    if parity > _GRAVITY_PARITY_TOL:
        raise EnergyConservationError(f"single-gravity-count parity failed: {parity} rad/s^2")
    power = fields["P_joint"] - fields["P_diss"] + fields["P_ext"]
    rate = _peak(fields["E_dot"] - power)
    if rate > _POWER_RATE_TOL:
        raise EnergyConservationError(f"power-rate closure failed: |E_dot - P_net| = {rate} W")
    dissipation = float(np.min(fields["P_diss"]))
    if dissipation < _MIN_DISSIPATION_W:
        raise EnergyConservationError(f"negative dissipation violates passivity: {dissipation} W")
    return max(closure, parity), rate


def _check_cumulative(fields: _Channels) -> tuple[float, float]:
    """Enforce INV-5911-E2; return the work-energy error and the observed drift."""
    drift = np.asarray(fields["E_mech"] - fields["E_mech"][0], dtype=np.float64)
    power = fields["P_joint"] - fields["P_diss"] + fields["P_ext"]
    increments = 0.5 * np.diff(fields["t"]) * (power[1:] + power[:-1])
    work = np.asarray(np.concatenate(([0.0], np.cumsum(increments))), dtype=np.float64)
    work_err = _peak(drift - work)
    if work_err > _WORK_ENERGY_TOL:
        raise EnergyConservationError(f"cumulative work-energy balance failed: {work_err} J")
    return work_err, _peak(drift)


def _check_lossless_limit(payload: Mapping[str, object], fields: _Channels, drift: float) -> None:
    """Enforce the lossless unforced limit of INV-5911-E2 when the bundle claims it."""
    if not _flag(payload, "lossless"):
        return
    for name in ("u_ref", "P_diss", "P_ext"):
        if _peak(fields[name]) != 0.0:
            raise EnergyConservationError(f"lossless bundle declares nonzero {name}")
    if drift > _LOSSLESS_DRIFT_TOL:
        raise EnergyConservationError(f"lossless drift {drift} J exceeds {_LOSSLESS_DRIFT_TOL} J")


def verify_rollout_ledger_conservation(payload: Mapping[str, object]) -> RolloutEnergyReport:
    """Verify one #5911 v2 rollout ledger, failing closed on any contract violation.

    Args:
        payload: an ``affinedrift.counterfactual-bundle/v2`` rollout document.
    Returns:
        RolloutEnergyReport: residuals, each inside its declared tolerance.
    Raises:
        RolloutLedgerError: RolloutContractError or LegacyWriteForbiddenError for a
            REQ-5911-E1/E2 breach, RolloutStackingError for INV-5911-E3, and
            EnergyConservationError for an INV-5911-E1/E2 residual over tolerance.
    """
    _validate_header(payload)
    fields = _load_bundle(payload)
    input_diff = _check_anti_stacking(payload, fields)
    accel_err, power_err = _check_instantaneous(fields)
    work_err, drift = _check_cumulative(fields)
    _check_lossless_limit(payload, fields, drift)
    return RolloutEnergyReport(
        ok=True,
        max_accel_closure_err=accel_err,
        max_power_rate_err_W=power_err,
        max_energy_work_err_J=work_err,
        max_lossless_drift_J=drift,
        max_u_diff=input_diff,
    )
