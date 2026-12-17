"""Failing-first suite for the #5911 WP-2b settings-driven teaching bundle."""

from __future__ import annotations

import copy
import dataclasses
import json
import math
from pathlib import Path

import pytest

from scripts import generate_counterfactual_teaching_bundle as cli
from src.affine_control.counterfactual_bundle_v2 import validate_counterfactual_bundle
from src.affine_control.counterfactual_teaching_bundle import (
    REPO_ROOT,
    TEACHING_BUNDLE_SETTINGS_PATH,
    TeachingBundleSettingsError,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    SCHEMA_VERSION,
    RolloutLedgerError,
    verify_rollout_ledger_conservation,
)


def _raw_settings() -> dict[str, object]:
    raw: object = json.loads(TEACHING_BUNDLE_SETTINGS_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise TypeError("settings fixture must be a JSON object")
    return raw


def _write(tmp_path: Path, raw: object) -> Path:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_default_teaching_bundle_passes_schema_and_ledger_gates() -> None:
    """The committed settings build a v2 teaching bundle both gates accept."""
    settings = load_teaching_bundle_settings()
    bundle = build_teaching_bundle(settings)

    validate_counterfactual_bundle(bundle)
    report = verify_rollout_ledger_conservation(bundle)
    assert report.ok is True
    assert report.max_u_diff == 0.0
    assert bundle["schema_version"] == SCHEMA_VERSION
    assert bundle["source_kind"] == "teaching"
    assert bundle["operator_signatures"] == dict(CANONICAL_OPERATOR_SIGNATURES)
    assert bundle["additive_stacking_allowed"] is False


def test_bundle_header_and_grid_mirror_the_settings() -> None:
    """Every header value and the time grid come from settings, not literals."""
    raw = _raw_settings()
    bundle = build_teaching_bundle(load_teaching_bundle_settings())

    assert bundle["contact_convention"] == raw["contact_convention"]
    assert bundle["switch_time_s"] == raw["switch_time_s"]
    assert bundle["initial_preload_J"] == raw["initial_preload_J"]
    times = bundle["t"]
    assert isinstance(times, list)
    assert times[0] == pytest.approx(raw["t_start_s"], abs=0.0)
    assert times[-1] == pytest.approx(raw["t_end_s"], rel=1e-12)
    q_rows = bundle["q"]
    assert isinstance(q_rows, list)
    assert q_rows[0] == raw["q0_rad"]


def test_teaching_provenance_is_linked_to_its_generator() -> None:
    """Provenance names an existing generator and carries no upstream fields."""
    raw = _raw_settings()
    provenance = build_teaching_bundle(load_teaching_bundle_settings())["provenance"]

    assert isinstance(provenance, dict)
    assert set(provenance) == {"generator", "generated_at", "issue"}
    assert (REPO_ROOT / str(provenance["generator"])).is_file()
    assert provenance["generated_at"] == raw["generated_at"]
    assert provenance["issue"] == raw["issue"]


def test_build_is_deterministic() -> None:
    """Two builds from the same settings serialize to identical JSON."""
    settings = load_teaching_bundle_settings()
    first = json.dumps(build_teaching_bundle(settings), sort_keys=True)
    second = json.dumps(build_teaching_bundle(settings), sort_keys=True)
    assert first == second


def test_settings_are_immutable() -> None:
    """The loaded settings object is frozen (DbC class invariant)."""
    settings = load_teaching_bundle_settings()
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.dt_s = 1.0  # type: ignore[misc]


def _mutated(path: tuple[str, ...], value: object) -> dict[str, object]:
    raw = copy.deepcopy(_raw_settings())
    target: dict[str, object] = raw
    for key in path[:-1]:
        nested = target[key]
        if not isinstance(nested, dict):
            raise TypeError("mutation path must address JSON objects")
        target = nested
    target[path[-1]] = value
    return raw


def _without(key: str) -> dict[str, object]:
    raw = copy.deepcopy(_raw_settings())
    del raw[key]
    return raw


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param([], id="root-not-object"),
        pytest.param(_without("dt_s"), id="missing-key"),
        pytest.param({**_raw_settings(), "extra": 1}, id="unknown-key"),
        pytest.param(_mutated(("plant",), []), id="plant-not-object"),
        pytest.param(_mutated(("plant", "m_hub_kg"), True), id="bool-plant-value"),
        pytest.param(_mutated(("plant", "extra_kg"), 1.0), id="unknown-plant-key"),
        pytest.param(_mutated(("dt_s",), True), id="bool-scalar"),
        pytest.param(_mutated(("dt_s",), "0.1"), id="string-scalar"),
        pytest.param(_mutated(("t_end_s",), math.nan), id="nan-scalar"),
        pytest.param(_mutated(("initial_preload_J",), math.inf), id="inf-scalar"),
        pytest.param(_mutated(("q0_rad",), [0.3]), id="short-vector"),
        pytest.param(_mutated(("v0_rad_s",), [1.5, -0.4, 0.0]), id="long-vector"),
        pytest.param(_mutated(("tau_Nm",), [0.0, False]), id="bool-in-vector"),
        pytest.param(_mutated(("tau_Nm",), "00"), id="vector-not-list"),
        pytest.param(_mutated(("contact_convention",), "sticky"), id="bad-contact"),
        pytest.param(_mutated(("generated_at",), ""), id="empty-generated-at"),
        pytest.param(_mutated(("issue",), "5911"), id="issue-not-hash-number"),
    ],
)
def test_loader_rejects_malformed_settings(tmp_path: Path, raw: object) -> None:
    """DbC precondition: malformed settings raise, never build a bundle."""
    with pytest.raises(TeachingBundleSettingsError):
        load_teaching_bundle_settings(_write(tmp_path, raw))


