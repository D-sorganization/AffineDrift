"""Deterministic float64 2-DOF flexible-shaft counterfactual kernel for #5911.

Planar hub/shaft/club chain in the canonical ``z_up_rh`` frame (+X forward,
+Z up). Emits the ztcf/1, zvcf/2, zvbl/1 and zvcp/1 operators plus the energy
ledger verified by :mod:`src.affine_control.rollout_ledger_conservation`.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Final, Literal, cast

import numpy as np
from numpy.typing import NDArray

from src.affine_control.shaft_flex_plant import (
    _DOF,
    STANDARD_GRAVITY_M_S2,
    Float64Array,
    PlanarShaftFlexPlant,
    _coriolis_vectors,
    _gravity_potentials,
    _gravity_vectors,
    _mass_matrices,
    _mass_matrix,
    _tip_jacobians,
    _tip_jdot_v,
    _tip_positions,
)

ControlLaw = Callable[[float, Float64Array, Float64Array], Float64Array]
ContactConvention = Literal["frozen_reaction", "resolved_contact"]

CONTACT_HOLD: Final[str] = "zero_order"
CONTACT_FORCE_FIELD: Final[str] = "contact_force_N"
CONTACT_EVENT_WORK_FIELD: Final[str] = "contact_event_work_J"
_CONTACT_CONVENTIONS: Final[tuple[str, str]] = ("frozen_reaction", "resolved_contact")
_TOL: Final[float] = 1e-12
_EVENT_ENERGY_TOL_J: Final[float] = 1e-12


def _finite_vector(name: str, value: object) -> Float64Array:
    """Return *value* as a finite float64 2-vector (DbC precondition)."""
    array = np.asarray(value, dtype=np.float64)
    if array.shape != (_DOF,):
        raise ValueError(f"{name} must have shape ({_DOF},)")
    if not bool(np.all(np.isfinite(array))):
        raise ValueError(f"{name} must be finite")
    return array


def _preload_angle(plant: PlanarShaftFlexPlant, initial_preload_J: float) -> float:
    """Return ``theta_preload`` from ``E_p = k * theta_preload^2 / 2``."""
    if not math.isfinite(initial_preload_J) or initial_preload_J < 0.0:
        raise ValueError("initial_preload_J must be finite and non-negative")
    return math.sqrt(2.0 * initial_preload_J / plant.k_shaft_Nm_per_rad)


def _shaft_bias(
    plant: PlanarShaftFlexPlant, theta_shaft: float, theta_preload: float
) -> Float64Array:
    """Return ``k(q) - p``: the elastic restoring minus preload on the shaft."""
    stiffness = plant.k_shaft_Nm_per_rad
    return np.array([0.0, stiffness * (float(theta_shaft) - theta_preload)], dtype=np.float64)


def _damping_vector(plant: PlanarShaftFlexPlant, v: Float64Array) -> Float64Array:
    """Return ``D v``: shaft damping only, so the hub joint stays undamped."""
    return np.array([0.0, plant.d_shaft_Nm_s_per_rad * float(v[1])], dtype=np.float64)


def _free_acceleration(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    theta_preload: float,
) -> Float64Array:
    """Return ``M(q)^-1 * (u - Cv - g - (k - p) - Dv)`` without contact reaction."""
    forcing = (
        u
        - _coriolis_vectors(plant, np.atleast_2d(q), np.atleast_2d(v))[0]
        - _gravity_vectors(plant, np.atleast_2d(q))[0]
        - _shaft_bias(plant, q[1], theta_preload)
        - _damping_vector(plant, v)
    )
    return np.linalg.solve(_mass_matrix(plant, q), forcing)


def normal_compliances(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return the per-row tip normal compliance ``J(q) M(q)^-1 J(q)^T``.

    This is the inverse effective mass of the wall constraint at each sampled
    configuration; the bundle verifier rebuilds each recorded impulse event as
    ``0.5 * (force_N * interval_s)^2 * compliance`` joules.
    """
    jacobian = _tip_jacobians(plant, q)
    mass_inverse_jacobian = _solve_rows(_mass_matrices(plant, q), jacobian)
    return cast("Float64Array", np.einsum("ni,ni->n", jacobian, mass_inverse_jacobian))


