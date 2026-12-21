"""X-factor variants, Cheetham stretch, and kinematic-sequence gate (MM-2).

Pure-NumPy/stdlib offline calculations with explicit Design-by-Contract
checks that stay active under ``python -O`` (no ``assert`` statements).

Conventions, pinned by the tests rather than left to the reader:

* Units. X-factor variants and the stretch kernels are degrees and deg/s; the
  sequence gate is rad/s on the caller's ``time_s`` axis (seconds).
* Frame and sign. Rotations are active and right-handed about the world axes,
  with +z the normal of the transverse (XY) plane and the third coordinate of
  every supplied omega row. A positive X-factor is therefore a
  counter-clockwise thorax offset relative to the pelvis about +z.
* Peak selection. A peak is the sample of largest *magnitude*, reported with its
  sign (so an all-negative trace peaks on its fastest sample, not its quietest),
  and ties resolve to the earliest sample.
* Degeneracy. A measurement that cannot fail — a zero-width stretch window, a
  flat component trace, a one-segment ordering claim — is refused rather than
  reported, so a vacuous pass never reads as a result.
* Representability. Inputs are refused before coercion when they are bool or
  outside the float64 range, and every computed output is required to be finite.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

import numpy as np

SO3_TOL = 1e-10
GIMBAL_TOL = 1e-7
_MAX_SEQUENCE_DEPTH = 100
_HELICAL_AXIS_TOL = 1e-12
_COMPONENT_KINDS = frozenset({"world_z", "segment_axial", "euclidean_norm"})


class XFactorContractError(ValueError):
    """Raised when a public contract precondition is violated."""


def _require(cond: bool, msg: str) -> None:
    """Raise :class:`XFactorContractError` unless ``cond`` holds.

    Used instead of ``assert`` so every contract stays live under ``python -O``.
    """
    if not cond:
        raise XFactorContractError(msg)


def _canon_zero(val: float) -> float:
    """Collapse ``-0.0`` onto ``0.0`` so equal results compare equal."""
    return 0.0 if val == 0.0 else float(val)


def _reject_bool(obj: object, name: str, *, depth: int = 0) -> None:
    """Refuse a bool or overly nested container before coercion hides it.

    ``np.asarray([0.0, True])`` silently becomes ``[0.0, 1.0]`` and a nested bool
    array is widened by the enclosing dtype, so a flag has to be rejected while it
    is still visible as a bool: a bool is not a number for this module and is
    never read as 0/1. Nesting beyond ``_MAX_SEQUENCE_DEPTH`` (including cyclic
    lists/tuples) raises :class:`XFactorContractError` instead of leaking a raw
    ``RecursionError``. An array whose dtype is already float or int is trusted,
    because that widening is a decision the caller made outside this boundary.
    """
    _require(
        depth <= _MAX_SEQUENCE_DEPTH,
        f"{name} exceeds maximum nesting depth ({_MAX_SEQUENCE_DEPTH})",
    )
    _require(
        not isinstance(obj, (bool, np.bool_)), f"{name} must not be bool; a flag is not a number"
    )
    if isinstance(obj, np.ndarray):
        _require(obj.dtype.kind != "b", f"{name} must not be bool; a flag is not a number")
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _reject_bool(item, name, depth=depth + 1)


def _as_finite_float(x: object, name: str) -> float:
    """Return ``x`` as a finite, float64-representable real ``float``.

    bool and complex are rejected before any coercion, and a Python int or
    ``np.longdouble`` too large for float64 is refused instead of raising
    ``OverflowError`` or narrowing silently to ``inf``.
    """
    _reject_bool(x, name)
    _require(not isinstance(x, (complex, np.complexfloating)), f"{name} must not be complex")
    _require(
        isinstance(x, (int, float, np.integer, np.floating)),
        f"{name} must be a real number, got {type(x).__name__}",
    )
    try:
        out = float(cast("int | float | np.integer[Any] | np.floating[Any]", x))
    except (OverflowError, ValueError) as exc:
        raise XFactorContractError(f"{name} is outside the float64 range") from exc
    _require(math.isfinite(out), f"{name} must be finite and representable in float64")
    return _canon_zero(out)


def _require_finite_output(values: object, name: str) -> None:
    """Require a computed result to stay finite, so overflow cannot pass as data."""
    arr = np.asarray(values, dtype=np.float64)
    _require(bool(np.all(np.isfinite(arr))), f"{name} overflowed float64 and is not finite")


def _as_finite_array(arr: object, name: str, ndim: int) -> np.ndarray:
    """Return ``arr`` as a fresh finite ``float64`` array of exactly ``ndim`` dims.

    Ragged, non-numeric, bool and str/bytes inputs are rejected before coercion,
    and the range test runs on the coerced values, so no raw
    ``ValueError``/``TypeError``/``OverflowError`` escapes the contract.
    """
    _require(arr is not None, f"{name} must not be None")
    _require(not isinstance(arr, (str, bytes)), f"{name} must not be str/bytes")
    _require(isinstance(arr, (np.ndarray, list, tuple)), f"{name} must be an array or sequence")
    _reject_bool(arr, name)
    try:
        probe = np.asarray(arr)
    except (ValueError, TypeError, OverflowError) as exc:
        raise XFactorContractError(f"{name} is ragged or malformed") from exc
    _require(probe.dtype.kind in "fiu", f"{name} must have real numeric dtype")
    out = np.array(arr, dtype=np.float64, copy=True)
    _require(out.ndim == ndim, f"{name} must be {ndim}-D, got {out.ndim}-D")
    _require(bool(np.all(np.isfinite(out))), f"{name} must be finite and representable in float64")
    return out


def _validate_so3(mat: object, name: str) -> np.ndarray:
    """Return ``mat`` as a rotation matrix, rejecting reflections and drift from SO(3)."""
    rot = _as_finite_array(mat, name, 2)
    _require(rot.shape == (3, 3), f"{name} must have shape (3, 3)")
    resid = float(np.linalg.norm(rot.T @ rot - np.eye(3), ord="fro"))
    _require(resid <= SO3_TOL, f"{name} violates SO(3) orthogonality: {resid:.3e}")
    det = float(np.linalg.det(rot))
    _require(abs(det - 1.0) <= SO3_TOL, f"{name} violates SO(3) det=1: det={det!r}")
    return rot


def _validate_index(idx: object, name: str) -> int:
    """Return ``idx`` as an ``int``, rejecting bool which would silently pass as 0/1."""
    _require(not isinstance(idx, (bool, np.bool_)), f"{name} must not be bool")
    _require(isinstance(idx, (int, np.integer)), f"{name} must be an integer")
    return int(cast("int | np.integer[Any]", idx))


def _as_angle_triple(vals: object, name: str) -> tuple[float, float, float]:
    """Return ``vals`` as three finite degrees, from either an array or a sequence."""
    if isinstance(vals, np.ndarray):
        arr = _as_finite_array(vals, name, 1)
        _require(arr.shape == (3,), f"{name} must have length 3")
        return (float(arr[0]), float(arr[1]), float(arr[2]))
    _require(isinstance(vals, (tuple, list)), f"{name} must be a 3-sequence")
    seq = list(cast(Sequence[object], vals))
    _require(len(seq) == 3, f"{name} must have length 3")
    return (
        _as_finite_float(seq[0], name + "[0]"),
        _as_finite_float(seq[1], name + "[1]"),
        _as_finite_float(seq[2], name + "[2]"),
    )


def _rz(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world z-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def _ry(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world y-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def _rx(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world x-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _zyx(z_deg: float, y_deg: float, x_deg: float) -> np.ndarray:
    """Return ``Rz(z) @ Ry(y) @ Rx(x)``, the yaw-pitch-roll convention used here."""
    return cast(np.ndarray, _rz(z_deg) @ _ry(y_deg) @ _rx(x_deg))


def _canonical_pi_axis(rel: np.ndarray, cos_th: float) -> np.ndarray:
    """Extract a unit rotation axis at ``theta == pi`` with canonical sign.

    At 180 degrees ``axis`` and ``-axis`` denote the same rotation matrix, so the
    sign is fixed by taking the largest-diagonal column of the symmetric outer
    product ``u u^T = ((R + R^T) / 2 - cos(theta) I) / (1 - cos(theta))`` and
    keeping that largest-magnitude component positive (ties break to the earliest
    coordinate index: x, then y, then z).
    """
    outer = (0.5 * (rel + rel.T) - cos_th * np.eye(3)) / (1.0 - cos_th)
    pivot = int(np.argmax(np.diag(outer)))
    axis = outer[:, pivot]
    return cast(np.ndarray, axis / float(np.linalg.norm(axis)))


def _helical_axial_deg(rel: np.ndarray) -> float:
    """Return the signed helical-rotation angle (deg) projected on the z axis.

    Uses ``atan2(|vee(R - R^T)| / 2, (tr R - 1) / 2)`` so float64 cancellation in
    ``acos`` cannot corrupt rotations near 180 degrees. Within
    ``_HELICAL_AXIS_TOL`` of 180 degrees, :func:`_canonical_pi_axis` fixes the
    ambiguous axis sign by making the largest-magnitude component positive
    (earliest-index tie-break).
    """
    vee = np.array([rel[2, 1] - rel[1, 2], rel[0, 2] - rel[2, 0], rel[1, 0] - rel[0, 1]])
    sin_th = 0.5 * float(np.linalg.norm(vee))
    cos_th = 0.5 * (float(np.trace(rel)) - 1.0)
    theta = math.atan2(sin_th, cos_th)
    if theta < _HELICAL_AXIS_TOL:
        return _canon_zero(math.degrees(0.5 * float(vee[2])))
    if theta >= math.pi - _HELICAL_AXIS_TOL:
        axis = _canonical_pi_axis(rel, cos_th)
    else:
        axis = vee / (2.0 * sin_th)
    return _canon_zero(math.degrees(theta * float(axis[2])))


@dataclass(frozen=True)
class CheethamStretchResult:
    """Unwrapped angle increment between a declared anchor and peak sample.

    ``delta_deg`` is ``X[peak_idx] - X[anchor_idx]`` in degrees, signed by the
    direction of time (positive means the X-factor grew from anchor to peak) on
    the same right-handed +z convention as :func:`evaluate_xfactor_variants`.
    The delta is *unwrapped*: no +/-360 reduction is applied, so a series that
    crosses the branch cut reports the raw difference (179 to -179 gives -358,
    not -2). Callers wanting a continuous angle must unwrap the series first.
    Both indices are echoed so the caller's event choice stays auditable; this
    record describes a window, never a detected event.
    """

    anchor_idx: int
    peak_idx: int
    delta_deg: float
    unit: Literal["deg"]


@dataclass(frozen=True)
class StretchRateResult:
    """Finite-difference X-factor stretch rate (deg/s) on the sample grid.

    ``rates_deg_s[k]`` is ``(X[k + 1] - X[k]) / dt_s`` — one forward difference
    per interval, attributed to the interval that *begins* at sample ``k`` and
    spans ``[t0 + k * dt_s, t0 + (k + 1) * dt_s)``. The series is assumed
    uniformly sampled at ``dt_s``: there is no time array and no interpolation.
    ``peak_rate_deg_s`` keeps the sign of the rate of largest magnitude, and a
    magnitude tie resolves to the earliest interval. A flat series is an honest
    all-zero rate, not a rejected measurement.
    """

    dt_s: float
    rates_deg_s: tuple[float, ...]
    peak_rate_deg_s: float
    unit: Literal["deg/s"]


@dataclass(frozen=True)
class KinematicSequenceReport:
    """Per-segment component peaks (rad/s) and the ordering claim.

    Both dicts are keyed in declared ``segment_order`` order. ``peak_times_s``
    holds a value taken straight from ``time_s`` — a grid sample, never an
    interpolated instant — and a peak may legitimately sit on the first or last
    sample of the record. ``peak_values_rad_s`` is the signed component at the
    largest-magnitude sample. ``is_proximal_to_distal`` is a strict claim on peak
    *time* only: every segment must peak later than its predecessor. It says
    nothing about magnitudes, and an equal peak time makes it False.
    """

    component_kind: str
    peak_times_s: dict[str, float]
    peak_values_rad_s: dict[str, float]
    is_proximal_to_distal: bool


def build_synthetic_swing_rotations(
    pelvis_zyx_deg: Sequence[float] | np.ndarray,
    thorax_zyx_deg: Sequence[float] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Build pelvis/thorax orientations ``R = Rz(yaw) Ry(pitch) Rx(roll)``."""
    pz, py, px = _as_angle_triple(pelvis_zyx_deg, "pelvis_zyx_deg")
    tz, ty, tx = _as_angle_triple(thorax_zyx_deg, "thorax_zyx_deg")
    return _zyx(pz, py, px), _zyx(tz, ty, tx)


