"""Fail-closed float64 energy-ledger verifier for the #5911 matched rollout views.

Checks an ``affinedrift.counterfactual-bundle/v2`` rollout against
REQ/INV/ENS-5911-E1..E3: instantaneous ztcf/1 + zvcf/2 ledger closure,
single-gravity-count parity, cumulative work-energy and passivity, and the
matched-input anti-stacking rule.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, cast

import numpy as np
from numpy.typing import ArrayLike, NDArray

from src.affine_control.shaft_flex_counterfactuals import (
    CONTACT_HOLD,
    PlanarShaftFlexPlant,
    compute_instantaneous_operators,
    held_reaction_ledger,
    normal_compliances,
    recorded_energy,
    replay_contact_step,
    tip_position,
)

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
_SERIES_FIELDS: Final[tuple[str, ...]] = (
    "t",
    "E_mech",
    "E_dot",
    "P_joint",
    "P_diss",
    "P_ext",
    "contact_force_N",
    "W_impulse_J",
)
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
_REPLAY_STATE_TOL: Final[float] = 1e-9
_LOSSLESS_DRIFT_TOL: Final[float] = 1e-11
_MIN_ACCEL_SCALE: Final[float] = 1.0  # rad/s^2; below it a closure tolerance is absolute
OPERATOR_RECOMPUTE_TOL: Final[float] = _ACCEL_CLOSURE_TOL  # row-scaled per #6361/#6362
PLANT_OPERATOR_CHECK_ID: Final[str] = "plant_operator_recompute"
STATUS_VERIFIED: Final[str] = "VERIFIED"
STATUS_IDENTITIES_ONLY: Final[str] = "IDENTITIES_ONLY"
_OPERATOR_CHANNEL_MAP: Final[tuple[tuple[str, str], ...]] = (
    ("ztcf", "ztcf_1"),
    ("zvcf", "zvcf_2"),
    ("zvbl", "zvbl_1"),
    ("zvcp", "zvcp_1"),
    ("a_total", "qddot_total"),
    ("a_zv_full", "zvcp_1"),
)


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
    ``max_impulse_work_err_J`` is 0.0 on the plantless path, which cannot rebuild
    the impulse ledger. ``operators_recomputed`` is ``True`` (and
    ``verification_status`` is ``"VERIFIED"``) only when a ``plant`` was given and
    at least one wall-free sample had its operators recomputed against it; otherwise
    ``verification_status`` is ``"IDENTITIES_ONLY"``.
    """

    ok: bool
    max_accel_closure_err: float
    max_power_rate_err_W: float
    max_energy_work_err_J: float
    max_lossless_drift_J: float
    max_u_diff: float
    max_impulse_work_err_J: float
    operators_recomputed: bool = False
    operator_samples_recomputed: int = 0
    max_operator_recompute_err: float = 0.0
    checks_run: tuple[str, ...] = ()
    verification_status: str = STATUS_IDENTITIES_ONLY


def _require(payload: Mapping[str, object], name: str) -> object:
    """Return ``payload[name]``, failing closed when a REQ-5911 precondition omits it."""
    if name not in payload:
        raise RolloutContractError(f"{name} is required by the v2 rollout ledger")
    return payload[name]


def _flag(payload: Mapping[str, object], name: str) -> bool:
    """Return a declared boolean flag, rejecting non-bool values."""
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
    """Return the largest absolute residual in *array* as an infinity norm."""
    return float(np.max(np.abs(array)))


def _validate_header(payload: Mapping[str, object]) -> None:
    """Enforce the REQ-5911-E2 identity, enum and canonical-signature preconditions."""
    if _require(payload, "schema_version") != SCHEMA_VERSION:
        raise RolloutContractError(f"schema_version must be {SCHEMA_VERSION}")
    if _require(payload, "control_hold") != CONTACT_HOLD:
        raise RolloutContractError(f"control_hold must declare {CONTACT_HOLD!r}, never inferred")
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
    _require_non_negative_channels(fields)
    _validate_shapes(len(grid), fields)
    return fields


def _require_non_negative_channels(fields: _Channels) -> None:
    """Enforce REQ-5911-E1 DbC: the impulse ledger channels are never negative."""
    for name in ("contact_force_N", "W_impulse_J"):
        if float(np.min(fields[name])) < 0.0:
            raise RolloutContractError(f"{name} must be non-negative")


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