def _contact_multiplier(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    theta_preload: float,
    wall_x: float,
) -> float:
    """Solve the unilateral multiplier ``lambda >= 0`` for ``x_tip(q) <= wall_x``.

    Only the acceleration level ``J qddot + Jdot v = 0`` is enforced here; the
    position and velocity levels are restored by :func:`_contact_event`, whose
    velocity kill is recorded in the impulse ledger, so the held reaction stays
    workless at the recorded samples.
    """
    gap = float(_tip_positions(plant, np.atleast_2d(q))[0]) - wall_x
    if gap < -_TOL:
        return 0.0
    jacobian = _tip_jacobians(plant, np.atleast_2d(q))[0]
    mass_inverse_jacobian = np.linalg.solve(_mass_matrix(plant, q), jacobian)
    denominator = float(jacobian @ mass_inverse_jacobian)
    if denominator <= _TOL:
        return 0.0
    numerator = float(jacobian @ _free_acceleration(plant, q, v, u, theta_preload))
    return max((numerator + _tip_jdot_v(plant, q, v)) / denominator, 0.0)


def _mechanical_energy(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    theta_preload: float,
) -> float:
    """Return the scalar mechanical energy (kinetic + gravitational + elastic)."""
    mass = _mass_matrix(plant, q)
    return (
        0.5 * float(v @ mass @ v)
        + float(_gravity_potentials(plant, np.atleast_2d(q))[0])
        + 0.5 * plant.k_shaft_Nm_per_rad * (float(q[1]) - theta_preload) ** 2
    )


def _contact_event(
    plant: PlanarShaftFlexPlant,
    state: Float64Array,
    wall_x: float,
    theta_preload: float,
    interval_s: float,
) -> tuple[Float64Array, float, float]:
    """Restore ``x_tip <= wall_x`` and record the discrete capture impulse.

    Applies the same mass-consistent position/velocity projection as before
    (only incoming normal velocity is killed) and returns the corrected state
    plus, when the projection was a kill whose removal dominates any
    position-snap exchange, the energy-equivalent mean normal force over
    ``interval_s`` and the mechanical energy removed. A position-only
    correction, or a sub-tolerance exchange, applies the projection and
    records no impulse: sustained pressing is governed by the stage
    multiplier, whose held reaction is workless at the recorded samples. The
    recorded force uses the wall compliance at the corrected configuration,
    which is exactly what the bundle verifier rebuilds; any ledger whose
    unrecorded exchange breaks the 1e-9 J closure is rejected by the verifier
    rather than by the kernel.
    """
    q, v = state[:_DOF], state[_DOF:]
    gap = float(_tip_positions(plant, np.atleast_2d(q))[0]) - wall_x
    if gap <= 0.0:
        return state, 0.0, 0.0
    jacobian = _tip_jacobians(plant, np.atleast_2d(q))[0]
    mass_inverse_jacobian = np.linalg.solve(_mass_matrix(plant, q), jacobian)
    denominator = float(jacobian @ mass_inverse_jacobian)
    if denominator <= _TOL:
        return state, 0.0, 0.0
    corrected_q = q - mass_inverse_jacobian * (gap / denominator)
    normal_velocity = float(jacobian @ v)
    if normal_velocity <= 0.0:
        return np.concatenate((corrected_q, v)), 0.0, 0.0
    before_J = _mechanical_energy(plant, q, v, theta_preload)
    corrected_v = v - mass_inverse_jacobian * (normal_velocity / denominator)
    removal_J = before_J - _mechanical_energy(plant, corrected_q, corrected_v, theta_preload)
    state = np.concatenate((corrected_q, corrected_v))
    if removal_J <= _EVENT_ENERGY_TOL_J:
        return state, 0.0, 0.0
    compliance = normal_compliances(plant, np.atleast_2d(corrected_q))[0]
    force_N = float(np.sqrt(2.0 * removal_J / compliance)) / interval_s
    return state, force_N, removal_J


