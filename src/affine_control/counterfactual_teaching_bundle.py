"""Settings-driven ``affinedrift.counterfactual-bundle/v2`` teaching bundle (#5911 WP-2b).

Runs the shaft-flex kernel from :mod:`src.affine_control.shaft_flex_counterfactuals`
with parameters read from ``config/counterfactual_teaching_bundle_5911.json`` and wraps
the channels in the v2 header. Every returned bundle has passed both the JSON Schema
gate and the rollout ledger conservation verifier; numbers live in settings, not here.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

import numpy as np

from src.affine_control.counterfactual_bundle_v2 import validate_counterfactual_bundle
from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    CONTACTS,
    SCHEMA_VERSION,
    cumulative_per_episode,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import (
    CONTACT_EVENT_WORK_FIELD,
    CONTACT_FORCE_FIELD,
    CONTACT_HOLD,
    ContactConvention,
    PlanarShaftFlexPlant,
    integrate_counterfactual_rollout,
)
from src.affine_control.shaft_flex_ledger_parity import INITIAL_PRELOAD_TOL_J

__all__ = [
    "REPO_ROOT",
    "TEACHING_BUNDLE_SETTINGS_PATH",
    "TEACHING_GENERATOR",
    "TEACHING_SOURCE_KIND",
    "TeachingBundleSettings",
    "TeachingBundleSettingsError",
    "build_teaching_bundle",
    "load_teaching_bundle_settings",
]

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
TEACHING_BUNDLE_SETTINGS_PATH: Final[Path] = (
    REPO_ROOT / "config" / "counterfactual_teaching_bundle_5911.json"
)
_GENERATOR: Final[str] = Path(__file__).resolve().relative_to(REPO_ROOT).as_posix()
_SOURCE_KIND: Final[str] = "teaching"
TEACHING_GENERATOR, TEACHING_SOURCE_KIND = _GENERATOR, _SOURCE_KIND
_ISSUE_PATTERN: Final[re.Pattern[str]] = re.compile(r"^#[0-9]+$")
_PLANT_KEYS: Final[frozenset[str]] = frozenset(
    field.name for field in PlanarShaftFlexPlant.__dataclass_fields__.values()
)
_VECTOR_KEYS: Final[tuple[str, ...]] = ("q0_rad", "v0_rad_s", "tau_Nm")
_SCALAR_KEYS: Final[tuple[str, ...]] = (
    "t_start_s",
    "t_end_s",
    "dt_s",
    "initial_preload_J",
    "switch_time_s",
)
_TEXT_KEYS: Final[tuple[str, ...]] = ("issue", "generated_at", "contact_convention")
_TOP_KEYS: Final[frozenset[str]] = frozenset(("plant", *_VECTOR_KEYS, *_SCALAR_KEYS, *_TEXT_KEYS))
_DOF: Final[int] = 2


class TeachingBundleSettingsError(ValueError):
    """Raised when the teaching-bundle settings file violates its contract."""


@dataclass(frozen=True)
class TeachingBundleSettings:
    """Validated, immutable inputs for one deterministic teaching rollout."""

    issue: str
    generated_at: str
    plant: PlanarShaftFlexPlant
    q0_rad: tuple[float, float]
    v0_rad_s: tuple[float, float]
    tau_Nm: tuple[float, float]
    t_start_s: float
    t_end_s: float
    dt_s: float
    initial_preload_J: float
    switch_time_s: float
    contact_convention: ContactConvention


def _require_keys(name: str, raw: object, expected: frozenset[str]) -> Mapping[str, object]:
    """Return *raw* as a mapping whose key set is exactly *expected*."""
    if not isinstance(raw, dict):
        raise TeachingBundleSettingsError(f"{name} must be a JSON object")
    keys = set(raw)
    if keys != expected:
        missing, unknown = sorted(expected - keys), sorted(keys - expected)
        raise TeachingBundleSettingsError(f"{name}: missing {missing}, unknown {unknown}")
    return cast("Mapping[str, object]", raw)


def _finite(name: str, value: object) -> float:
    """Return *value* as a finite float, rejecting bools and non-numbers."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TeachingBundleSettingsError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(number := float(value)):
        raise TeachingBundleSettingsError(f"{name} must be finite, got {value!r}")
    return number


def _pair(name: str, value: object) -> tuple[float, float]:
    """Return *value* as a finite 2-vector matching the kernel's DOF."""
    if not isinstance(value, list) or len(value) != _DOF:
        raise TeachingBundleSettingsError(f"{name} must be a list of {_DOF} numbers")
    return (_finite(f"{name}[0]", value[0]), _finite(f"{name}[1]", value[1]))


def _text(name: str, value: object) -> str:
    """Return *value* as a non-empty string."""
    if not isinstance(value, str) or not value:
        raise TeachingBundleSettingsError(f"{name} must be a non-empty string")
    return value


