"""Generate or verify widget parity fixtures (``affinedrift/widget-parity/v1``).

ADR 0002 section 6: each browser widget that mirrors ``src/`` code is checked
against golden vectors computed by the Python reference. This script owns those
files under ``tests/fixtures/widgets/``; ``--check`` fails when a committed
fixture differs from a fresh in-memory regeneration.

Usage::

    python -m scripts.generate_widget_parity          # rewrite every fixture
    python -m scripts.generate_widget_parity --check  # fail if any is stale
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from src.affine_control.double_pendulum_affine import (
    SANDBOX_DEFAULT_PARAMS,
    DoublePendulumParams,
    affine_split,
    generalized_torque,
    sandbox_params,
    simulate,
    tip_acceleration_split,
)
from src.affine_control.ztcf_contract import execute_ztcf_intervention
from src.affine_control.ztcf_explorer import DECLARED_TORQUE, HORIZON, STEPS, explore, load_fixture
from src.tools.rotation_reference_examples import (
    GIMBAL_COSINE_TOLERANCE,
    axis_angle_to_rotation,
    euler_zyx_to_rotation,
    rotation_to_axis_angle,
    rotation_to_euler_zyx,
    rotation_to_quaternion,
)

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "widgets"
SCHEMA = "affinedrift/widget-parity/v1"
GENERATOR = "python -m scripts.generate_widget_parity"
#: ADR 0002 tolerance policy: closed-form ports 1e-12, integrated results 1e-9.
CLOSED_FORM = {"abs": 1e-12, "rel": 1e-12}
INTEGRATED = {"abs": 1e-9, "rel": 1e-9}


@dataclass(frozen=True)
class WidgetSpec:
    """One widget: its id, cited Python source, case builder, and ported modules.

    ``dependency_paths`` lists every other module whose functions the JS mirror
    ports; their digests are pinned too, so editing one makes the fixture stale.
    """

    widget: str
    source_path: str
    source_function: str
    build_cases: Callable[[], list[dict[str, Any]]]
    dependency_paths: tuple[str, ...] = ()


def _floats(values: Any) -> Any:
    """Convert numpy scalars and arrays to plain JSON numbers."""
    return np.asarray(values, dtype=float).tolist()


# --------------------------------------------------------------------------
# drift-control-sandbox (WEB-06.3, #4533)
# --------------------------------------------------------------------------


def _sandbox_params_dict(params: DoublePendulumParams) -> dict[str, float]:
    """JSON-ready parameter object for a fixture case."""
    return {
        "m1": params.m1,
        "m2": params.m2,
        "l1": params.l1,
        "l2": params.l2,
        "l_c2": params.club_com_from_grip_m,
        "I_c2": params.I_c2,
        "gravity": params.gravity,
    }


#: Declared illustrative parameters shared with js/drift-control-sandbox.js.
SANDBOX_PARAMS = _sandbox_params_dict(SANDBOX_DEFAULT_PARAMS)
SANDBOX_HORIZON = 0.5
SANDBOX_STEPS = 500
SANDBOX_SAMPLE_EVERY = 25
#: Widget presets: start at rest at the top of a declared downswing.
SANDBOX_PRESETS = {
    "zero-torque": {"shoulder": 0.0, "wrist": 0.0},
    "shoulder-drive": {"shoulder": -20.0, "wrist": 0.0},
    "shoulder-and-wrist": {"shoulder": -20.0, "wrist": -3.0},
}
#: Slider corners of the widget (articles/theory-part1.qmd) pinned by the fixture.
SANDBOX_SLIDER_CORNERS = (
    ("club-short", {"l1": 0.75, "l2": 0.8, "m1": 7.0, "m2": 0.32}),
    ("club-long", {"l1": 0.75, "l2": 1.3, "m1": 7.0, "m2": 0.32}),
    ("club-light", {"l1": 0.75, "l2": 1.1, "m1": 7.0, "m2": 0.2}),
    ("club-heavy", {"l1": 0.75, "l2": 1.1, "m1": 7.0, "m2": 1.5}),
)
SANDBOX_Q0 = [2.6, 4.2]
SANDBOX_QD0 = [0.0, 0.0]
SPLIT_STATES = [
    {"q": [2.3, 3.6], "qd": [-1.5, 2.0], "shoulder": -25.0, "wrist": 3.0},
    {"q": [0.4, -0.2], "qd": [3.0, -4.5], "shoulder": 10.0, "wrist": -2.0},
]


def _sandbox_split_case(case_id: str, state: dict[str, Any]) -> dict[str, Any]:
    params = SANDBOX_DEFAULT_PARAMS
    torque = generalized_torque(state["shoulder"], state["wrist"])
    drift, input_qdd = affine_split(state["q"], state["qd"], torque, params)
    tip_drift, tip_input = tip_acceleration_split(state["q"], state["qd"], drift, input_qdd, params)
    return {
        "id": case_id,
        "inputs": {"params": SANDBOX_PARAMS, **state},
        "expected": {
            "torque": _floats(torque),
            "drift_qdd": _floats(drift),
            "input_qdd": _floats(input_qdd),
            "tip_drift": _floats(tip_drift),
            "tip_input": _floats(tip_input),
        },
    }


def _sandbox_trajectory_case(
    case_id: str, params: DoublePendulumParams, joints: dict[str, float]
) -> dict[str, Any]:
    torque = generalized_torque(joints["shoulder"], joints["wrist"])
    samples = simulate(params, SANDBOX_Q0, SANDBOX_QD0, torque, SANDBOX_HORIZON, SANDBOX_STEPS)
    kept = samples[::SANDBOX_SAMPLE_EVERY]
    return {
        "id": case_id,
        "tolerance": INTEGRATED,
        "inputs": {
            "params": _sandbox_params_dict(params),
            "q0": SANDBOX_Q0,
            "qd0": SANDBOX_QD0,
            **joints,
            "horizon": SANDBOX_HORIZON,
            "steps": SANDBOX_STEPS,
            "sample_every": SANDBOX_SAMPLE_EVERY,
        },
        "expected": {
            "t": [s.t for s in kept],
            "q": [_floats(s.q) for s in kept],
            "qd": [_floats(s.qd) for s in kept],
            "drift_qdd": [_floats(s.drift_qdd) for s in kept],
            "input_qdd": [_floats(s.input_qdd) for s in kept],
        },
    }


def _sandbox_cases() -> list[dict[str, Any]]:
    cases = [_sandbox_split_case(f"split-{i}", state) for i, state in enumerate(SPLIT_STATES)]
    cases += [
        _sandbox_trajectory_case(f"preset-{preset}", SANDBOX_DEFAULT_PARAMS, joints)
        for preset, joints in SANDBOX_PRESETS.items()
    ]
    return cases + [
        _sandbox_trajectory_case(
            f"geometry-{name}", sandbox_params(**corner), SANDBOX_PRESETS["shoulder-drive"]
        )
        for name, corner in SANDBOX_SLIDER_CORNERS
    ]


# --------------------------------------------------------------------------
# ztcf-explorer (WEB-06.4, #4534)
# --------------------------------------------------------------------------

#: Intervention steps pinned for the widget; the slider moves in these strides.
ZTCF_STEPS = (0, 50, 100, 150)
ZTCF_SAMPLE_EVERY = 10


def _ztcf_model_inputs() -> dict[str, Any]:
    """Model parameters and initial state of the registered fixture."""
    fixture = load_fixture()
    return {
        "params": fixture.model.parameters.model_dump(),
        "q0": list(fixture.state.q),
        "qd0": list(fixture.state.qd),
    }


def _ztcf_samples(samples: list[Any]) -> dict[str, Any]:
    """Every ``ZTCF_SAMPLE_EVERY``-th sample, plus the terminal one."""
    kept = samples[::ZTCF_SAMPLE_EVERY]
    if (len(samples) - 1) % ZTCF_SAMPLE_EVERY:
        kept.append(samples[-1])
    return {
        "t": [s[0] for s in kept],
        "q": [_floats(s[1]) for s in kept],
        "qd": [_floats(s[2]) for s in kept],
        "clubhead_speed": [float(s[3]) for s in kept],
    }


def _ztcf_replay_case() -> dict[str, Any]:
    """The registered fixture replayed through the contract (horizon 10 ms)."""
    fixture = load_fixture()
    terminal = execute_ztcf_intervention(fixture)
    integration = fixture.integration
    return {
        "id": "fixture-replay",
        "tolerance": INTEGRATED,
        "inputs": {
            **_ztcf_model_inputs(),
            "duration": integration.end_time - integration.start_time,
            "steps": integration.steps,
        },
        "expected": {
            "q": list(terminal.q),
            "qd": list(terminal.qd),
            "clubhead_speed": terminal.clubhead_speed,
        },
    }


def _ztcf_explore_case(step: int) -> dict[str, Any]:
    """Actual run, branched ZTCF and terminal difference at one intervention step."""
    run = explore(step)
    return {
        "id": f"explore-step-{step}",
        "tolerance": INTEGRATED,
        "inputs": {
            **_ztcf_model_inputs(),
            "torque": list(DECLARED_TORQUE),
            "horizon": HORIZON,
            "steps": STEPS,
            "intervention_step": step,
            "sample_every": ZTCF_SAMPLE_EVERY,
        },
        "expected": {
            "actual": _ztcf_samples(run.actual),
            "branch": _ztcf_samples(run.branch),
            "difference": {
                "q": _floats(run.difference.q),
                "qd": _floats(run.difference.qd),
                "clubhead_speed": float(run.difference.clubhead_speed),
            },
        },
    }


def _ztcf_cases() -> list[dict[str, Any]]:
    """Fixture replay plus one explorer case per pinned intervention step."""
    return [_ztcf_replay_case()] + [_ztcf_explore_case(step) for step in ZTCF_STEPS]


# --------------------------------------------------------------------------
# rotation-converter (ISSUE-4127)
# --------------------------------------------------------------------------


def _rotation_case(case_id: str, R_matrix: np.ndarray) -> dict[str, Any]:
    R = np.asarray(R_matrix, dtype=float)
    q = rotation_to_quaternion(R)
    axis, angle = rotation_to_axis_angle(R)
    yaw, pitch, roll = rotation_to_euler_zyx(R)
    cosine_pitch = float(np.hypot(R[0, 0], R[1, 0]))
    gimbal_lock = bool(cosine_pitch < GIMBAL_COSINE_TOLERANCE)
    exp_coord = axis * angle
    return {
        "id": case_id,
        "inputs": {
            "R": _floats(R.flatten()),
            "quaternion": _floats(q),
            "axisAngle": {"axis": _floats(axis), "angle": float(angle)},
            "eulerZYX": {"psi": float(yaw), "theta": float(pitch), "phi": float(roll)},
            "expCoord": _floats(exp_coord),
        },
        "expected": {
            "R": _floats(R.flatten()),
            "quaternion": _floats(q),
            "axisAngle": {"axis": _floats(axis), "angle": float(angle)},
            "eulerZYX": {
                "psi": float(yaw),
                "theta": float(pitch),
                "phi": float(roll),
                "gimbalLock": gimbal_lock,
            },
            "expCoord": _floats(exp_coord),
        },
    }


def _rotation_converter_cases() -> list[dict[str, Any]]:
    """Golden vectors for SO(3) rotation representation parity."""
    cases = []
    # 1. Identity
    cases.append(_rotation_case("identity", np.eye(3)))

    # 2. Cardinal 90-degree rotations
    axes = np.eye(3)
    cases.append(_rotation_case("x-90", axis_angle_to_rotation(axes[0], math.pi / 2)))
    cases.append(_rotation_case("y-90", axis_angle_to_rotation(axes[1], math.pi / 2)))
    cases.append(_rotation_case("z-90", axis_angle_to_rotation(axes[2], math.pi / 2)))

    # 3. Cardinal 180-degree rotations
    cases.append(_rotation_case("x-180", axis_angle_to_rotation(axes[0], math.pi)))
    cases.append(_rotation_case("y-180", axis_angle_to_rotation(axes[1], math.pi)))
    cases.append(_rotation_case("z-180", axis_angle_to_rotation(axes[2], math.pi)))

    # 4. Arbitrary rotations
    u_sym = np.array([1.0, 1.0, 1.0]) / math.sqrt(3)
    cases.append(
        _rotation_case("arb-symmetric-47deg", axis_angle_to_rotation(u_sym, 47.3 * math.pi / 180))
    )

    u_gen = np.array([1.0, 2.0, 3.0]) / math.sqrt(14)
    cases.append(_rotation_case("arb-general-1_23rad", axis_angle_to_rotation(u_gen, 1.234)))

    # 5. Gimbal lock cases (pitch = +pi/2 and -pi/2)
    cases.append(
        _rotation_case("gimbal-lock-positive", euler_zyx_to_rotation(0.5, math.pi / 2, 0.0))
    )
    cases.append(
        _rotation_case("gimbal-lock-negative", euler_zyx_to_rotation(-0.3, -math.pi / 2, 0.0))
    )

    return cases


WIDGETS: tuple[WidgetSpec, ...] = (
    WidgetSpec(
        widget="drift-control-sandbox",
        source_path="src/affine_control/double_pendulum_affine.py",
        source_function="simulate",
        build_cases=_sandbox_cases,
        dependency_paths=("src/affine_control/dynamics.py",),
    ),
    WidgetSpec(
        widget="ztcf-explorer",
        source_path="src/affine_control/ztcf_explorer.py",
        source_function="explore",
        build_cases=_ztcf_cases,
        dependency_paths=(
            "src/affine_control/golf_model.py",
            "src/affine_control/dynamics.py",
            "src/affine_control/ztcf_contract.py",
            "data/ztcf/planar_golf_forward_fixture_v2.json",
        ),
    ),
    WidgetSpec(
        widget="rotation-converter",
        source_path="src/tools/rotation_reference_examples.py",
        source_function="rotation_to_quaternion",
        build_cases=_rotation_converter_cases,
        dependency_paths=("articles/The_Geometry_of_Motion/Volume_0/code/quaternion_demo.py",),
    ),
)


# --------------------------------------------------------------------------
# Rendering and checking
# --------------------------------------------------------------------------


def fixture_path(spec: WidgetSpec, root: Path = REPO_ROOT) -> Path:
    """Committed location of ``spec``'s fixture."""
    return root / "tests" / "fixtures" / "widgets" / f"{spec.widget}.parity.json"