def replay_contact_step(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    initial_preload_J: float,
    wall_x: float,
    step_s: float,
) -> tuple[Float64Array, Float64Array, float, float]:
    """Re-run one ``resolved_contact`` step from a recorded state.

    Returns the next ``q`` and ``v``, the mechanical energy (J) of that state and
    the energy removed by its capture event (0.0 when no event is recorded).
    """
    theta_preload = _preload_angle(plant, initial_preload_J)
    advanced = _rk4_step(
        plant,
        0.0,
        step_s,
        np.concatenate((q, v)),
        u,
        theta_preload,
        wall_x,
        "resolved_contact",
        None,
    )
    state, _, removal_J = _contact_event(plant, advanced, wall_x, theta_preload, step_s)
    next_q, next_v = state[:_DOF], state[_DOF:]
    energy_J = _mechanical_energy(plant, next_q, next_v, theta_preload)
    return next_q, next_v, energy_J, removal_J


def recorded_energy(
    plant: PlanarShaftFlexPlant, q: Float64Array, v: Float64Array, initial_preload_J: float
) -> float:
    """Return the mechanical energy (J) of one recorded state."""
    return _mechanical_energy(plant, q, v, _preload_angle(plant, initial_preload_J))


def tip_position(plant: PlanarShaftFlexPlant, q: Float64Array) -> float:
    """Return the club-tip X coordinate for one configuration."""
    return float(_tip_positions(plant, np.atleast_2d(q))[0])


def frozen_reaction_N(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    initial_preload_J: float,
) -> float:
    """Return the wall multiplier ``frozen_reaction`` holds from the switch state on."""
    theta_preload = _preload_angle(plant, initial_preload_J)
    return _contact_multiplier(plant, q, v, u, theta_preload, tip_position(plant, q))


def tip_normal_velocities(
    plant: PlanarShaftFlexPlant, q: Float64Array, v: Float64Array
) -> Float64Array:
    """Return the per-row club-tip X velocity ``J(q) v``."""
    return cast("Float64Array", np.einsum("ni,ni->n", _tip_jacobians(plant, q), v))


def held_reaction_ledger(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u_switch: Float64Array,
    initial_preload_J: float,
) -> tuple[Float64Array, Float64Array]:
    """Return the power and exact interval work of a ``frozen_reaction`` hold.

    Row 0 of ``q`` and ``v`` is the switch sample, whose state and input set the
    multiplier ``lambda`` held over all later rows. The per-row power is
    ``-lambda * J v`` (W); because ``lambda`` is constant, the work over each
    interval is exactly ``-lambda * delta x_tip`` (J).
    """
    multiplier = frozen_reaction_N(plant, q[0], v[0], u_switch, initial_preload_J)
    tip_x = _tip_positions(plant, q)
    power = cast("Float64Array", -multiplier * tip_normal_velocities(plant, q, v))
    work = cast("Float64Array", -multiplier * np.diff(tip_x))
    return power, work


def _reaction(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    theta_preload: float,
    wall_x: float | None,
    convention: ContactConvention,
    frozen: float | None,
) -> tuple[Float64Array, float]:
    """Return the generalized wall reaction and its multiplier for one state."""
    if wall_x is None:
        return np.zeros(_DOF, dtype=np.float64), 0.0
    if convention == "resolved_contact":
        multiplier = _contact_multiplier(plant, q, v, u, theta_preload, wall_x)
    else:
        multiplier = 0.0 if frozen is None else frozen
    return -_tip_jacobians(plant, np.atleast_2d(q))[0] * multiplier, float(multiplier)


