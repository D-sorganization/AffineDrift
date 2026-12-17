"""TS-01/EV-01 held-repro regression gate tests (Refs #5565)."""

from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path
from typing import Any, SupportsFloat, TypeGuard, get_type_hints

import numpy as np
import pytest

from src.affine_control.ts_ev_repro_gate import (
    Ev01HashAliasingError,
    Ev01ManifestError,
    Ts01ContractionError,
    Ts01InputError,
    Ts01MetricError,
    verify_ev01_manifest_non_aliasing,
    verify_ts01_contraction_metric,
)


def _write_artifact(root: Path, rel: str, data: bytes) -> dict[str, str]:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"path": rel, "sha256": hashlib.sha256(data).hexdigest()}


def test_ts01_exact_contraction_and_finite_step_decrease() -> None:
    a_mat = np.array([[0.6, 0.0], [0.0, 0.5]], dtype=np.float64)
    p_mat = np.array([[2.0, 0.0], [0.0, 4.0]], dtype=np.float64)
    dx0 = np.array([1.0, 1.0], dtype=np.float64)
    rep = verify_ts01_contraction_metric(a_mat, p_mat, rho=0.7, delta_x0=dx0, n_steps=2)
    assert rep.ok is True
    assert np.isclose(rep.min_eig_P, 2.0, rtol=0.0, atol=1e-12)
    assert np.isclose(rep.max_eig_lyap_diff, -0.26, rtol=0.0, atol=1e-12)
    assert np.allclose(rep.step_values, [6.0, 1.72, 0.5092], rtol=0.0, atol=1e-12)


def test_ts01_coupled_metric_passes_and_expanding_system_fails() -> None:
    a_mat = np.array([[0.5, 0.1], [0.0, 0.4]], dtype=np.float64)
    p_mat = np.array([[2.0, 0.2], [0.2, 1.5]], dtype=np.float64)
    rep = verify_ts01_contraction_metric(a_mat, p_mat, rho=0.6)
    assert rep.ok is True and rep.min_eig_P >= 1.42 and rep.max_eig_lyap_diff < -0.17
    a_exp = np.array([[1.05, 0.0], [0.0, 0.5]], dtype=np.float64)
    with pytest.raises(Ts01ContractionError):
        verify_ts01_contraction_metric(a_exp, np.eye(2, dtype=np.float64), rho=0.9)


@pytest.mark.parametrize(
    "bad_P",
    [
        np.array([[2.0, 0.3], [0.0, 2.0]], dtype=np.float64),
        np.array([[1.0, 0.0], [0.0, 5.0e-10]], dtype=np.float64),
    ],
)
def test_ts01_rejects_asymmetric_or_near_singular_metric(bad_P: np.ndarray) -> None:
    a_mat = 0.5 * np.eye(2, dtype=np.float64)
    with pytest.raises(Ts01MetricError):
        verify_ts01_contraction_metric(a_mat, bad_P, rho=0.8)


@pytest.mark.parametrize(
    "bad_A,bad_P,bad_rho",
    [
        (np.array([[True, False], [False, True]]), np.eye(2), 0.8),
        (np.eye(2), np.array([[1.0, np.nan], [0.0, 1.0]]), 0.8),
        (np.eye(2), np.array([[1.0, 0.0], [0.0, np.inf]]), 0.8),
        (np.eye(2), np.array([[1.0 + 1.0j, 0.0], [0.0, 1.0]]), 0.8),
        (0.5 * np.eye(2), np.eye(2), True),
        (0.5 * np.eye(2), np.eye(2), 1.0),
        (np.eye(3), np.eye(2), 0.8),
        (np.ones((2, 3)), np.eye(2), 0.8),
    ],
)
def test_ts01_pre_coercion_rejects_bool_nan_inf_and_invalid_rho(
    bad_A: Any, bad_P: Any, bad_rho: Any
) -> None:
    with pytest.raises(Ts01InputError):
        verify_ts01_contraction_metric(bad_A, bad_P, rho=bad_rho)
    eye = np.eye(2, dtype=np.float64)
    for kwargs in ({"delta_x0": np.ones(3)}, {"n_steps": 0}, {"n_steps": True}):
        with pytest.raises(Ts01InputError):
            verify_ts01_contraction_metric(eye, eye, rho=0.5, **kwargs)


def test_ev01_distinct_hashes_pass_and_aliased_hashes_fail(tmp_path: Path) -> None:
    a1 = _write_artifact(tmp_path, "trust/a.json", b'{"metric":1.0}\n')
    a2 = _write_artifact(tmp_path, "trust/b.json", b'{"metric":2.0}\n')
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"artifacts": [a1, a2]}), encoding="utf-8")
    rep = verify_ev01_manifest_non_aliasing(manifest, tmp_path)
    assert rep.ok is True and rep.checked_artifacts == 2 and rep.unique_digests == 2
    assert rep.manifest_sha256 == hashlib.sha256(manifest.read_bytes()).hexdigest()

    a3 = _write_artifact(tmp_path, "trust/c_alias.json", b'{"metric":1.0}\n')
    manifest.write_text(json.dumps({"artifacts": [a1, a3]}), encoding="utf-8")
    with pytest.raises(Ev01HashAliasingError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)


