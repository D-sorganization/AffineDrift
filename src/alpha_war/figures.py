"""SVG figures for the Alpha War WSCG time series and Butterworth sweep."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.alpha_war.filter_sweep import TWO_PASS_CUTOFF_RATIO
from src.alpha_war.svg_axes import AxisMap
from src.alpha_war.svg_axes import axis_ticks as _axis_ticks
from src.alpha_war.svg_axes import band as _band
from src.alpha_war.svg_axes import points as _points
from src.alpha_war.svg_axes import svg_header as _svg_header
from src.alpha_war.svg_axes import y_axis_label as _y_axis_label

SHARE_TIME_S = 0.2151
FIG2_WIDTH = 800
FIG2_HEIGHT = 430
FIG4_WIDTH = 820
FIG4_HEIGHT = 450
COLOR_COUPLE = "#1f77b4"
COLOR_ZTCF = "#2ca02c"
COLOR_COM = "#ff7f0e"
COLOR_BLEED = "#d62728"
COLOR_TRUTH = "#333"
COUPLE_AXIS_LABEL = "Couple / moment (N·m)"
FIG2_ALT_TEXT = (
    "Line chart of the hand couple, ZTCF couple, and moment about the center of mass "
    "in N·m against downswing time in seconds, with propagated uncertainty bands"
)
FIG4_ALT_TEXT = (
    "Two-panel line chart of a synthetic couple in N·m against per-pass Butterworth design "
    "cutoff in Hz: on the left, one pre-impact sample with and without later data beside "
    "its true value; on the right, filtering across impact"
)


def _column(series: dict[str, Any], key: str) -> list[float]:
    """Read one non-empty numeric column."""
    values = series.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"{key} must be a non-empty list")
    return [float(value) for value in values]


def _fig2_columns(study2: dict[str, Any]) -> tuple[list[float], ...]:
    """Time, three couple series, and their propagated sigmas."""
    series = study2.get("wscg_fig2_timeseries")
    if not isinstance(series, dict):
        raise ValueError("wscg_fig2_timeseries is required")
    keys = (
        "time_s",
        "total_hand_couple_mid_nm",
        "ztcf_passive_couple_mid_nm",
        "sum_of_moments_about_com_nm",
        "total_hand_couple_sigma_nm",
        "ztcf_passive_couple_sigma_nm",
        "sum_of_moments_about_com_sigma_nm",
    )
    columns = tuple(_column(series, key) for key in keys)
    if any(len(column) != len(columns[0]) for column in columns):
        raise ValueError("Figure 2 series must share one length")
    return columns


def _share_snapshot(study2: dict[str, Any]) -> tuple[float, float, float]:
    """ZTCF share, total couple, and ZTCF couple at the annotated time."""
    snapshots = study2.get("snapshots")
    if not isinstance(snapshots, list):
        raise ValueError("snapshots must be a list")
    for row in snapshots:
        if not isinstance(row, dict) or abs(float(row["time_s"]) - SHARE_TIME_S) >= 1e-4:
            continue
        total = float(row["total_hand_couple_mid_nm"])
        ztcf = float(row["ztcf_passive_couple_mid_nm"])
        if total == 0.0:
            raise ValueError("total hand couple at the share snapshot is zero")
        return 100.0 * abs(ztcf) / abs(total), total, ztcf
    raise ValueError("share snapshot at 0.2151 s is missing")


def _model_name(study2: dict[str, Any]) -> str:
    """Propagation method recorded with the Figure 2 snapshot."""
    model = study2.get("error_propagation_model")
    if not isinstance(model, dict):
        raise ValueError("error_propagation_model is required")
    method = model.get("method")
    if not isinstance(method, str) or not method:
        raise ValueError("error_propagation_model.method is required")
    return method


def _padded_span(values: list[float]) -> tuple[float, float]:
    """Span that includes zero and a small margin around the plotted values."""
    low = min([0.0, *values])
    high = max([0.0, *values])
    pad = 0.08 * (high - low or 1.0)
    return low - pad, high + pad


def _fig2_captions(share: float, method: str) -> list[str]:
    """Title, takeaway, and band description for Figure 2."""
    return [
        '<text x="72" y="22" font-size="13" font-weight="bold">'
        "Fig 2: WSCG Time Series — Hand Couple vs ZTCF vs COM Moment (N·m vs s)</text>",
        '<text x="72" y="40" font-size="11" fill="#333">'
        "Plain-language takeaway: The hand couple turns negative before impact "
        "and tracks ZTCF</text>",
        f'<text x="72" y="56" font-size="11" fill="#333">'
        f"({share:.2f}% of the hand couple at t={SHARE_TIME_S:.4f} s "
        "on this simulated trajectory).</text>",
        '<text x="72" y="74" font-size="10.5" fill="#555">'
        "Frame: F_FSP | Sign: +CCW uncocking | Bands: propagated grip-force residual</text>",
        f'<text x="72" y="90" font-size="10.5" fill="#555">Method: {method}</text>',
    ]


def _share_marker(axis: AxisMap, share: float, total: float, ztcf: float) -> list[str]:
    """Marker and computed share sentence, anchored inside the panel."""
    return [
        f'<circle cx="{axis.x(SHARE_TIME_S):.1f}" cy="{axis.y(total):.1f}" '
        f'r="4.5" fill="{COLOR_COUPLE}"/>',
        f'<circle cx="{axis.x(SHARE_TIME_S):.1f}" cy="{axis.y(ztcf):.1f}" '
        f'r="4.5" fill="{COLOR_ZTCF}"/>',
        f'<text x="{axis.x0 + 8}" y="{axis.y_top + 18}" font-size="10.5" fill="{COLOR_COUPLE}">'
        f"t={SHARE_TIME_S:.4f} s: |ZTCF|/|hand couple| = {share:.2f}% "
        f"({ztcf:.2f}/{total:.2f} N·m)</text>",
        f'<text x="{axis.x0 + 8}" y="{axis.y_top + 34}" font-size="10.5" fill="#333">'
        "Legend: Blue = hand couple | Green dashed = ZTCF | Orange = COM moment</text>",
    ]


def _frame(axis: AxisMap) -> list[str]:
    """Panel border and zero line."""
    y0 = axis.y(0.0)
    return [
        f'<rect x="{axis.x0}" y="{axis.y_top}" width="{axis.x1 - axis.x0}" '
        f'height="{axis.y_bot - axis.y_top}" fill="#fafafa" stroke="#333"/>',
        f'<line x1="{axis.x0}" y1="{y0:.1f}" x2="{axis.x1}" y2="{y0:.1f}" '
        'stroke="#666" stroke-dasharray="4 3"/>',
    ]


@dataclass(frozen=True)
class _DrawnSeries:
    """One polyline, or a band when half-widths are present."""

    xs: list[float]
    ys: list[float]
    color: str
    dash: str = ""
    half: list[float] | None = None


def _polyline(axis: AxisMap, series: _DrawnSeries) -> str:
    """One series polyline."""
    dash_attr = f' stroke-dasharray="{series.dash}"' if series.dash else ""
    return (
        f'<polyline fill="none" stroke="{series.color}" stroke-width="2.2"{dash_attr} '
        f'points="{_points(axis, series.xs, series.ys)}"/>'
    )


def _polygon(axis: AxisMap, series: _DrawnSeries) -> str:
    """Filled uncertainty or sensitivity polygon."""
    if series.half is None:
        raise ValueError("a polygon requires per-sample half-widths")
    return (
        f'<polygon points="{_band(axis, series.xs, series.ys, series.half)}" '
        f'fill="{series.color}" fill-opacity="0.16" stroke="none"/>'
    )


def fig_couple_timeseries(study2: dict[str, Any]) -> str:
    """Draw the hand couple, ZTCF couple, and COM moment with propagated bands."""
    times, couple, ztcf, com, couple_sigma, ztcf_sigma, com_sigma = _fig2_columns(study2)
    share, total, ztcf_at = _share_snapshot(study2)
    banded = [
        value + sign * width
        for series, half in (
            (couple, couple_sigma),
            (ztcf, ztcf_sigma),
            (com, com_sigma),
        )
        for value, width in zip(series, half, strict=True)
        for sign in (-1.0, 1.0)
    ]
    y_min, y_max = _padded_span([*banded, total, ztcf_at])
    axis = AxisMap(min(times), max(times), y_min, y_max, 78, 760, 124, 360)
    lines = [
        _svg_header(FIG2_WIDTH, FIG2_HEIGHT, FIG2_ALT_TEXT),
        *_fig2_captions(share, _model_name(study2)),
        *_frame(axis),
        _polygon(axis, _DrawnSeries(times, couple, COLOR_COUPLE, half=couple_sigma)),
        _polygon(axis, _DrawnSeries(times, ztcf, COLOR_ZTCF, half=ztcf_sigma)),
        _polygon(axis, _DrawnSeries(times, com, COLOR_COM, half=com_sigma)),
        _polyline(axis, _DrawnSeries(times, couple, COLOR_COUPLE)),
        _polyline(axis, _DrawnSeries(times, ztcf, COLOR_ZTCF, dash="6 4")),
        _polyline(axis, _DrawnSeries(times, com, COLOR_COM)),
        *_share_marker(axis, share, total, ztcf_at),
        *_axis_ticks(axis),
        f'<text x="{axis.x0}" y="{FIG2_HEIGHT - 16}" font-size="11">Downswing time t (s)</text>',
        _y_axis_label(axis, 16, COUPLE_AXIS_LABEL),
        "</svg>",
    ]
    return "\n".join(lines)


def _sweep_rows(sweep: dict[str, Any]) -> list[dict[str, Any]]:
    """Cutoff rows from a Figure 4 sweep."""
    rows = sweep.get("rows")
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError("rows must list the cutoff sweep")
    return [row for row in rows if isinstance(row, dict)]


def _row_column(rows: list[dict[str, Any]], key: str) -> list[float]:
    """One numeric field from every cutoff row."""
    return [float(row[key]) for row in rows]


def _row_at(rows: list[dict[str, Any]], cutoff_hz: float) -> dict[str, Any]:
    """Return the row for one cutoff."""
    for row in rows:
        if float(row["cutoff_hz"]) == cutoff_hz:
            return row
    raise ValueError(f"cutoff {cutoff_hz} Hz is missing")


def _readout_spread(rows: list[dict[str, Any]]) -> list[float]:
    """|tau(t=0) - tau(t=-5 ms)| on the across-impact record."""
    at_impact = _row_column(rows, "across_impact_filtered_at_impact_nm")
    earlier = _row_column(rows, "across_impact_filtered_5ms_pre_nm")
    return [abs(left - right) for left, right in zip(at_impact, earlier, strict=True)]


def _fig4_captions(sweep: dict[str, Any]) -> list[str]:
    """Title, one takeaway, and the filter specification for Figure 4."""
    truncation_ms = float(sweep["truncation_before_contact_s"]) * 1000.0
    return [
        '<text x="64" y="20" font-size="13" font-weight="bold">'
        "Fig 4: Butterworth Cutoff Sweep of a Synthetic Couple, End Effect vs Bleed</text>",
        '<text x="64" y="38" font-size="11" fill="#333">Plain-language takeaway: '
        "The error at the end of a cut record comes from missing later data.</text>",
        '<text x="64" y="54" font-size="11" fill="#333">'
        "Filtering through impact bleeds the collision backward; "
        f"panel (a) reads one sample at least {truncation_ms:.0f} ms before contact.</text>",
        f'<text x="64" y="70" font-size="10.5" fill="#555">{sweep["phase_handling"]} | '
        f"two-pass -3 dB point: about {TWO_PASS_CUTOFF_RATIO:.2f} f_c</text>",
        '<text x="64" y="84" font-size="10.5" fill="#555">Frame: F_FSP (+CCW uncocking) | '
        "Panel (b) band: readout spread, not an inverse-dynamics covariance.</text>",
    ]


def _fig4_panel(axis: AxisMap, primary: _DrawnSeries, secondary: _DrawnSeries) -> list[str]:
    """One small-multiple panel. The primary series carries the optional band."""
    lines = list(_frame(axis))
    if primary.half is not None:
        lines.append(_polygon(axis, primary))
    lines.append(_polyline(axis, primary))
    lines.append(_polyline(axis, secondary))
    lines.extend(_axis_ticks(axis))
    return lines


def _boundary_notes(axis: AxisMap, sweep: dict[str, Any], low: dict[str, Any]) -> list[str]:
    """Same-instant callout and line key for the record-end panel."""
    boundary_ms = float(sweep["retained_end_time_s"]) * 1000.0
    truncated = float(low["truncated_pre_contact_at_boundary_nm"])
    full_record = float(low["full_record_at_boundary_nm"])
    truth = float(sweep["true_couple_at_boundary_nm"])
    key = [
        (COLOR_COUPLE, "Solid blue = record cut at this sample"),
        (COLOR_ZTCF, "Dashed green = later data kept"),
        (COLOR_TRUTH, "Dotted = true couple"),
    ]
    return [
        f'<text x="{axis.x0 + 8}" y="{axis.y_top + 16}" font-size="10" fill="{COLOR_TRUTH}">'
        f"8 Hz at t = {boundary_ms:.0f} ms: cut {truncated:+.2f}, "
        f"full {full_record:+.2f}, true {truth:+.2f} N·m</text>",
        *(
            f'<text x="{axis.x1 - 8}" y="{axis.y_bot - 36 + 14 * index}" font-size="10" '
            f'text-anchor="end" fill="{color}">{text}</text>'
            for index, (color, text) in enumerate(key)
        ),
    ]


def _bleed_notes(axis_b: AxisMap, bleed: dict[str, Any]) -> list[str]:
    """Callout for the 30 Hz bleed value."""
    bled = float(bleed["across_impact_filtered_at_impact_nm"])
    bled_100 = float(bleed["full_record_100_hz_nm"])
    return [
        f'<text x="{axis_b.x0 + 8}" y="{axis_b.y_top + 16}" font-size="10" fill="{COLOR_BLEED}">'
        f"30 Hz bleed at impact: {bled:.2f} N·m (100 Hz: {bled_100:.2f} N·m)</text>",
    ]


def fig_filter_sweep(sweep: dict[str, Any]) -> str:
    """Draw the record-end effect and across-impact bleed as two panels."""
    rows = _sweep_rows(sweep)
    xs = _row_column(rows, "cutoff_hz")
    trunc = _row_column(rows, "truncated_pre_contact_at_boundary_nm")
    full = _row_column(rows, "full_record_at_boundary_nm")
    truth = [float(sweep["true_couple_at_boundary_nm"])] * len(xs)
    bleed = _row_column(rows, "across_impact_filtered_at_impact_nm")
    bleed_early = _row_column(rows, "across_impact_filtered_5ms_pre_nm")
    y_min, y_max = _padded_span([*trunc, *full, *truth, *bleed, *bleed_early])
    axis_a = AxisMap(min(xs), max(xs), y_min, y_max, 64, 390, 112, 370)
    axis_b = AxisMap(min(xs), max(xs), y_min, y_max, 470, 796, 112, 370)
    low = _row_at(rows, 8.0)
    high = _row_at(rows, 100.0)
    noted = _bleed_note(_row_at(rows, 30.0), high)
    panel_a = _DrawnSeries(xs, trunc, COLOR_COUPLE)
    panel_a_full = _DrawnSeries(xs, full, COLOR_ZTCF, dash="5 3")
    panel_a_truth = _DrawnSeries(xs, truth, COLOR_TRUTH, dash="1.5 3")
    panel_b = _DrawnSeries(xs, bleed, COLOR_BLEED, half=_readout_spread(rows))
    panel_b_early = _DrawnSeries(xs, bleed_early, COLOR_BLEED, dash="5 3")
    lines = [
        _svg_header(FIG4_WIDTH, FIG4_HEIGHT, FIG4_ALT_TEXT),
        *_fig4_captions(sweep),
        '<text x="64" y="104" font-size="11.5" font-weight="bold" fill="#1f77b4">'
        "Panel (a): End Effect: Same Sample, With and Without Later Data</text>",
        '<text x="470" y="104" font-size="11.5" font-weight="bold" fill="#d62728">'
        "Panel (b): Filtering across impact (collision bleed)</text>",
        *_fig4_panel(axis_a, panel_a, panel_a_full),
        _polyline(axis_a, panel_a_truth),
        *_fig4_panel(axis_b, panel_b, panel_b_early),
        *_boundary_notes(axis_a, sweep, low),
        *_bleed_notes(axis_b, noted),
        _y_axis_label(axis_a, 16, COUPLE_AXIS_LABEL),
        _y_axis_label(axis_b, 422, COUPLE_AXIS_LABEL),
        '<text x="120" y="434" font-size="11">Per-pass design cutoff f_c (Hz)</text>',
        '<text x="530" y="434" font-size="11">Per-pass design cutoff f_c (Hz)</text>',
        "</svg>",
    ]
    return "\n".join(lines)


def _bleed_note(bleed_row: dict[str, Any], high_row: dict[str, Any]) -> dict[str, Any]:
    """30 Hz bleed row with the 100 Hz impact value used by the callout."""
    return {
        **bleed_row,
        "across_impact_filtered_at_impact_nm": bleed_row["across_impact_filtered_at_impact_nm"],
        "full_record_100_hz_nm": high_row["across_impact_filtered_at_impact_nm"],
    }
