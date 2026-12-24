"""Failing-first schema and validator contract for the #5911 v2 counterfactual bundle."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from src.affine_control.counterfactual_bundle_v2 import (
    CounterfactualBundleSchemaError,
    validate_counterfactual_bundle,
)
from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    RolloutContractError,
    verify_rollout_ledger_conservation,
)

Payload = dict[str, Any]
Mutator = Callable[[Payload], None]
REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "data" / "ztcf" / "counterfactual_bundle_v2.schema.json"


def _load_schema() -> Payload:
    schema: Payload = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def _rows(vector: np.ndarray, samples: int) -> list[list[float]]:
    return np.tile(vector, (samples, 1)).tolist()


def _teaching_shaft_flex_bundle() -> Payload:
    """Lossless 2-DOF shaft-flex oscillator as a JSON-ready teaching bundle."""
    i1, i2, k_s, phi0 = 2.0, 0.5, 100.0, 0.1
    wn = float(np.sqrt(k_s / ((i1 * i2) / (i1 + i2))))
    t = np.linspace(0.0, 0.25, 201)
    phi = phi0 * np.cos(wn * t)
    phi_dot = -phi0 * wn * np.sin(wn * t)
    phi_ddot = -(wn**2) * phi
    share_1, share_2 = i2 / (i1 + i2), i1 / (i1 + i2)
    q = np.column_stack([share_1 * (phi0 - phi), share_1 * phi0 + share_2 * phi])
    v = np.column_stack([-share_1 * phi_dot, share_2 * phi_dot])
    a = np.column_stack([-share_1 * phi_ddot, share_2 * phi_ddot])
    zeros_2, zeros_1 = np.zeros_like(a), np.zeros_like(t)
    x0 = np.concatenate([q[0], v[0]])
    energy = 0.5 * (i1 * v[:, 0] ** 2 + i2 * v[:, 1] ** 2) + 0.5 * k_s * phi**2
    return {
        "schema_version": "affinedrift.counterfactual-bundle/v2",
        "source_kind": "teaching",
        "contact_convention": "frozen_reaction",
        "control_hold": "zero_order",
        "switch_time_s": 0.125,
        "initial_preload_J": 0.5 * k_s * phi0**2,
        "operator_signatures": dict(CANONICAL_OPERATOR_SIGNATURES),
        "additive_stacking_allowed": False,
        "provenance": {
            "generator": "tests/test_affine_control/test_counterfactual_bundle_v2_schema_5911.py",
            "generated_at": "2026-12-14T00:00:00Z",
            "issue": "#5911",
        },
        "t": t.tolist(),
        "q": q.tolist(),
        "v": v.tolist(),
        "a_total": a.tolist(),
        "a_zv_full": a.tolist(),
        "ledger_components": {
            "ztcf": a.tolist(),
            "zvcf": zeros_2.tolist(),
            "zvbl": a.tolist(),
            "zvcp": a.tolist(),
        },
        "E_mech": energy.tolist(),
        "E_dot": zeros_1.tolist(),
        "P_joint": zeros_1.tolist(),
        "P_diss": zeros_1.tolist(),
        "P_ext": zeros_1.tolist(),
        "u_ref": zeros_2.tolist(),
        "u_rollout": zeros_2.tolist(),
        "x_ref_0": x0.tolist(),
        "x_rollout_0": x0.tolist(),
        "contact_force_N": zeros_1.tolist(),
        "W_impulse_J": zeros_1.tolist(),
        "lossless": True,
    }


def _upstream_shaft_gravity_bundle() -> Payload:
    """Static gravity + shaft-preload equilibrium exported from UpstreamDrift."""
    payload = _teaching_shaft_flex_bundle()
    inertia, gravity = np.array([2.0, 0.5]), np.array([4.0, 2.0])
    elastic, preload = np.array([1.5, -0.6]), np.array([0.4, 0.2])
    samples = 3
    control = gravity + elastic - preload
    ztcf = -control / inertia
    zeros_2, zeros_1 = np.zeros((samples, 2)).tolist(), [0.0] * samples
    payload.update(
        {
            "source_kind": "upstreamdrift",
            "contact_convention": "resolved_contact",
            "control_hold": "zero_order",
            "switch_time_s": 0.05,
            "initial_preload_J": 0.25,
            "provenance": {
                "generator": "UpstreamDrift counterfactual export",
                "generated_at": "2026-12-14T00:00:00Z",
                "issue": "#5911",
                "upstreamdrift_revision": "0123456789abcdef0123456789abcdef01234567",
                "command": "python scripts/export_counterfactual_bundle.py --kind shaft-gravity",
            },
            "t": np.linspace(0.0, 0.1, samples).tolist(),
            "q": zeros_2,
            "v": zeros_2,
            "a_total": zeros_2,
            "a_zv_full": zeros_2,
            "ledger_components": {
                "ztcf": _rows(ztcf, samples),
                "zvcf": _rows(-ztcf, samples),
                "zvbl": _rows(ztcf, samples),
                "zvcp": _rows((-elastic + preload) / inertia, samples),
            },
            "E_mech": [0.5] * samples,
            "E_dot": zeros_1,
            "P_joint": zeros_1,
            "P_diss": zeros_1,
            "P_ext": zeros_1,
            "u_ref": _rows(control, samples),
            "u_rollout": _rows(control, samples),
            "x_ref_0": [0.0] * 4,
            "x_rollout_0": [0.0] * 4,
            "contact_force_N": zeros_1,
            "W_impulse_J": zeros_1,
            "lossless": False,
        }
    )
    return payload


@pytest.mark.parametrize("builder", [_teaching_shaft_flex_bundle, _upstream_shaft_gravity_bundle])
def test_valid_shaft_bundles_satisfy_schema_and_ledger(
    builder: Callable[[], Payload],
) -> None:
    """Both a teaching shaft-flex and an upstream gravity bundle pass both gates."""
    payload = builder()
    Draft202012Validator(_load_schema()).validate(payload)
    validate_counterfactual_bundle(payload)
    assert verify_rollout_ledger_conservation(payload).ok is True


_SCHEMA_MUTATIONS: tuple[tuple[str, Mutator], ...] = (
    ("source_kind", lambda p: p.update(source_kind="vendor")),
    ("control_hold", lambda p: p.update(control_hold="first_order")),
    ("contact_force_N", lambda p: p.update(contact_force_N=["a"] * len(p["t"]))),
    ("W_impulse_J", lambda p: p.pop("W_impulse_J")),
    ("operator_signatures", lambda p: p["operator_signatures"].update(zvcf="zvcf/1")),
    ("additive_stacking_allowed", lambda p: p.update(additive_stacking_allowed=True)),
    ("switch_time_s", lambda p: p.update(switch_time_s=-1.0)),
    ("initial_preload_J", lambda p: p.update(initial_preload_J=-1e-3)),
    ("ledger_components", lambda p: p["ledger_components"].pop("zvcp")),
    ("rollout_ztcf_plus_zvcf", lambda p: p.update(rollout_ztcf_plus_zvcf=p["a_total"])),
)


@pytest.mark.parametrize(("label", "mutate"), _SCHEMA_MUTATIONS)
def test_schema_rejects_structural_mutations(label: str, mutate: Mutator) -> None:
    """Every undeclared or malformed v2 field fails closed with its path named."""
    payload = _teaching_shaft_flex_bundle()
    mutate(payload)
    with pytest.raises(ValidationError):
        Draft202012Validator(_load_schema()).validate(payload)
    with pytest.raises(CounterfactualBundleSchemaError, match=label):
        validate_counterfactual_bundle(payload)


def test_upstream_provenance_is_kind_controlled() -> None:
    """Upstream bundles need a pinned revision; teaching bundles must not claim one."""
    upstream, teaching = _upstream_shaft_gravity_bundle(), _teaching_shaft_flex_bundle()
    upstream["provenance"].pop("upstreamdrift_revision")
    teaching["provenance"]["upstreamdrift_revision"] = "0" * 40
    for payload in (upstream, teaching):
        with pytest.raises(CounterfactualBundleSchemaError, match="upstreamdrift"):
            validate_counterfactual_bundle(payload)


def test_legacy_zvcf_signature_is_rejected_by_schema_and_ledger() -> None:
    """zvcf/1 is read-only: both the schema and the ledger verifier refuse it."""
    payload = _teaching_shaft_flex_bundle()
    payload["operator_signatures"]["zvcf"] = "zvcf/1"
    with pytest.raises(CounterfactualBundleSchemaError, match="operator_signatures"):
        validate_counterfactual_bundle(payload)
    with pytest.raises(RolloutContractError):
        verify_rollout_ledger_conservation(payload)


def test_validator_fails_closed_on_non_mapping_input() -> None:
    """The DbC boundary rejects a decoded JSON value that is not an object."""
    with pytest.raises(CounterfactualBundleSchemaError, match="mapping"):
        validate_counterfactual_bundle([])  # type: ignore[arg-type]
