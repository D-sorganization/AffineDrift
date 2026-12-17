"""TS-01/EV-01 held-repro deterministic regression gate (Refs #5565).

TS-01 verifies a discrete contraction metric (symmetry/SPD floor for ``P``,
Lyapunov inequality, finite-step quadratic-form decrease). EV-01 verifies a
trust manifest (path confinement, on-disk SHA-256 match, digest non-aliasing).
Contracts use explicit ``raise`` guards (active under ``python -O``) and all
validation precedes ``np.float64`` coercion.
"""

from __future__ import annotations

import hashlib
import json
import math
import numbers
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, SupportsFloat, TypeGuard

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
MIN_SPD_EIG: float = 1e-9
SYM_TOL: float = 1e-12
LYAP_TOL: float = 1e-12
_STEP_TOL: float = 1e-12
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_CHUNK = 65536


class TsEvReproGateError(ValueError):
    """Base error for the TS-01/EV-01 repro gate."""


class Ts01GateError(TsEvReproGateError):
    """Raised when a TS-01 verification fails."""


class Ts01InputError(Ts01GateError):
    """Raised when a TS-01 input violates its precondition."""


class Ts01MetricError(Ts01GateError):
    """Raised when ``P`` is asymmetric or lacks strict positive-definiteness."""


class Ts01ContractionError(Ts01GateError):
    """Raised when the Lyapunov or finite-step contraction invariant fails."""


class Ev01ManifestError(TsEvReproGateError):
    """Raised when an EV-01 manifest or artifact fails closed."""


class Ev01HashAliasingError(Ev01ManifestError):
    """Raised when two distinct artifacts share the same SHA-256 digest."""


@dataclass(frozen=True)
class Ts01GateReport:
    """Verified TS-01 contraction-metric result."""

    ok: bool
    dim: int
    rho: float
    symmetry_residual: float
    min_eig_P: float
    max_eig_lyap_diff: float
    step_values: tuple[float, ...]


@dataclass(frozen=True)
class Ev01NonAliasingReport:
    """Verified EV-01 manifest non-aliasing result."""

    ok: bool
    checked_artifacts: int
    unique_digests: int
    manifest_sha256: str


def _is_real_scalar(value: object) -> TypeGuard[SupportsFloat]:
    """Return whether ``value`` is a real scalar (bool and complex excluded)."""
    if isinstance(value, bool | np.bool_ | complex | np.complexfloating):
        return False
    return isinstance(value, numbers.Real) or isinstance(value, np.integer | np.floating)


