"""Unit tests for #5565 slice NC-05: LTV backward reachability Gramian contract."""

from __future__ import annotations

import ast
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from src.affine_control.nc05_gramian_contract import (
    GramianContractError,
    LtvGramianResult,
    evaluate_ltv_gramian_contract,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB_PATH = REPO_ROOT / "src" / "affine_control" / "nc05_gramian_contract.py"


def _ltv_system(n_steps: int = 4) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a deterministic 2-state, 1-input LTV double-integrator sequence."""
    a_seq = np.array(
        [[[1.0, 0.1 + 0.02 * k], [0.0, 0.98 - 0.01 * k]] for k in range(n_steps)],
        dtype=np.float64,
    )
    b_seq = np.array([[[0.005], [0.1 + 0.01 * k]] for k in range(n_steps)], dtype=np.float64)
    target = np.array([0.25, -0.4], dtype=np.float64)
    return a_seq, b_seq, target


def test_backward_gramian_is_symmetric_psd_and_loewner_monotone() -> None:
    """Gramians stay symmetric, PSD, and non-decreasing in the Loewner order."""
    a_seq, b_seq, target = _ltv_system(n_steps=5)
    result = evaluate_ltv_gramian_contract(a_seq, b_seq, target, regularization_weight=10.0)
    assert isinstance(result, LtvGramianResult)
    assert result.is_symmetric is True
    assert result.is_psd is True
    assert result.loewner_monotone is True
    assert len(result.step_gramians) == 5

    np.testing.assert_allclose(result.gramian, result.gramian.T, atol=1e-12)
    assert result.min_eigenvalue >= -1e-10
    assert result.max_eigenvalue >= result.min_eigenvalue

    for prev, curr in zip(result.step_gramians, result.step_gramians[1:], strict=False):
        diff = curr - prev
        np.testing.assert_allclose(diff, diff.T, atol=1e-12)
        assert float(np.min(np.linalg.eigvalsh(diff))) >= -1e-10


def test_regularized_minimum_energy_bound_is_finite_and_monotone_in_weight() -> None:
    """Increasing regularization weight must not decrease the energy/control bound."""
    a_seq, b_seq, target = _ltv_system(n_steps=4)
    weights = (0.0, 0.1, 1.0, 10.0, 100.0, 1e4)
    results = [
        evaluate_ltv_gramian_contract(a_seq, b_seq, target, regularization_weight=w)
        for w in weights
    ]
    energies = [r.regularized_energy_bound for r in results]
    norms = [r.regularized_control_norm_bound for r in results]
    assert all(math.isfinite(e) and e >= 0.0 for e in energies)
    assert all(math.isfinite(n) and n >= 0.0 for n in norms)
    for earlier, later in zip(energies, energies[1:], strict=False):
        assert later >= earlier - 1e-12
    for earlier, later in zip(norms, norms[1:], strict=False):
        assert later >= earlier - 1e-12


def test_singular_gramian_remains_finite_with_regularization() -> None:
    """An uncontrollable direction (singular Gramian) still yields a finite bound."""
    a_seq = np.array([np.eye(2), np.eye(2)], dtype=np.float64)
    b_seq = np.array([[[1.0], [0.0]], [[1.0], [0.0]]], dtype=np.float64)
    target = np.array([1.0, 2.0], dtype=np.float64)
    result = evaluate_ltv_gramian_contract(a_seq, b_seq, target, regularization_weight=5.0)
    assert result.min_eigenvalue == pytest.approx(0.0, abs=1e-12)
    assert math.isfinite(result.regularized_energy_bound)
    assert result.regularized_energy_bound > 0.0


@pytest.mark.parametrize(
    "bad_weight",
    [True, False, np.bool_(True), float("nan"), float("inf"), -0.1, "1.0"],
)
def test_rejects_bool_nan_inf_negative_or_non_real_weight(bad_weight: Any) -> None:
    """Reject bool, NaN, inf, and negative regularization weights before float coercion."""
    a_seq, b_seq, target = _ltv_system(n_steps=2)
    with pytest.raises(GramianContractError):
        evaluate_ltv_gramian_contract(a_seq, b_seq, target, regularization_weight=bad_weight)


def test_rejects_bool_nan_inf_and_bad_shapes_in_arrays() -> None:
    """Reject bool, NaN, inf, and mismatched shapes in A, B, and target_state."""
    a_seq, b_seq, target = _ltv_system(n_steps=2)
    bad_cases: list[tuple[Any, Any, Any]] = [
        (np.ones((2, 2, 2), dtype=bool), b_seq, target),
        (a_seq, np.ones((2, 2, 1), dtype=bool), target),
        (a_seq, b_seq, np.array([True, False])),
        (np.array([[[np.nan, 0.0], [0.0, 1.0]]]), b_seq[:1], target),
        (a_seq, np.array([[[np.inf], [0.0]], [[0.0], [1.0]]]), target),
        (a_seq, b_seq, np.array([1.0, np.nan])),
        (np.zeros((0, 2, 2)), np.zeros((0, 2, 1)), target),
        (a_seq, b_seq[:1], target),
        (a_seq, b_seq, np.array([1.0, 2.0, 3.0])),
    ]
    for bad_a, bad_b, bad_t in bad_cases:
        with pytest.raises(GramianContractError):
            evaluate_ltv_gramian_contract(bad_a, bad_b, bad_t)


def test_library_has_no_bare_asserts_and_runs_under_python_dash_o() -> None:
    """No bare assert statements in the library; contracts still enforce under python -O."""
    tree = ast.parse(LIB_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))
    code = (
        "from src.affine_control.nc05_gramian_contract import "
        "GramianContractError, evaluate_ltv_gramian_contract\n"
        "try:\n"
        "    evaluate_ltv_gramian_contract([[[1.0]]], [[[1.0]]], [1.0], regularization_weight=True)\n"
        "except GramianContractError:\n"
        "    pass\n"
        "else:\n"
        "    raise SystemExit(2)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-O", "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