def evaluate_xfactor_variants(R_pelvis: np.ndarray, R_thorax: np.ndarray) -> dict[str, float]:
    """Compute five deterministic X-factor variants in degrees.

    Variants use ``R_rel = R_pelvis.T @ R_thorax``; all agree on pure yaw. The
    sign convention is right-handed about +z, the transverse-plane normal, so a
    positive value means the thorax is turned counter-clockwise relative to the
    pelvis when viewed from +z — for a pure yaw pair it reduces to
    ``thorax_yaw - pelvis_yaw``. Each variant is a raw projection in degrees in
    [-180, 180] — no wrapping, folding or absolute value is applied — so the five
    values stay comparable with the signed stretch delta from
    :func:`compute_cheetham_stretch`.
    """
    rp = _validate_so3(R_pelvis, "R_pelvis")
    rt = _validate_so3(R_thorax, "R_thorax")
    rel = rp.T @ rt
    for den, label in (
        (math.hypot(rel[0, 0], rel[1, 0]), "cardan_zyx_deg"),
        (math.hypot(rel[0, 0], rel[0, 1]), "cardan_xyz_deg"),
    ):
        _require(den >= GIMBAL_TOL, f"{label} ill-defined near gimbal lock")
    py_xy, ty_xy = rp[:2, 1], rt[:2, 1]
    _require(
        bool(np.linalg.norm(py_xy) >= 1e-12 and np.linalg.norm(ty_xy) >= 1e-12),
        "transverse_2d_deg ill-defined: mediolateral axis has no XY projection",
    )
    transverse = math.degrees(
        math.atan2(float(py_xy[0] * ty_xy[1] - py_xy[1] * ty_xy[0]), float(py_xy @ ty_xy))
    )
    normal = rp[:, 2]
    axis = rt[:, 1]
    proj = axis - float(axis @ normal) * normal
    _require(
        bool(np.linalg.norm(proj) >= 1e-12), "vector_projected_deg ill-defined: zero projection"
    )
    pelvis_y = rp[:, 1]
    vec_proj = math.degrees(
        math.atan2(float(np.cross(pelvis_y, proj) @ normal), float(pelvis_y @ proj))
    )
    return {
        "transverse_2d_deg": _canon_zero(transverse),
        "cardan_zyx_deg": _canon_zero(math.degrees(math.atan2(rel[1, 0], rel[0, 0]))),
        "cardan_xyz_deg": _canon_zero(math.degrees(math.atan2(-rel[0, 1], rel[0, 0]))),
        "vector_projected_deg": _canon_zero(vec_proj),
        "helical_axial_deg": _helical_axial_deg(rel),
    }


