"""Numeric SVG axes for the Alpha War Figures 2 and 4."""

from __future__ import annotations

import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

TICK_TARGET = 5
MAX_TICK_DECIMALS = 12


@dataclass(frozen=True)
class AxisMap:
    """Linear map from data coordinates to one SVG panel."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float
    x0: int
    x1: int
    y_top: int
    y_bot: int

    def x(self, value: float) -> float:
        """Map a horizontal data value into the panel."""
        span = self.x_max - self.x_min or 1.0
        return self.x0 + (value - self.x_min) / span * (self.x1 - self.x0)

    def y(self, value: float) -> float:
        """Map a vertical data value into the panel."""
        span = self.y_max - self.y_min or 1.0
        return self.y_bot - (value - self.y_min) / span * (self.y_bot - self.y_top)


def svg_header(width: int, height: int, alt_text: str) -> str:
    """Opening SVG element, with ``alt_text`` as the image's accessible name."""
    if not alt_text.strip():
        raise ValueError("alt text must not be blank")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f"<title>{escape(alt_text)}</title>"
    )


def _nice_step(span: float) -> float:
    """Choose a 1-2-2.5-5 tick step for a data span."""
    if span <= 0.0:
        return 1.0
    raw = span / TICK_TARGET
    magnitude = float(10 ** math.floor(math.log10(raw)))
    for multiplier in (1.0, 2.0, 2.5, 5.0, 10.0):
        step = magnitude * multiplier
        if step >= raw:
            return step
    return magnitude * 10.0


def _tick_values(low: float, high: float) -> tuple[float, list[float]]:
    """Return the tick step and the values that fall inside the range.

    A range endpoint gets its own tick only when the step's label precision states
    it exactly; a rounded label such as ``-231`` at -231.07 would misreport the axis.
    """
    step = _nice_step(high - low)
    start = math.ceil((low / step) - 1e-9) * step
    values: list[float] = []
    cursor = start
    while cursor <= high + 1e-9:
        values.append(cursor)
        cursor += step
    for endpoint in (low, high, 0.0):
        inside = low - 1e-9 <= endpoint <= high + 1e-9
        missing = not any(abs(value - endpoint) <= 1e-6 for value in values)
        exact = abs(float(_format_tick(endpoint, step)) - endpoint) <= 1e-9
        if inside and missing and exact:
            values.append(endpoint)
    return step, values


def _step_decimals(step: float) -> int:
    """Fewest decimal places that write the tick step without rounding it."""
    for decimals in range(MAX_TICK_DECIMALS):
        if math.isclose(round(step, decimals), step, rel_tol=1e-9):
            return decimals
    return MAX_TICK_DECIMALS


def _format_tick(value: float, step: float) -> str:
    """Format one tick label at the precision its step requires."""
    if abs(value) < 1e-9:
        return "0"
    return f"{value:.{_step_decimals(step)}f}"


def axis_ticks(axis: AxisMap) -> list[str]:
    """Numeric x and y ticks for one panel, including a bare zero when it is in range."""
    lines: list[str] = []
    x_step, x_ticks = _tick_values(axis.x_min, axis.x_max)
    for tick in x_ticks:
        px = axis.x(tick)
        label = _format_tick(tick, x_step)
        lines.append(
            f'<line x1="{px:.1f}" y1="{axis.y_bot}" x2="{px:.1f}" y2="{axis.y_bot + 5}" '
            'stroke="#333"/>'
        )
        lines.append(
            f'<text x="{px:.1f}" y="{axis.y_bot + 16}" font-size="9.5" text-anchor="middle">'
            f"{label}</text>"
        )
    y_step, y_ticks = _tick_values(axis.y_min, axis.y_max)
    for tick in y_ticks:
        py = axis.y(tick)
        label = _format_tick(tick, y_step)
        lines.append(
            f'<line x1="{axis.x0 - 5}" y1="{py:.1f}" x2="{axis.x0}" y2="{py:.1f}" stroke="#333"/>'
        )
        lines.append(
            f'<text x="{axis.x0 - 8}" y="{py + 3:.1f}" font-size="9.5" text-anchor="end">'
            f"{label}</text>"
        )
    return lines


def points(axis: AxisMap, xs: list[float], ys: list[float]) -> str:
    """Polyline coordinate string."""
    if len(xs) != len(ys):
        raise ValueError("x and y series must have the same length")
    return " ".join(
        f"{axis.x(x_value):.1f},{axis.y(y_value):.1f}"
        for x_value, y_value in zip(xs, ys, strict=True)
    )


def band(axis: AxisMap, xs: list[float], ys: list[float], half: list[float]) -> str:
    """Closed polygon around a series using a per-sample half-width."""
    if not len(xs) == len(ys) == len(half):
        raise ValueError("band series must have the same length")
    upper = [value + width for value, width in zip(ys, half, strict=True)]
    lower_y = [value - width for value, width in zip(reversed(ys), reversed(half), strict=True)]
    return f"{points(axis, xs, upper)} {points(axis, list(reversed(xs)), lower_y)}"


def y_axis_label(axis: AxisMap, x: int, text: str) -> str:
    """Rotated vertical-axis label centered on the panel at pixel column ``x``."""
    y = (axis.y_top + axis.y_bot) // 2
    return (
        f'<text x="{x}" y="{y}" font-size="11" text-anchor="middle" '
        f'transform="rotate(-90 {x},{y})">{escape(text)}</text>'
    )
