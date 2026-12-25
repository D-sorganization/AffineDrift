"""Reproduce-or-retire probe harness for the #6335 mid-span frozen-reaction rejection.

Runs the live gates (:func:`~src.affine_control.counterfactual_teaching_bundle.
build_teaching_bundle` and ``verify_rollout_ledger_conservation``) over the #6335 spec's
parameter axes for a ``frozen_reaction`` switch that fires strictly inside the span while
the wall carries a nonzero held force. The verdict of every cell is the verifier's own
recomputed quantity — never a stored stamp — and the tolerance reported is the gate's own
``_WORK_ENERGY_TOL``, so no probe can silently loosen it.

Axis findings recorded before running (spec section 4; the lane's own values):

* ``integrator`` is degenerate: the kernel exposes exactly one scheme, fixed-step
  classical RK4 with a zero-order-held control.
* ``segments`` is degenerate: a v2 teaching bundle is a single span; the gate has no
  segment-subdivision knob.
* The held-force axis is a multiplier on ``(v0, tau)`` of the disclosure-shaped state;
  the retained reaction itself is emergent (the kernel records no force channel under
  ``frozen_reaction``), so the force scale is only varied where the wall engages.

The verifier fix (#6346) retired the reproduction for all matrix cells but the coarsest
timestep: see ``tests/test_affine_control/test_midspan_switch_rejection_6335.py``.
"""

from __future__ import annotations

import functools
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from src.affine_control.counterfactual_teaching_bundle import (
    TeachingBundleSettings,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    _WORK_ENERGY_TOL,
    RolloutLedgerError,
    verify_rollout_ledger_conservation,
)

BASELINE_STATE: Final[str] = "baseline"
TEACHING_DEFAULT_STATE: Final[str] = "teaching-default"
_STATE_IDS: Final[tuple[str, str]] = (BASELINE_STATE, TEACHING_DEFAULT_STATE)

SPAN_S: Final[float] = 0.025
BASELINE_Q0_RAD: Final[tuple[float, float]] = (0.3, 0.1)
BASELINE_V0_RAD_S: Final[tuple[float, float]] = (-4.0, 1.0)
BASELINE_TAU_NM: Final[tuple[float, float]] = (2.0, -1.0)

TOLERANCE_J: Final[float] = _WORK_ENERGY_TOL
DISCLOSURE_ERROR_MIN_J: Final[float] = 6e-7
DISCLOSURE_ERROR_MAX_J: Final[float] = 2e-3

_BASELINE_DT_S: Final[float] = 1.25e-4
_SWITCH_FRACTIONS: Final[tuple[float, ...]] = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
_FORCE_SCALES: Final[tuple[float, ...]] = (0.0, 0.5, 1.0, 2.0)
_ONE_FACTOR_DT_S: Final[tuple[float, ...]] = (2.5e-3, 2.5e-4, 2.5e-5)
_DT_REFINEMENT_S: Final[tuple[float, ...]] = (2.5e-4, 1.25e-4, 6.25e-5, 3.125e-5)

AXIS_ENUMERATION: Final[Mapping[str, tuple[object, ...]]] = {
    "switch_fraction": _SWITCH_FRACTIONS,
    "force_scale": _FORCE_SCALES,
    "dt_s": (2.5e-3, 2.5e-4, 1.25e-4, 6.25e-5, 3.125e-5, 2.5e-5),
    "integrator": ("rk4_zero_order_hold",),
    "segments": ("single_span",),
    "span_s": (SPAN_S,),
    "state": _STATE_IDS,
}
MATRIX_CELL_COUNT: Final[int] = (
    len(_SWITCH_FRACTIONS) * len(_FORCE_SCALES)
    + len(_ONE_FACTOR_DT_S)
    + 2  # 6.25e-5 and 3.125e-5 refinements; the other two refine cells are in the grid
    + 2  # teaching-default mid-span replications
)

_ERROR_J_RE: Final[re.Pattern[str]] = re.compile(r"([0-9]+\.?[0-9]*(?:[eE][-+]?[0-9]+)?)\s*J")


class MidspanProbeSettingsError(ValueError):
    """Raised when a probe cell violates the harness contract (fail-closed refusal)."""


@dataclass(frozen=True)
class MidspanProbeCell:
    """One probe configuration: which state, where the switch fires, how stiff the grid."""

    state_id: str
    switch_fraction: float
    force_scale: float
    dt_s: float


@dataclass(frozen=True)
class MidspanProbeRecord:
    """Section-1 closing evidence for one cell: verdict, error, tolerance, detail."""

    cell: MidspanProbeCell
    verdict: str
    error_J: float | None
    tolerance_J: float
    detail: str


@dataclass(frozen=True)
class _ProbeState:
    """One named rollout state: start angles, rates, torques and declared preload."""

    q0_rad: tuple[float, float]
    v0_rad_s: tuple[float, float]
    tau_Nm: tuple[float, float]
    initial_preload_J: float


@functools.lru_cache(maxsize=1)
def _base_settings() -> TeachingBundleSettings:
    """Return the shipped teaching settings (plant geometry and default state)."""
    return load_teaching_bundle_settings()