def _power_rate_residuals(fields: _Channels) -> NDArray[np.float64]:
    """Return ``E_dot - (P_joint - P_diss + P_ext)`` per sample in watts."""
    return fields["E_dot"] - (fields["P_joint"] - fields["P_diss"] + fields["P_ext"])


def acceleration_closure(
    total: ArrayLike, left: ArrayLike, zvcf: ArrayLike, tol: float
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Return the residual and bound [rad/s^2] of ``total = left + zvcf`` for each row (#6361).

    The residual is ``||total - (left + zvcf)||_inf`` and the bound is ``tol * max(1, s)``
    with ``s`` the largest absolute entry of the row's three operands. Round-off scales
    with ``s``, so a fixed bound refuses valid high loads. The floor of 1 rad/s^2 keeps
    ``tol`` absolute for small rows. The norm runs over one row, because a small entry is
    the difference of large ones, and never over several, so no row loosens another.

    Args:
        total, left, zvcf: finite equal-shape operands [rad/s^2], coordinates on the last axis.
        tol: positive dimensionless tolerance; the absolute limit [rad/s^2] at the floor.
    Returns:
        Residuals and bounds without the last axis. A row closes only when
        ``residual <= bound``, which is false for NaN.
    """
    lhs, base, control = (np.asarray(x, dtype=np.float64) for x in (total, left, zvcf))
    residual = np.asarray(np.max(np.abs(lhs - (base + control)), axis=-1))
    scale = np.max(np.abs(np.stack((lhs, base, control))), axis=(0, -1))
    return residual, np.asarray(tol * np.maximum(_MIN_ACCEL_SCALE, scale))


def _require_accel_closure(
    label: str, operands: tuple[ArrayLike, ArrayLike, ArrayLike], tol: float
) -> float:
    """Refuse the first sample outside its own bound; return the worst raw residual."""
    residual, bound = acceleration_closure(*operands, tol)
    outside = np.flatnonzero(~(residual <= bound))
    if len(outside):
        k = int(outside[0])
        raise EnergyConservationError(
            f"{label} failed at sample {k}: residual {residual[k]} rad/s^2 exceeds {bound[k]}"
        )
    return float(np.max(residual))


def _check_instantaneous(fields: _Channels) -> tuple[float, float]:
    """Enforce INV-5911-E1 and passivity; return the worst closure and rate residuals."""
    zvcf = fields["zvcf"]
    closure = _require_accel_closure(
        "zvcf/2 ledger closure", (fields["a_total"], fields["ztcf"], zvcf), _ACCEL_CLOSURE_TOL
    )
    parity = _require_accel_closure(
        "single-gravity-count parity",
        (fields["a_zv_full"], fields["zvbl"], zvcf),
        _GRAVITY_PARITY_TOL,
    )
    rate = _peak(_power_rate_residuals(fields))
    if rate > _POWER_RATE_TOL:
        raise EnergyConservationError(f"power-rate closure failed: |E_dot - P_net| = {rate} W")
    dissipation = float(np.min(fields["P_diss"]))
    if dissipation < _MIN_DISSIPATION_W:
        raise EnergyConservationError(f"negative dissipation violates passivity: {dissipation} W")
    return max(closure, parity), rate


def cumulative_per_episode(
    contact_force: NDArray[np.float64], event_work: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Return the event work accumulated per contact episode, zero outside one.

    A contact episode is a maximal run of samples with a strictly positive
    recorded normal force; the running total restarts when the run ends.
    """
    cumulative = np.zeros(len(contact_force), dtype=np.float64)
    running = 0.0
    for row, force in enumerate(contact_force):
        running = running + float(event_work[row]) if force > 0.0 else 0.0
        cumulative[row] = running
    return cumulative


def _recomputed_impulse_events(
    fields: _Channels, plant: PlanarShaftFlexPlant
) -> NDArray[np.float64]:
    """Rebuild the per-sample impulse work from the recorded force history alone.

    Each recorded force spike spans the interval ending at its sample; the
    impulse it delivers is ``force_N * interval_s`` and the energy it removed is
    ``impulse^2 / (2 * effective_mass)`` with the wall compliance
    ``J M^-1 J^T`` evaluated at the recorded configuration.
    """
    times = fields["t"]
    intervals = np.diff(times)
    dt = np.concatenate((intervals[:1], intervals)) if len(intervals) else np.ones(1)
    return 0.5 * (fields["contact_force_N"] * dt) ** 2 * normal_compliances(plant, fields["q"])


def _verify_contact_events(
    payload: Mapping[str, object],
    fields: _Channels,
    plant: PlanarShaftFlexPlant,
    switch_index: int,
    per_event: NDArray[np.float64],
) -> float:
    """Bind every recorded event to the state and energy records by replaying its step.

    The force-history identity alone is self-attested, so each interval ending at
    a recorded force is re-integrated from its recorded start state: the end
    state, both end-point energies and the removed work must all match. Returns
    the largest removed-work deviation in joules.
    """
    rows = np.flatnonzero(fields["contact_force_N"] > 0.0)
    if not len(rows):
        return 0.0
    if payload["contact_convention"] != "resolved_contact":
        raise EnergyConservationError("impulse events are only valid under resolved_contact")
    if int(rows[0]) <= switch_index:
        raise EnergyConservationError("impulse event recorded before the wall exists")
    times, q, v = fields["t"], fields["q"], fields["v"]
    wall_x = tip_position(plant, q[switch_index])
    preload_J = float(np.asarray(payload["initial_preload_J"]))
    worst = 0.0
    for row in rows:
        start = int(row) - 1
        next_q, next_v, energy_J, removal_J = replay_contact_step(
            plant,
            q[start],
            v[start],
            fields["u_ref"][start],
            preload_J,
            wall_x,
            float(times[row] - times[start]),
        )
        state_err = max(_peak(next_q - q[row]), _peak(next_v - v[row]))
        if removal_J <= 0.0 or state_err > _REPLAY_STATE_TOL:
            raise EnergyConservationError(f"impulse event at sample {row} does not replay")
        start_J = recorded_energy(plant, q[start], v[start], preload_J)
        energy_err = max(
            abs(energy_J - float(fields["E_mech"][row])),
            abs(start_J - float(fields["E_mech"][start])),
        )
        work_err = abs(float(per_event[row]) - removal_J)
        if max(energy_err, work_err) > _WORK_ENERGY_TOL:
            raise EnergyConservationError(
                f"impulse event at sample {row} does not close: {max(energy_err, work_err)} J"
            )
        worst = max(worst, work_err)
    return worst


def _interval_weights(nodes: NDArray[np.float64], lo: float, hi: float) -> NDArray[np.float64]:
    """Return the exact quadrature weights integrating each Lagrange basis on [lo, hi].

    The basis is built on the window's own coordinate ``(t - nodes[0]) / width``:
    on absolute times the antiderivative difference cancels catastrophically once
    the node spacing is small against the time value (#6342).
    """
    origin, width = float(nodes[0]), float(nodes[-1] - nodes[0])
    nodes = (nodes - origin) / width
    lo, hi = (lo - origin) / width, (hi - origin) / width
    weights = np.empty(len(nodes), dtype=np.float64)
    for i in range(len(nodes)):
        basis = np.array([1.0], dtype=np.float64)
        for j in range(len(nodes)):
            if j != i:
                scaled = np.array([1.0, -nodes[j]], dtype=np.float64) / (nodes[i] - nodes[j])
                basis = np.convolve(basis, scaled).astype(np.float64)
        integral = np.polyint(basis).astype(np.float64)
        weights[i] = width * float(np.polyval(integral, hi) - np.polyval(integral, lo))
    return cast("NDArray[np.float64]", weights)


def _interval_integrals(
    times: NDArray[np.float64], values: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Integrate *values* over each sample interval with a clamped cubic window.

    Fourth-order on smooth rows, so a zero-order-held input times the integrated
    state reproduces the kernel's exact interval work.
    """
    count = len(times)
    out = np.empty((max(count - 1, 0), *values.shape[1:]), dtype=np.float64)
    for index in range(count - 1):
        left = max(index - 1, 0)
        window = times[left : min(left + 4, count)]
        weights = _interval_weights(window, float(times[index]), float(times[index + 1]))
        out[index] = np.tensordot(weights, values[left : left + len(window)], axes=(0, 0))
    return out


def _split_dissipation(
    fields: _Channels, plant: PlanarShaftFlexPlant, switch_index: int
) -> NDArray[np.float64]:
    """Integrate ``P_diss`` over each interval without a window crossing the switch.

    Engaging a held reaction jumps the acceleration, so ``P_diss = d v^2`` has a
    kink there. A side with a single interval has too few nodes for a cubic; it
    uses the quadratic through both nodes and the recorded slope ``2 d v a`` at
    its first node, which lies on that side of the kink.
    """
    times, power = fields["t"], fields["P_diss"]
    parts = []
    for side in (slice(None, switch_index + 1), slice(switch_index, None)):
        t, p = times[side], power[side]
        part = _interval_integrals(t, p)
        if len(t) == _MIN_SAMPLES:
            step = float(t[1] - t[0])
            rate, accel = fields["v"][side][0, 1], fields["a_total"][side][0, 1]
            slope = 2.0 * plant.d_shaft_Nm_s_per_rad * float(rate * accel)
            part[0] = step * (2.0 * p[0] + p[1]) / 3.0 + step**2 * slope / 6.0
        parts.append(part)
    return np.concatenate(parts)


def _held_reaction_work(
    payload: Mapping[str, object],
    fields: _Channels,
    plant: PlanarShaftFlexPlant,
    switch_index: int,
) -> NDArray[np.float64] | None:
    """Return the exact per-interval work of a frozen reaction, or None if none is held.

    The multiplier is rebuilt from the recorded switch state, never from
    ``P_ext``, so no quadrature crosses the jump at the switch. ``P_ext`` must
    reproduce the held power from the switch on and be zero before it. A switch
    at the last sample has no interval left to act on and holds nothing.
    """
    if payload["contact_convention"] != "frozen_reaction":
        return None
    power = np.zeros(len(fields["t"]), dtype=np.float64)
    work = np.zeros(len(power) - 1, dtype=np.float64)
    if switch_index < len(work):
        power[switch_index:], work[switch_index:] = held_reaction_ledger(
            plant,
            fields["q"][switch_index:],
            fields["v"][switch_index:],
            fields["u_ref"][switch_index],
            float(np.asarray(payload["initial_preload_J"])),
        )
    mismatch = _peak(fields["P_ext"] - power)
    if mismatch > _POWER_RATE_TOL:
        raise EnergyConservationError(f"P_ext is not the held reaction power: {mismatch} W")
    return work


def _zero_order_increments(
    fields: _Channels,
    plant: PlanarShaftFlexPlant,
    switch_index: int,
    held_work: NDArray[np.float64] | None,
) -> NDArray[np.float64]:
    """Return per-interval net work from the records under the declared zero-order hold.

    ``u_ref`` holds its sample value across the interval starting there, so with
    ``qdot = v`` the exact joint work is ``u dot delta q`` - a node-product
    quadrature would only approximate it. ``held_work`` is the exact work of a
    frozen reaction, whose dissipation is integrated on each side of the switch. A
    resolved reaction (``held_work`` None) starts at its switch sample, so the
    interval ending there carries no contact work. Node powers integrate per
    interval at fourth order.
    """
    joint = cast(
        "NDArray[np.float64]",
        np.einsum("ki,ki->k", fields["u_ref"][:-1], np.diff(fields["q"], axis=0)),
    )
    if held_work is not None:
        return joint - _split_dissipation(fields, plant, switch_index) + held_work
    external = _interval_integrals(fields["t"], fields["P_ext"])
    if 0 < switch_index < len(fields["t"]):
        external[switch_index - 1] = 0.0
    return joint - _interval_integrals(fields["t"], fields["P_diss"]) + external


def _require_no_held_reaction(payload: Mapping[str, object], fields: _Channels) -> None:
    """Enforce the plantless precondition: the held multiplier needs a plant to rebuild."""
    if payload["contact_convention"] == "frozen_reaction" and _peak(fields["P_ext"]) > 0.0:
        raise RolloutContractError("a plant is required to verify a held frozen reaction (P_ext)")


def _resolve_impulse_ledger(
    fields: _Channels, plant: PlanarShaftFlexPlant | None
) -> tuple[NDArray[np.float64] | None, float]:
    """Rebuild the impulse ledger from the force history, or reject unverifiable records.

    Returns the per-event impulse work array (``None`` on the plantless path)
    used by the energy balance, and the largest deviation between the
    per-episode recomputation and the declared ``W_impulse_J`` channel, which
    must stay inside the 1e-9 J work-energy budget: a forged record or a
    mis-reset episode is rejected here.
    """
    if plant is None:
        if _peak(fields["contact_force_N"]) > 0.0:
            raise RolloutContractError(
                "a recorded contact force needs a plant for independent recomputation"
            )
        if _peak(fields["W_impulse_J"]) > 0.0:
            raise EnergyConservationError("impulse work was declared without any contact force")
        return None, 0.0
    per_event = _recomputed_impulse_events(fields, plant)
    identity_err = _peak(
        cumulative_per_episode(fields["contact_force_N"], per_event) - fields["W_impulse_J"]
    )
    if identity_err > _WORK_ENERGY_TOL:
        raise EnergyConservationError(
            f"impulse work does not close against the recorded force history: {identity_err} J"
        )
    return per_event, identity_err


def _switch_index(payload: Mapping[str, object], fields: _Channels) -> int:
    """Return the first sample at or after the declared switch time."""
    switch_time = float(np.asarray(_require(payload, "switch_time_s")))
    return int(np.searchsorted(fields["t"], switch_time - _POWER_RATE_TOL))


def _cumulative_residuals(
    fields: _Channels,
    plant: PlanarShaftFlexPlant | None,
    switch_index: int,
    impulse_events: NDArray[np.float64] | None,
    held_work: NDArray[np.float64] | None,
) -> NDArray[np.float64]:
    """Return the running work-energy residual per sample in joules, zero at sample 0.

    With ``plant`` the balance is rebuilt from the fundamental records under the
    declared zero-order hold; the interval ending at a recorded impulse event
    carries a velocity discontinuity no node quadrature may cross, so that
    interval is excluded here and verified instead by the step replay in
    :func:`_verify_contact_events`.
    """
    step_drift = np.diff(fields["E_mech"])
    if plant is None:
        power = fields["P_joint"] - fields["P_diss"] + fields["P_ext"]
        increments = 0.5 * np.diff(fields["t"]) * (power[1:] + power[:-1])
        residual = step_drift - increments
    else:
        residual = step_drift - _zero_order_increments(fields, plant, switch_index, held_work)
        if impulse_events is not None:
            events = impulse_events[1:]
            residual = np.where(events > 0.0, 0.0, residual + events)
    return np.concatenate(([0.0], np.cumsum(residual)))


def _check_cumulative(fields: _Channels, residuals: NDArray[np.float64]) -> tuple[float, float]:
    """Enforce INV-5911-E2; return the work-energy error and the observed drift."""
    work_err = _peak(residuals)
    if work_err > _WORK_ENERGY_TOL:
        raise EnergyConservationError(f"cumulative work-energy balance failed: {work_err} J")
    drift = np.concatenate(([0.0], np.cumsum(np.diff(fields["E_mech"]))))
    return work_err, _peak(drift)


def _check_lossless_limit(payload: Mapping[str, object], fields: _Channels, drift: float) -> None:
    """Enforce the lossless unforced limit of INV-5911-E2 when the bundle claims it."""
    if not _flag(payload, "lossless"):
        return
    for name in ("u_ref", "P_diss", "P_ext", "contact_force_N", "W_impulse_J"):
        if _peak(fields[name]) != 0.0:
            raise EnergyConservationError(f"lossless bundle declares nonzero {name}")
    if drift > _LOSSLESS_DRIFT_TOL:
        raise EnergyConservationError(f"lossless drift {drift} J exceeds {_LOSSLESS_DRIFT_TOL} J")


def power_rate_residuals_W(payload: Mapping[str, object]) -> list[float]:
    """Return the per-sample power residual [W] that INV-5911-E1 bounds."""
    return cast("list[float]", _power_rate_residuals(_load_bundle(payload)).tolist())


def energy_closure_residuals_J(
    payload: Mapping[str, object], *, plant: PlanarShaftFlexPlant
) -> list[float]:
    """Return the per-sample cumulative work-energy residual [J] that INV-5911-E2 bounds.

    The work-energy tolerance is not applied and no contact event is replayed: the series
    is evidence only for a payload that :func:`verify_rollout_ledger_conservation` has
    accepted.

    Raises:
        RolloutLedgerError: if the plant, header, channels or impulse record is invalid,
            or ``P_ext`` is not the power of a declared frozen reaction.
    """
    if not isinstance(plant, PlanarShaftFlexPlant):
        raise RolloutContractError("plant must be a PlanarShaftFlexPlant")
    _validate_header(payload)
    fields = _load_bundle(payload)
    events, _ = _resolve_impulse_ledger(fields, plant)
    switch_index = _switch_index(payload, fields)
    held_work = _held_reaction_work(payload, fields, plant, switch_index)
    residuals = _cumulative_residuals(fields, plant, switch_index, events, held_work)
    return cast("list[float]", residuals.tolist())


def _pre_switch_sample_count(total_samples: int, switch_index: int) -> int:
    """Return wall-free sample count (all samples if switch is at the end, else ``< switch``)."""
    return total_samples if switch_index >= total_samples - 1 else switch_index


def _check_plant_operators(
    payload: Mapping[str, object],
    fields: _Channels,
    plant: PlanarShaftFlexPlant,
    switch_index: int,
) -> tuple[int, float]:
    """Recompute wall-free operators from *plant* within the #6361 row-scaled bound (#6362)."""
    count = _pre_switch_sample_count(len(fields["t"]), switch_index)
    if count == 0:
        return 0, 0.0
    preload_J = float(np.asarray(payload["initial_preload_J"]))
    q_rows, v_rows, u_rows = fields["q"], fields["v"], fields["u_ref"]
    zeros = np.zeros(q_rows.shape[1], dtype=np.float64)
    worst = 0.0
    for k in range(count):
        try:
            expected = compute_instantaneous_operators(
                plant, q_rows[k], v_rows[k], u_rows[k], preload_J
            )
        except ValueError as exc:
            raise RolloutContractError(
                f"plant operator recomputation precondition failed: {exc}"
            ) from exc
        for channel, op_key in _OPERATOR_CHANNEL_MAP:
            res_arr, bound_arr = acceleration_closure(
                fields[channel][k], expected[op_key], zeros, OPERATOR_RECOMPUTE_TOL
            )
            residual, bound = float(res_arr), float(bound_arr)
            if not (np.isfinite(residual) and np.isfinite(bound)):
                raise EnergyConservationError(
                    f"plant operator recomputation failed for channel {channel} at sample {k}: "
                    f"non-finite residual {residual} rad/s^2 against bound {bound}"
                )
            if not residual <= bound:
                raise EnergyConservationError(
                    f"plant operator recomputation failed for channel {channel} at sample {k}: "
                    f"residual {residual} rad/s^2 exceeds {bound}"
                )
            worst = max(worst, residual)
    return count, worst


def verify_rollout_ledger_conservation(
    payload: Mapping[str, object], *, plant: PlanarShaftFlexPlant | None = None
) -> RolloutEnergyReport:
    """Verify one #5911 v2 rollout ledger, failing closed on any contract violation.

    With ``plant``, wall-free operators (``t < switch_time_s``, or all samples when
    ``switch_time_s`` is at the end) are recomputed via
    :func:`compute_instantaneous_operators` within the row-scaled #6361 bound, the
    work-energy balance uses the declared zero-order hold, and impulses are rebuilt
    from the force history. Without ``plant``, operator channels are not recomputed
    (``verification_status == "IDENTITIES_ONLY"``) and contact forces, impulse work,
    or nonzero ``frozen_reaction`` ``P_ext`` are refused.
    """
    if plant is not None and not isinstance(plant, PlanarShaftFlexPlant):
        raise RolloutContractError("plant must be a PlanarShaftFlexPlant")
    _validate_header(payload)
    fields = _load_bundle(payload)
    input_diff = _check_anti_stacking(payload, fields)
    accel_err, power_err = _check_instantaneous(fields)
    switch_index = _switch_index(payload, fields)
    impulse_events, impulse_err = _resolve_impulse_ledger(fields, plant)
    held_work: NDArray[np.float64] | None = None
    operator_samples, operator_err = 0, 0.0
    checks = ["header", "anti_stacking", "instantaneous_identities"]
    if plant is None:
        _require_no_held_reaction(payload, fields)
    else:
        held_work = _held_reaction_work(payload, fields, plant, switch_index)
        operator_samples, operator_err = _check_plant_operators(
            payload, fields, plant, switch_index
        )
        if operator_samples > 0:
            checks.append(PLANT_OPERATOR_CHECK_ID)
        if impulse_events is not None:
            impulse_err = max(
                impulse_err,
                _verify_contact_events(payload, fields, plant, switch_index, impulse_events),
            )
    residuals = _cumulative_residuals(fields, plant, switch_index, impulse_events, held_work)
    work_err, drift = _check_cumulative(fields, residuals)
    _check_lossless_limit(payload, fields, drift)
    checks.append("cumulative_work_energy")
    recomputed = operator_samples > 0
    return RolloutEnergyReport(
        ok=True,
        max_accel_closure_err=accel_err,
        max_power_rate_err_W=power_err,
        max_energy_work_err_J=work_err,
        max_lossless_drift_J=drift,
        max_u_diff=input_diff,
        max_impulse_work_err_J=impulse_err,
        operators_recomputed=recomputed,
        operator_samples_recomputed=operator_samples,
        max_operator_recompute_err=operator_err,
        checks_run=tuple(checks),
        verification_status=STATUS_VERIFIED if recomputed else STATUS_IDENTITIES_ONLY,
    )