def fixture_document(spec: WidgetSpec, root: Path = REPO_ROOT) -> dict[str, Any]:
    """Return the fixture content for ``spec``, generated from current ``src/``."""

    def digest(path: str) -> str:
        """SHA-256 of one repository file."""
        return hashlib.sha256((root / path).read_bytes()).hexdigest()

    return {
        "schema": SCHEMA,
        "widget": spec.widget,
        "source": f"{spec.source_path}::{spec.source_function}",
        "source_sha256": digest(spec.source_path),
        "dependency_sha256": {path: digest(path) for path in spec.dependency_paths},
        "generator": GENERATOR,
        "tolerance": CLOSED_FORM,
        "cases": spec.build_cases(),
    }


def render_fixture(spec: WidgetSpec, root: Path = REPO_ROOT) -> str:
    """Return the fixture text for ``spec``: deterministic JSON, one trailing newline."""
    return json.dumps(fixture_document(spec, root), indent=2) + "\n"


def _close(committed: Any, fresh: Any, tolerance: dict[str, float]) -> bool:
    """Exact match, except that numbers may differ within ``tolerance``."""
    numbers = (int, float)
    if isinstance(fresh, float) or isinstance(committed, float):
        return (
            isinstance(committed, numbers)
            and isinstance(fresh, numbers)
            and math.isclose(committed, fresh, rel_tol=tolerance["rel"], abs_tol=tolerance["abs"])
        )
    if isinstance(fresh, dict):
        return (
            isinstance(committed, dict)
            and committed.keys() == fresh.keys()
            and all(_close(committed[key], fresh[key], tolerance) for key in fresh)
        )
    if isinstance(fresh, list):
        return (
            isinstance(committed, list)
            and len(committed) == len(fresh)
            and all(_close(c, f, tolerance) for c, f in zip(committed, fresh, strict=True))
        )
    return bool(committed == fresh)