def _scalar(name: str, value: object, low: float, high: float) -> float:
    """Return *value* as a finite float in [low, high], rejecting bools and containers.

    A nested or self-referential sequence is refused here as a non-scalar instead of
    being coerced, so a RecursionError from ``np.asarray`` cannot escape the harness.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MidspanProbeSettingsError(f"{name} must be a real scalar, got {value!r}")
    number = float(value)
    if not math.isfinite(number) or not low <= number <= high:
        raise MidspanProbeSettingsError(
            f"{name} must be finite and inside [{low}, {high}], got {number!r}"
        )
    return number


def _validate(cell: MidspanProbeCell) -> None:
    """Enforce the harness preconditions: known state, fraction in [0, 1], 0 < dt <= span."""
    if not isinstance(cell, MidspanProbeCell):
        raise MidspanProbeSettingsError(f"cell must be a MidspanProbeCell, got {cell!r}")
    if cell.state_id not in _STATE_IDS:
        raise MidspanProbeSettingsError(
            f"state_id must be one of {_STATE_IDS}, got {cell.state_id!r}"
        )
    _scalar("switch_fraction", cell.switch_fraction, 0.0, 1.0)
    _scalar("force_scale", cell.force_scale, 0.0, math.inf)
    dt = _scalar("dt_s", cell.dt_s, 0.0, SPAN_S)
    if dt == 0.0:
        raise MidspanProbeSettingsError("dt_s must be strictly positive")


def _states() -> Mapping[str, _ProbeState]:
    """Return the two probe states; the baseline preload is declared consistently."""
    base = _base_settings()
    stiffness = base.plant.k_shaft_Nm_per_rad
    preload_J = 0.5 * stiffness * (BASELINE_Q0_RAD[1] / 2.0) ** 2
    return {
        BASELINE_STATE: _ProbeState(
            q0_rad=BASELINE_Q0_RAD,
            v0_rad_s=BASELINE_V0_RAD_S,
            tau_Nm=BASELINE_TAU_NM,
            initial_preload_J=preload_J,
        ),
        TEACHING_DEFAULT_STATE: _ProbeState(
            q0_rad=base.q0_rad,
            v0_rad_s=base.v0_rad_s,
            tau_Nm=base.tau_Nm,
            initial_preload_J=base.initial_preload_J,
        ),
    }


def _settings_for(cell: MidspanProbeCell) -> TeachingBundleSettings:
    """Build the validated teaching settings for one probe cell."""
    _validate(cell)
    frac = float(cell.switch_fraction)
    scale = float(cell.force_scale)
    state = _states()[cell.state_id]
    base = _base_settings()
    return TeachingBundleSettings(
        issue="#6335",
        generated_at="midspan-switch-probe",
        plant=base.plant,
        q0_rad=state.q0_rad,
        v0_rad_s=(state.v0_rad_s[0] * scale, state.v0_rad_s[1] * scale),
        tau_Nm=(state.tau_Nm[0] * scale, state.tau_Nm[1] * scale),
        t_start_s=0.0,
        t_end_s=SPAN_S,
        dt_s=float(cell.dt_s),
        initial_preload_J=state.initial_preload_J,
        switch_time_s=frac * SPAN_S,
        contact_convention="frozen_reaction",
    )


def bundle_for_cell(cell: MidspanProbeCell) -> dict[str, object]:
    """Return the gated v2 bundle for one cell (schema and preload gates applied)."""
    return build_teaching_bundle(_settings_for(cell))


def _error_J_from(message: str) -> float | None:
    """Return the first joule magnitude the verifier itself printed, if any."""
    match = _ERROR_J_RE.search(message)
    return float(match.group(1)) if match else None


def classify_bundle(cell: MidspanProbeCell, bundle: Mapping[str, object]) -> MidspanProbeRecord:
    """Classify one assembled bundle with the live conservation verifier."""
    try:
        report = verify_rollout_ledger_conservation(bundle, plant=_base_settings().plant)
    except RolloutLedgerError as error:
        return MidspanProbeRecord(
            cell, "rejected", _error_J_from(str(error)), TOLERANCE_J, str(error)
        )
    return MidspanProbeRecord(cell, "closed", report.max_energy_work_err_J, TOLERANCE_J, "closed")


def run_probe_cell(cell: MidspanProbeCell) -> MidspanProbeRecord:
    """Build one probe bundle and record the verifier's verdict for it."""
    try:
        bundle = bundle_for_cell(cell)
    except RolloutLedgerError as error:
        return MidspanProbeRecord(
            cell, "rejected", _error_J_from(str(error)), TOLERANCE_J, str(error)
        )
    return classify_bundle(cell, bundle)


def _matrix_cells() -> tuple[MidspanProbeCell, ...]:
    """Enumerate every matrix cell before running it (grid, sweeps, refinement, defaults)."""
    grid = [
        MidspanProbeCell(BASELINE_STATE, frac, scale, _BASELINE_DT_S)
        for frac in _SWITCH_FRACTIONS
        for scale in _FORCE_SCALES
    ]
    sweeps = [MidspanProbeCell(BASELINE_STATE, 0.5, 1.0, dt) for dt in _ONE_FACTOR_DT_S]
    known_dt = (_BASELINE_DT_S, *_ONE_FACTOR_DT_S)
    refinement = [
        MidspanProbeCell(BASELINE_STATE, 0.5, 1.0, dt)
        for dt in _DT_REFINEMENT_S
        if dt not in known_dt
    ]
    defaults = [
        MidspanProbeCell(TEACHING_DEFAULT_STATE, frac, 1.0, _BASELINE_DT_S) for frac in (0.25, 0.5)
    ]
    return tuple(grid) + tuple(sweeps) + tuple(refinement) + tuple(defaults)


def probe_matrix() -> tuple[MidspanProbeRecord, ...]:
    """Run the enumerated matrix once and return every cell's evidence record."""
    return tuple(run_probe_cell(cell) for cell in _matrix_cells())
