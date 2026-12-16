"""Box 3.3 / Appendix A.4 system-boundary power audit (#5459).

The power-invariance identity holds for the hand-club contact wrench alone.
These tests check the kinetic-energy balance it feeds: hand power equals the
club's kinetic-energy rate only once gravity, aerodynamic and elastic-storage
terms are booked, and the A.4 moment equation holds for the hand moment only
when gravity is the sole other load.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

CALCS_DIR = Path(__file__).resolve().parent
ALPHA_WAR_DIR = CALCS_DIR.parent
if str(CALCS_DIR) not in sys.path:
    sys.path.insert(0, str(CALCS_DIR))

from alpha_war_flexible_shaft_params import GRAVITY_M_S2  # noqa: E402
from alpha_war_spatial_wrench import (  # noqa: E402
    a4_hand_moment_about_station,
    elastic_storage_rate,
    gravity_power,
    mechanical_power,
    rigid_body_kinetic_energy_rate,
    transport_wrench,
)

GRAVITY = np.array([0.0, 0.0, -GRAVITY_M_S2])


def _random_spd(rng: np.random.Generator) -> np.ndarray:
    """Return a random symmetric positive-definite 3x3 inertia tensor."""
    a = rng.normal(size=(3, 3))
    return a @ a.T + 0.05 * np.eye(3)


def _rigid_club_state(rng: np.random.Generator, with_aero: bool) -> dict[str, object]:
    """Integrate one Newton-Euler step of a rigid club from its external loads."""
    mass = float(rng.uniform(0.2, 0.5))
    inertia = _random_spd(rng)
    r_g = rng.normal(size=3)
    r_m = rng.normal(size=3)
    r_c = rng.normal(size=3)
    omega = rng.normal(size=3)
    v_g = rng.normal(size=3)
    force_hand = rng.normal(size=3) * 50.0
    couple_hand = rng.normal(size=3) * 5.0
    force_aero = rng.normal(size=3) * 2.0 if with_aero else np.zeros(3)
    # Hand moment about G from the couple about M (Poinsot).
    moment_hand_g = couple_hand - np.cross(r_g - r_m, force_hand)
    moment_total_g = moment_hand_g + np.cross(r_c - r_g, force_aero)
    a_g = (force_hand + mass * GRAVITY + force_aero) / mass
    omega_dot = np.linalg.solve(inertia, moment_total_g - np.cross(omega, inertia @ omega))
    v_m = v_g + np.cross(omega, r_m - r_g)
    v_c = v_g + np.cross(omega, r_c - r_g)
    return {
        "mass": mass,
        "inertia": inertia,
        "r_g": r_g,
        "r_m": r_m,
        "omega": omega,
        "omega_dot": omega_dot,
        "v_g": v_g,
        "v_m": v_m,
        "a_g": a_g,
        "force_hand": force_hand,
        "couple_hand": couple_hand,
        "aero_power": float(force_aero @ v_c),
    }


class TestRigidClubPowerBalance(unittest.TestCase):
    """dE_kin/dt = Pi_hand + Pi_gravity + Pi_aero for a rigid club."""

    def test_kinetic_energy_rate_books_every_external_power(self) -> None:
        """Hand, gravity and aero power together equal the club's KE rate."""
        rng = np.random.default_rng(54591)
        for _ in range(32):
            s = _rigid_club_state(rng, with_aero=True)
            wrench_m = np.concatenate([s["force_hand"], s["couple_hand"]])
            twist_m = np.concatenate([s["omega"], s["v_m"]])
            pi_hand = mechanical_power(wrench_m, twist_m)
            pi_grav = gravity_power(s["mass"], GRAVITY, s["v_g"])
            ke_rate = rigid_body_kinetic_energy_rate(
                s["mass"], s["inertia"], s["omega"], s["omega_dot"], s["v_g"], s["a_g"]
            )
            self.assertAlmostEqual(ke_rate, pi_hand + pi_grav + s["aero_power"], places=8)

    def test_hand_power_alone_is_not_the_kinetic_energy_rate(self) -> None:
        """With gravity present, hand power differs from dE_kin/dt by m g.v_G."""
        rng = np.random.default_rng(54592)
        s = _rigid_club_state(rng, with_aero=False)
        wrench_m = np.concatenate([s["force_hand"], s["couple_hand"]])
        twist_m = np.concatenate([s["omega"], s["v_m"]])
        pi_hand = mechanical_power(wrench_m, twist_m)
        ke_rate = rigid_body_kinetic_energy_rate(
            s["mass"], s["inertia"], s["omega"], s["omega_dot"], s["v_g"], s["a_g"]
        )
        gap = ke_rate - pi_hand
        self.assertGreater(abs(gap), 1e-6)
        self.assertAlmostEqual(gap, gravity_power(s["mass"], GRAVITY, s["v_g"]))

    def test_hand_power_is_station_invariant_but_balance_is_not_hand_only(self) -> None:
        """Transporting the hand wrench to G leaves Pi_hand unchanged."""
        rng = np.random.default_rng(54593)
        s = _rigid_club_state(rng, with_aero=False)
        wrench_m = np.concatenate([s["force_hand"], s["couple_hand"]])
        wrench_g = transport_wrench(wrench_m, s["r_g"] - s["r_m"])
        pi_m = mechanical_power(wrench_m, np.concatenate([s["omega"], s["v_m"]]))
        pi_g = mechanical_power(wrench_g, np.concatenate([s["omega"], s["v_g"]]))
        self.assertAlmostEqual(pi_m, pi_g, places=10)


