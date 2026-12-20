"""Contact-phase transition gate: recomputed differential nullities (#5968).

The article's counts are phase-local (@sec-counts, @tbl-grf-foot-models):
as the trail foot passes from a full wrench through heel lift and toe
contact to swing, its transmitted components shrink, so the differential
nullity ``c_1 + c_2 - r_b`` of the stacked contact map drops. This gate
recomputes that account in float64 from the transported per-foot contact
blocks -- rank by a *relative* singular-value tolerance, never an absolute
threshold -- and checks that a phase sequence's nullity never grows.

Every guard raises through ``_require`` (never a bare ``assert``), so
enforcement is identical under ``python -O``; the module does no I/O,
prints nothing, and mutates no caller input. SI units: forces in N,
moments in N*m, positions in m; wrenches are ``[Fx, Fy, Fz, Mx, My, Mz]``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray

_WRENCH_DIM = 6
_POINT_DIM = 3


class ContactPhaseGateError(ValueError):
    """Precondition, postcondition, or domain-hygiene failure in the phase gate."""


class ContactPhaseRankError(ContactPhaseGateError):
    """Recomputed rank account disagrees with an expectation or the progression."""


def _require(
    cond: bool,
    message: str,
    exc: type[ContactPhaseGateError] = ContactPhaseGateError,
) -> None:
    if not cond:
        raise exc(message)


def _as_int(value: object, name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ContactPhaseGateError(f"{name} must be an integer, got {type(value).__name__}")
    return int(value)


def _as_float(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        raise ContactPhaseGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise ContactPhaseGateError(f"{name} must be a real scalar, got {type(value).__name__}")
    try:
        out = float(value)
    except (OverflowError, ValueError, TypeError) as exc:
        raise ContactPhaseGateError(f"{name} must be finite, got {value!r}") from exc
    if not math.isfinite(out):
        raise ContactPhaseGateError(f"{name} must be finite, got {out!r}")
    return out


def _as_name(value: object, field: str) -> str:
    _require(
        isinstance(value, str) and value.strip() != "",
        f"{field} must be a non-empty string, got {value!r}",
    )
    return cast(str, value)


def _reject_nested_bools(value: object, name: str) -> None:
    """Fail closed before NumPy upcasts mixed bool/number sequences."""
    seen: set[int] = set()
    stack: list[object] = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, (bool, np.bool_)):
            raise ContactPhaseGateError(f"{name} must not contain bool elements")
        if isinstance(item, np.ndarray):
            if id(item) in seen:
                continue
            seen.add(id(item))
            if np.issubdtype(item.dtype, np.bool_):
                raise ContactPhaseGateError(f"{name} must not contain bool elements")
            if item.dtype == object:
                stack.extend(item.flat)
        elif (
            isinstance(item, Sequence)
            and not isinstance(item, (str, bytes, bytearray, range))
            and id(item) not in seen
        ):
            seen.add(id(item))
            stack.extend(item)


def _as_block(value: object, name: str) -> NDArray[np.float64]:
    """Return ``value`` as a finite float64 ``(6, c)`` block (``c`` may be 0)."""
    if isinstance(value, (str, bytes)) or value is None:
        raise ContactPhaseGateError(f"{name} must be a rectangular numeric array")
    _reject_nested_bools(value, name)
    try:
        arr = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise ContactPhaseGateError(f"{name} must be a rectangular numeric array: {exc}") from exc
    _require(arr.ndim == 2, f"{name} must be 2-D, got {arr.ndim}-D")
    if np.issubdtype(arr.dtype, np.bool_) or np.issubdtype(arr.dtype, np.complexfloating):
        raise ContactPhaseGateError(f"{name} must be real, got dtype {arr.dtype}")
    if arr.dtype == object:
        flat = [_as_float(el, f"{name}[]") for el in arr.ravel()]
        out = np.array(flat, dtype=np.float64).reshape(arr.shape)
    elif np.issubdtype(arr.dtype, np.integer) or np.issubdtype(arr.dtype, np.floating):
        out = np.array(arr, dtype=np.float64, copy=True)
    else:
        raise ContactPhaseGateError(f"{name} has unsupported dtype {arr.dtype}")
    rows = len(out)
    _require(rows == _WRENCH_DIM, f"{name} needs {_WRENCH_DIM} rows, got {rows}")
    _require(bool(np.all(np.isfinite(out))), f"{name} must be finite")
    return out


def _as_point(value: object, name: str) -> tuple[float, float, float]:
    _require(
        not isinstance(value, (str, bytes)) and value is not None,
        f"{name} must be a 3-vector",
    )
    _reject_nested_bools(value, name)
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise ContactPhaseGateError(f"{name} must be a 3-vector: {exc}") from exc
    _require(raw.ndim == 1 and raw.shape == (_POINT_DIM,), f"{name} must have shape (3,)")
    vals = [_as_float(el, f"{name}[]") for el in raw.ravel()]
    _require(len(vals) == _POINT_DIM, f"{name} must have shape (3,)")
    return (vals[0], vals[1], vals[2])


def transport_block(block: object, point: object) -> NDArray[np.float64]:
    """Transport a foot-centre block to a wrench about the origin.

    ``point`` is the foot-centre position (m) in the spatial frame; the map
    is ``w_O = w_p + p x F`` on the force columns, matching
    ``frames.transport``. The input block is not mutated.
    """
    arr = _as_block(block, "block")
    px, py, pz = _as_point(point, "point")
    mapped = np.eye(_WRENCH_DIM, dtype=np.float64)
    mapped[3, 1], mapped[3, 2] = -pz, py
    mapped[4, 0], mapped[4, 2] = pz, -px
    mapped[5, 0], mapped[5, 1] = -py, px
    return np.array(mapped @ arr, dtype=np.float64, copy=True)


@dataclass(frozen=True)
class PhaseRankReport:
    """Frozen recomputed rank account of one contact phase."""

    name: str
    lead_components: int
    trail_components: int
    total_components: int
    balance_rank: int
    nullity: int
    sigma_min: float
    sigma_max: float
    surjective: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _as_name(self.name, "name"))
        for field in (
            "lead_components",
            "trail_components",
            "total_components",
            "balance_rank",
            "nullity",
        ):
            object.__setattr__(self, field, _as_int(getattr(self, field), field))
        for field in ("sigma_min", "sigma_max"):
            object.__setattr__(self, field, _as_float(getattr(self, field), field))
        _require(
            isinstance(self.surjective, (bool, np.bool_)),
            "surjective must be a bool",
        )
        object.__setattr__(self, "surjective", bool(self.surjective))
        _require(
            0 <= self.lead_components <= _WRENCH_DIM and 0 <= self.trail_components <= _WRENCH_DIM,
            f"per-foot component counts must be in 0..{_WRENCH_DIM}",
        )
        _require(
            self.total_components == self.lead_components + self.trail_components,
            "total_components must equal lead_components + trail_components",
        )
        _require(self.total_components >= 1, "total_components must be >= 1")
        _require(
            1 <= self.balance_rank <= min(_WRENCH_DIM, self.total_components),
            f"balance_rank {self.balance_rank} out of bounds for "
            f"{self.total_components} components",
        )
        _require(
            self.nullity == self.total_components - self.balance_rank,
            "nullity must equal total_components - balance_rank",
        )
        _require(self.sigma_max > 0.0, "sigma_max must be > 0")
        _require(
            0.0 <= self.sigma_min <= self.sigma_max,
            "sigma_min must satisfy 0 <= sigma_min <= sigma_max",
        )
        _require(
            self.surjective == (self.balance_rank == _WRENCH_DIM),
            "surjective must equal (balance_rank == 6)",
        )


@dataclass(frozen=True)
class ProgressionReport:
    """Frozen verdict of a contact-phase progression (nullity non-increasing)."""

    phases: tuple[PhaseRankReport, ...]
    drops: tuple[int, ...]
    initial_nullity: int
    final_nullity: int
    monotonic_nonincreasing: bool

    def __post_init__(self) -> None:
        _require(
            isinstance(self.phases, tuple)
            and all(isinstance(p, PhaseRankReport) for p in self.phases),
            "phases must be a tuple of PhaseRankReport",
        )
        _require(len(self.phases) >= 2, "progression needs at least two phases")
        names = [p.name for p in self.phases]
        _require(len(set(names)) == len(names), "phase names must be unique")
        nullities = [p.nullity for p in self.phases]
        expected_drops = tuple(a - b for a, b in zip(nullities[:-1], nullities[1:], strict=True))
        _require(isinstance(self.drops, tuple), "drops must be a tuple of integers")
        normalized_drops = tuple(_as_int(d, "drops[]") for d in self.drops)
        object.__setattr__(self, "drops", normalized_drops)
        _require(
            normalized_drops == expected_drops,
            "drops must equal the successive nullity differences",
        )
        normalized_initial = _as_int(self.initial_nullity, "initial_nullity")
        object.__setattr__(self, "initial_nullity", normalized_initial)
        _require(
            normalized_initial == nullities[0],
            "initial_nullity must equal the first phase nullity",
        )
        normalized_final = _as_int(self.final_nullity, "final_nullity")
        object.__setattr__(self, "final_nullity", normalized_final)
        _require(
            normalized_final == nullities[-1],
            "final_nullity must equal the last phase nullity",
        )
        _require(
            isinstance(self.monotonic_nonincreasing, (bool, np.bool_)),
            "monotonic_nonincreasing must be a bool",
        )
        object.__setattr__(self, "monotonic_nonincreasing", bool(self.monotonic_nonincreasing))
        _require(
            bool(self.monotonic_nonincreasing) == all(d >= 0 for d in expected_drops),
            "monotonic_nonincreasing must match the recomputed drops",
        )


def _checked_rcond(value: object) -> float:
    rcond = _as_float(value, "rcond")
    _require(0.0 < rcond < 1.0, f"rcond must satisfy 0.0 < rcond < 1.0, got {rcond}")
    return rcond


def evaluate_contact_phase(
    name: object,
    lead_block: object,
    trail_block: object,
    *,
    rcond: float = 1e-12,
) -> PhaseRankReport:
    """Recompute one phase's balance rank and differential nullity.

    Preconditions: non-empty ``name``; each block a finite real ``(6, c)``
    map from that foot's contact components to the net wrench about a common
    origin (``c`` may be 0 for a lifted foot, but a non-empty block must not
    be all-zero); ``0 < rcond < 1``. Rank is the count of singular values
    above ``rcond * sigma_max`` (a relative tolerance, invariant to the
    overall load scale). Inputs are not mutated.
    """
    phase_name = _as_name(name, "name")
    rel = _checked_rcond(rcond)
    lead = _as_block(lead_block, "lead_block")
    trail = _as_block(trail_block, "trail_block")
    for label, block in (("lead_block", lead), ("trail_block", trail)):
        if block.shape[1] > 0:
            _require(
                bool(np.any(block != 0.0)),
                f"{label} is all-zero: a transmitting contact needs live components",
            )
    _require(
        lead.shape[1] + trail.shape[1] >= 1,
        "at least one foot must transmit contact components",
    )
    stacked = np.hstack([lead, trail]) if trail.shape[1] else lead.copy()
    sigma = np.sort(np.asarray(np.linalg.svd(stacked, compute_uv=False), dtype=np.float64))[::-1]
    sigma_max = float(sigma[0])
    _require(sigma_max > 0.0, "stacked contact map is all-zero", ContactPhaseRankError)
    rank = int(np.count_nonzero(sigma > rel * sigma_max))

    # Components transmitted by a foot are the rank of its block, not its
    # column count: a two-point forefoot block has six force columns but
    # transmits only five independent wrench components (@tbl-grf-foot-models).
    def _block_rank(block: NDArray[np.float64]) -> int:
        if block.shape[1] == 0:
            return 0
        own = np.linalg.svd(block, compute_uv=False)
        return int(np.count_nonzero(own > rel * float(own[0])))

    lead_components = _block_rank(lead)
    trail_components = _block_rank(trail)
    total = lead_components + trail_components
    _require(total >= 1, "at least one foot must transmit contact components")
    return PhaseRankReport(
        name=phase_name,
        lead_components=lead_components,
        trail_components=trail_components,
        total_components=total,
        balance_rank=rank,
        nullity=total - rank,
        sigma_min=float(sigma[-1]),
        sigma_max=sigma_max,
        surjective=rank == _WRENCH_DIM,
    )


def verify_contact_phase_progression(
    phases: object,
    *,
    expected_nullities: object = None,
) -> ProgressionReport:
    """Verify a phase sequence: unique names, non-increasing nullity.

    When ``expected_nullities`` is given it must be a sequence of integers
    equal to the recomputed nullities, in order; any disagreement raises
    ``ContactPhaseRankError`` rather than trusting the declared record.
    """
    _require(
        isinstance(phases, (list, tuple)) and len(phases) >= 2,
        "phases must be a sequence of at least two PhaseRankReport",
    )
    seq: tuple[PhaseRankReport, ...] = cast(
        "tuple[PhaseRankReport, ...]", tuple(cast(list[PhaseRankReport], phases))
    )
    _require(
        all(isinstance(p, PhaseRankReport) for p in seq),
        "phases must be PhaseRankReport records",
    )
    names = [p.name for p in seq]
    _require(len(set(names)) == len(names), "phase names must be unique")
    nullities = [p.nullity for p in seq]
    if expected_nullities is not None:
        _require(
            isinstance(expected_nullities, (list, tuple)),
            "expected_nullities must be a sequence of integers",
        )
        expected_seq = cast("list[object] | tuple[object, ...]", expected_nullities)
        expected = [_as_int(v, "expected_nullities[]") for v in expected_seq]
        _require(
            expected == nullities,
            f"expected nullities {expected} disagree with recomputed {nullities}",
            ContactPhaseRankError,
        )
    drops = tuple(a - b for a, b in zip(nullities[:-1], nullities[1:], strict=True))
    _require(
        all(d >= 0 for d in drops),
        f"phase nullities must be non-increasing, got {nullities}",
        ContactPhaseRankError,
    )
    return ProgressionReport(
        phases=seq,
        drops=drops,
        initial_nullity=nullities[0],
        final_nullity=nullities[-1],
        monotonic_nonincreasing=True,
    )
