"""Fail-closed #5911 shaft-flex ledger rows (``schemas/shaft_flex_ledger_row_v1``),
their operator/energy closure, rollout-view parity and deterministic SHA-256 export."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

import numpy as np

from src.affine_control import rollout_ledger_conservation as rlc

ROW_SCHEMA_PATH: Final = Path(__file__).parents[2] / "schemas/shaft_flex_ledger_row_v1.schema.json"
COORDINATE_FRAME: Final[str] = "z_up_rh"
CONDITION_LABEL: Final[str] = "Model-conditioned · Matched-input u(t)"
_VECTOR_FIELDS: Final[tuple[str, ...]] = ("ztcf", "zvcf", "zvbl", "zvcp", "a_total")
_ENERGY_FIELDS: Final[tuple[str, ...]] = ("kinetic_J", "gravity_potential_J", "shaft_elastic_J")
_POWER_FIELDS: Final = ("p_joint_W", "p_diss_W", "p_ext_W", "power_residual_W")
_SCALAR_FIELDS: Final = ("time_s", *_ENERGY_FIELDS, *_POWER_FIELDS, "energy_closure_residual_J")
_DERIVED: Final = ("accel_residual", "total_energy_J")
_PEAK_FIELDS: Final = ("accel_residual", "power_residual_W", "energy_closure_residual_J")
_META_SCALARS: Final = ("switch_time_s", "initial_preload_J")
_ROLLOUT_FIELDS: Final[tuple[str, ...]] = ("q_full", "q_ztcf", "q_zvcf", "q_zvbl")
_IDENTITY: Final = {"schema_version": rlc.SCHEMA_VERSION, "coordinate_frame": COORDINATE_FRAME}
# Required viewer flags: no additive branch stacking, no muscle-intent claim, preload-free zvcf/2.
_VIEWER_FLAGS: Final = dict.fromkeys(("additive_stacking_allowed", "claims_muscle_intent"), False)
_VIEWER_FLAGS["zvcf_excludes_preload"] = True
_MIN_FRAMES: Final[int] = 2
_OPERATOR_TOL: Final[float] = 1e-12  # also the total-energy, preload and switch tolerance
INITIAL_PRELOAD_TOL_J: Final[float] = _OPERATOR_TOL  # public name for the teaching builder
_POWER_RESIDUAL_TOL_W: Final[float] = 1e-11
_ENERGY_CLOSURE_TOL_J: Final[float] = 1e-9
# Public names for consumers that must apply these exact limits and flags.
OPERATOR_TOL, POWER_RESIDUAL_TOL_W = _OPERATOR_TOL, _POWER_RESIDUAL_TOL_W
ENERGY_CLOSURE_TOL_J, VIEWER_FLAGS = _ENERGY_CLOSURE_TOL_J, _VIEWER_FLAGS


class LedgerParityContractError(ValueError):
    """Raised when a ledger row, bundle or rollout view breaks a #5911 parity contract."""


