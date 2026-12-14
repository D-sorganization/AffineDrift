"""Design-by-Contract tests for physically realizable central inertia tensors."""

from __future__ import annotations

import numpy as np
import pytest

from src.affine_control.inertia_validation import validate_inertia_com


class TestValidateInertiaCom:
    def test_accepts_a_rigid_body_tensor(self):
        tensor = np.diag([0.05, 0.06, 0.08])
        assert validate_inertia_com(tensor) == pytest.approx(tensor)

    def test_accepts_a_singular_point_mass(self):
        assert validate_inertia_com(np.zeros((3, 3))) == pytest.approx(np.zeros((3, 3)))

    def test_rejects_asymmetry(self):
        with pytest.raises(ValueError, match="symmetric"):
            validate_inertia_com(np.array([[1.0, 0.5, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]))

    def test_rejects_non_finite_entries(self):
        with pytest.raises(ValueError, match="finite"):
            validate_inertia_com(np.diag([np.nan, 1.0, 1.0]))

    def test_rejects_a_wrong_shape(self):
        with pytest.raises(ValueError, match="3 by 3"):
            validate_inertia_com(np.eye(2))

    def test_rejects_a_negative_principal_moment(self):
        with pytest.raises(ValueError, match="positive semidefinite"):
            validate_inertia_com(np.diag([0.1, -0.2, 0.3]))

    def test_rejects_a_triangle_inequality_violation(self):
        with pytest.raises(ValueError, match="triangle inequality"):
            validate_inertia_com(np.diag([1.0, 1.0, 3.0]))