def test_loader_rejects_a_missing_file(tmp_path: Path) -> None:
    """A missing settings path is a contract error, not a silent default."""
    with pytest.raises(TeachingBundleSettingsError):
        load_teaching_bundle_settings(tmp_path / "absent.json")


def test_builder_fails_closed_when_the_ledger_does_not_close(tmp_path: Path) -> None:
    """Postcondition: a grid too coarse to close the ledger raises, never returns."""
    raw = _raw_settings()
    coarse = _mutated(("dt_s",), float(str(raw["t_end_s"])) / 2.0)
    settings = load_teaching_bundle_settings(_write(tmp_path, coarse))
    with pytest.raises(RolloutLedgerError):
        build_teaching_bundle(settings)


def test_builder_surfaces_kernel_precondition_errors(tmp_path: Path) -> None:
    """A switch time outside the span is rejected by the kernel contract."""
    raw = _raw_settings()
    late = _mutated(("switch_time_s",), float(str(raw["t_end_s"])) * 2.0)
    settings = load_teaching_bundle_settings(_write(tmp_path, late))
    with pytest.raises(ValueError, match="switch_time_s"):
        build_teaching_bundle(settings)


def test_cli_writes_the_gated_bundle(tmp_path: Path) -> None:
    """The generator CLI writes the same bundle the builder returns."""
    out = tmp_path / "bundle.json"
    assert cli.main(["--out", str(out)]) == 0
    written: object = json.loads(out.read_text(encoding="utf-8"))
    assert written == build_teaching_bundle(load_teaching_bundle_settings())
    assert out.read_text(encoding="utf-8").endswith("\n")


def test_cli_reports_bad_settings_without_writing(tmp_path: Path) -> None:
    """A malformed settings file yields a non-zero exit and no output file."""
    out = tmp_path / "bundle.json"
    bad = _write(tmp_path, _without("issue"))
    assert cli.main(["--settings", str(bad), "--out", str(out)]) != 0
    assert not out.exists()
