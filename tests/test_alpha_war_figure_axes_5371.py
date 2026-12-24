"""Alpha War data figures carry truthful tick labels, axis units, and alt text (#5371)."""

from __future__ import annotations

import json
from pathlib import Path
from xml.etree.ElementTree import Element

import pytest
from defusedxml import ElementTree as ET

from src.alpha_war.figures import fig_couple_timeseries, fig_filter_sweep
from src.alpha_war.filter_sweep import run_butterworth_cutoff_sweep
from src.alpha_war.svg_axes import AxisMap, axis_ticks, svg_header

SVG = "{http://www.w3.org/2000/svg}"
SNAPSHOT = Path(__file__).resolve().parents[1] / "src" / "alpha_war" / "fig2_wscg_snapshot.json"
PANEL = (0, 100, 0, 100)


@pytest.fixture(scope="module")
def figures() -> dict[str, Element]:
    """Both committed-data figures, parsed as XML."""
    study2 = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["study_2_couple_vs_sum_of_moments"]
    return {
        "fig2": ET.fromstring(fig_couple_timeseries(study2)),
        "fig4": ET.fromstring(fig_filter_sweep(run_butterworth_cutoff_sweep())),
    }


def _x_ticks(axis: AxisMap) -> list[tuple[float, str]]:
    """Pixel position and label of every horizontal tick."""
    root = ET.fromstring(f"<g>{''.join(axis_ticks(axis))}</g>")
    return [
        (float(node.attrib["x"]), node.text or "")
        for node in root.iter("text")
        if node.attrib["text-anchor"] == "middle"
    ]


@pytest.mark.parametrize(
    ("low", "high"),
    [(0.0, 12.0), (-5.0, 7.0), (0.0, 0.012), (4.0, 100.0), (-231.07, 45.4)],
)
def test_tick_labels_state_the_value_at_their_position(low: float, high: float) -> None:
    """A reader who trusts a tick label must recover the value drawn at that pixel."""
    axis = AxisMap(low, high, 0.0, 1.0, *PANEL)
    ticks = _x_ticks(axis)
    assert len(ticks) >= 3
    for pixel, label in ticks:
        assert axis.x(float(label)) == pytest.approx(pixel, abs=0.051)


def test_exact_data_endpoints_stay_labelled() -> None:
    """The 4 Hz and 100 Hz sweep limits remain on the cutoff axis."""
    labels = {label for _, label in _x_ticks(AxisMap(4.0, 100.0, 0.0, 1.0, *PANEL))}
    assert {"4", "100"} <= labels


@pytest.mark.parametrize(("name", "panels"), [("fig2", 1), ("fig4", 2)])
def test_every_panel_names_its_vertical_quantity_and_unit(
    figures: dict[str, Element], name: str, panels: int
) -> None:
    """Each panel has a rotated vertical-axis label in N·m."""
    labels = [
        node.text or ""
        for node in figures[name].iter(f"{SVG}text")
        if "rotate(-90" in node.attrib.get("transform", "")
    ]
    assert len(labels) == panels
    assert all("(N·m)" in label for label in labels)


@pytest.mark.parametrize("name", ["fig2", "fig4"])
def test_every_figure_has_alt_text(figures: dict[str, Element], name: str) -> None:
    """``role="img"`` needs an accessible name: a leading, non-empty SVG title."""
    first = figures[name][0]
    assert first.tag == f"{SVG}title"
    assert len((first.text or "").split()) >= 5


def test_svg_header_escapes_and_requires_alt_text() -> None:
    """Alt text is XML-escaped, and a blank one is rejected."""
    root = ET.fromstring(svg_header(10, 10, "a < b & c") + "</svg>")
    assert root[0].text == "a < b & c"
    with pytest.raises(ValueError, match="alt text"):
        svg_header(10, 10, "  ")
