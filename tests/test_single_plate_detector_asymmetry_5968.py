"""Failing-first TDD suite for AffineDrift#5968 Governing Claim 4."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.single_plate_detector_asymmetry import (
    BilateralStanceState,
    SinglePlateContractError,
    SupportPolygonContractError,
    evaluate_lead_vs_trail_asymmetry,
    evaluate_physical_feasibility,
    invert_single_plate_wrench,
)

MOD_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts/grf_observability/single_plate_detector_asymmetry.py"
)


def _heel_lift_fixture() -> BilateralStanceState:
    return BilateralStanceState(
        p_base_m=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        p_lead_m=np.array([0.25, 0.0, 0.0], dtype=np.float64),
        p_trail_m=np.array([-0.25, 0.0, 0.0], dtype=np.float64),
        w_lead_true=np.array([10.0, 0.0, 680.0, 0.0, 0.0, 0.0], dtype=np.float64),
        w_trail_true=np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0], dtype=np.float64),
        hull_lead_m=np.array(
            [[-0.10, -0.05], [0.14, -0.05], [0.14, 0.05], [-0.10, 0.05]],
            dtype=np.float64,
        ),
        hull_trail_m=np.array(
            [[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]],
            dtype=np.float64,
        ),
        mu_friction=0.6,
    )


def test_ac01_single_plate_inversion_zero_overdet_and_full_absorption() -> None:
    st = _heel_lift_fixture()
    delta = np.array([15.0, 0.0, -30.0, 0.0, -2.0, 0.0], dtype=np.float64)
    inv_clean = invert_single_plate_wrench(st, plate_under="lead")
    inv_pert = invert_single_plate_wrench(st, plate_under="lead", residual_base=delta)
    assert inv_clean.linear_overdetermination_eqs == 0
    assert inv_clean.closure_residual_norm <= 1e-12
    assert inv_pert.closure_residual_norm <= 1e-12
    assert inv_pert.w_inferred_unmeasured.flags.writeable is False
    # Exact G_trail^{-1} * delta with p_base - p_trail = (+0.25, 0, 0):
    # (p_base - p_trail) x [15, 0, -30] = [0, +7.5, 0] -> dtau_y = -2.0 + 7.5 = +5.5
    expected_shift = np.array([15.0, 0.0, -30.0, 0.0, 5.5, 0.0], dtype=np.float64)
    np.testing.assert_allclose(
        inv_pert.w_inferred_unmeasured - inv_clean.w_inferred_unmeasured,
        expected_shift,
        atol=1e-12,
    )


def test_ac02_feasibility_detectors_and_zero_fz_guard() -> None:
    hull = np.array(
        [[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]],
        dtype=np.float64,
    )
    ok = evaluate_physical_feasibility(
        np.array([5.0, 0.0, 20.0, 0.0, 0.0, 0.0]), hull, mu_friction=0.6
    )
    assert (ok.fz_nonnegative, ok.friction_cone, ok.cop_inside, ok.detected) == (
        True,
        True,
        True,
        False,
    )
    assert np.isclose(ok.friction_margin_N, 7.0, atol=1e-12)
    assert np.isclose(ok.cop_margin_m, 0.03, atol=1e-12)

    unloaded = evaluate_physical_feasibility(
        np.array([0.0, 0.0, -10.0, 0.0, 0.0, 0.0]), hull, mu_friction=0.6
    )
    assert (unloaded.fz_nonnegative, unloaded.cop_inside, unloaded.detected) == (
        False,
        False,
        True,
    )
    assert unloaded.cop_xy_m is None and unloaded.cop_margin_m is None


def test_ac03_lead_vs_trail_3_of_3_vs_0_of_3_and_symmetric_control() -> None:
    st = _heel_lift_fixture()
    residuals = (
        np.array([0.0, 0.0, -30.0, 0.0, 0.0, 0.0]),  # trips trail fz_nonnegative
        np.array([15.0, 0.0, 0.0, 0.0, 0.0, 0.0]),  # trips trail friction_cone
        np.array([0.0, 0.0, 0.0, 0.0, -2.0, 0.0]),  # trips trail cop_inside
    )
    rep = evaluate_lead_vs_trail_asymmetry(st, residuals)
    assert rep.n_cases == 3
    assert rep.lead_plate_detected == 3
    assert rep.trail_plate_detected == 0
    assert rep.asymmetry_delta == 3
    assert rep.lead_cases[0].fz_nonnegative is False
    assert rep.lead_cases[1].friction_cone is False
    assert rep.lead_cases[2].cop_inside is False

    sym = BilateralStanceState(
        p_base_m=st.p_base_m,
        p_lead_m=np.array([0.20, 0.0, 0.0]),
        p_trail_m=np.array([-0.20, 0.0, 0.0]),
        w_lead_true=np.array([0.0, 0.0, 350.0, 0.0, 0.0, 0.0]),
        w_trail_true=np.array([0.0, 0.0, 350.0, 0.0, 0.0, 0.0]),
        hull_lead_m=st.hull_lead_m,
        hull_trail_m=st.hull_lead_m,
        mu_friction=0.6,
    )
    sym_rep = evaluate_lead_vs_trail_asymmetry(sym, residuals)
    assert sym_rep.asymmetry_delta == 0


def test_ac04_rejects_clockwise_and_degenerate_polygons() -> None:
    cw_hull = np.array([[0.0, 0.0], [0.0, 0.1], [0.1, 0.1], [0.1, 0.0]])
    collinear = np.array([[0.0, 0.0], [0.1, 0.0], [0.2, 0.0]])
    w = np.array([0.0, 0.0, 100.0, 0.0, 0.0, 0.0])
    with pytest.raises(SupportPolygonContractError):
        evaluate_physical_feasibility(w, cw_hull, mu_friction=0.6)
    with pytest.raises(SupportPolygonContractError):
        evaluate_physical_feasibility(w, collinear, mu_friction=0.6)


@pytest.mark.parametrize("bad", [True, np.bool_(True), float("nan"), float("inf"), 1 + 0j])
def test_ac05_pre_coercion_numeric_hygiene_and_non_mutation(bad: object) -> None:
    hull = np.array([[-0.1, -0.1], [0.1, -0.1], [0.1, 0.1], [-0.1, 0.1]])
    w = np.array([0.0, 0.0, 100.0, 0.0, 0.0, 0.0], dtype=np.float64)
    w_snap = w.copy()
    evaluate_physical_feasibility(w, hull, mu_friction=0.6)
    np.testing.assert_array_equal(w, w_snap)

    w_bad = np.array([bad, 0.0, 100.0, 0.0, 0.0, 0.0], dtype=object)
    with pytest.raises(SinglePlateContractError):
        evaluate_physical_feasibility(w_bad, hull, mu_friction=0.6)


def test_ac06_ast_no_assert_or_print_and_python_dash_o_survival() -> None:
    tree = ast.parse(MOD_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )
    cmd = [
        sys.executable,
        "-O",
        "-c",
        "import numpy as np; "
        "from scripts.grf_observability.single_plate_detector_asymmetry import "
        "evaluate_physical_feasibility, SinglePlateContractError; "
        "h = np.array([[-1.,-1.],[1.,-1.],[1.,1.],[-1.,1.]])\n"
        "try:\n"
        " evaluate_physical_feasibility(\n"
        "  np.array([True,0,10,0,0,0], dtype=object), h, mu_friction=0.5\n"
        " )\n"
        " raise SystemExit(1)\n"
        "except SinglePlateContractError:\n"
        " raise SystemExit(0)",
    ]
    assert subprocess.run(cmd, check=False).returncode == 0