def _xfactor_array(xfactor_deg: object) -> np.ndarray:
    """Return a sampled X-factor series as a finite 1-D array of length >= 2."""
    arr = _as_finite_array(xfactor_deg, "xfactor_deg", 1)
    _require(arr.shape[0] >= 2, "xfactor_deg must have length >= 2")
    return arr


def compute_cheetham_stretch(
    xfactor_deg: np.ndarray, anchor_idx: int, peak_idx: int, *, unit: str = "deg"
) -> CheethamStretchResult:
    """Return ``X[peak] - X[anchor]`` strictly in degrees (never a rate).

    The anchor is the swing event that *opens* the stretch window (for the
    Cheetham definition, the X-factor reversal near P6) and the peak is the
    sample that closes it. Neither is detected here: the caller declares both,
    and the result reports the anchor and the peak it was given rather than a
    peak it found on its own. The window is the closed index range
    ``[anchor_idx, peak_idx]`` and must be non-degenerate, so ``anchor_idx <
    peak_idx`` is required — a zero-width window measures 0.0 for any input and
    would be a vacuous pass. A *flat* window is not refused: a genuine 0.0 deg
    stretch is a measurement. The result is unwrapped and is refused when the
    difference of two finite samples cannot be represented in float64.
    """
    _require(isinstance(unit, str) and unit == "deg", 'unit must be "deg"')
    xf = _xfactor_array(xfactor_deg)
    anchor = _validate_index(anchor_idx, "anchor_idx")
    peak = _validate_index(peak_idx, "peak_idx")
    _require(0 <= anchor < xf.shape[0], "anchor_idx out of range")
    _require(0 <= peak < xf.shape[0], "peak_idx out of range")
    _require(anchor < peak, "anchor_idx must be < peak_idx: a zero-width window measures nothing")
    delta = _canon_zero(float(xf[peak] - xf[anchor]))
    _require_finite_output(delta, "delta_deg")
    return CheethamStretchResult(
        anchor_idx=anchor,
        peak_idx=peak,
        delta_deg=delta,
        unit="deg",
    )