def _stage_derivative(
    plant: PlanarShaftFlexPlant,
    state: Float64Array,
    control: Float64Array,
    theta_preload: float,
    wall_x: float | None,
    convention: ContactConvention,
    frozen: float | None,
) -> Float64Array:
    """Return ``[v, qddot]`` for one RK4 stage including the contact reaction."""
    q, v = state[:_DOF], state[_DOF:]
    reaction, _ = _reaction(plant, q, v, control, theta_preload, wall_x, convention, frozen)
    acceleration = _free_acceleration(plant, q, v, control, theta_preload)
    acceleration += np.linalg.solve(_mass_matrix(plant, q), reaction)
    return np.concatenate((v, acceleration))


def _rk4_step(
    plant: PlanarShaftFlexPlant,
    time: float,
    step: float,
    state: Float64Array,
    control: Float64Array,
    theta_preload: float,
    wall_x: float | None,
    convention: ContactConvention,
    frozen: float | None,
) -> Float64Array:
    """Advance one classical RK4 step with a zero-order-held control."""

    def derivative(stage_time: float, stage_state: Float64Array) -> Float64Array:
        """Return the held-control RK4 stage derivative ``[v, qddot]``."""
        return _stage_derivative(
            plant, stage_state, control, theta_preload, wall_x, convention, frozen
        )

    k1 = derivative(time, state)
    k2 = derivative(time + 0.5 * step, state + 0.5 * step * k1)
    k3 = derivative(time + 0.5 * step, state + 0.5 * step * k2)
    k4 = derivative(time + step, state + step * k3)
    return state + (step / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)


def _integrate_states(
    plant: PlanarShaftFlexPlant,
    q0: Float64Array,
    v0: Float64Array,
    tau_fn: ControlLaw,
    start: float,
    stop: float,
    dt: float,
    theta_preload: float,
    switch_time_s: float,
    contact_convention: ContactConvention,
) -> tuple[
    Float64Array,
    Float64Array,
    Float64Array,
    Float64Array,
    Float64Array,
    NDArray[np.bool_],
    Float64Array,
    Float64Array,
]:
    """Run the fixed-step RK4 loop and return the sampled state channels.

    ``active`` is the per-sample constrained branch: true only under
    ``resolved_contact`` where the wall exists and the solved multiplier is
    strictly positive. Operators evaluated there use the constrained branch.
    ``frozen_reaction`` samples are never active because the held multiplier is
    independent of the control; their reaction is carried by the free split.

    Under ``resolved_contact`` the stage multiplier governs sustained pressing
    (workless at the recorded samples) and each end-of-step projection records
    its velocity kill as ``contact_force_N`` (energy-equivalent mean normal
    force) and ``contact_event_work_J`` (mechanical energy removed); both are
    identically zero for ``frozen_reaction``.
    """
    steps = max(int(round((stop - start) / dt)), 1)
    step = (stop - start) / steps
    times = start + step * np.arange(steps + 1, dtype=np.float64)
    q = np.empty((steps + 1, _DOF), dtype=np.float64)
    v, u = np.empty_like(q), np.empty_like(q)
    multipliers = np.zeros(steps + 1, dtype=np.float64)
    active = np.zeros(steps + 1, dtype=np.bool_)
    forces = np.zeros(steps + 1, dtype=np.float64)
    event_work = np.zeros(steps + 1, dtype=np.float64)
    q[0], v[0] = q0, v0
    wall_x: float | None = None
    frozen: float | None = None
    resolved = contact_convention == "resolved_contact"
    for index in range(steps):
        time = float(times[index])
        control = _finite_vector("tau_fn output", np.asarray(tau_fn(time, q[index], v[index])))
        u[index] = control
        if wall_x is None and time >= switch_time_s - _TOL:
            wall_x = float(_tip_positions(plant, np.atleast_2d(q[index]))[0])
        if wall_x is not None and not resolved and frozen is None:
            frozen = _contact_multiplier(plant, q[index], v[index], control, theta_preload, wall_x)
        state = np.concatenate((q[index], v[index]))
        advanced = _rk4_step(
            plant, time, step, state, control, theta_preload, wall_x, contact_convention, frozen
        )
        if wall_x is not None and resolved:
            advanced, forces[index + 1], event_work[index + 1] = _contact_event(
                plant, advanced, wall_x, theta_preload, step
            )
        q[index + 1], v[index + 1] = advanced[:_DOF], advanced[_DOF:]
        _, multipliers[index] = _reaction(
            plant, q[index], v[index], control, theta_preload, wall_x, contact_convention, frozen
        )
        active[index] = (
            contact_convention == "resolved_contact"
            and wall_x is not None
            and multipliers[index] > _TOL
        )
    u[-1], multipliers[-1] = u[-2], multipliers[-2]
    active[-1] = active[-2]
    return times, q, v, u, multipliers, active, forces, event_work


