"""Chapter 9: the flat left wrist, hinge actions and what can change during impact.

Two small models, both stated with their assumptions:

1. Rotation during contact. Whatever the club is doing at impact continues through the
   contact interval, so the angle swept during contact is rate x contact time. Contact time
   of about 0.4-0.5 ms brackets Ujihashi's 420-480 us, as reviewed by Penner (2003). The in-plane
   club rate comes from the shared double-pendulum model (dp_model, chapters 4-6).
2. Wrist flexion/extension decomposition. To first order (small angles, wrist treated as a
   hinge whose axis turns with the forearm), a wrist extension E moves the clubface by
   E*cos(beta) in loft and E*sin(beta) in face angle, where beta is forearm rotation away
   from Kelley's 'vertical' hand. This is a geometric idealisation, not a measured wrist
   model; it ignores lie angle, shaft offset and the ulnar/radial axis.

Face weight for the start line (share of a face-angle change that appears in the launch
direction) is 0.76 for drivers, the player-test mean in Wood, Henrikson and Broadie (2018).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

# Brackets 420-480 us (Penner 2003) and 446-490 us measured directly (Roberts 2001).
CONTACT_TIMES_S = (0.40e-3, 0.45e-3, 0.50e-3)
DRIVER_FACE_WEIGHT = 0.76  # Wood, Henrikson and Broadie 2018, Table 1 (players, driver)
CARRY_M = 230.0  # illustrative driver carry (assumption)


def rotation_during_contact(rate_deg_s: float, contact_s: float) -> float:
    """Angle (deg) swept during contact by a body rotating at rate_deg_s."""
    require(contact_s > 0.0, "contact time must be positive", contact_s)
    return float(rate_deg_s) * float(contact_s)


def model_club_rate_deg_s() -> float:
    """In-plane club angular speed (deg/s) at impact in the shared baseline model."""
    require(len(CONTACT_TIMES_S) > 0, "need contact times")
    run = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls())
    return float(abs(np.degrees(run["omega2"][-1])))


def start_line_shift(face_change_deg: Any, face_weight: float = DRIVER_FACE_WEIGHT) -> Any:
    """Change in horizontal launch direction (deg) for a face-angle change, path fixed."""
    require(0.0 <= face_weight <= 1.0, "face weight must be in [0, 1]", face_weight)
    return face_weight * np.asarray(face_change_deg, dtype=float)


def wrist_effect(extension_deg: float, forearm_rotation_deg: float) -> tuple[Any, ...]:
    """Return (loft_change, face_change) in degrees for a lead-wrist extension.

    forearm_rotation_deg = 0 is Kelley's 'vertical' hand (back of hand toward the target);
    positive values rotate toward his 'turned' condition. Positive face_change is open.
    """
    require(
        abs(forearm_rotation_deg) <= 90.0,
        "forearm rotation must be within +/-90 deg",
        forearm_rotation_deg,
    )
    beta = np.radians(forearm_rotation_deg)
    loft = extension_deg * np.cos(beta)
    face = extension_deg * np.sin(beta)
    return float(loft), float(face)


def plot_contact_rotation(path: Path) -> Path:
    """Angle swept during contact versus rotation rate, with the lateral consequence."""
    path = png_path(path)
    rates = np.linspace(0.0, 3000.0, 121)
    fig, (a1, a2) = new_axes(ncols=2, width=9.2, height=3.9)
    colours = (PALETTE["teal"], PALETTE["ink"], PALETTE["violet"])
    for tau, col in zip(CONTACT_TIMES_S, colours, strict=True):
        ang = rates * tau
        a1.plot(rates, ang, color=col, label=f"Contact {tau * 1e3:.2f} ms")
        lateral = CARRY_M * np.tan(np.radians(start_line_shift(ang)))
        a2.plot(rates, lateral, color=col)
    club = model_club_rate_deg_s()
    a1.axvline(club, color=PALETTE["accent"], ls="--", lw=1)
    a1.text(
        club + 40, 0.15, "Model club rate\n(in swing plane)", color=PALETTE["accent"], fontsize=8
    )
    a1.set_xlabel("Rotation rate through impact (deg/s)")
    a1.set_ylabel("Angle swept during contact (deg)")
    a1.set_title("Rotation During the Contact Interval")
    a1.legend(frameon=False, fontsize=8)
    a2.set_xlabel("Face rotation rate through impact (deg/s)")
    a2.set_ylabel(f"Start-line offset at {CARRY_M:.0f} m (m)")
    a2.set_title("If That Rotation Were All Face Rotation")
    return save(fig, path)


def plot_wrist_decomposition(path: Path) -> Path:
    """Loft and face change per 10 deg of lead-wrist extension versus forearm rotation."""
    path = png_path(path)
    beta = np.linspace(-90.0, 90.0, 181)
    loft, face = np.vectorize(wrist_effect)(10.0, beta)
    fig, ax = new_axes(width=7.0, height=3.9)
    ax.plot(beta, loft, color=PALETTE["ink"], label="Change in loft (deg)")
    ax.plot(beta, face, color=PALETTE["accent"], label="Change in face angle (deg, + open)")
    ax.axvline(0.0, color=PALETTE["grey"], ls=":", lw=1)
    ax.text(2, 1.0, "Kelley's 'vertical' hand", fontsize=8, color=PALETTE["grey"])
    ax.set_xlabel("Forearm rotation away from 'vertical' (deg; + toward 'turned')")
    ax.set_ylabel("Effect of 10 deg wrist extension (deg)")
    ax.set_title("Where a Bent Lead Wrist Sends Its Error")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    return save(fig, path)
