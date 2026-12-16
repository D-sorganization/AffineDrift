"""Machine-checked contract for the dated Option A preregistration amendment (#5550 Slice 2).

The amendment ``docs/development/option-a-preregistration-amendment-2026-11-09.md``
freezes three A-4 inputs (task coordinate, drift term, lead time), a rad-space
scope clause and a single-fixture claim boundary. This module checks that the
document still states them, in order, and that the Option A implementation
computes each frozen input as defined. It adds no analysis and no new claim.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from math import isfinite, pi
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from src.affine_control.option_a_comparison import (
    LINK_LENGTHS,
    _lead_time,
    _ltv_steps,
    _planar_tip_xy,
)
from src.affine_control.option_a_trace import INPUT_DIM, STATE_DIM, OptionATrace

Array = NDArray[np.float64]
LeadTimeFn = Callable[[float | None, float | None], float | None]
DriftFn = Callable[[Array, Array, Array, Array], tuple[Array, ...]]
TaskCoordinateFn = Callable[[Array], Array]

AMENDMENT_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "development"
    / "option-a-preregistration-amendment-2026-11-09.md"
)


def _require_finite_real(value: object, name: str) -> None:
    """Raise ``ValueError`` naming ``name`` unless ``value`` is a finite non-bool real."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number, not {value!r}")
    if not isfinite(value):
        raise ValueError(f"{name} must be finite, not {value!r}")


def _require_int(value: object, name: str) -> None:
    """Raise ``ValueError`` naming ``name`` unless ``value`` is a non-bool ``int``."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int, not {value!r}")


@dataclass(frozen=True)
class AmendmentContract:
    """Every number and phrase the contract checks; nothing is hard-coded in the checks."""

    amendment_path: Path = AMENDMENT_PATH
    clauses: tuple[str, ...] = (
        "**Task Coordinate:**",
        "**Drift Term:**",
        "**Lead Time:**",
        "**Scientific Scope:**",
    )
    required_phrases: tuple[str, ...] = (
        "one fixture, one task, and one",
        "Assessment Board sign-off remains required",
        "no metre-space guarantee is claimed",
        "`STATE_DIM=4`",
    )
    expected_state_dim: int = 4
    probe_flag_s: float = 1.0
    probe_failure_s: float = 2.5
    probe_steps: int = 6
    probe_seed: int = 5550
    residual_atol: float = 1e-12
    reach_atol_m: float = 1e-12
    link_lengths_m: tuple[float, ...] = field(default=LINK_LENGTHS)

    def __post_init__(self) -> None:
        """Reject settings under which a check could not discriminate.

        Every real setting must be a finite ``int``/``float`` and every integer
        setting an ``int``; ``bool`` is refused although it subclasses ``int``,
        because ``True``/``False`` are never a meaningful tolerance, time or count.
        """
        if not self.clauses:
            raise ValueError("clauses must name at least one frozen clause")
        for name in ("residual_atol", "reach_atol_m", "probe_flag_s", "probe_failure_s"):
            _require_finite_real(getattr(self, name), name)
        for name in ("expected_state_dim", "probe_steps", "probe_seed"):
            _require_int(getattr(self, name), name)
        for length in self.link_lengths_m:
            _require_finite_real(length, "link_lengths_m")
        if self.residual_atol < 0.0 or self.reach_atol_m < 0.0:
            raise ValueError("residual_atol and reach_atol_m must be non-negative")
        if not 0.0 <= self.probe_flag_s < self.probe_failure_s:
            raise ValueError("probe times need 0 <= probe_flag_s < probe_failure_s")
        if self.probe_steps < 2 or self.expected_state_dim < 1:
            raise ValueError("probe_steps must be >= 2 and expected_state_dim >= 1")
        if len(self.link_lengths_m) != 2 or min(self.link_lengths_m) <= 0.0:
            raise ValueError("link_lengths_m must be two positive lengths")


DEFAULT_AMENDMENT_CONTRACT = AmendmentContract()


@dataclass(frozen=True)
class AmendmentContractReport:
    """Names of the checks run and every violation found (empty when the contract holds)."""

    checked: tuple[str, ...]
    violations: tuple[str, ...]


class AmendmentContractError(ValueError):
    """Raised when the amendment or the implementation departs from the frozen inputs."""

    def __init__(self, violations: tuple[str, ...]) -> None:
        """Keep the violations for callers and list them all in the message."""
        self.violations = violations
        super().__init__("Option A amendment contract violated:\n- " + "\n- ".join(violations))


def check_document(
    text: str, contract: AmendmentContract = DEFAULT_AMENDMENT_CONTRACT
) -> tuple[str, ...]:
    """Return violations where the amendment no longer states its frozen clauses and scope."""
    if not isinstance(text, str):
        raise TypeError("amendment text must be a str")
    violations = [f"missing frozen clause {c}" for c in contract.clauses if c not in text]
    found = [text.index(c) for c in contract.clauses if c in text]
    if len(found) == len(contract.clauses) and found != sorted(found):
        violations.append("frozen clauses are out of order: " + ", ".join(contract.clauses))
    violations += [
        f"missing claim-boundary or scope phrase {p!r}"
        for p in contract.required_phrases
        if p not in text
    ]
    if STATE_DIM != contract.expected_state_dim:
        violations.append(
            f"trace STATE_DIM={STATE_DIM} is not the amended {contract.expected_state_dim}"
        )
    return tuple(violations)


def check_task_coordinate(
    fk: TaskCoordinateFn = _planar_tip_xy, contract: AmendmentContract = DEFAULT_AMENDMENT_CONTRACT
) -> tuple[str, ...]:
    """Return violations unless the task coordinate is the FK distal-tip position in metres."""
    reach = float(sum(contract.link_lengths_m))
    probes = ((np.zeros(2), (0.0, reach)), (np.array([pi / 2.0, 0.0]), (reach, 0.0)))
    for angles, expected in probes:
        tip = np.asarray(fk(angles), dtype=np.float64)
        if tip.shape != (2,) or not np.allclose(tip, expected, atol=contract.reach_atol_m):
            return (
                f"task coordinate at q={angles.tolist()} is {tip.tolist()}, "
                f"not the FK distal-tip {expected} in metres",
            )
    return ()


def _implementation_drift(x: Array, u: Array, a: Array, b: Array) -> tuple[Array, ...]:
    """Run the comparison's own LTV builder on a single synthetic trial with onset 0."""
    trace = OptionATrace(
        x=x[None], u=u[None], a=a[None], b=b[None], outcome_label=("probe",),
        baseline_flag_time_s=np.array([np.nan]), control_effort=np.array([0.0]),
        perturbation_metadata=({"onset_fraction": 0.0},), timestep_s=1.0,
        torque_limit_nm=1.0, recovery_threshold_rad=1.0, tracking_error_baseline_rad=1.0,
        payload_sha256="probe",
    )  # fmt: skip
    return tuple(step.drift for step in _ltv_steps(trace, 0, 0))