def _solve_rows(mass: Float64Array, rhs: Float64Array) -> Float64Array:
    """Solve the batched system ``mass[i] x[i] = rhs[i]`` for row vectors."""
    return np.linalg.solve(mass, rhs[..., None])[..., 0]


def _project_bias(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    mass: Float64Array,
    bias: Float64Array,
    active: NDArray[np.bool_],
) -> Float64Array:
    """Project *bias* rows onto the wall-constraint null space ``H = M^-1 P_c``.

    Precondition: ``active`` is a per-sample boolean mask aligned with ``q``.
    Rows outside the active contact branch are returned untouched, so a wall
    that appears mid-rollout never retroactively projects earlier samples.
    """
    projected = np.array(bias, dtype=np.float64, copy=True)
    if not bool(np.any(active)):
        return projected
    jacobian = _tip_jacobians(plant, q[active])
    mass_inverse_jacobian = _solve_rows(mass[active], jacobian)
    denominator = np.einsum("ni,ni->n", jacobian, mass_inverse_jacobian)
    engaged = denominator > _TOL
    scale = np.zeros(int(np.count_nonzero(active)), dtype=np.float64)
    scale[engaged] = (
        np.einsum("ni,ni->n", jacobian[engaged], bias[active][engaged]) / denominator[engaged]
    )
    projected[active] = bias[active] - mass_inverse_jacobian * scale[:, None]
    return projected