def compute_xfactor_stretch_rate(
    xfactor_deg: np.ndarray, dt_s: float, *, unit: str = "deg/s"
) -> StretchRateResult:
    """Return finite-difference ``dX/dt`` strictly in deg/s.

    One forward difference per sample interval: ``rates_deg_s[k]`` belongs to the
    interval beginning at sample ``k`` (see :class:`StretchRateResult`), so the
    result has ``len(xfactor_deg) - 1`` entries. ``peak_rate_deg_s`` is the
    signed rate of largest magnitude, earliest interval winning a magnitude tie.
    ``dt_s`` is bounded only by being finite and > 0: no magic minimum period is
    imposed, because what matters is whether the *rate* is representable, and a
    ``dt_s`` small enough to overflow one is refused by the finite-output guard.
    """
    _require(isinstance(unit, str) and unit == "deg/s", 'unit must be "deg/s"')
    dt = _as_finite_float(dt_s, "dt_s")
    _require(dt > 0.0, "dt_s must be > 0")
    xf = _xfactor_array(xfactor_deg)
    rates = tuple(_canon_zero(float(v)) for v in np.diff(xf) / dt)
    _require_finite_output(rates, "rates_deg_s")
    peak_rate = max(rates, key=abs)
    return StretchRateResult(dt_s=dt, rates_deg_s=rates, peak_rate_deg_s=peak_rate, unit="deg/s")