@dataclasses.dataclass(frozen=True)
class LedgerRow:
    """One validated per-frame shaft-flex ledger row (INV-LRP-01 holds on construction)."""

    frame_idx: int
    time_s: float
    is_post_switch: bool
    contact_active: bool
    contact_convention: str
    ztcf: tuple[float, ...]
    zvcf: tuple[float, ...]
    zvbl: tuple[float, ...]
    zvcp: tuple[float, ...]
    a_total: tuple[float, ...]
    accel_residual: float
    kinetic_J: float
    gravity_potential_J: float
    shaft_elastic_J: float
    total_energy_J: float
    p_joint_W: float
    p_diss_W: float
    p_ext_W: float
    power_residual_W: float
    energy_closure_residual_J: float

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-ready copy with vector operands as lists."""
        return {k: list(v) if isinstance(v, tuple) else v for k, v in vars(self).items()}


@dataclasses.dataclass(frozen=True)
class LedgerRolloutParityReport:
    """Immutable outcome of a passed ledger-to-rollout parity check (ENS-LRP-01)."""

    ok: bool
    row_count: int
    max_accel_residual: float
    max_power_residual_W: float
    max_energy_residual_J: float
    preload_delta_J: float
    rows: tuple[LedgerRow, ...]
    rollout_meta: dict[str, object]


_ROW_FIELDS: Final = frozenset(f.name for f in dataclasses.fields(LedgerRow))
_fail = LedgerParityContractError
_Columns = Mapping[str, Sequence[object]]


def _require_finite_float(value: object, name: str) -> float:
    """Return ``value`` as a finite float; reject bool, complex and non-numbers."""
    for kinds, label in (((bool, np.bool_), "bool"), ((complex, np.complexfloating), "complex")):
        if isinstance(value, kinds):
            raise _fail(f"{name} must be a real number, not {label}")
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise _fail(f"{name} must be a real number")
    number = float(value)
    if not math.isfinite(number):
        raise _fail(f"{name} must be finite")
    return number


def _require_sequence(value: object, name: str, expected_len: int | None) -> Sequence[object]:
    """Return ``value`` as a non-string sequence, optionally of ``expected_len``."""
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise _fail(f"{name} must be an array")
    if expected_len is not None and len(value) != expected_len:
        raise _fail(f"{name} length {len(value)} != expected length {expected_len}")
    return value


def _require_finite_vec(value: object, name: str, expected_len: int | None) -> tuple[float, ...]:
    """Return a non-empty tuple of finite floats, optionally of ``expected_len``."""
    items = _require_sequence(value, name, expected_len)
    if not items:
        raise _fail(f"{name} must be non-empty")
    return tuple(_require_finite_float(item, f"{name}[{i}]") for i, item in enumerate(items))


def _require_bool(value: object, name: str) -> bool:
    """Return ``value`` as a bool; reject any non-boolean type."""
    if not isinstance(value, (bool, np.bool_)):
        raise _fail(f"{name} must be a bool")
    return bool(value)


def _require_key(mapping: Mapping[str, object], name: str) -> object:
    """Return ``mapping[name]``, failing closed when the key is missing."""
    if name not in mapping:
        raise _fail(f"{name} is missing")
    return mapping[name]


def _require_mapping(mapping: Mapping[str, object], name: str) -> Mapping[str, object]:
    """Return ``mapping[name]``, which must be present and itself a mapping."""
    if not isinstance(value := _require_key(mapping, name), Mapping):
        raise _fail(f"{name} must be a mapping")
    return value


def _accel_gap(row: Mapping[str, Any], total: str, left: str) -> tuple[float, float]:
    """Return the residual of ``row[total] = row[left] + zvcf`` and its row-scaled bound."""
    gap, bound = rlc.acceleration_closure(row[total], row[left], row["zvcf"], _OPERATOR_TOL)
    return float(gap), float(bound)


def _total_energy(row: Mapping[str, object]) -> float:
    """Return the compensated sum of the row's energy-ledger fields [J]."""
    return math.fsum(float(row[name]) for name in _ENERGY_FIELDS)  # type: ignore[arg-type]


def _normalize_row(raw: Mapping[str, object]) -> LedgerRow:
    """Type-check every field against REQ-LRP-01 and build the frozen record."""
    keys = set(raw)
    if missing := sorted(_ROW_FIELDS - keys):
        raise _fail(f"ledger row is missing fields {missing}")
    if extra := sorted(keys - _ROW_FIELDS):
        raise _fail(f"ledger row has unexpected fields {extra}")
    frame_idx = raw["frame_idx"]
    if isinstance(frame_idx, (bool, np.bool_)) or not isinstance(frame_idx, (int, np.integer)):
        raise _fail("frame_idx must be an integer, not bool")
    if frame_idx < 0:
        raise _fail("frame_idx must be >= 0")
    if raw["contact_convention"] not in rlc.CONTACTS:
        raise _fail(f"contact_convention must be one of {sorted(rlc.CONTACTS)}")
    width = len(_require_finite_vec(raw["a_total"], "a_total", None))
    vals: dict[str, object] = {n: _require_finite_vec(raw[n], n, width) for n in _VECTOR_FIELDS}
    vals.update({n: _require_finite_float(raw[n], n) for n in (*_SCALAR_FIELDS, *_DERIVED)})
    vals.update({n: _require_bool(raw[n], n) for n in ("is_post_switch", "contact_active")})
    vals.update(frame_idx=int(frame_idx), contact_convention=str(raw["contact_convention"]))
    return LedgerRow(**vals)  # type: ignore[arg-type]