def _as_finite_float64_scalar(value: object, name: str) -> float:
    """Return ``value`` as a finite float; ``Ts01InputError`` otherwise."""
    if not _is_real_scalar(value):
        raise Ts01InputError(f"{name} must be a finite real number, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise Ts01InputError(f"{name} must be finite, got {number!r}")
    return number


def _as_finite_float64_array(value: Any, name: str, ndim: int) -> FloatArray:
    """Return a finite, non-empty ``ndim``-D float64 copy checked before coercion."""
    if isinstance(value, np.ndarray):
        if value.dtype.kind not in "fiu":
            raise Ts01InputError(f"{name} must be real numeric, got dtype {value.dtype}")
    else:
        try:
            raw = np.asarray(value, dtype=object)
        except (TypeError, ValueError) as exc:
            raise Ts01InputError(f"{name} must be a real numeric array") from exc
        if any(not _is_real_scalar(item) for item in raw.ravel().tolist()):
            raise Ts01InputError(f"{name} must contain only finite real numbers")
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise Ts01InputError(f"{name} must be a real numeric array") from exc
    if arr.ndim != ndim:
        raise Ts01InputError(f"{name} must be {ndim}D, got shape {arr.shape}")
    if arr.size == 0 or not bool(np.all(np.isfinite(arr))):
        raise Ts01InputError(f"{name} must be non-empty and finite")
    return arr


def _as_strict_int(value: object, name: str) -> int:
    """Return ``value`` as an int, refusing bool and non-integral numbers."""
    if isinstance(value, bool | np.bool_) or not isinstance(value, numbers.Integral):
        raise Ts01InputError(f"{name} must be an integer, got {value!r}")
    return int(value)


def _sym_eigvals(matrix: FloatArray, error_type: type[Ts01GateError]) -> NDArray[np.float64]:
    """Return the ascending eigenvalues of the symmetric part of ``matrix``."""
    sym = np.asarray(0.5 * (matrix + matrix.T), dtype=np.float64)
    try:
        return np.asarray(np.linalg.eigvalsh(sym), dtype=np.float64)
    except np.linalg.LinAlgError as exc:
        raise error_type(f"eigenvalue computation failed: {exc}") from exc


def _rollout_values(
    a_mat: FloatArray, p_mat: FloatArray, rho: float, x0: FloatArray, n_steps: int
) -> tuple[float, ...]:
    """Roll ``x0`` forward ``n_steps`` and check ``V(x+) <= rho^2 V(x)`` each step."""
    values: list[float] = []
    state = x0.copy()
    prev = float(state @ p_mat @ state)
    if not math.isfinite(prev) or prev < -_STEP_TOL:
        raise Ts01ContractionError(f"initial quadratic form invalid: {prev!r}")
    values.append(prev)
    for _ in range(n_steps):
        state = a_mat @ state
        current = float(state @ p_mat @ state)
        bound = rho * rho * prev + _STEP_TOL * max(1.0, prev)
        if not math.isfinite(current) or current > bound:
            raise Ts01ContractionError(f"finite-step decrease violated: {current!r} > {bound!r}")
        values.append(current)
        prev = current
    return tuple(values)


def verify_ts01_contraction_metric(
    a_mat: Any,
    p_mat: Any,
    *,
    rho: float,
    delta_x0: Any | None = None,
    n_steps: int = 1,
    min_eig_floor: float = MIN_SPD_EIG,
) -> Ts01GateReport:
    """Verify the TS-01 discrete contraction metric ``(A, P, rho)``.

    Preconditions: finite real square ``A``/``P`` of shape ``(n, n)``,
    ``0 < rho < 1``, ``min_eig_floor > 0``, optional ``delta_x0`` of shape
    ``(n,)``, ``n_steps >= 1``;
    bool/complex/NaN/inf rejected pre-coercion. Postconditions: ``P`` symmetric
    within ``1e-12`` relative Frobenius with ``lambda_min >= min_eig_floor``,
    ``lambda_max(A^T P A - rho^2 P) <= 1e-12``, finite-step decrease holds, and
    inputs are not mutated.
    """
    rho_val = _as_finite_float64_scalar(rho, "rho")
    if not 0.0 < rho_val < 1.0:
        raise Ts01InputError(f"rho must satisfy 0 < rho < 1, got {rho_val!r}")
    floor = _as_finite_float64_scalar(min_eig_floor, "min_eig_floor")
    if floor <= 0.0:
        raise Ts01InputError(f"min_eig_floor must be > 0, got {floor!r}")
    steps = _as_strict_int(n_steps, "n_steps")
    if steps < 1:
        raise Ts01InputError(f"n_steps must be >= 1, got {steps!r}")
    a_arr = _as_finite_float64_array(a_mat, "A", 2)
    p_arr = _as_finite_float64_array(p_mat, "P", 2)
    if a_arr.shape != p_arr.shape or a_arr.shape[0] != a_arr.shape[1]:
        raise Ts01InputError(f"A/P must be square and equal, got {a_arr.shape} {p_arr.shape}")
    dim = int(a_arr.shape[0])
    x0: FloatArray | None = None
    if delta_x0 is not None:
        x0 = _as_finite_float64_array(delta_x0, "delta_x0", 1)
        if x0.shape != (dim,):
            raise Ts01InputError(f"delta_x0 shape {x0.shape} must match dim ({dim},)")
    residual = float(np.linalg.norm(p_arr - p_arr.T, ord="fro"))
    scale = max(1.0, float(np.linalg.norm(p_arr, ord="fro")))
    if residual > SYM_TOL * scale:
        raise Ts01MetricError(f"P asymmetric: ||P-P^T||_F={residual:.3e} > {SYM_TOL:.1e}*scale")
    min_eig = float(_sym_eigvals(p_arr, Ts01MetricError)[0])
    if not math.isfinite(min_eig) or min_eig < floor:
        raise Ts01MetricError(f"P not strictly positive definite: lambda_min={min_eig:.3e}")
    lyap = a_arr.T @ p_arr @ a_arr - (rho_val * rho_val) * p_arr
    max_eig_lyap = float(_sym_eigvals(lyap, Ts01ContractionError)[-1])
    if not math.isfinite(max_eig_lyap) or max_eig_lyap > LYAP_TOL:
        raise Ts01ContractionError(f"Lyapunov contraction violated: lambda_max={max_eig_lyap:.3e}")
    step_values = _rollout_values(a_arr, p_arr, rho_val, x0, steps) if x0 is not None else ()
    return Ts01GateReport(
        ok=True,
        dim=dim,
        rho=rho_val,
        symmetry_residual=residual,
        min_eig_P=min_eig,
        max_eig_lyap_diff=max_eig_lyap,
        step_values=step_values,
    )


def _require_path(value: object, name: str) -> Path:
    """Return ``value`` as a ``Path``; refuse non-paths, empty text and NUL bytes."""
    if isinstance(value, bool) or not isinstance(value, str | os.PathLike):
        raise Ev01ManifestError(f"{name} must be a path, got {value!r}")
    text = os.fspath(value)
    if not isinstance(text, str) or not text.strip() or "\x00" in text:
        raise Ev01ManifestError(f"{name} must be a non-empty path without NUL: {value!r}")
    return Path(text)


def _reject_constant(name: str) -> Any:
    """``parse_constant`` hook: refuse ``NaN`` and ``Infinity``."""
    raise Ev01ManifestError(f"manifest contains non-strict JSON constant {name!r}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """``object_pairs_hook``: refuse a repeated key instead of keeping the last."""
    counts = Counter(key for key, _ in pairs)
    repeated = sorted(key for key, count in counts.items() if count > 1)
    if repeated:
        raise Ev01ManifestError(f"manifest object has duplicate key(s): {repeated}")
    return dict(pairs)


def _resolve_confined_path(rel: str, root: Path) -> Path:
    """Resolve a normalized relative ``rel`` strictly inside ``root``."""
    if not rel or "\x00" in rel or "\\" in rel or rel.startswith("/") or ":" in rel.split("/")[0]:
        raise Ev01ManifestError(f"artifact path must be relative/normalized: {rel!r}")
    pure = Path(rel)
    if pure.is_absolute() or pure.drive or rel != pure.as_posix():
        raise Ev01ManifestError(f"artifact path must be relative/normalized: {rel!r}")
    if any(part in ("..", ".", "") for part in pure.parts):
        raise Ev01ManifestError(f"artifact path must be normalized: {rel!r}")
    candidate = (root / pure).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        raise Ev01ManifestError(f"artifact path escapes artifact root: {rel!r}")
    return candidate


def _sha256_file(path: Path) -> str:
    """Return the lowercase hex SHA-256 of the file at ``path``."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(_CHUNK), b""):
                digest.update(chunk)
    except OSError as exc:
        raise Ev01ManifestError(f"cannot read artifact {path}: {exc}") from exc
    return digest.hexdigest()


def _read_strict_json(manifest: Path) -> tuple[Any, bytes]:
    """Return the parsed manifest and its bytes; strict UTF-8 JSON only."""
    if not manifest.is_file():
        raise Ev01ManifestError(f"manifest_path must be an existing file: {manifest}")
    try:
        raw = manifest.read_bytes()
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Ev01ManifestError(f"manifest must be strict UTF-8 JSON: {exc}") from exc
    except OSError as exc:
        raise Ev01ManifestError(f"cannot read manifest {manifest}: {exc}") from exc
    try:
        parsed = json.loads(
            text, parse_constant=_reject_constant, object_pairs_hook=_reject_duplicate_keys
        )
    except Ev01ManifestError:
        raise
    except RecursionError as exc:
        raise Ev01ManifestError("manifest is too deeply nested to parse") from exc
    except (json.JSONDecodeError, ValueError) as exc:
        raise Ev01ManifestError(f"manifest must be strict JSON: {exc}") from exc
    return parsed, raw


def _parse_artifact_entries(parsed: Any) -> list[tuple[str, str]]:
    """Return the manifest's ``(path, sha256)`` pairs after shape checks."""
    if not isinstance(parsed, dict):
        raise Ev01ManifestError("manifest top level must be a JSON object")
    artifacts = parsed.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise Ev01ManifestError("manifest 'artifacts' must be a non-empty list")
    entries: list[tuple[str, str]] = []
    for entry in artifacts:
        if not isinstance(entry, dict):
            raise Ev01ManifestError(f"each artifact must be an object, got {entry!r}")
        rel, sha = entry.get("path"), entry.get("sha256")
        if not isinstance(rel, str) or not isinstance(sha, str):
            raise Ev01ManifestError(f"each artifact needs string 'path' and 'sha256': {entry!r}")
        if not _DIGEST_RE.fullmatch(sha):
            raise Ev01ManifestError(f"artifact sha256 must be lowercase 64-hex: {sha!r}")
        entries.append((rel, sha))
    return entries


def verify_ev01_manifest_non_aliasing(
    manifest_path: Path | str, artifact_root: Path | str
) -> Ev01NonAliasingReport:
    """Verify EV-01 confinement, disk integrity, and digest non-aliasing.

    Preconditions: both paths exist; strict UTF-8 JSON with a non-empty
    ``artifacts`` list of unique normalized relative paths and lowercase
    64-hex digests. Postconditions: every artifact resolves inside the root,
    its on-disk SHA-256 matches, all digests are distinct, and no writes occur.
    """
    manifest = _require_path(manifest_path, "manifest_path")
    root = _require_path(artifact_root, "artifact_root").resolve()
    if not root.is_dir():
        raise Ev01ManifestError(f"artifact_root must be an existing directory: {root}")
    parsed, raw = _read_strict_json(manifest)
    entries = _parse_artifact_entries(parsed)
    seen_paths: set[str] = set()
    seen_resolved: set[Path] = set()
    digests: list[str] = []
    for rel, declared in entries:
        if rel in seen_paths:
            raise Ev01ManifestError(f"duplicate artifact path: {rel!r}")
        seen_paths.add(rel)
        candidate = _resolve_confined_path(rel, root)
        if candidate in seen_resolved:
            raise Ev01ManifestError(f"duplicate artifact path (resolves alike): {rel!r}")
        seen_resolved.add(candidate)
        if not candidate.is_file():
            raise Ev01ManifestError(f"artifact file is missing: {rel!r}")
        actual = _sha256_file(candidate)
        if actual != declared:
            raise Ev01ManifestError(
                f"hash mismatch for {rel!r}: declared {declared}, disk {actual}"
            )
        digests.append(actual)
    if len(set(digests)) != len(digests):
        raise Ev01HashAliasingError("aliased evidence: distinct paths share a SHA-256 digest")
    return Ev01NonAliasingReport(
        ok=True,
        checked_artifacts=len(entries),
        unique_digests=len(set(digests)),
        manifest_sha256=hashlib.sha256(raw).hexdigest(),
    )
