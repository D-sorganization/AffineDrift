"""Regenerate every chapter 9-16 figure: python -m src.tools.tgm_review.figures_b"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from . import (
    ch09_wrist,
    ch10_impact,
    ch11_flight,
    ch12_body,
    ch13_timing,
    ch14_catalog,
    ch15_focus,
    ch16_verdicts,
)
from ._contracts import require
from ._style import CLAIMS_CSV, FIG_DIR

logger = logging.getLogger(__name__)

JOBS = (
    ("ch09-contact-rotation.png", ch09_wrist.plot_contact_rotation),
    ("ch09-wrist-decomposition.png", ch09_wrist.plot_wrist_decomposition),
    ("ch10-impact-trace.png", ch10_impact.plot_impact_trace),
    ("ch10-shaft-bound.png", ch10_impact.plot_shaft_bound),
    ("ch10-energy-partition.png", ch10_impact.plot_energy_partition),
    ("ch10-launch-ratio.png", ch10_impact.plot_launch_ratio),
    ("ch11-spin-trajectories.png", ch11_flight.plot_spin_trajectories),
    ("ch11-face-path.png", ch11_flight.plot_face_path),
    ("ch11-face-weight.png", ch11_flight.plot_face_weight),
    ("ch11-attack-carry.png", ch11_flight.plot_attack_carry),
    ("ch12-hub-paths.png", ch12_body.plot_hub_paths),
    ("ch12-hub-sensitivity.png", ch12_body.plot_hub_sensitivity),
    ("ch13-tempo-scaling.png", ch13_timing.plot_tempo_scaling),
    ("ch13-timing-window.png", ch13_timing.plot_timing_window),
    ("ch14-catalog.png", ch14_catalog.plot_catalog),
    ("ch14-redundancy.png", ch14_catalog.plot_redundancy),
    ("ch15-focus-forest.png", ch15_focus.plot_focus_forest),
)


def build_all(out_dir: Path = FIG_DIR) -> list[Any]:
    """Write every chapter 9-16 figure into out_dir and return their paths."""
    require(isinstance(out_dir, Path), "out_dir must be a Path", out_dir)
    paths = [fn(out_dir / name) for name, fn in JOBS]
    for by in ("domain", "chapter"):
        paths.append(
            ch16_verdicts.plot_heatmap(CLAIMS_CSV, by, out_dir / f"ch16-verdicts-{by}.png")
        )
    for p in paths:
        logger.info("wrote %s", p)
    return paths


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    build_all()