def fixture_matches(committed: dict[str, Any], fresh: dict[str, Any]) -> bool:
    """True when ``committed`` equals ``fresh`` up to each case's numeric tolerance.

    Every field other than ``cases`` must match exactly, including the source
    digest. LAPACK builds differ in the last bits across platforms, so case
    numbers are compared within the case tolerance (default: the document's).
    """
    if committed.keys() != fresh.keys():
        return False
    if any(committed[key] != value for key, value in fresh.items() if key != "cases"):
        return False
    cases, expected = committed["cases"], fresh["cases"]
    if not isinstance(cases, list) or len(cases) != len(expected):
        return False
    return all(
        _close(case, want, want.get("tolerance", fresh["tolerance"]))
        for case, want in zip(cases, expected, strict=True)
    )


def stale_fixtures(root: Path = REPO_ROOT) -> list[str]:
    """Return the widget ids whose committed fixture is missing or stale."""
    stale = []
    for spec in WIDGETS:
        path = fixture_path(spec, root)
        if not path.is_file() or not fixture_matches(
            json.loads(path.read_text(encoding="utf-8")), json.loads(render_fixture(spec, root))
        ):
            stale.append(spec.widget)
    return stale


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if any fixture is stale")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if args.check:
        stale = stale_fixtures()
        if stale:
            logger.error("Stale widget parity fixtures (run %s): %s", GENERATOR, stale)
            return 1
        logger.info("Widget parity fixtures are current.")
        return 0
    for spec in WIDGETS:
        path = fixture_path(spec)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_fixture(spec), encoding="utf-8", newline="\n")
        logger.info("Wrote %s", path.relative_to(REPO_ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