def _sample_bundle(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    multipliers: Float64Array,
    active: NDArray[np.bool_],
    theta_preload: float,
    contact_convention: ContactConvention,
) -> dict[str, Float64Array]:
    """Return every instantaneous operator, energy and power channel.

    Precondition: ``active`` is a per-sample boolean mask, true only where the
    wall constraint is engaged under ``resolved_contact``. A sample with a
    positive multiplier outside ``active`` is a ``frozen_reaction`` sample,
    whose held reaction does not depend on the control.

    Postcondition (Decision 4, ADR-0062): on every active sample ``zvcf`` is the
    constrained control acceleration ``H u``, ``zvbl`` is the constrained
    baseline ``H (-g - k + p)`` and ``ztcf`` is the branch drift ``a(q, v, 0)``
    including the constraint-curvature term. On frozen samples ``zvcf`` stays
    ``M^-1 u`` while ``ztcf`` carries ``M^-1(f0 - J^T lambda_frozen)`` and
    ``zvbl`` carries ``M^-1(-g - k + p - J^T lambda_frozen)``: the held force is
    control- and velocity-independent, so it stays in ``a(q, 0, 0)``. On
    samples with no reaction the three are the free operators. ``zvcp`` is always
    ``zvbl + zvcf`` and the assembled ``a_total`` closes against
    ``ztcf + zvcf``.
    """
    if contact_convention != "resolved_contact" and bool(np.any(active)):
        raise ValueError("active contact samples require contact_convention='resolved_contact'")
    mass = _mass_matrices(plant, q)
    gravity_force = _gravity_vectors(plant, q)
    bias = np.column_stack((np.zeros(len(q)), plant.k_shaft_Nm_per_rad * (q[:, 1] - theta_preload)))
    damping = np.column_stack((np.zeros(len(q)), plant.d_shaft_Nm_s_per_rad * v[:, 1]))
    reaction_rows = multipliers > _TOL
    reaction = np.zeros_like(q)
    if bool(np.any(reaction_rows)):
        reaction[reaction_rows] = (
            -_tip_jacobians(plant, q[reaction_rows]) * multipliers[reaction_rows, None]
        )
    forcing = -_coriolis_vectors(plant, q, v) - gravity_force - bias - damping
    free = _solve_rows(mass, forcing)
    control = _solve_rows(mass, u)
    baseline = _solve_rows(mass, -gravity_force - bias)
    zvcf = _project_bias(plant, q, mass, control, active)
    zvbl = _project_bias(plant, q, mass, baseline, active)
    ztcf = np.array(free, dtype=np.float64, copy=True)
    if bool(np.any(active)):
        jacobian = _tip_jacobians(plant, q[active])
        mass_inverse_jacobian = _solve_rows(mass[active], jacobian)
        denominator = np.einsum("ni,ni->n", jacobian, mass_inverse_jacobian)
        engaged = denominator > _TOL
        zero_control = np.array(multipliers[active], dtype=np.float64, copy=True)
        zero_control[engaged] -= (
            np.einsum("ni,ni->n", jacobian[engaged], control[active][engaged])
            / denominator[engaged]
        )
        ztcf[active] = free[active] - mass_inverse_jacobian * zero_control[:, None]
    frozen_rows = reaction_rows & ~active
    if bool(np.any(frozen_rows)):
        frozen_jacobian = _tip_jacobians(plant, q[frozen_rows])
        frozen_mass_inverse_jacobian = _solve_rows(mass[frozen_rows], frozen_jacobian)
        held_reaction = frozen_mass_inverse_jacobian * multipliers[frozen_rows, None]
        ztcf[frozen_rows] = free[frozen_rows] - held_reaction
        zvbl[frozen_rows] = zvbl[frozen_rows] - held_reaction
    return {
        "ztcf": ztcf,
        "zvcf": zvcf,
        "zvbl": zvbl,
        "zvcp": zvbl + zvcf,
        "a_total": _solve_rows(mass, forcing + u + reaction),
        "a_zv_full": zvbl + zvcf,
        "a_grav": _solve_rows(mass, -gravity_force),
        "kinetic": 0.5 * np.einsum("ni,nij,nj->n", v, mass, v),
        "gravity": _gravity_potentials(plant, q),
        "elastic": 0.5 * plant.k_shaft_Nm_per_rad * (q[:, 1] - theta_preload) ** 2,
        "p_joint": np.einsum("ni,ni->n", u, v),
        "p_diss": plant.d_shaft_Nm_s_per_rad * v[:, 1] ** 2,
        "p_ext": np.einsum("ni,ni->n", reaction, v),
    }


def _cumulative_trapezoid(times: Float64Array, values: Float64Array) -> Float64Array:
    """Return the cumulative trapezoidal integral of *values* over *times*."""
    increments = 0.5 * np.diff(times) * (values[1:] + values[:-1])
    return np.concatenate((np.zeros(1, dtype=np.float64), np.cumsum(increments)))


