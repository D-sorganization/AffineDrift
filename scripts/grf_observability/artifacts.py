"""Write the nullspace table and the plate schematic."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from scripts.grf_observability.constants import ARTIFACT_DIR, FEET, FOOT_LEAD, FOOT_TRAIL, RESIDUALS
from scripts.grf_observability.counts import nullspace_table
from scripts.grf_observability.decoupling import decoupling_report
from scripts.grf_observability.leak import (
    contact_flags,
    infer_unmeasured,
    open_foot_carries_residual,
)
from scripts.grf_observability.schematic import schematic_svg

_JSON_NAME = "nullspace-counts.json"
_SVG_NAME = "plate-schematic.svg"


def write_artifacts(directory: Path | None = None) -> Path:
    """Write the golden table and the schematic. Returns the destination directory.

    Preconditions: a provided path is not an existing file.
    Postcondition: both artifact files exist under the returned directory.
    """
    target = _destination(directory)
    if target.exists() and not target.is_dir():
        raise ValueError(f"artifact path must be a directory, got {target}")
    target.mkdir(parents=True, exist_ok=True)
    payload = {
        "issue": 5969,
        "epic": 5968,
        "rows": [asdict(row) for row in nullspace_table()],
        "decoupling": asdict(decoupling_report()),
        "detectors": _detectors(),
    }
    (target / _JSON_NAME).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (target / _SVG_NAME).write_text(schematic_svg(), encoding="utf-8")
    return target


def _destination(directory: Path | None) -> Path:
    if directory is not None:
        return Path(directory)
    root = Path(__file__).resolve().parents[2]
    return root.joinpath(*ARTIFACT_DIR)


def _detectors() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for residual in RESIDUALS:
        for plate in FEET:
            flags = contact_flags(infer_unmeasured(plate, residual))
            records.append(
                {
                    "residual": residual,
                    "plate_under": plate,
                    "inferred_foot": FOOT_TRAIL if plate == FOOT_LEAD else FOOT_LEAD,
                    "leak_exact": open_foot_carries_residual(plate, residual),
                    **flags,
                }
            )
    return records