def check_drift_term(
    drift_fn: DriftFn = _implementation_drift,
    contract: AmendmentContract = DEFAULT_AMENDMENT_CONTRACT,
) -> tuple[str, ...]:
    """Return violations unless d_k equals the measured residual x_{k+1} - (A_k x_k + B_k u_k)."""
    rng = np.random.default_rng(contract.probe_seed)
    n, dim, m = contract.probe_steps, contract.expected_state_dim, INPUT_DIM
    x, u = rng.normal(size=(n, dim)), rng.normal(size=(n, m))
    a, b = rng.normal(size=(n, dim, dim)), rng.normal(size=(n, dim, m))
    expected = [x[k + 1] - (a[k] @ x[k] + b[k] @ u[k]) for k in range(n - 1)]
    got = drift_fn(x, u, a, b)
    if len(got) != len(expected) or not all(
        np.allclose(g, e, atol=contract.residual_atol) for g, e in zip(got, expected, strict=True)
    ):
        return ("drift term is not the measured one-step residual x_{k+1} - (A_k x_k + B_k u_k)",)
    return ()


def check_lead_time(
    lead_time: LeadTimeFn = _lead_time, contract: AmendmentContract = DEFAULT_AMENDMENT_CONTRACT
) -> tuple[str, ...]:
    """Return violations unless lead time is t_failure - t_flag with the amended sign and gaps."""
    early, late = contract.probe_flag_s, contract.probe_failure_s
    violations: list[str] = []
    if lead_time(early, late) != late - early:
        violations.append("lead time must be t_failure - t_flag, positive when the flag precedes")
    if lead_time(late, early) != early - late:
        violations.append("lead time must be negative when the flag follows failure")
    if lead_time(early, early) != 0.0:
        violations.append("lead time must be zero when flag and failure coincide")
    if any(lead_time(f, t) is not None for f, t in ((None, late), (early, None), (None, None))):
        violations.append("lead time must be unavailable (None) when either event is absent")
    return tuple(violations)


def require_amendment_contract(
    contract: AmendmentContract = DEFAULT_AMENDMENT_CONTRACT,
) -> AmendmentContractReport:
    """Run every check; raise AmendmentContractError listing all violations if any fail.

    Postcondition: the returned report has no violations.
    """
    text = contract.amendment_path.read_text(encoding="utf-8")
    checks = {
        "document": check_document(text, contract),
        "task_coordinate": check_task_coordinate(contract=contract),
        "drift_term": check_drift_term(contract=contract),
        "lead_time": check_lead_time(contract=contract),
    }
    violations = tuple(item for found in checks.values() for item in found)
    if violations:
        raise AmendmentContractError(violations)
    return AmendmentContractReport(checked=tuple(checks), violations=())