def _component_values(
    omega: np.ndarray, kind: str, axes: np.ndarray | None, name: str
) -> np.ndarray:
    """Reduce per-sample angular velocity to the one scalar component being gated.

    Each branch is a stated frame contract, in rad/s: ``world_z`` takes the
    third coordinate of each row, i.e. the component along the transverse-plane
    normal of the frame the caller supplied; ``segment_axial`` without axes reads
    the same coordinate of a body-frame omega; ``segment_axial`` with axes
    projects a world-frame omega on each row's normalized axis; and
    ``euclidean_norm`` is the frame-invariant magnitude. All four share one
    finite-output guard, so a norm or projection that overflows float64 raises
    instead of reporting a plausible number.
    """
    if kind == "euclidean_norm":
        vals = cast(np.ndarray, np.linalg.norm(omega, axis=1))
    elif kind == "segment_axial" and axes is not None:
        norms = cast(np.ndarray, np.linalg.norm(axes, axis=1))
        _require(bool(np.all(norms > 0.0)), f"segment_axes[{name}] rows must be non-zero")
        _require_finite_output(norms, f"segment_axes[{name}] norms")
        vals = cast(np.ndarray, np.einsum("ij,ij->i", omega, axes / norms[:, None]))
    else:
        vals = np.array(omega[:, 2], dtype=np.float64, copy=True)
    _require_finite_output(vals, f"component[{name}]")
    return vals


def _peak_index(vals: np.ndarray, name: str) -> int:
    """Return the largest-magnitude sample of a component trace.

    The peak is chosen by magnitude and reported with its sign, so an
    all-negative trace peaks on its fastest sample rather than on the
    least-negative one. Ties resolve to the earliest sample. A flat trace has no
    peak to locate, so it is refused: reporting index 0 would turn an absent
    measurement into a successful-looking timestamp.
    """
    _require(bool(vals.max() > vals.min()), f"{name} component trace is flat: no peak to report")
    return int(np.argmax(np.abs(vals)))


