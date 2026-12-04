"""Regenerate every chapter 1-8 figure: python -m src.tools.tgm_review.figures_a"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from . import (
    ch01_timeline,
    ch02_ledger,
    ch03_contact,
    ch03_newton,
    ch04_centrifugal,
    ch05_accumulators,
    ch06_lag,
    ch07_hitting,
    ch08_plane,
)
from ._contracts import require
from ._style import CLAIMS_CSV, FIG_DIR

logger = logging.getLogger(__name__)

JOBS = (
    ("ch01-timeline.png", ch01_timeline.plot_timeline),
    ("ch03-impact-mass.png", ch03_newton.plot_impact_mass),
    ("ch03-kelley-check.png", ch03_newton.plot_kelley_check),
    ("ch04-grip-force.png", ch04_centrifugal.plot_grip_force),
    ("ch04-inward-pull.png", ch04_centrifugal.plot_inward_pull),
    ("ch05-release-sweep.png", ch05_accumulators.plot_release_sweep),
    ("ch05-energy-flow.png", ch05_accumulators.plot_energy_flow),
    ("ch06-angular-speeds.png", ch06_lag.plot_angular_speeds),
    ("ch06-wrist-torque.png", ch06_lag.plot_wrist_torque),
    ("ch07-power-partition.png", ch07_hitting.plot_power_partition),
    ("ch07-hit-vs-swing.png", ch07_hitting.plot_hit_vs_swing),
    ("ch08-miss-distance.png", ch08_plane.plot_miss_distance),
    ("ch08-attack-path.png", ch08_plane.plot_attack_path),
    ("ch01-strobe.png", ch01_timeline.plot_strobe),
    ("ch02-pattern-count.png", ch02_ledger.plot_pattern_count),
    ("ch03-contact.png", ch03_contact.plot_contact),
    ("ch04-frame-terms.png", ch04_centrifugal.plot_frame_terms),
    ("ch05-sensitivity.png", ch05_accumulators.plot_sensitivity),
    ("ch06-cock-angle.png", ch06_lag.plot_cock_angle),
    ("ch07-continuum.png", ch07_hitting.plot_continuum),
    ("ch08-plane-rotation.png", ch08_plane.plot_plane_rotation),
)


def build_all(out_dir: Path = FIG_DIR) -> list[Any]:
    """Write every chapter 1-8 figure into out_dir and return their paths."""
    require(isinstance(out_dir, Path), "out_dir must be a Path", out_dir)
    paths = [fn(out_dir / name) for name, fn in JOBS]
    paths.append(ch02_ledger.plot_verdicts(CLAIMS_CSV, out_dir / "ch02-verdicts.png"))
    for p in paths:
        logger.info("wrote %s", p)
    return paths


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    build_all()
