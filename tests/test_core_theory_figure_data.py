"""Check every plotted core-theory quantity against the pinned series it declares.

The string-marker guard this replaces matched exact spellings of one past
mistake: the F-AD-001 lines could be restored, or a committed SVG hand-edited,
with every gate green. These tests compare what each builder actually draws with
the dataclass returned by the pinned simulation, and one mutation test proves
the comparison rejects the original fabricated curve.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Rectangle
from matplotlib.text import Annotation

from scripts.core_theory_figures import superposition, ztcf
from src.affine_control.core_theory_simulations import (
    ZtcfFigureSeries,
    superposition_breakdown_series,
    superposition_instantaneous_vectors,
    superposition_modal_responses,
    ztcf_figure_series,
)

ATOL = 1e-12
Builder = Callable[[Path], None]
Capture = Callable[[Builder], Figure]


def _data_lines(axis: Axes) -> list[Line2D]:
    """Lines that carry data; axis decorations are labelled ``_child<n>``."""
    return [line for line in axis.lines if not line.get_label().startswith("_child")]


def _assert_line(line: Line2D, x: np.ndarray, y: np.ndarray) -> None:
    np.testing.assert_allclose(np.asarray(line.get_xdata(), dtype=float), x, atol=ATOL, rtol=0)
    np.testing.assert_allclose(np.asarray(line.get_ydata(), dtype=float), y, atol=ATOL, rtol=0)


def _check_trajectory_divergence(figure: Figure, series: ZtcfFigureSeries) -> None:
    """Tip paths and the final-tip marker are the pinned run and its branches."""
    (axis,) = figure.axes
    expected = [(series.actual_tip_xy[:, 0], series.actual_tip_xy[:, 1])]
    expected += [(path[:, 0], path[:, 1]) for path in series.branch_tip_xy.values()]
    lines = _data_lines(axis)
    assert len(lines) == len(expected), "One plotted path per pinned trajectory"
    for line, (x, y) in zip(lines, expected, strict=True):
        _assert_line(line, x, y)
    markers = [item for item in axis.collections if isinstance(item, PathCollection)]
    assert len(markers) == 1, "Only the final-tip marker is scattered"
    np.testing.assert_allclose(markers[0].get_offsets(), series.actual_tip_xy[-1:], atol=ATOL)


def _check_clubhead_speed_loss(figure: Figure, series: ZtcfFigureSeries) -> None:
    """Reference speed and every branch speed are the pinned series, on model time."""
    (axis,) = figure.axes
    time_ms = series.time_s * 1000
    expected = [(time_ms, series.actual_speed_m_s)]
    for speeds in series.branch_speeds_m_s.values():
        expected.append((np.linspace(0.0, time_ms[-1], len(speeds)), speeds))
    lines = _data_lines(axis)
    assert len(lines) == len(expected), "One plotted speed trace per pinned branch"
    for line, (x, y) in zip(lines, expected, strict=True):
        _assert_line(line, x, y)


def _check_passive_dynamics_attribution(figure: Figure, series: ZtcfFigureSeries) -> None:
    """The chart plots the declared split, and its total is exactly their sum."""
    (axis,) = figure.axes
    time_ms = series.time_s * 1000
    expected = [
        (time_ms, series.distal_drift_qdd + series.distal_input_qdd),
        (time_ms, series.distal_input_qdd),
        (time_ms, series.distal_drift_qdd),
    ]
    lines = _data_lines(axis)
    assert len(lines) == len(expected), "Total, declared input and drift, in that order"
    for line, (x, y) in zip(lines, expected, strict=True):
        _assert_line(line, x, y)


def _check_modal_response(figure: Figure) -> None:
    """Every bar height is ``M(q)^{-1}`` at the pinned configuration, at its own x."""
    bars = superposition_modal_responses()
    (axis,) = figure.axes
    rectangles = [patch for patch in axis.patches if isinstance(patch, Rectangle)]
    width = 0.25
    assert len(rectangles) == bars.responses.size, "One bar per joint pair"
    for torque_index in range(bars.responses.shape[0]):
        for joint_index in range(bars.responses.shape[1]):
            rectangle = rectangles[torque_index * 3 + joint_index]
            assert rectangle.get_height() == pytest.approx(
                bars.responses[torque_index, joint_index], abs=ATOL
            )
            assert rectangle.get_x() == pytest.approx(
                joint_index + (torque_index - 1) * width - width / 2.0, abs=ATOL
            )


def _check_breakdown_boundary(figure: Figure) -> None:
    """Left panel: the four trajectories; right panel: the scaled position residual."""
    series = superposition_breakdown_series()
    left, right = figure.axes
    time_ms = series.time_s * 1000
    expected_left = [
        (time_ms, series.exact_q1),
        (time_ms, series.naive_q1),
        (time_ms, series.drift_q1),
    ]
    lines = _data_lines(left)
    assert len(lines) == len(expected_left)
    for line, (x, y) in zip(lines, expected_left, strict=True):
        _assert_line(line, x, y)
    expected_right = [
        (time_ms, series.scaled_position_error_norm[scale]) for scale in series.torque_scales
    ]
    lines = _data_lines(right)
    assert len(lines) == len(expected_right)
    for line, (x, y) in zip(lines, expected_right, strict=True):
        _assert_line(line, x, y)


def _check_decomposition(figure: Figure) -> None:
    """The four drawn arrows are the pinned acceleration vectors, head to tail."""
    vectors = superposition_instantaneous_vectors()
    (axis,) = figure.axes
    annotations = [
        text
        for text in axis.texts
        if isinstance(text, Annotation) and isinstance(text.arrow_patch, FancyArrowPatch)
    ]
    baseline = vectors.baseline
    expected = [
        (np.zeros(2), baseline),
        (baseline, baseline + vectors.delta_u1),
        (baseline, baseline + vectors.delta_u2),
        (np.zeros(2), vectors.combined),
    ]
    assert len(annotations) == len(expected), "Drift, both increments and the combined vector"
    for annotation, (start, end) in zip(annotations, expected, strict=True):
        np.testing.assert_allclose(annotation.xyann, start, atol=ATOL)
        np.testing.assert_allclose(annotation.xy, end, atol=ATOL)


def test_ztcf_trajectory_divergence_plots_the_pinned_series(capture_plot: Capture) -> None:
    _check_trajectory_divergence(
        capture_plot(ztcf.build_ztcf_trajectory_divergence), ztcf_figure_series()
    )


def test_ztcf_clubhead_speed_loss_plots_the_pinned_series(capture_plot: Capture) -> None:
    _check_clubhead_speed_loss(
        capture_plot(ztcf.build_ztcf_clubhead_speed_loss), ztcf_figure_series()
    )


def test_ztcf_passive_dynamics_attribution_plots_the_pinned_series(capture_plot: Capture) -> None:
    _check_passive_dynamics_attribution(
        capture_plot(ztcf.build_ztcf_passive_dynamics_attribution), ztcf_figure_series()
    )


def test_superposition_modal_response_plots_the_pinned_bars(capture_plot: Capture) -> None:
    _check_modal_response(capture_plot(superposition.build_superposition_modal_response))


def test_superposition_breakdown_boundary_plots_the_pinned_series(capture_plot: Capture) -> None:
    _check_breakdown_boundary(capture_plot(superposition.build_superposition_breakdown_boundary))


def test_superposition_decomposition_plots_the_pinned_vectors(capture_plot: Capture) -> None:
    _check_decomposition(capture_plot(superposition.build_superposition_decomposition))


def test_a_fabricated_speed_curve_is_rejected(
    capture_plot: Capture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The F-AD-001 logistic curve, drawn again, must fail the data comparison.

    The old guard searched for the exact literal spelling; this one compares the
    plotted array with the pinned series, so any invented curve is rejected.
    """
    series = ztcf_figure_series()
    fabricated = 48.2 / (1.0 + np.exp(-25.0 * (series.time_s - 0.19)))
    monkeypatch.setattr(
        ztcf, "ztcf_figure_series", lambda: replace(series, actual_speed_m_s=fabricated)
    )
    figure = capture_plot(ztcf.build_ztcf_clubhead_speed_loss)
    with pytest.raises(AssertionError):
        _check_clubhead_speed_loss(figure, series)