def _assemble_outputs(
    plant: PlanarShaftFlexPlant,
    times: Float64Array,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    multipliers: Float64Array,
    active: NDArray[np.bool_],
    forces: Float64Array,
    event_work: Float64Array,
    theta_preload: float,
    contact_convention: ContactConvention,
) -> dict[str, object]:
    """Assemble the trajectory, energy ledger and v2 bundle channels."""
    channels = _sample_bundle(
        plant, q, v, u, multipliers, active, theta_preload, contact_convention
    )
    mechanical = channels["kinetic"] + channels["gravity"] + channels["elastic"]
    power = channels["p_joint"] - channels["p_diss"] + channels["p_ext"]
    components = {name: channels[name].tolist() for name in ("ztcf", "zvcf", "zvbl", "zvcp")}
    gravity_mode = {0.0: "zero_g", STANDARD_GRAVITY_M_S2: "one_g"}.get(
        plant.g_scalar_m_s2, "custom_g"
    )
    joint, dissipative = channels["p_joint"].tolist(), channels["p_diss"].tolist()
    ledger = {
        "gravity_mode": gravity_mode,
        "g_scalar_m_s2": plant.g_scalar_m_s2,
        "ledger_components": components,
        "kinetic_J": channels["kinetic"].tolist(),
        "gravity_potential_J": channels["gravity"].tolist(),
        "shaft_elastic_J": channels["elastic"].tolist(),
        "joint_work_J": _cumulative_trapezoid(times, channels["p_joint"]).tolist(),
        "shaft_damping_loss_J": _cumulative_trapezoid(times, channels["p_diss"]).tolist(),
        "external_work_J": _cumulative_trapezoid(times, channels["p_ext"]).tolist(),
        "energy_closure_residual_J": (
            mechanical - mechanical[0] - _cumulative_trapezoid(times, power)
        ).tolist(),
    }
    trajectory = {
        "time_s": times.tolist(),
        "theta_hub_rad": q[:, 0].tolist(),
        "theta_shaft_rad": q[:, 1].tolist(),
        "omega_hub_rad_s": v[:, 0].tolist(),
        "omega_shaft_rad_s": v[:, 1].tolist(),
        "k_shaft_Nm_per_rad": plant.k_shaft_Nm_per_rad,
        "theta_preload_rad": theta_preload,
        "d_shaft_Nm_s_per_rad": plant.d_shaft_Nm_s_per_rad,
        "drift_angle_rad": (q[:, 1] - theta_preload).tolist(),
        "drift_strain_energy_J": channels["elastic"].tolist(),
    }
    initial = np.concatenate((q[0], v[0])).tolist()
    return {
        "shaft_flex_trajectory": trajectory,
        "rollout_ledger": ledger,
        "t": times.tolist(),
        "q": q.tolist(),
        "v": v.tolist(),
        "a_total": channels["a_total"].tolist(),
        "a_zv_full": channels["a_zv_full"].tolist(),
        "ledger_components": components,
        "E_mech": mechanical.tolist(),
        "E_dot": power.tolist(),
        "P_joint": joint,
        "P_diss": dissipative,
        "P_ext": channels["p_ext"].tolist(),
        "u_ref": u.tolist(),
        "u_rollout": u.tolist(),
        "x_ref_0": initial,
        "x_rollout_0": list(initial),
        CONTACT_FORCE_FIELD: forces.tolist(),
        CONTACT_EVENT_WORK_FIELD: event_work.tolist(),
        "lossless": bool(
            not np.any(u)
            and plant.d_shaft_Nm_s_per_rad == 0.0
            and not np.any(channels["p_ext"])
            and not np.any(forces)
        ),
    }


def wall_free_operators(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    initial_preload_J: float,
) -> dict[str, Float64Array]:
    """Return the acceleration channels [rad/s^2] of samples that carry no wall reaction.

    ``q`` [rad], ``v`` [rad/s] and ``u`` [N m] hold one sample per row. Keys are the bundle
    names ``ztcf``, ``zvcf``, ``zvbl``, ``zvcp``, ``a_total`` and ``a_zv_full``, plus ``a_grav``.
    Raises ``ValueError`` on rows that are not the plant's coordinates or a bad preload.
    """
    if not (q.ndim == 2 and q.shape[1] == _DOF and q.shape == v.shape == u.shape):
        raise ValueError(f"q, v and u must share the plant's (samples, {_DOF}) shape")
    free = np.zeros(len(q), dtype=np.float64)
    theta_preload = _preload_angle(plant, initial_preload_J)
    channels = _sample_bundle(plant, q, v, u, free, free > 0.0, theta_preload, "resolved_contact")
    names = ("ztcf", "zvcf", "zvbl", "zvcp", "a_total", "a_zv_full", "a_grav")
    return {name: channels[name] for name in names}