def test_ev01_rejects_tampered_hash_and_path_traversal(tmp_path: Path) -> None:
    a1 = _write_artifact(tmp_path, "trust/a.json", b'{"v":1}\n')
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"artifacts": [{"path": a1["path"], "sha256": "0" * 64}]}), encoding="utf-8"
    )
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)

    manifest.write_text(
        json.dumps({"artifacts": [{"path": "../escape.json", "sha256": a1["sha256"]}]}),
        encoding="utf-8",
    )
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)


@pytest.mark.parametrize(
    "manifest_obj",
    [
        {"artifacts": []},
        {"artifacts": [{"path": "trust/a.json", "sha256": "A" * 64}]},
        {"artifacts": [{"path": "trust/a.json", "sha256": "xyz"}]},
        {"artifacts": [{"path": "trust/missing.json", "sha256": "0" * 64}]},
    ],
)
def test_ev01_rejects_malformed_manifests(tmp_path: Path, manifest_obj: dict[str, object]) -> None:
    _write_artifact(tmp_path, "trust/a.json", b"data\n")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(manifest_obj), encoding="utf-8")
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)


def test_ev01_rejects_duplicate_paths_empty_and_non_strict_json(tmp_path: Path) -> None:
    a1 = _write_artifact(tmp_path, "trust/a.json", b"data\n")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"artifacts": [a1, a1]}), encoding="utf-8")
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)

    manifest.write_text('{"artifacts": NaN}', encoding="utf-8")
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)

    manifest.write_bytes(b"\xff\xfe{}")
    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(manifest, tmp_path)

    with pytest.raises(Ev01ManifestError):
        verify_ev01_manifest_non_aliasing(tmp_path / "nope.json", tmp_path)


#: Nesting deeper than the JSON decoder's recursion limit.
DEEP_NESTING = 100_000


def _good_manifest(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    root = tmp_path / "root"
    entry = _write_artifact(root, "t/a.json", b'{"a": 1}')
    return tmp_path / "manifest.json", root, entry


def _duplicate_key_manifests(entry: dict[str, str]) -> dict[str, str]:
    """Manifests whose last duplicate key would hide a tampered earlier value."""
    good, tampered = entry["sha256"], "0" * 64
    return {
        "sha256": (
            f'{{"artifacts": [{{"path": "t/a.json", "sha256": "{tampered}", "sha256": "{good}"}}]}}'
        ),
        "path": f'{{"artifacts": [{{"path": "../x", "path": "t/a.json", "sha256": "{good}"}}]}}',
        "artifacts": (
            f'{{"artifacts": [{{"path": "t/a.json", "sha256": "{tampered}"}}], '
            f'"artifacts": [{json.dumps(entry)}]}}'
        ),
    }


@pytest.mark.parametrize("key", ["sha256", "path", "artifacts"])
def test_ev01_rejects_duplicate_json_keys(tmp_path: Path, key: str) -> None:
    manifest, root, entry = _good_manifest(tmp_path)
    manifest.write_text(_duplicate_key_manifests(entry)[key], encoding="utf-8")
    with pytest.raises(Ev01ManifestError, match="duplicate key"):
        verify_ev01_manifest_non_aliasing(manifest, root)


def test_ev01_rejects_nul_in_artifact_path(tmp_path: Path) -> None:
    manifest, root, entry = _good_manifest(tmp_path)
    bad = dict(entry, path="t/a\u0000.json")
    manifest.write_text(json.dumps({"artifacts": [bad]}), encoding="utf-8")
    with pytest.raises(Ev01ManifestError, match="relative/normalized"):
        verify_ev01_manifest_non_aliasing(manifest, root)


@pytest.mark.parametrize("bad_root", ["", "   ", "root\u0000x"])
def test_ev01_rejects_empty_or_nul_artifact_root(tmp_path: Path, bad_root: str) -> None:
    manifest, _, entry = _good_manifest(tmp_path)
    manifest.write_text(json.dumps({"artifacts": [entry]}), encoding="utf-8")
    with pytest.raises(Ev01ManifestError, match="artifact_root"):
        verify_ev01_manifest_non_aliasing(manifest, bad_root)


def test_ev01_rejects_nul_in_manifest_path(tmp_path: Path) -> None:
    _, root, _ = _good_manifest(tmp_path)
    with pytest.raises(Ev01ManifestError, match="manifest_path"):
        verify_ev01_manifest_non_aliasing("m\u0000.json", root)


def test_ev01_rejects_deeply_nested_manifest(tmp_path: Path) -> None:
    manifest, root, _ = _good_manifest(tmp_path)
    manifest.write_text("[" * DEEP_NESTING, encoding="utf-8")
    with pytest.raises(Ev01ManifestError, match="nested"):
        verify_ev01_manifest_non_aliasing(manifest, root)


def test_ts01_rejects_a_zero_eigenvalue_floor() -> None:
    singular = np.diag([1.0, 0.0])
    with pytest.raises(Ts01InputError, match="min_eig_floor"):
        verify_ts01_contraction_metric(0.5 * np.eye(2), singular, rho=0.8, min_eig_floor=0.0)


def test_scalar_guard_is_a_type_guard_without_a_suppression() -> None:
    """The real-scalar guard narrows to a float-coercible type on its own."""
    module = importlib.import_module("src.affine_control.ts_ev_repro_gate")
    hints = get_type_hints(module._is_real_scalar)
    assert hints["return"] == TypeGuard[SupportsFloat]
    assert module.__file__ is not None
    source = Path(module.__file__).read_text(encoding="utf-8")
    assert "# type: ignore" not in source