def _parse(raw: object) -> TeachingBundleSettings:
    """Validate the decoded settings document and build the frozen settings."""
    top = _require_keys("settings", raw, _TOP_KEYS)
    plant_raw = _require_keys("plant", top["plant"], _PLANT_KEYS)
    plant_values = {key: _finite(f"plant.{key}", plant_raw[key]) for key in sorted(_PLANT_KEYS)}
    try:
        plant = PlanarShaftFlexPlant(**plant_values)
    except ValueError as error:
        raise TeachingBundleSettingsError(f"plant: {error}") from error
    texts = {key: _text(key, top[key]) for key in _TEXT_KEYS}
    if not _ISSUE_PATTERN.fullmatch(texts["issue"]):
        raise TeachingBundleSettingsError(f"issue must match {_ISSUE_PATTERN.pattern}")
    if texts["contact_convention"] not in CONTACTS:
        raise TeachingBundleSettingsError(f"contact_convention must be one of {CONTACTS}")
    vectors = {key: _pair(key, top[key]) for key in _VECTOR_KEYS}
    scalars = {key: _finite(key, top[key]) for key in _SCALAR_KEYS}
    return TeachingBundleSettings(
        issue=texts["issue"],
        generated_at=texts["generated_at"],
        plant=plant,
        q0_rad=vectors["q0_rad"],
        v0_rad_s=vectors["v0_rad_s"],
        tau_Nm=vectors["tau_Nm"],
        t_start_s=scalars["t_start_s"],
        t_end_s=scalars["t_end_s"],
        dt_s=scalars["dt_s"],
        initial_preload_J=scalars["initial_preload_J"],
        switch_time_s=scalars["switch_time_s"],
        contact_convention=cast("ContactConvention", texts["contact_convention"]),
    )


def load_teaching_bundle_settings(
    path: Path = TEACHING_BUNDLE_SETTINGS_PATH,
) -> TeachingBundleSettings:
    """Read and validate the teaching-bundle settings file.

    Raises:
        TeachingBundleSettingsError: if the file is missing, is not JSON, or any key,
            type, finiteness, vector length, contact convention or plant sign is wrong.
    """
    try:
        raw: object = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise TeachingBundleSettingsError(f"cannot read settings {path}: {error}") from error
    return _parse(raw)


def _require_declared_preload(settings: TeachingBundleSettings, ledger: object) -> None:
    """Require the kernel's first-sample shaft elastic energy to equal the declared preload."""
    elastic_J = cast("Mapping[str, list[float]]", ledger)["shaft_elastic_J"]
    first_J, declared_J = elastic_J[0], settings.initial_preload_J
    if not abs(first_J - declared_J) <= INITIAL_PRELOAD_TOL_J:
        raise TeachingBundleSettingsError(
            f"initial_preload_J declares {declared_J!r} J but the first-sample shaft elastic "
            f"energy is {first_J!r} J at shaft start angle q0_rad[1] = {settings.q0_rad[1]!r} rad"
        )


def build_teaching_bundle(settings: TeachingBundleSettings) -> dict[str, object]:
    """Integrate the teaching rollout and return a gated v2 bundle.

    Raises:
        TeachingBundleSettingsError: if the first-sample shaft elastic energy of the
            integrated trajectory is not the declared ``initial_preload_J``.
        ValueError: when the kernel rejects a state, grid, preload or switch time.
        CounterfactualBundleSchemaError: if the assembled bundle breaks the schema.
        RolloutLedgerError: if the rollout ledger does not close (postcondition).
    """
    tau = np.asarray(settings.tau_Nm, dtype=np.float64)
    rollout = integrate_counterfactual_rollout(
        plant=settings.plant,
        q0=np.asarray(settings.q0_rad, dtype=np.float64),
        v0=np.asarray(settings.v0_rad_s, dtype=np.float64),
        tau_fn=lambda _t, _q, _v: tau,
        t_span=(settings.t_start_s, settings.t_end_s),
        dt=settings.dt_s,
        initial_preload_J=settings.initial_preload_J,
        switch_time_s=settings.switch_time_s,
        contact_convention=settings.contact_convention,
    )
    rollout.pop("shaft_flex_trajectory")
    _require_declared_preload(settings, rollout.pop("rollout_ledger"))
    event_work = rollout.pop(CONTACT_EVENT_WORK_FIELD)
    bundle: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "source_kind": _SOURCE_KIND,
        "contact_convention": settings.contact_convention,
        "control_hold": CONTACT_HOLD,
        "operator_signatures": dict(CANONICAL_OPERATOR_SIGNATURES),
        "additive_stacking_allowed": False,
        "switch_time_s": settings.switch_time_s,
        "initial_preload_J": settings.initial_preload_J,
        "provenance": {
            "generator": _GENERATOR,
            "generated_at": settings.generated_at,
            "issue": settings.issue,
        },
        "W_impulse_J": cumulative_per_episode(
            np.asarray(rollout[CONTACT_FORCE_FIELD], dtype=np.float64),
            np.asarray(event_work, dtype=np.float64),
        ).tolist(),
        **rollout,
    }
    validate_counterfactual_bundle(bundle)
    verify_rollout_ledger_conservation(bundle, plant=settings.plant)
    return bundle
