"""Synthetic acceleration rows whose closure gap and bound are exact in float64 (#6361)."""

from __future__ import annotations

import math
from typing import Any

# (total, left, zvcf) of the leading entry; the second entry carries only the seeded gap.
# The first three rows each put a different operand at the row scale of 1024 rad/s^2.
ROWS: dict[str, tuple[float, float, float]] = {
    "total-1024": (1024.0, 512.0, 512.0),
    "left-1024": (512.0, 1024.0, -512.0),
    "zvcf-1024": (512.0, -512.0, 1024.0),
    "floor": (0.5, 0.25, 0.25),
}
SCALES = {"total-1024": 1024.0, "left-1024": 1024.0, "zvcf-1024": 1024.0, "floor": 1.0}
# Row 138 of the settings-file bundle at tau_Nm = [200, 40]: its second entry nearly cancels.
CANCELLING_ROW: dict[str, list[float]] = {
    "a_total": [693.8031605231673, -0.6859441193365936],
    "ztcf": [-339.6783379885339, 1070.006461175031],
    "zvcf": [1033.4814985117014, -1070.692405294368],
}


def limits(kind: str, tol: float) -> tuple[float, float]:
    """Return the largest accepted gap of a ``ROWS`` entry and the next float above it."""
    bound = tol * SCALES[kind]  # exact: the scale is a power of two
    return bound, math.nextafter(bound, math.inf)


def channels(total_name: str, kind: str, gap: float) -> dict[str, list[float]]:
    """Return one row whose only open closure is *total_name*, open by exactly *gap*."""
    total, left, zvcf = ([x, y] for x, y in zip(ROWS[kind], (gap, 0.0, 0.0), strict=True))
    zero, closed = [0.0, 0.0], [left[0] + zvcf[0], 0.0]
    if total_name == "a_total":
        row = {"ztcf": left, "zvbl": zero, "zvcp": zvcf, "a_zv_full": zvcf}
    else:
        row = {"ztcf": zero, "zvbl": left, "zvcp": closed, "a_zv_full": closed, "a_total": zvcf}
    return row | {"zvcf": zvcf, total_name: total}


def put_row(payload: dict[str, Any], index: int, row: dict[str, list[float]]) -> None:
    """Overwrite sample *index* of a v2 bundle payload in place."""
    for name, values in row.items():
        target = payload if name in payload else payload["ledger_components"]
        target[name][index] = list(values)