def validate_kinematic_sequence_peaks(
    segment_omega_rad_s: Mapping[str, np.ndarray],
    time_s: np.ndarray,
    *,
    component_kind: str,
    declared_component: str,
    segment_order: Sequence[str] = ("pelvis", "thorax", "lead_arm", "club"),
    segment_axes: Mapping[str, np.ndarray] | np.ndarray | None = None,
) -> KinematicSequenceReport:
    """Gate peaks on a declared velocity component; report peak times/values.

    Units and frame: ``segment_omega_rad_s`` rows are rad/s, ``time_s`` is
    seconds, and the reported peaks are rad/s on that same axis. The phase window
    is the whole supplied record — no phase slicing, resampling or interpolation
    happens here, so a caller who wants backswing-only peaks must trim the arrays
    first. ``time_s`` must be strictly increasing. See :func:`_component_values`
    for the frame each ``component_kind`` reads; ``segment_axes`` (per-segment
    ``(N, 3)`` rows or one shared ``(N, 3)`` array, normalized row-wise) is
    consulted only by ``segment_axial`` with a world-frame omega.

    Reporting policy: one peak per segment, the largest-magnitude sample of that
    segment's component, signed and earliest-on-ties, taken from ``time_s`` as a
    grid sample (it may be the first or last one). Ordering is strict and time
    based — a tie or a reversal gives ``is_proximal_to_distal`` False. Degenerate
    inputs are refused instead of reported: fewer than two segments (the ordering
    claim would be vacuously true), a flat or all-zero trace (no peak exists), a
    zero-length or non-increasing time axis, and any component that overflows
    float64.
    """
    _require(isinstance(component_kind, str), "component_kind must be a string")
    _require(isinstance(declared_component, str), "declared_component must be a string")
    _require(component_kind in _COMPONENT_KINDS, f"unknown component_kind: {component_kind!r}")
    _require(
        declared_component in _COMPONENT_KINDS,
        f"unknown declared_component: {declared_component!r}",
    )
    _require(
        component_kind == declared_component,
        "component_kind must equal declared_component",
    )
    _require(
        isinstance(segment_order, (tuple, list)) and len(segment_order) >= 2,
        "segment_order must have at least 2 segments: a one-segment ordering claim is vacuous",
    )
    order = tuple(segment_order)
    _require(all(isinstance(s, str) and s for s in order), "segment names must be strings")
    _require(len(set(order)) == len(order), "segment_order entries must be unique")
    _require(isinstance(segment_omega_rad_s, Mapping), "segment_omega_rad_s must be a mapping")
    _require(
        set(segment_omega_rad_s.keys()) == set(order),
        "segment_omega_rad_s keys must match segment_order exactly",
    )
    times = _as_finite_array(time_s, "time_s", 1)
    _require(times.shape[0] >= 2, "time_s must have length >= 2")
    _require(bool(np.all(np.diff(times) > 0.0)), "time_s must be strictly increasing")
    shared_axes: np.ndarray | None = None
    if isinstance(segment_axes, np.ndarray):
        shared_axes = _as_finite_array(segment_axes, "segment_axes", 2)
        _require(shared_axes.shape == (times.shape[0], 3), "segment_axes shape mismatch")
    elif segment_axes is not None:
        _require(isinstance(segment_axes, Mapping), "segment_axes must be a mapping or array")
    peak_times: dict[str, float] = {}
    peak_values: dict[str, float] = {}
    for seg in order:
        omega = _as_finite_array(segment_omega_rad_s[seg], f"omega[{seg}]", 2)
        _require(omega.shape == (times.shape[0], 3), f"omega[{seg}] shape must be (N, 3)")
        axes: np.ndarray | None = shared_axes
        if isinstance(segment_axes, Mapping):
            _require(seg in segment_axes, f"segment_axes missing {seg!r}")
            axes = _as_finite_array(segment_axes[seg], f"segment_axes[{seg}]", 2)
            _require(axes.shape == omega.shape, f"segment_axes[{seg}] shape mismatch")
        vals = _component_values(omega, component_kind, axes, seg)
        idx = _peak_index(vals, seg)
        peak_times[seg] = _canon_zero(float(times[idx]))
        peak_values[seg] = _canon_zero(float(vals[idx]))
    seq_times = [peak_times[s] for s in order]
    proximal = all(b > a for a, b in zip(seq_times, seq_times[1:], strict=False))
    return KinematicSequenceReport(
        component_kind=component_kind,
        peak_times_s=peak_times,
        peak_values_rad_s=peak_values,
        is_proximal_to_distal=bool(proximal),
    )
