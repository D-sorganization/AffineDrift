"""Two-Schema Angular-Speed and Energy-Transfer Reporting Standard (#6102, Panel th_2bfb9bb4448c).

Schema A (angular speed) requires every reported peak to declare rate kind
(absolute vs. relative), quantity (vector, norm, or signed component), reference
frame, and filtering. Schema B (energy transfer) requires a declared system
boundary, interface work, segment energy changes, and external work closing a
ledger within tolerance. Angular-speed peak ordering alone never establishes
energy transfer: it carries no force, displacement, or inertia information.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import asdict, dataclass
from typing import Any, Literal

RateKind = Literal["absolute", "relative"]
Quantity = Literal["vector", "norm", "signed_component"]
EnergyMethod = Literal["interface_power_integration", "segment_energy_balance", "joint_work"]

_RATE_KINDS = ("absolute", "relative")
_QUANTITIES = ("vector", "norm", "signed_component")
_ENERGY_METHODS = ("interface_power_integration", "segment_energy_balance", "joint_work")

ANGULAR_SPEED_FIELDS = (
    "segment",
    "rate_kind",
    "quantity",
    "frame",
    "axis",
    "peak_value_rad_s",
    "peak_time_s",
    "filtering",
)
ENERGY_TRANSFER_FIELDS = (
    "source_segment",
    "target_segment",
    "system_boundary",
    "interface_work_j",
    "source_energy_change_j",
    "target_energy_change_j",
    "external_work_on_source_j",
    "external_work_on_target_j",
    "method",
    "closure_tolerance_j",
)


def _nonempty(name: str, value: str) -> str:
    """Return ``value`` stripped, or raise ``ValueError`` if it is not a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _finite(name: str, value: object) -> float:
    """Return ``value`` as a float, or raise ``ValueError`` if non-real or non-finite."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} must be a finite real number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


@dataclass(frozen=True)
class AngularSpeedReport:
    """One angular-speed peak declaration (Schema A). Units are rad/s and s."""

    segment: str
    rate_kind: RateKind
    quantity: Quantity
    frame: str
    peak_value_rad_s: float
    peak_time_s: float
    filtering: str
    axis: str | None = None

    def __post_init__(self) -> None:
        """Validate and normalize the text and numeric fields of the declaration."""
        object.__setattr__(self, "segment", _nonempty("segment", self.segment))
        object.__setattr__(self, "frame", _nonempty("frame", self.frame))
        object.__setattr__(self, "filtering", _nonempty("filtering", self.filtering))
        if self.rate_kind not in _RATE_KINDS:
            raise ValueError(f"rate_kind must be one of {_RATE_KINDS}, got {self.rate_kind!r}")
        if self.quantity not in _QUANTITIES:
            raise ValueError(f"quantity must be one of {_QUANTITIES}, got {self.quantity!r}")
        _finite("peak_value_rad_s", self.peak_value_rad_s)
        _finite("peak_time_s", self.peak_time_s)
        if self.quantity == "signed_component":
            object.__setattr__(
                self, "axis", _nonempty("axis (required for signed_component)", self.axis or "")
            )
        else:
            if self.quantity in ("vector", "norm") and self.peak_value_rad_s < 0:
                raise ValueError(f"peak_value_rad_s must be >= 0 for quantity={self.quantity!r}")
            if self.axis is not None:
                raise ValueError("axis is only permitted for quantity='signed_component'")

    def to_record(self) -> dict[str, Any]:
        """Return the declaration as a plain dict keyed by field name."""
        return asdict(self)


@dataclass(frozen=True)
class EnergyTransferReport:
    """One energy-transfer ledger declaration (Schema B), in joules."""

    source_segment: str
    target_segment: str
    system_boundary: str
    interface_work_j: float
    source_energy_change_j: float
    target_energy_change_j: float
    external_work_on_source_j: float
    external_work_on_target_j: float
    method: EnergyMethod
    closure_tolerance_j: float = 1e-6

    def __post_init__(self) -> None:
        """Validate distinct segments, finite energies and a non-peak-derived method."""
        src = _nonempty("source_segment", self.source_segment)
        tgt = _nonempty("target_segment", self.target_segment)
        if src == tgt:
            raise ValueError("source_segment and target_segment must be distinct")
        object.__setattr__(self, "source_segment", src)
        object.__setattr__(self, "target_segment", tgt)
        object.__setattr__(
            self, "system_boundary", _nonempty("system_boundary", self.system_boundary)
        )
        if "peak" in str(self.method):
            raise ValueError("method must not be derived from angular-speed peak ordering")
        if self.method not in _ENERGY_METHODS:
            raise ValueError(f"method must be one of {_ENERGY_METHODS}, got {self.method!r}")
        for name in (
            "interface_work_j",
            "source_energy_change_j",
            "target_energy_change_j",
            "external_work_on_source_j",
            "external_work_on_target_j",
            "closure_tolerance_j",
        ):
            _finite(name, getattr(self, name))
        if self.closure_tolerance_j < 0:
            raise ValueError("closure_tolerance_j must be >= 0")
        if self.interface_work_j <= self.closure_tolerance_j:
            raise ValueError(
                "interface_work_j must exceed closure_tolerance_j for a "
                "source -> target transfer claim (positive work done by the "
                f"source on the target), got {self.interface_work_j:.6g} J"
            )
        residual = self.closure_residual_j
        if abs(residual) > self.closure_tolerance_j:
            raise ValueError(
                f"energy ledger closure residual {residual:.6g} J exceeds "
                f"closure_tolerance_j {self.closure_tolerance_j:.6g} J"
            )
        source_residual = self.source_closure_residual_j
        if abs(source_residual) > self.closure_tolerance_j:
            raise ValueError(
                f"source energy ledger closure residual {source_residual:.6g} J exceeds "
                f"closure_tolerance_j {self.closure_tolerance_j:.6g} J"
            )

    @property
    def closure_residual_j(self) -> float:
        """Target change minus (interface work in plus external work on target)."""
        return self.target_energy_change_j - (
            self.interface_work_j + self.external_work_on_target_j
        )

    @property
    def source_closure_residual_j(self) -> float:
        """Source change plus interface work out minus external work on source."""
        return self.source_energy_change_j + self.interface_work_j - self.external_work_on_source_j

    def to_record(self) -> dict[str, Any]:
        """Return the declaration as a plain dict keyed by field name."""
        return asdict(self)


def absolute_norm_bounds(proximal_norm: float, relative_norm: float) -> tuple[float, float]:
    """Bound the absolute norm from proximal and relative norms (triangle inequality).

    Preconditions: both norms are finite and >= 0. Relative norms never sum
    directly to an absolute norm; only these bounds are warranted.
    """
    _finite("proximal_norm", proximal_norm)
    _finite("relative_norm", relative_norm)
    if proximal_norm < 0 or relative_norm < 0:
        raise ValueError("proximal_norm and relative_norm must be >= 0")
    return (abs(proximal_norm - relative_norm), proximal_norm + relative_norm)


def assess_energy_transfer_claim(*, evidence: str, target_segment: str) -> bool:
    """Gate an energy-transfer claim on admissible evidence.

    Angular-speed peak ordering is inadmissible as sole evidence. Returns True
    for admissible mechanical evidence (interface power, energy balance, joint work).
    """
    _nonempty("target_segment", target_segment)
    if "peak" in evidence:
        raise ValueError(
            "angular-speed peak ordering alone cannot establish energy transfer; "
            "report interface power/work or a closed segment energy ledger"
        )
    if evidence not in _ENERGY_METHODS:
        raise ValueError(f"evidence must be one of {_ENERGY_METHODS}, got {evidence!r}")
    return True


def validate_record(schema: str, record: dict[str, Any]) -> dict[str, Any]:
    """Validate a plain-dict record against Schema A or B; return the normalised record."""
    if schema == "angular_speed":
        data = _exact_fields(schema, record, ANGULAR_SPEED_FIELDS, optional={"axis"})
        return AngularSpeedReport(**data).to_record()
    if schema == "energy_transfer":
        obj = EnergyTransferReport(**_exact_fields(schema, record, ENERGY_TRANSFER_FIELDS))
        return obj.to_record()
    raise ValueError(f"unknown schema {schema!r}; expected 'angular_speed' or 'energy_transfer'")


def _exact_fields(
    schema: str, record: dict[str, Any], fields: tuple[str, ...], optional: set[str] | None = None
) -> dict[str, Any]:
    """Return ``record`` limited to ``fields``, rejecting missing required or extra keys."""
    allowed = set(fields)
    optional = optional or set()
    missing = [f for f in fields if f not in record and f not in optional]
    if missing:
        raise ValueError(f"{schema} record missing required field(s): {', '.join(missing)}")
    extra = [k for k in record if k not in allowed]
    if extra:
        raise ValueError(f"{schema} record has unexpected field(s): {', '.join(extra)}")
    return {f: record[f] for f in fields if f in record}