def _check_row_closure(row: LedgerRow) -> LedgerRow:
    """Enforce INV-LRP-01: operator split, total-energy, power and energy closure."""
    accel, accel_bound = _accel_gap(vars(row), "a_total", "ztcf")
    if not accel <= accel_bound:
        raise _fail(f"frame {row.frame_idx}: a_total != ztcf + zvcf closure ({accel:.3e})")
    if abs(row.accel_residual - accel) > _OPERATOR_TOL:
        raise _fail(f"frame {row.frame_idx}: accel_residual disagrees with recomputed {accel}")
    zvcp_gap, zvcp_bound = _accel_gap(vars(row), "zvcp", "zvbl")
    if not zvcp_gap <= zvcp_bound:
        raise _fail(f"frame {row.frame_idx}: zvcp != zvbl + zvcf closure ({zvcp_gap:.3e})")
    if abs(row.total_energy_J - _total_energy(vars(row))) > _OPERATOR_TOL:
        raise _fail(f"frame {row.frame_idx}: total_energy_J closure violated")
    if abs(row.power_residual_W) > _POWER_RESIDUAL_TOL_W:
        raise _fail(f"frame {row.frame_idx}: |power_residual_W| exceeds tolerance")
    if abs(row.energy_closure_residual_J) > _ENERGY_CLOSURE_TOL_J:
        raise _fail(f"frame {row.frame_idx}: |energy_closure_residual_J| exceeds tolerance")
    return row


def validate_ledger_row(row: LedgerRow | Mapping[str, object]) -> LedgerRow:
    """Return the validated, normalized ``LedgerRow``; raise on any contract breach."""
    raw = row.to_dict() if isinstance(row, LedgerRow) else row
    if not isinstance(raw, Mapping):
        raise _fail("ledger row must be a LedgerRow or a mapping")
    return _check_row_closure(_normalize_row(raw))


def _validate_metadata(bundle: Mapping[str, object]) -> dict[str, Any]:
    """Enforce REQ-LRP-02 / AC-04 and return a detached copy of the epistemic metadata."""
    if not isinstance(bundle, Mapping):
        raise _fail("bundle must be a mapping")
    for name, expected in _IDENTITY.items():
        if _require_key(bundle, name) != expected:
            raise _fail(f"{name} must be {expected!r}")
    if _require_key(bundle, "contact_convention") not in rlc.CONTACTS:
        raise _fail(f"contact_convention must be one of {sorted(rlc.CONTACTS)}")
    signatures = _require_mapping(bundle, "operator_signatures")
    if dict(signatures) != dict(rlc.CANONICAL_OPERATOR_SIGNATURES):
        raise _fail("operator_signatures must be canonical; zvcf must be zvcf/2")
    contract = _require_mapping(bundle, "viewer_contract")
    if contract.get("condition_label") != CONDITION_LABEL:
        raise _fail(f"viewer condition_label must be {CONDITION_LABEL!r}")
    for flag, required in _VIEWER_FLAGS.items():
        if _require_bool(_require_key(contract, flag), flag) is not required:
            raise _fail(f"viewer_contract.{flag} must be {required}")
    meta: dict[str, Any] = {k: _require_finite_float(bundle.get(k), k) for k in _META_SCALARS}
    if meta["initial_preload_J"] < 0.0:
        raise _fail("initial_preload_J must be >= 0")
    meta.update(_IDENTITY, contact_convention=str(bundle["contact_convention"]))
    return meta | {"viewer_contract": dict(contract), "operator_signatures": dict(signatures)}


def _require_time_axis(bundle: Mapping[str, object], switch_time_s: float) -> tuple[float, ...]:
    """Return ``time_s``: finite, strictly increasing, and spanning ``switch_time_s``."""
    times = _require_finite_vec(_require_key(bundle, "time_s"), "time_s", None)
    if len(times) < _MIN_FRAMES:
        raise _fail(f"time_s needs at least {_MIN_FRAMES} frames")
    if any(later <= earlier for earlier, later in zip(times, times[1:], strict=False)):
        raise _fail("time_s must be strictly monotonic increasing")
    if not times[0] <= switch_time_s <= times[-1]:
        raise _fail(f"switch_time_s {switch_time_s} must lie within time_s")
    return times