class TestAppendixA4HandMoment(unittest.TestCase):
    """A.4 gives the hand moment only when gravity is the only other load."""

    def test_a4_recovers_hand_couple_without_aero(self) -> None:
        """Without aero load, the A.4 expression equals the hand couple at M."""
        rng = np.random.default_rng(54594)
        for _ in range(16):
            s = _rigid_club_state(rng, with_aero=False)
            moment = a4_hand_moment_about_station(
                s["mass"],
                s["inertia"],
                s["omega"],
                s["omega_dot"],
                s["a_g"],
                GRAVITY,
                s["r_g"],
                s["r_m"],
            )
            np.testing.assert_allclose(moment, s["couple_hand"], atol=1e-9)

    def test_a4_differs_from_hand_couple_with_aero(self) -> None:
        """With an aero load, A.4 returns a total-load moment, not the hand couple."""
        rng = np.random.default_rng(54595)
        s = _rigid_club_state(rng, with_aero=True)
        moment = a4_hand_moment_about_station(
            s["mass"],
            s["inertia"],
            s["omega"],
            s["omega_dot"],
            s["a_g"],
            GRAVITY,
            s["r_g"],
            s["r_m"],
        )
        self.assertFalse(np.allclose(moment, s["couple_hand"], atol=1e-6))


class TestFlexibleShaftStorage(unittest.TestCase):
    """With an elastic shaft, hand power also pays the stored strain energy."""

    def test_two_mass_spring_balance_includes_storage(self) -> None:
        """Pi_hand + Pi_gravity = dE_kin/dt + dU_shaft/dt for a grip-head spring."""
        rng = np.random.default_rng(54596)
        stiffness, rest_length = 4.0e3, 1.0
        m1, m2 = 0.05, 0.2
        x1 = np.zeros(3)
        x2 = np.array([1.02, 0.03, -0.01])
        v1 = rng.normal(size=3)
        v2 = rng.normal(size=3)
        force_hand = rng.normal(size=3) * 30.0
        d = x2 - x1
        spring_on_2 = -stiffness * (np.linalg.norm(d) - rest_length) * d / np.linalg.norm(d)
        a1 = (force_hand - spring_on_2 + m1 * GRAVITY) / m1
        a2 = (spring_on_2 + m2 * GRAVITY) / m2
        ke_rate = m1 * v1 @ a1 + m2 * v2 @ a2
        pi_hand = float(force_hand @ v1)
        pi_grav = gravity_power(m1, GRAVITY, v1) + gravity_power(m2, GRAVITY, v2)
        storage = elastic_storage_rate(stiffness, rest_length, x1, x2, v1, v2)
        self.assertGreater(abs(storage), 1e-6)
        self.assertAlmostEqual(pi_hand + pi_grav, ke_rate + storage, places=8)
        self.assertNotAlmostEqual(pi_hand + pi_grav, ke_rate, places=6)


def _box_3_3_text() -> str:
    """Return Box 3.3 from its callout title to the closing fence."""
    draft = (ALPHA_WAR_DIR / "draft" / "alpha-war-v1.md").read_text(encoding="utf-8")
    start = draft.index('title="Box 3.3')
    end = draft.index("\n:::\n", start)
    return draft[start:end]


def _appendix_a4_text() -> str:
    """Return Appendix A.4 up to Appendix B."""
    draft = (ALPHA_WAR_DIR / "draft" / "alpha-war-v1.md").read_text(encoding="utf-8")
    start = draft.index("### A.4")
    end = draft.index("## Appendix B")
    return draft[start:end]


class TestBox33Prose(unittest.TestCase):
    """Box 3.3 states the full energy balance and keeps P for stations only."""

    def test_power_symbol_is_pi_not_station_p(self) -> None:
        """Power uses Pi; P is the evaluation-station label in Appendix A."""
        box = _box_3_3_text()
        self.assertNotIn("power $P$", box)
        self.assertNotIn(r"P_{\text{", box)
        self.assertIn(r"\Pi_{\text{hand}\rightarrow\text{club}}", box)

    def test_energy_balance_names_every_boundary_term(self) -> None:
        """No open-ended '+ cdots': gravity, aero and shaft storage are explicit."""
        box = _box_3_3_text()
        self.assertNotIn(r"+ \cdots", box)
        self.assertIn(r"\Pi_{\text{gravity}} = m_c\mathbf{g}\cdot\mathbf{v}_G", box)
        self.assertIn(r"\Pi_{\text{aero}}", box)
        self.assertIn(r"\dot{U}_{\text{shaft}}", box)

    def test_a4_states_hand_versus_total_moment(self) -> None:
        """A.4 must say its moment is the hand moment only without aero loads."""
        a4 = _appendix_a4_text()
        self.assertIn("total external moment", a4)
        self.assertIn("aerodynamic", a4)


if __name__ == "__main__":
    unittest.main()
