"""Preconditions on the chapter 9-16 public functions raise PreconditionError."""

import pytest

from src.tools.tgm_review import (
    ch09_wrist,
    ch10_impact,
    ch11_flight,
    ch12_body,
    ch13_timing,
    ch14_catalog,
    ch15_focus,
    ch16_verdicts,
)
from src.tools.tgm_review._contracts import PreconditionError

CASES = [
    (ch09_wrist.rotation_during_contact, (1000.0, 0.0)),
    (ch09_wrist.start_line_shift, (1.0, 1.5)),
    (ch10_impact.oblique_impact, (95.0, ch10_impact.ImpactConfig())),
    (ch10_impact.tension_stiffening, (1.0, -5.0, ch10_impact.ImpactConfig())),
    (ch11_flight.face_weight, (0.0,)),
    (ch11_flight.aero_coeffs, (0.1, -1.0)),
    (ch12_body.strike, (0.5, 0.0)),
    (ch13_timing.tempo_run, (0.0,)),
    (ch14_catalog.subset_count, (-1,)),
    (ch15_focus.shrinkage, ("no-such-outcome",)),
    (ch16_verdicts.tgm_chapter, ("bad",)),
]


@pytest.mark.parametrize(("fn", "args"), CASES)
def test_bad_input_raises(fn, args):
    with pytest.raises(PreconditionError):
        fn(*args)


def test_plot_requires_png(tmp_path):
    with pytest.raises(PreconditionError):
        ch14_catalog.plot_catalog(tmp_path / "x.jpg")