def _project_row(frame_idx: int, columns: _Columns, meta: Mapping[str, Any]) -> LedgerRow:
    """Build one validated ledger row for ``frame_idx`` with derived closures."""
    raw: dict[str, object] = {name: column[frame_idx] for name, column in columns.items()}
    raw.update(dict.fromkeys(_DERIVED, 0.0), frame_idx=frame_idx)
    raw["contact_convention"] = meta["contact_convention"]
    raw["is_post_switch"] = columns["time_s"][frame_idx] >= meta["switch_time_s"] - _OPERATOR_TOL
    typed = vars(_normalize_row(raw))  # derive closures only from type-checked operands
    accel, _ = _accel_gap(typed, "a_total", "ztcf")
    return validate_ledger_row(
        typed | {"accel_residual": accel, "total_energy_J": _total_energy(typed)}
    )


def build_ledger_rows_from_bundle(bundle: Mapping[str, object]) -> tuple[LedgerRow, ...]:
    """Project a v2 counterfactual bundle onto validated per-frame ledger rows."""
    meta = _validate_metadata(bundle)
    times = _require_time_axis(bundle, meta["switch_time_s"])
    count = len(times)
    columns: dict[str, Sequence[object]] = {"time_s": times}
    for name in (*_VECTOR_FIELDS, *_SCALAR_FIELDS[1:], "contact_active"):
        columns[name] = _require_sequence(_require_key(bundle, name), name, count)
    return tuple(_project_row(k, columns, meta) for k in range(count))


def _check_temporal(rows: Sequence[LedgerRow], times: Sequence[float], switch: float) -> None:
    """Enforce INV-LRP-02 frame order, exact timestamps and switch-flag consistency."""
    for k, (row, stamp) in enumerate(zip(rows, times, strict=True)):
        if row.frame_idx != k:
            raise _fail(f"row {k} has frame_idx {row.frame_idx}")
        if row.time_s != stamp:
            raise _fail(f"row {k} time_s {row.time_s!r} != rollout time_s {stamp!r}")
        if row.is_post_switch != (stamp >= switch - _OPERATOR_TOL):
            raise _fail(f"row {k} is_post_switch disagrees with switch_time_s")


def verify_ledger_rollout_parity(
    rows: Sequence[LedgerRow], rollout_view: Mapping[str, object]
) -> LedgerRolloutParityReport:
    """Verify ledger rows against the rollout view and return the immutable report."""
    meta = _validate_metadata(rollout_view)
    switch = meta["switch_time_s"]
    times = _require_time_axis(rollout_view, switch)
    checked = tuple(validate_ledger_row(row) for row in rows)
    if len(checked) != len(times):
        raise _fail(f"ledger row count length {len(checked)} != time_s length {len(times)}")
    rollouts = _require_mapping(rollout_view, "rollouts")
    for name in _ROLLOUT_FIELDS:
        trajectory = _require_sequence(_require_key(rollouts, name), name, len(times))
        for k, sample in enumerate(trajectory):
            _require_finite_vec(sample, f"rollouts.{name}[{k}]", None)
    _check_temporal(checked, times, switch)
    delta = abs(checked[0].shaft_elastic_J - meta["initial_preload_J"])
    if delta > _OPERATOR_TOL:
        raise _fail(f"initial elastic preload parity violated ({delta:.3e} J)")
    accel, power, energy = (max(abs(getattr(r, f)) for r in checked) for f in _PEAK_FIELDS)
    return LedgerRolloutParityReport(True, len(checked), accel, power, energy, delta, checked, meta)


def export_parity_fixture_json(report: LedgerRolloutParityReport) -> tuple[str, str]:
    """Return canonical UTF-8 JSON for a passed report and its SHA-256 hex digest."""
    if not isinstance(report, LedgerRolloutParityReport) or report.ok is not True:
        raise _fail("only a passed LedgerRolloutParityReport can be exported")
    payload = dataclasses.asdict(report)
    blob = json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return blob, hashlib.sha256(blob.encode("utf-8")).hexdigest()
