"""Chapter 3: one-dimensional head-ball impact and a check of Kelley's 2-E arithmetic.

Model: two bodies colliding along one line, with momentum conserved and the coefficient of
restitution e defined as the ratio of separation speed to approach speed, as in Penner (2003)
and Cross (2014). The grip impulse during the roughly 0.45 ms contact (Ujihashi's
420-480 us, as reviewed by Penner 2003) is neglected; the head is a free body of mass M.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

BALL_MASS = 0.0459  # kg, rules maximum 1.62 oz = 45.93 g (tgmUSGAHistory)
COR_TYPICAL = 0.80  # representative driver impact; Penner (2003) reviews 0.78 at 45 m/s
COR_RULE_EQUIV = 0.830  # COR matching the driver CT limit, 239 us + 18 us (tgmUSGAHistory)


def impact_1d(head_mass: float, ball_mass: float, cor: float, head_speed: float) -> tuple[Any, ...]:
    """Return (ball_speed, head_speed_after) for a head striking a ball at rest.

    Preconditions: masses positive, 0 <= cor <= 1. Postcondition: momentum is conserved.
    """
    require(head_mass > 0 and ball_mass > 0, "masses must be positive", (head_mass, ball_mass))
    require(0.0 <= cor <= 1.0, "coefficient of restitution must lie in [0, 1]", cor)
    total = head_mass + ball_mass
    v_ball = (1.0 + cor) * head_mass * head_speed / total
    v_head = head_speed * (head_mass - cor * ball_mass) / total
    return v_ball, v_head


def kelley_check() -> dict[str, Any]:
    """Test the numbers in TGM 2-E for internal consistency.

    Kelley's example: head 100 mph before impact, 80 mph after, ball 150 mph.
    Separation speed 150 - 80 = 70 = 0.70 x 100, so his '70%' is a restitution ratio.
    Momentum then fixes the ball-to-head mass ratio: m/M = (100 - 80) / 150.
    His second example keeps the head at 40 mph after impact and gives a 110 mph ball.
    The separation rule holds (110 - 40 = 70), but momentum then needs
    m * v_b = M * (100 - 40), i.e. v_b = 60 * M/m mph, far above 110.
    """
    approach, head_after, ball = 100.0, 80.0, 150.0
    cor = (ball - head_after) / approach
    ratio = (approach - head_after) / ball
    second_ball = (approach - 40.0) / ratio
    return {
        "implied_cor": cor,
        "implied_mass_ratio": ratio,
        "implied_head_mass_kg": BALL_MASS / ratio,
        "second_example_ball_speed_from_momentum": second_ball,
        "second_example_ball_speed_kelley": 110.0,
    }


def smash_factor(head_mass: float, cor: float) -> float:
    """Ball speed divided by head speed for a 1-D central impact (preconditions as impact_1d)."""
    require(head_mass > 0, "head mass must be positive", head_mass)
    return impact_1d(head_mass, BALL_MASS, cor, 1.0)[0]


def plot_impact_mass(path: Path) -> Path:
    """Ball speed ratio versus head mass for several COR values."""
    path = png_path(path)
    fig, ax = new_axes(width=7.0, height=4.2)
    masses = np.linspace(0.15, 2.0, 300)
    cors = (
        (0.70, PALETTE["grey"]),
        (COR_TYPICAL, PALETTE["teal"]),
        (COR_RULE_EQUIV, PALETTE["ink"]),
    )
    for cor, col in cors:
        ax.plot(masses, [smash_factor(m, cor) for m in masses], color=col, label=f"e = {cor:.2f}")
        ax.axhline(1 + cor, color=col, ls=":", lw=0.8)
    ax.axvspan(0.19, 0.21, color=PALETTE["gold"], alpha=0.25, label="Typical driver head")
    ax.set_xlabel("Effective head mass M (kg)")
    ax.set_ylabel("Ball speed / head speed")
    ax.set_title("Ball Speed Ratio Versus Head Mass in a One-Dimensional Impact")
    ax.legend(loc="lower right", fontsize=8)
    return save(fig, path)


def plot_kelley_check(path: Path) -> Path:
    """Compare Kelley's two worked examples with momentum and restitution."""
    path = png_path(path)
    r = kelley_check()
    fig, ax = new_axes(width=7.0, height=4.0)
    labels = ["Example 1\n(head 100 to 80 mph)", "Example 2\n(head 100 to 40 mph)"]
    kelley = [150.0, r["second_example_ball_speed_kelley"]]
    physics = [150.0, r["second_example_ball_speed_from_momentum"]]
    x = np.arange(2)
    ax.bar(x - 0.18, kelley, 0.36, color=PALETTE["gold"], label="Ball speed stated in TGM 2-E")
    ax.bar(
        x + 0.18,
        physics,
        0.36,
        color=PALETTE["ink"],
        label="Ball speed required by momentum (same head mass)",
    )
    for xi, k, p in zip(x, kelley, physics, strict=True):
        ax.text(xi - 0.18, k + 6, f"{k:.0f}", ha="center", fontsize=8)
        ax.text(xi + 0.18, p + 6, f"{p:.0f}", ha="center", fontsize=8)
    ax.set_xticks(x, labels)
    ax.set_ylabel("Ball speed (mph)")
    ax.set_title("Kelley's Impact Examples Checked Against Momentum Conservation")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


CONTACT_TIME = 0.45e-3  # s, mid-range of 420-480 us (Penner 2003); cf. 446 us (Roberts 2001)
GRIP_FORCE_ALONG_PATH = 50.0  # N, generous upper bound (assumption); model value is ~6 N late


def grip_impulse_bound(head_mass: float = 0.2, head_speed: float = 45.0) -> dict[str, Any]:
    """Compare the ball's impulse on the head with any push the hands could add during contact.

    Even a sustained 50 N push along the path (several times the late tangential grip force in
    our double-pendulum model, see chapter 4) changes head speed by a tiny fraction of the
    speed the ball removes. Shaft compliance, which delays any change at the grip from reaching
    the head, would make the true effect smaller still.
    """
    require(head_mass > 0 and head_speed > 0, "head mass and speed must be positive")
    vb, vh = impact_1d(head_mass, BALL_MASS, COR_TYPICAL, head_speed)
    impulse = BALL_MASS * vb
    return {
        "ball_speed": vb,
        "head_speed_after": vh,
        "mean_contact_force": impulse / CONTACT_TIME,
        "head_dv_from_ball": head_speed - vh,
        "head_dv_from_grip": GRIP_FORCE_ALONG_PATH * CONTACT_TIME / head_mass,
    }