def compute_instantaneous_operators(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    initial_preload_J: float,
) -> dict[str, Float64Array]:
    """Return the ztcf/1, zvcf/2, zvbl/1 and zvcp/1 operators at one state.

    Returns ``ztcf_1``, ``zvcf_2``, ``zvbl_1``, ``zvcp_1``, ``a_grav`` (gravity-only
    acceleration) and ``qddot_total`` (= ztcf/1 + zvcf/2). ``zvcp_1`` is the
    control-preserved zero-velocity evaluation ``zvbl_1 + zvcf_2`` (ADR-0062).
    Raises ``ValueError`` on a malformed vector or an invalid preload.
    """
    channels = wall_free_operators(
        plant,
        np.atleast_2d(_finite_vector("q", q)),
        np.atleast_2d(_finite_vector("v", v)),
        np.atleast_2d(_finite_vector("u", u)),
        initial_preload_J,
    )
    return {
        "ztcf_1": channels["ztcf"][0],
        "zvcf_2": channels["zvcf"][0],
        "zvbl_1": channels["zvbl"][0],
        "zvcp_1": channels["zvcp"][0],
        "a_grav": channels["a_grav"][0],
        "qddot_total": channels["a_total"][0],
    }


def integrate_counterfactual_rollout(
    plant: PlanarShaftFlexPlant,
    q0: Float64Array,
    v0: Float64Array,
    tau_fn: ControlLaw,
    t_span: tuple[float, float],
    dt: float,
    initial_preload_J: float,
    switch_time_s: float,
    contact_convention: ContactConvention,
) -> dict[str, object]:
    """Integrate one RK4 counterfactual rollout into bundle-shaped channels.

    Contact is the unilateral wall ``x_tip(q) <= x_tip(q(switch))``, fixed at the
    first sample at or after ``switch_time_s``. ``resolved_contact`` solves the
    multiplier each stage and restores the wall at the sample end; every
    recorded velocity kill returns as ``contact_force_N`` (energy-equivalent
    mean force) and ``contact_event_work_J`` (energy removed).
    ``frozen_reaction`` holds the switch-time multiplier, so the constraint
    drifts and both channels are zero. Returns ``shaft_flex_trajectory``,
    ``rollout_ledger`` and the v2
    bundle channels (``t``, ``q``, ``v``, ``a_total``, ``a_zv_full``,
    ``ledger_components``, ``E_mech``, ``E_dot``, ``P_joint``, ``P_diss``,
    ``P_ext``, ``u_ref``, ``u_rollout``, ``x_ref_0``, ``x_rollout_0``,
    ``contact_force_N``, ``contact_event_work_J``, ``lossless``). Raises
    ``ValueError`` when a precondition on the state, time grid, preload, switch
    time or contact convention is violated.
    """
    start, stop = float(t_span[0]), float(t_span[1])
    if not (math.isfinite(start) and math.isfinite(stop) and stop > start):
        raise ValueError("t_span must be finite and strictly increasing")
    if not (math.isfinite(dt) and dt > 0.0):
        raise ValueError("dt must be finite and strictly positive")
    if contact_convention not in _CONTACT_CONVENTIONS:
        raise ValueError(f"contact_convention must be one of {_CONTACT_CONVENTIONS}")
    if not (math.isfinite(switch_time_s) and start <= switch_time_s <= stop):
        raise ValueError("switch_time_s must lie inside t_span")
    theta_preload = _preload_angle(plant, initial_preload_J)
    states = _integrate_states(
        plant,
        _finite_vector("q0", q0),
        _finite_vector("v0", v0),
        tau_fn,
        start,
        stop,
        dt,
        theta_preload,
        switch_time_s,
        contact_convention,
    )
    return _assemble_outputs(plant, *states, theta_preload, contact_convention)


__all__ = [
    "CONTACT_EVENT_WORK_FIELD",
    "CONTACT_FORCE_FIELD",
    "CONTACT_HOLD",
    "STANDARD_GRAVITY_M_S2",
    "ContactConvention",
    "PlanarShaftFlexPlant",
    "compute_instantaneous_operators",
    "frozen_reaction_N",
    "held_reaction_ledger",
    "integrate_counterfactual_rollout",
    "normal_compliances",
    "recorded_energy",
    "replay_contact_step",
    "tip_normal_velocities",
    "tip_position",
    "wall_free_operators",
]
