"""Tests for the Two-Schema Angular-Speed and Energy-Transfer Reporting Standard (#6102)."""

import pytest

from src.core.two_schema_reporting import (
    AngularSpeedReport,
    EnergyTransferReport,
    absolute_norm_bounds,
    assess_energy_transfer_claim,
    validate_record,
)


def _angular(**kw):
    base = dict(
        segment="club",
        rate_kind="absolute",
        quantity="norm",
        frame="world",
        peak_value_rad_s=40.0,
        peak_time_s=0.28,
        filtering="none_declared",
    )
    base.update(kw)
    return AngularSpeedReport(**base)


def _energy(**kw):
    base = dict(
        source_segment="trunk",
        target_segment="club",
        system_boundary="club_segment",
        interface_work_j=120.0,
        source_energy_change_j=-80.0,
        target_energy_change_j=50.0,
        external_work_j=-70.0,
        method="interface_power_integration",
        closure_tolerance_j=1e-6,
    )
    base.update(kw)
    return EnergyTransferReport(**base)


def test_angular_valid_norm_report():
    assert _angular().peak_value_rad_s == 40.0


def test_angular_signed_component_requires_axis():
    with pytest.raises(ValueError, match="axis"):
        _angular(quantity="signed_component", axis=None)


def test_angular_signed_component_allows_negative_peak():
    r = _angular(quantity="signed_component", axis="y", peak_value_rad_s=-3.0)
    assert r.peak_value_rad_s == -3.0


def test_angular_norm_rejects_negative_and_nonfinite():
    with pytest.raises(ValueError):
        _angular(peak_value_rad_s=-1.0)
    with pytest.raises(ValueError):
        _angular(peak_value_rad_s=float("inf"))


def test_angular_rejects_empty_frame_or_filtering_or_segment():
    for kw in ({"frame": ""}, {"filtering": " "}, {"segment": ""}):
        with pytest.raises(ValueError):
            _angular(**kw)


def test_angular_rejects_unknown_enums():
    with pytest.raises(ValueError):
        _angular(rate_kind="segmental")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        _angular(quantity="peak_order")  # type: ignore[arg-type]


def test_angular_to_record_roundtrip_validates():
    rec = _angular().to_record()
    assert validate_record("angular_speed", rec) == rec


def test_absolute_norm_bounds_triangle_inequality():
    lo, hi = absolute_norm_bounds(2.0, 1.0)
    assert (lo, hi) == (1.0, 3.0)
    with pytest.raises(ValueError):
        absolute_norm_bounds(-1.0, 1.0)


def test_energy_valid_ledger_closes():
    # interface 120 into target; target +50, source -80, external -70:
    # closure: target_change - (interface + external) = 50 - 50 = 0
    r = _energy()
    assert r.closure_residual_j == pytest.approx(0.0)


def test_energy_rejects_same_source_target():
    with pytest.raises(ValueError, match="distinct"):
        _energy(target_segment="trunk")


def test_energy_rejects_nonfinite_values():
    with pytest.raises(ValueError):
        _energy(interface_work_j=float("nan"))


def test_energy_unclosed_ledger_raises():
    with pytest.raises(ValueError, match="closure"):
        _energy(target_energy_change_j=51.0)


def test_energy_rejects_peak_ordering_method():
    with pytest.raises(ValueError, match="peak"):
        _energy(method="angular_speed_peak_ordering")  # type: ignore[arg-type]


def test_energy_to_record_validates():
    rec = _energy().to_record()
    assert validate_record("energy_transfer", rec) == rec


def test_validate_record_rejects_missing_and_extra_fields():
    rec = _angular().to_record()
    del rec["frame"]
    with pytest.raises(ValueError, match="frame"):
        validate_record("angular_speed", rec)
    rec2 = _angular().to_record()
    rec2["energy_transfer_j"] = 1.0
    with pytest.raises(ValueError, match="energy_transfer_j"):
        validate_record("angular_speed", rec2)


def test_validate_record_rejects_unknown_schema():
    with pytest.raises(ValueError, match="unknown"):
        validate_record("speeds", {})


def test_peak_ordering_alone_never_establishes_energy_transfer():
    with pytest.raises(ValueError, match="peak"):
        assess_energy_transfer_claim(evidence="angular_speed_peak_order", target_segment="club")
    ok = assess_energy_transfer_claim(evidence="interface_power_integration", target_segment="club")
    assert ok is True
