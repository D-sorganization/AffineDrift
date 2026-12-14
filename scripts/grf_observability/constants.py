"""Named scene data for the ground-reaction observability verification.

Positions are metres. Wrenches are (force_x, force_y, force_z, moment_x,
moment_y, moment_z) about the foot centre, in newtons and newton-metres.
The planar wrench keeps (force_x, force_z, moment_y).
"""

from __future__ import annotations

import sympy as sp

FRAME_3D = "3d"
FRAME_PLANAR = "planar"
FRAMES = (FRAME_3D, FRAME_PLANAR)

CONFIG_NO_GRF = "no_grf"
CONFIG_SINGLE = "single_plate"
CONFIG_DUAL = "dual_plate"
CONFIG_ONE_FOOT = "one_foot_plate"
CONFIGURATIONS = (CONFIG_NO_GRF, CONFIG_SINGLE, CONFIG_DUAL, CONFIG_ONE_FOOT)

FOOT_LEAD = "lead"
FOOT_TRAIL = "trail"
FEET = (FOOT_LEAD, FOOT_TRAIL)
WRENCH_DIM = {FRAME_3D: 6, FRAME_PLANAR: 3}
TWO_FEET = 2

LEAD_POSITION = (sp.Rational(1, 4), sp.Rational(3, 25), sp.Integer(0))
TRAIL_POSITION = (sp.Rational(-1, 5), sp.Rational(-2, 25), sp.Integer(0))
NEWTON_EULER_ORIGIN = (sp.Integer(0), sp.Integer(0), sp.Integer(0))
PLATE_ORIGIN = (sp.Integer(0), sp.Integer(0), sp.Rational(-1, 50))

# Club-centred grip scene: shaft axis is +x, the grip reference sits at the
# lead hand, and the trail hand sits a quarter-metre down the shaft.
LEAD_HAND = "lead"
TRAIL_HAND = "trail"
HANDS = (LEAD_HAND, TRAIL_HAND)
GRIP_REFERENCE = (sp.Integer(0), sp.Integer(0), sp.Integer(0))
LEAD_HAND_POSITION = (sp.Integer(0), sp.Integer(0), sp.Integer(0))
TRAIL_HAND_POSITION = (sp.Rational(-1, 4), sp.Integer(0), sp.Integer(0))

HALF_LENGTH_M = sp.Rational(13, 100)
HALF_WIDTH_M = sp.Rational(1, 20)
FRICTION_MU = sp.Rational(3, 10)

LEAD_WRENCH = (
    sp.Integer(30),
    sp.Integer(8),
    sp.Integer(780),
    sp.Integer(0),
    sp.Integer(0),
    sp.Integer(0),
)
TRAIL_WRENCH = (
    sp.Integer(-20),
    sp.Integer(-6),
    sp.Integer(160),
    sp.Integer(0),
    sp.Integer(0),
    sp.Integer(0),
)
RESIDUALS = {
    "vertical": (
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(-200),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
    ),
    "shear": (
        sp.Integer(-50),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
    ),
    "moment": (
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(0),
        sp.Integer(25),
        sp.Integer(0),
    ),
}
MOCAP_SHIFT = (sp.Rational(1, 100), sp.Rational(-1, 125), sp.Rational(1, 500))
INERTIA_RESIDUAL = (
    sp.Integer(4),
    sp.Integer(-3),
    sp.Integer(5),
    sp.Rational(1, 2),
    sp.Rational(-1, 3),
    sp.Rational(1, 4),
)
REGISTRATION_COS = sp.Rational(3, 5)
REGISTRATION_SIN = sp.Rational(4, 5)
COUPLING = sp.Rational(1, 2)
ARTIFACT_DIR = ("docs", "development", "grf-observability")
