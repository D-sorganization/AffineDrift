"""Failing-first contract tests for rotation-vector / unwrap / hemisphere continuity (#5408 slice 2933).

Covers REQ-5408-03 (rotation vector <-> SO(3)), REQ-5408-04 (angle wrap/unwrap) and
REQ-5408-05 (quaternion hemisphere continuity). Deterministic analytic fixtures only;
no RNG, no mocks. Tolerances are relative to pi / unit scale.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.affine_control.so3_representations import quat_to_rotmat, validate_so3
from src.affine_control.so3_rotation_vector import (
    ensure_quat_continuity,
    rotmat_to_rotvec,
    rotvec_to_rotmat,
    unwrap_angles,
    wrap_angle,
)

REL = 1e-12


def _axis_angle_rotmat(axis: np.ndarray, theta: float) -> np.ndarray:
    u = np.asarray(axis, dtype=np.float64)
    u = u / float(np.linalg.norm(u))
    q = np.array([math.cos(theta / 2), *(math.sin(theta / 2) * u)], dtype=np.float64)
    return quat_to_rotmat(q)


def test_rotvec_roundtrip_analytic() -> None:
    for axis, theta in [
        (np.array([0.0, 0.0, 1.0]), 0.7),
        (np.array([1.0, 2.0, 3.0]), -1.9),
        (np.array([1.0, 0.0, 0.0]), math.pi),
        (np.array([0.3, -0.8, 0.52]), 1e-9),
        (np.array([1.0, 1.0, 0.0]), 0.0),
    ]:
        u = axis / float(np.linalg.norm(axis))
        vec = u * theta
        R = rotvec_to_rotmat(vec)
        validate_so3(R)
        np.testing.assert_allclose(R, _axis_angle_rotmat(axis, theta), rtol=REL, atol=REL)
        back = rotmat_to_rotvec(R)
        if abs(theta) < math.pi - 1e-6:
            np.testing.assert_allclose(back, vec, rtol=1e-9, atol=1e-12)
            assert float(np.linalg.norm(back)) <= math.pi + 1e-12


def test_rotvec_canonical_pi_hemisphere() -> None:
    # theta = pi about -z is the same rotation as +pi about +z; canonical form is unique.
    R = rotvec_to_rotmat(np.array([0.0, 0.0, -math.pi]))
    back = rotmat_to_rotvec(R)
    assert abs(float(np.linalg.norm(back)) - math.pi) <= 1e-12 * math.pi
    np.testing.assert_allclose(rotvec_to_rotmat(back), R, rtol=REL, atol=REL)


def test_dbc_rejects_bool_nan_inf_wrong_type_and_shape() -> None:
    for bad in [
        np.array([True, False, False]),
        np.array([np.nan, 0.0, 0.0]),
        np.array([np.inf, 0.0, 0.0]),
        np.array([1.0 + 1j, 0.0, 0.0]),
        np.array([1.0, 0.0]),
        np.array([[1.0, 0.0, 0.0]]),
        "not-a-vector",
        None,
    ]:
        with pytest.raises(ValueError):
            rotvec_to_rotmat(bad)
    with pytest.raises(ValueError):
        rotmat_to_rotvec(np.diag([1.0, 1.0, -1.0]))  # reflection
    with pytest.raises(ValueError):
        wrap_angle(float("nan"))
    with pytest.raises(ValueError):
        wrap_angle(True)
    with pytest.raises(ValueError):
        unwrap_angles(np.array([0.0, np.inf]))
    with pytest.raises(ValueError):
        unwrap_angles(np.array([[0.0, 1.0]]))
    with pytest.raises(ValueError):
        ensure_quat_continuity(np.array([[2.0, 0.0, 0.0, 0.0]]))  # forged non-unit record
    with pytest.raises(ValueError):
        ensure_quat_continuity(np.empty((0, 4)))


def test_wrap_unwrap_known_answers() -> None:
    assert wrap_angle(math.pi) == pytest.approx(math.pi, rel=REL)
    assert wrap_angle(-math.pi) == pytest.approx(math.pi, rel=REL)  # (-pi, pi] canonical
    assert wrap_angle(3 * math.pi / 2) == pytest.approx(-math.pi / 2, rel=REL)
    assert wrap_angle(0.25) == pytest.approx(0.25, rel=REL)
    seq = np.array([3.0, 3.1, -3.1, -3.0, 0.0])
    out = unwrap_angles(seq)
    # steps of -6.2 rad wrap to +0.0832, then -0.1; final 0.0 stays continuous from -3.0+2pi
    expected = np.array(
        [3.0, 3.1, 3.1 + (2 * math.pi - 6.2), 3.1 + (2 * math.pi - 6.2) + 0.1, 2 * math.pi]
    )
    np.testing.assert_allclose(out, expected, rtol=1e-12, atol=1e-12)
    # congruent to the input mod 2*pi at every sample, and no remaining step exceeds pi
    turns = (out - seq) / (2 * math.pi)
    np.testing.assert_allclose(turns, np.round(turns), rtol=0.0, atol=1e-12)
    assert bool(np.all(np.abs(np.diff(out)) <= math.pi))


def test_quat_continuity_flips_and_forged_record_recomputation() -> None:
    qs = []
    for theta in (0.0, 0.4, 0.8, 1.2):
        q = np.array([math.cos(theta / 2), 0.0, 0.0, math.sin(theta / 2)])
        qs.append(q)
    forged = np.array([qs[0], -qs[1], qs[2], -qs[3]], dtype=np.float64)
    out = ensure_quat_continuity(forged)
    dots = np.sum(out[1:] * out[:-1], axis=1)
    assert bool(np.all(dots >= 0.0))  # recomputed verdict: hemisphere-continuous
    # input not mutated
    np.testing.assert_array_equal(forged[1], -qs[1])
    # the function under test flips exactly the forged rows back and nothing else
    np.testing.assert_array_equal(out, np.array(qs, dtype=np.float64))
    for row_in, row_out in zip(forged, out, strict=True):
        np.testing.assert_allclose(
            quat_to_rotmat(row_out), quat_to_rotmat(row_in), rtol=REL, atol=REL
        )
    # forged record: a tampered row that is not a unit quaternion is rejected fail-closed
    tampered = out.copy()
    tampered[2] = 2.0 * tampered[2]
    with pytest.raises(ValueError):
        ensure_quat_continuity(tampered)
    # single record passes through unchanged (sign canonicalisation not applied)
    np.testing.assert_array_equal(ensure_quat_continuity(np.array([-qs[1]])), np.array([-qs[1]]))


def test_unwrap_discontinuity_validation() -> None:
    with pytest.raises(ValueError):
        unwrap_angles(np.array([0.0, 1.0]), discontinuity=0.0)
    with pytest.raises(ValueError):
        unwrap_angles(np.array([0.0, 1.0]), discontinuity=float("nan"))
    with pytest.raises(ValueError):
        unwrap_angles(np.array([0.0, 1.0]), discontinuity=4.0)  # > pi


_NEAR_PI_AXES = [
    np.array([0.0, 0.0, 1.0]),
    np.array([1.0, 0.0, 0.0]),
    np.array([1.0, 2.0, 3.0]),
    np.array([0.3, -0.8, 0.52]),
]


def test_rotvec_near_pi_log_sweep_roundtrip() -> None:
    """REQ-5408-03 just below pi: no spurious raise and a 1e-12 round trip, both signs."""
    for eps in np.logspace(-9.0, -2.0, 57):
        theta = math.pi - float(eps)
        for axis in _NEAR_PI_AXES:
            u = axis / float(np.linalg.norm(axis))
            for sign in (1.0, -1.0):
                R = rotvec_to_rotmat(sign * theta * u)
                back = rotmat_to_rotvec(R)
                assert float(np.linalg.norm(back)) <= math.pi
                err = float(np.linalg.norm(rotvec_to_rotmat(back) - R))
                assert err <= 1e-12, (eps, axis, sign, err)


def test_rotvec_near_pi_keeps_resolvable_axis_sign() -> None:
    """Below pi the skew part still fixes the sign: -(pi - 5e-7) z must not flip to +z."""
    vec = np.array([0.0, 0.0, -(math.pi - 5e-7)])
    back = rotmat_to_rotvec(rotvec_to_rotmat(vec))
    np.testing.assert_allclose(back, vec, rtol=0.0, atol=1e-12)


def test_rotvec_exact_pi_canonical_sign_with_tied_components() -> None:
    """At theta == pi the first nonzero axis component is canonically positive."""
    u = np.array([1.0, -1.0, 0.0]) / math.sqrt(2.0)
    for sign in (1.0, -1.0):
        back = rotmat_to_rotvec(rotvec_to_rotmat(sign * math.pi * u))
        np.testing.assert_allclose(back, math.pi * u, rtol=0.0, atol=1e-12)


def test_wrap_angle_never_returns_minus_pi() -> None:
    """REQ-5408-04 (-pi, pi]: float rounding of the modulo must not escape to -pi."""
    for angle in (
        float(np.nextafter(math.pi, 4.0)),
        -math.pi,
        3.0 * math.pi,
        -3.0 * math.pi,
        float(np.nextafter(-math.pi, -4.0)),
    ):
        wrapped = wrap_angle(angle)
        assert -math.pi < wrapped <= math.pi, (angle, wrapped)
    assert wrap_angle(float(np.nextafter(math.pi, 4.0))) == pytest.approx(math.pi, abs=1e-12)


def test_unwrap_discontinuity_below_pi_matches_numpy() -> None:
    """REQ-5408-04: for discontinuity < pi, shifts are still whole turns of 2*pi."""
    cases = [
        (np.array([0.0, 1.5]), 1.0),
        (np.array([0.0, 2.5, -2.5, 0.4, 6.0]), 1.0),
        (np.array([3.0, 3.1, -3.1, -3.0, 0.0]), 2.0),
        (np.array([0.0, 0.9, 1.8, -2.0]), 0.5),
    ]
    for seq, disc in cases:
        out = unwrap_angles(seq, discontinuity=disc)
        np.testing.assert_allclose(out, np.unwrap(seq, discont=disc), rtol=0.0, atol=1e-12)
        turns = (out - seq) / (2 * math.pi)
        np.testing.assert_allclose(turns, np.round(turns), rtol=0.0, atol=1e-12)


def test_unwrap_preserves_samples_that_need_no_correction() -> None:
    """Samples with no wrap come back bit-identical (no cumulative-sum drift)."""
    seq = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    np.testing.assert_array_equal(unwrap_angles(seq), seq)
    np.testing.assert_array_equal(unwrap_angles(seq), np.unwrap(seq))
