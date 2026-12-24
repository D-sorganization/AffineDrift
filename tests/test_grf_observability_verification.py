"""Golden checks for GRF plate nullity, loop decoupling, and one-foot leak.

Issue #5969 (epic #5968). The oracle below recomputes ranks and the
Newton-Euler transport; it does not trust the table builder's arithmetic.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability import (
    closure_problem,
    decoupling_report,
    foot_position,
    infer_unmeasured,
    newton_euler_matrix,
    nullspace_table,
    observation_matrix,
    plate_reading,
    residual_transfers_exactly,
    residual_vector,
    schematic_svg,
    single_plate_left_equivalent,
    true_wrench,
    write_artifacts,
)

_GOLDEN: dict[tuple[str, str], dict[str, int]] = {
    ("3d", "no_grf"): {
        "unknowns": 12,
        "ne_rank": 6,
        "observation_rank": 0,
        "reduction": 0,
        "nullity": 6,
        "redundant_checks": 0,
        "measured_channels": 0,
    },
    ("3d", "single_plate"): {
        "unknowns": 12,
        "ne_rank": 6,
        "observation_rank": 6,
        "reduction": 0,
        "nullity": 6,
        "redundant_checks": 6,
        "measured_channels": 6,
    },
    ("3d", "dual_plate"): {
        "unknowns": 12,
        "ne_rank": 6,
        "observation_rank": 12,
        "reduction": 6,
        "nullity": 0,
        "redundant_checks": 6,
        "measured_channels": 12,
    },
    ("3d", "one_foot_plate"): {
        "unknowns": 12,
        "ne_rank": 6,
        "observation_rank": 6,
        "reduction": 6,
        "nullity": 0,
        "redundant_checks": 0,
        "measured_channels": 6,
    },
    ("planar", "no_grf"): {
        "unknowns": 6,
        "ne_rank": 3,
        "observation_rank": 0,
        "reduction": 0,
        "nullity": 3,
        "redundant_checks": 0,
        "measured_channels": 0,
    },
    ("planar", "single_plate"): {
        "unknowns": 6,
        "ne_rank": 3,
        "observation_rank": 3,
        "reduction": 0,
        "nullity": 3,
        "redundant_checks": 3,
        "measured_channels": 3,
    },
    ("planar", "dual_plate"): {
        "unknowns": 6,
        "ne_rank": 3,
        "observation_rank": 6,
        "reduction": 3,
        "nullity": 0,
        "redundant_checks": 3,
        "measured_channels": 6,
    },
    ("planar", "one_foot_plate"): {
        "unknowns": 6,
        "ne_rank": 3,
        "observation_rank": 3,
        "reduction": 3,
        "nullity": 0,
        "redundant_checks": 0,
        "measured_channels": 3,
    },
}

_HALF_LENGTH_M = 0.13
_HALF_WIDTH_M = 0.05
_FRICTION_MU = 0.30
_OTHER_FOOT = {"lead": "trail", "trail": "lead"}


def _skew(position: np.ndarray) -> np.ndarray:
    x_m, y_m, z_m = position
    return np.array(
        [[0.0, -z_m, y_m], [z_m, 0.0, -x_m], [-y_m, x_m, 0.0]],
        dtype=float,
    )


def _transport(position: np.ndarray) -> np.ndarray:
    """Origin-frame wrench map used as the test oracle, not the library helper."""
    mapped = np.eye(6)
    mapped[3:, :3] = _skew(position)
    return mapped


def _numpy_nullity(frame: str, configuration: str, plate_under: str = "lead") -> int:
    newton = np.array(newton_euler_matrix(frame), dtype=float)
    observed = observation_matrix(frame, configuration, plate_under)
    if observed.rows == 0:
        stacked = newton
    else:
        stacked = np.vstack([newton, np.array(observed, dtype=float)])
    rank = int(np.linalg.matrix_rank(stacked, tol=1e-8))
    return int(stacked.shape[1] - rank)


def _contact_flags(wrench: np.ndarray) -> tuple[bool, bool, bool]:
    force_x, force_y, force_z = wrench[:3]
    moment_x, moment_y = wrench[3], wrench[4]
    vertical_ok = bool(force_z >= 0.0)
    if force_z == 0.0:
        cop_ok = False
    else:
        cop_x = float(-moment_y / force_z)
        cop_y = float(moment_x / force_z)
        cop_ok = abs(cop_x) <= _HALF_LENGTH_M and abs(cop_y) <= _HALF_WIDTH_M
    friction_ok = bool(vertical_ok and np.hypot(force_x, force_y) <= _FRICTION_MU * force_z)
    return vertical_ok, cop_ok, friction_ok


def test_golden_nullspace_counts_match_an_independent_rank() -> None:
    """3D is 6+6 and planar is 3+3 for the four plate configurations."""
    rows = {(row.frame, row.configuration): row for row in nullspace_table()}
    assert set(rows) == set(_GOLDEN)
    for key, expected in _GOLDEN.items():
        row = rows[key]
        assert row.unknowns == expected["unknowns"]
        assert row.ne_rank == expected["ne_rank"]
        assert row.observation_rank == expected["observation_rank"]
        assert row.reduction == expected["reduction"]
        assert row.nullity == expected["nullity"]
        assert row.redundant_checks == expected["redundant_checks"]
        assert row.measured_channels == expected["measured_channels"]
        assert _numpy_nullity(key[0], key[1]) == expected["nullity"]
        assert row.nullity == row.unknowns - row.ne_rank - row.reduction
        assert row.redundant_checks == row.observation_rank - row.reduction


def test_one_foot_plate_closes_either_foot() -> None:
    for frame in ("3d", "planar"):
        for plate_under in ("lead", "trail"):
            assert _numpy_nullity(frame, "one_foot_plate", plate_under) == 0


def test_single_plate_is_the_newton_euler_net_wrench() -> None:
    """A plate under both feet is a frame change of the whole-body balance."""
    for frame in ("3d", "planar"):
        assert single_plate_left_equivalent(frame)
        newton = newton_euler_matrix(frame)
        observed = observation_matrix(frame, "single_plate")
        columns = [np.array(vector, dtype=float).reshape(-1) for vector in newton.nullspace()]
        basis = np.column_stack(columns)
        observed_np = np.array(observed, dtype=float)
        assert observed.rows == newton.rows
        assert basis.shape[1] == newton.cols - newton.rows
        assert np.allclose(observed_np @ basis, 0.0, atol=1e-8)


def test_disjoint_columns_give_a_direct_sum_not_an_inertia_orthogonality() -> None:
    report = decoupling_report()
    assert set(report.lower_columns).isdisjoint(report.upper_columns)
    assert report.direct_sum is True
    assert report.intersection_dimension == 0
    assert report.combined_nullity == report.lower_nullity + report.upper_nullity
    assert report.euclidean_inner_product == 0
    assert report.inertia_inner_product != 0
    assert set(report.shared_lower_columns) & set(report.shared_upper_columns)
    assert report.shared_column_direct_sum is False


def test_newton_euler_residual_is_carried_only_by_the_open_foot() -> None:
    """100% of a whole-body residual appears on the unmeasured foot."""
    for plate_under, open_foot in _OTHER_FOOT.items():
        assert residual_transfers_exactly(plate_under)
        delta = np.array(residual_vector("vertical"), dtype=float)
        inferred = np.array(infer_unmeasured(plate_under, "vertical"), dtype=float)
        truth = np.array(true_wrench(open_foot), dtype=float)
        carried = _transport(np.array(foot_position(open_foot), dtype=float)) @ (inferred - truth)
        assert np.allclose(carried, delta, atol=1e-8)
        measured = np.array(plate_reading(plate_under, "vertical"), dtype=float)
        assert np.allclose(measured, np.array(true_wrench(plate_under), dtype=float))


def test_mocap_inertia_and_registration_still_close_on_the_open_foot() -> None:
    for plate_under in ("lead", "trail"):
        problem = closure_problem(plate_under)
        assert problem.inferred_foot == _OTHER_FOOT[plate_under]
        assert float(np.linalg.norm(problem.origin_residual)) > 1.0
        measured_error = np.array(problem.measured_wrench) - np.array(problem.plate_wrench)
        assert np.allclose(measured_error, 0.0, atol=1e-12)
        gap = np.array(problem.inferred_wrench) - np.array(problem.true_inferred_wrench)
        carried = _transport(np.array(problem.inferred_position, dtype=float)) @ gap
        assert np.allclose(carried, np.array(problem.origin_residual, dtype=float), atol=1e-8)


def test_lead_and_trail_placement_trip_different_contact_residuals() -> None:
    """The same residual is visible on the light trail foot and hidden on the lead."""
    expected = {
        ("vertical", "lead"): (False, False, False),
        ("vertical", "trail"): (True, True, True),
        ("shear", "lead"): (True, True, False),
        ("shear", "trail"): (True, True, True),
        ("moment", "lead"): (True, False, True),
        ("moment", "trail"): (True, True, True),
    }
    for (residual, plate_under), flags in expected.items():
        open_foot = _OTHER_FOOT[plate_under]
        inferred = np.array(infer_unmeasured(plate_under, residual), dtype=float)
        assert _contact_flags(inferred) == flags
        assert _contact_flags(np.array(true_wrench(open_foot), dtype=float)) == (True, True, True)
        carried = _transport(np.array(foot_position(open_foot), dtype=float))
        delta = np.array(residual_vector(residual), dtype=float)
        error = inferred - np.array(true_wrench(open_foot), dtype=float)
        assert np.allclose(carried @ error, delta, atol=1e-8)


def test_schematic_names_the_four_plates_and_the_direct_sum() -> None:
    svg = schematic_svg()
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert svg.endswith("</svg>")
    assert "<title>Ground-Reaction Observability</title>" in svg
    assert "<desc>" in svg and "</desc>" in svg
    assert "<script" not in svg
    for label in (
        "No GRF",
        "Single Plate",
        "Dual Plate",
        "One-Foot Plate",
        "N_lower",
        "N_upper",
        "nullity 6",
        "nullity 3",
    ):
        assert label in svg


def test_artifacts_round_trip_the_table_and_the_diagram(tmp_path: Path) -> None:
    destination = write_artifacts(tmp_path)
    payload = json.loads((destination / "nullspace-counts.json").read_text(encoding="utf-8"))
    assert len(payload["rows"]) == 8
    assert payload["rows"][2]["configuration"] == "dual_plate"
    assert payload["rows"][2]["measured_channels"] == 12
    assert (destination / "plate-schematic.svg").read_text(encoding="utf-8") == schematic_svg()
    assert not (tmp_path / "articles" / "grf-observability-and-loop-decoupling.qmd").exists()


def test_rejected_names_and_a_file_artifact_path_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="frame"):
        newton_euler_matrix("spatial")
    with pytest.raises(ValueError, match="plate"):
        observation_matrix("3d", "one_foot_plate", "both")
    with pytest.raises(ValueError, match="configuration"):
        observation_matrix("3d", "pressure_mat")
    with pytest.raises(ValueError, match="residual"):
        residual_vector("lateral")
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("blocked", encoding="utf-8")
    with pytest.raises(ValueError, match="directory"):
        write_artifacts(blocked)


def test_zero_vertical_force_leaves_the_centre_of_pressure_undefined() -> None:
    from scripts.grf_observability.leak import contact_flags

    flags = contact_flags((0.0, 0.0, 0.0, 0.0, 0.0, 0.0))
    assert flags["fz_nonnegative"] is True
    assert flags["cop_inside"] is False
    assert flags["friction_cone"] is True


def test_cli_prints_the_nullspace_table(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    bundle = tmp_path / "rank-bundle.json"
    monkeypatch.setattr("scripts.grf_observability.__main__.write_artifacts", lambda: tmp_path)
    monkeypatch.setattr("scripts.grf_observability.__main__.write_rank_bundle", lambda: bundle)
    from scripts.grf_observability.__main__ import main

    assert main() == 0
    printed = capsys.readouterr().out
    assert printed.splitlines()[-1] == str(bundle)
    assert "dual_plate" in printed
    assert "nullity=0" in printed
    assert str(tmp_path) in printed
