"""Stage-1 preregistration contract and Stage-2 ancestry gate for issue #6401.

The Directional Torque Authority track publishes theory first and withholds every
empirical verdict until the UpstreamDrift swing atlas lands, so its thresholds and
its publication gate are declared as machine-readable, digest-pinned data.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Final, Literal, NoReturn

from src.affine_control.reachability_protocol import reject_forbidden_protocol_phrases
from src.affine_control.research_readiness.errors import ResearchReadinessError
from src.affine_control.research_readiness.files import checked_file, digest, load_json

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORD_PATH = REPO_ROOT / "data/research_protocols/directional_torque_authority/stage1.json"
_STAGE1_SCHEMA = "affinedrift.directional-torque-authority-stage1/v1"
_THRESHOLDS_SCHEMA = "affinedrift.directional-torque-authority-thresholds/v1"
_FROZEN_STAGE = 1
_NULL_MODEL = "geometric-moment-arm"
_OPEN_UPPER_BOUND = 1_000_000_000_000.0
_LOWEST_GAIN = -1.0
_MISSING_PIN = "Stage 2 requires at least one digest-pinned thresholds artifact"

DeadZoneVerdict = Literal["useless", "inconclusive", "informative", "unavailable"]
AncestorPredicate = Callable[[str, str], bool]
DigestPredicate = Callable[[str, str], bool]
_UNAVAILABLE: Final[DeadZoneVerdict] = "unavailable"
_USELESS: Final[DeadZoneVerdict] = "useless"
_INCONCLUSIVE: Final[DeadZoneVerdict] = "inconclusive"
_INFORMATIVE: Final[DeadZoneVerdict] = "informative"
_MEASURED: Final[str] = "measured"

_STATUSES: tuple[str, ...] = (_UNAVAILABLE, "synthetic-dry-run", _MEASURED)
_STATES: tuple[str, ...] = ("concept", "evidence-reviewed", "simulation-ready", "preregistered")
_GROUPINGS: tuple[str, ...] = ("swing", "session", "participant")
_EXCLUSIONS: tuple[str, ...] = ("contact-switch", "missing-impact")
_RECORD_FIELDS = tuple(
    "schema_version protocol_id title stage track_issue state empirical_status "
    "stage2_publication_allowed protocol_revision null_model pinned_artifacts "
    "real_swing_ud_commits unavailable_boundaries".split()
)
_THRESHOLD_FIELDS = tuple(
    "schema_version protocol_id held_out_swing_split pulse_tolerances "
    "exclusions dead_zone".split()
)
_HEX40 = re.compile(r"\A[0-9a-f]{40}\Z")
_HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")
_PULSE_SYMBOL = re.compile(r"\AS_[a-z0-9]{1,8}\Z")


class DirectionalTorqueProtocolError(ValueError):
    """Raised when a Stage-1 preregistration record violates its own contract."""


class Stage2NotClearedError(DirectionalTorqueProtocolError):
    """Raised when Stage-2 publication is requested without a cleared ancestry gate."""


def is_revision(value: object) -> bool:
    """Return whether a value is a full lowercase 40-hex commit revision."""
    return isinstance(value, str) and _HEX40.fullmatch(value) is not None


def is_sha256(value: object) -> bool:
    """Return whether a value is a full lowercase 64-hex SHA-256 digest."""
    return isinstance(value, str) and _HEX64.fullmatch(value) is not None


def _fail(label: str, rule: str) -> NoReturn:
    """Reject one declared field with its contract label and the violated rule."""
    raise DirectionalTorqueProtocolError(f"{label} {rule}")


def _require_text(value: object, label: str) -> str:
    """Reject a declared field that is not authority-bounded prose."""
    if not isinstance(value, str):
        _fail(label, "must be declared as nonempty text")
    try:
        reject_forbidden_protocol_phrases(value)
    except ValueError as exc:
        raise DirectionalTorqueProtocolError(f"{label} exceeds the authority boundary") from exc
    if not value.strip():
        _fail(label, "must be declared as nonempty text")
    return value


def _require_bool(value: object, label: str) -> bool:
    """Reject a truth value smuggled in as a number or a string."""
    if not isinstance(value, bool):
        _fail(label, "must be a boolean")
    return value


def _require_count(value: object, label: str) -> int:
    """Reject booleans, floats and nonpositive values at a count field."""
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(label, "must be an integer")
    if value < 1:
        _fail(label, "must be a positive integer")
    return value


def _require_band(value: object, label: str, low: float, high: float) -> float:
    """Reject a nonfinite magnitude outside the declared open band."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        _fail(label, "must be a finite number")
    number = float(value)
    if not low < number < high:
        _fail(label, "must lie strictly inside the declared band")
    return number


def _require_revision(value: object, label: str) -> str:
    """Reject a revision that is not a full lowercase 40-hex commit."""
    if not isinstance(value, str) or not is_revision(value):
        _fail(label, "must be a 40-hex commit revision")
    return value


def _require_sha256(value: object, label: str) -> str:
    """Reject a digest that is not a full lowercase 64-hex SHA-256."""
    if not isinstance(value, str) or not is_sha256(value):
        _fail(label, "must be a 64-hex digest")
    return value


def _require_dead_zone(useless_below: object, inconclusive_below: object) -> tuple[float, float]:
    """Reject dead-zone bands that are nonfinite, out of range or out of order."""
    useless = _require_band(useless_below, "dead zone useless_below", 0.0, 1.0)
    inconclusive = _require_band(inconclusive_below, "dead zone inconclusive_below", 0.0, 1.0)
    if useless >= inconclusive:
        _fail("dead zone", "bands must be ordered and disjoint")
    return useless, inconclusive


def _require_keys(document: object, fields: tuple[str, ...], label: str) -> dict[str, object]:
    """Reject unknown or missing fields so the contract cannot drift silently."""
    if not isinstance(document, dict):
        _fail(label, "must be an object")
    declared, present = set(fields), set(document)
    if declared - present:
        _fail(label, f"is missing {sorted(declared - present)[0]}")
    if present - declared:
        _fail(label, f"has an undeclared field {sorted(present - declared)[0]}")
    return dict(document)


def _require_member(value: object, allowed: tuple[str, ...], label: str) -> str:
    """Reject a vocabulary term outside the preregistered enumeration."""
    if not isinstance(value, str) or value not in allowed:
        _fail(label, f"is not one of {'/'.join(allowed)}")
    return value


def _require_list(value: object, label: str) -> tuple[object, ...]:
    """Reject a scalar or mapping where a preregistered list was declared."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        _fail(label, "must be a list")
    return tuple(value)


@dataclass(frozen=True)
class DigestPin:
    """A repository-relative artifact pinned by SHA-256."""

    path: str
    sha256: str


@dataclass(frozen=True)
class PulseTolerance:
    """One pre-declared tolerance band on a signed torque-pulse estimate."""

    symbol: str
    unit: str
    absolute: float
    relative: float


@dataclass(frozen=True)
class NullModelDeclaration:
    """The frozen geometric moment-arm null and its pre-declared null policy."""

    kind: str
    declaration: str
    null_result_policy: str


@dataclass(frozen=True)
class Stage1Protocol:
    """The frozen Directional Torque Authority Stage-1 preregistration record."""

    protocol_id: str
    title: str
    stage: int
    track_issue: int
    state: str
    empirical_status: str
    stage2_publication_allowed: bool
    protocol_revision: str
    null_model: NullModelDeclaration
    fraction: float
    grouping: str
    seed: int
    minimum_swings: int
    pulse_tolerances: tuple[PulseTolerance, ...]
    exclusions: tuple[str, ...]
    useless_below: float
    inconclusive_below: float
    pinned_artifacts: tuple[DigestPin, ...]
    real_swing_ud_commits: tuple[str, ...]
    unavailable_boundaries: tuple[str, ...]


def _parse_pulse(raw: object) -> PulseTolerance:
    """Validate one declared pulse tolerance band."""
    fields = _require_keys(
        raw, ("symbol", "quantity", "unit", "absolute", "relative"), "pulse tolerance"
    )
    symbol = _require_text(fields["symbol"], "pulse tolerance symbol")
    if not _PULSE_SYMBOL.fullmatch(symbol):
        _fail(f"pulse tolerance {symbol}", "must be written like S_j")
    _require_text(fields["quantity"], f"pulse tolerance {symbol} quantity")
    return PulseTolerance(
        symbol=symbol,
        unit=_require_text(fields["unit"], f"pulse tolerance {symbol} unit"),
        absolute=_require_band(
            fields["absolute"], f"pulse tolerance {symbol} absolute", 0.0, _OPEN_UPPER_BOUND
        ),
        relative=_require_band(
            fields["relative"], f"pulse tolerance {symbol} relative", 0.0, _OPEN_UPPER_BOUND
        ),
    )


def _parse_pin(raw: object) -> DigestPin:
    """Validate one declared path-plus-SHA-256 artifact pin."""
    fields = _require_keys(raw, ("path", "sha256"), "digest pin")
    return DigestPin(
        path=_require_text(fields["path"], "digest pin path"),
        sha256=_require_sha256(fields["sha256"], "digest pin sha256"),
    )


def parse_stage1(record: Mapping[str, object], thresholds: Mapping[str, object]) -> Stage1Protocol:
    """Build the Stage-1 contract from its two preregistration documents."""
    doc = _require_keys(record, _RECORD_FIELDS, "Stage-1 record")
    band = _require_keys(thresholds, _THRESHOLD_FIELDS, "Stage-1 thresholds")
    _require_member(doc["schema_version"], (_STAGE1_SCHEMA,), "record schema_version")
    _require_member(band["schema_version"], (_THRESHOLDS_SCHEMA,), "thresholds schema_version")
    protocol_id = _require_text(doc["protocol_id"], "protocol_id")
    if protocol_id != _require_text(band["protocol_id"], "thresholds protocol_id"):
        _fail("protocol_id", "differs between record and thresholds")
    null = _require_keys(
        doc["null_model"], ("kind", "declaration", "null_result_policy"), "null model"
    )
    _require_member(null["kind"], (_NULL_MODEL,), "null model kind")
    split = _require_keys(
        band["held_out_swing_split"],
        ("fraction", "grouping", "seed", "minimum_swings"),
        "held_out split",
    )
    dead = _require_keys(
        band["dead_zone"], ("metric", "useless_below", "inconclusive_below"), "dead zone"
    )
    stage = _require_count(doc["stage"], "stage")
    if stage != _FROZEN_STAGE:
        _fail("stage", f"must be the frozen stage {_FROZEN_STAGE} integer")
    pulses = tuple(
        _parse_pulse(item) for item in _require_list(band["pulse_tolerances"], "pulse_tolerances")
    )
    exclusions = tuple(
        _require_member(item, _EXCLUSIONS, "exclusion rule")
        for item in _require_list(band["exclusions"], "exclusions")
    )
    useless, inconclusive = _require_dead_zone(dead["useless_below"], dead["inconclusive_below"])
    _require_text(dead["metric"], "dead zone metric")
    return Stage1Protocol(
        protocol_id=protocol_id,
        title=_require_text(doc["title"], "title"),
        stage=stage,
        track_issue=_require_count(doc["track_issue"], "track_issue"),
        state=_require_member(doc["state"], _STATES, "state"),
        empirical_status=_require_member(doc["empirical_status"], _STATUSES, "empirical_status"),
        stage2_publication_allowed=_require_bool(
            doc["stage2_publication_allowed"], "stage2_publication_allowed"
        ),
        protocol_revision=_require_revision(doc["protocol_revision"], "protocol_revision"),
        null_model=NullModelDeclaration(
            kind=str(null["kind"]),
            declaration=_require_text(null["declaration"], "null model declaration"),
            null_result_policy=_require_text(
                null["null_result_policy"], "null model null_result_policy"
            ),
        ),
        fraction=_require_band(split["fraction"], "held_out fraction", 0.0, 1.0),
        grouping=_require_member(split["grouping"], _GROUPINGS, "held_out grouping"),
        seed=_require_count(split["seed"], "held_out seed"),
        minimum_swings=_require_count(split["minimum_swings"], "held_out minimum_swings"),
        pulse_tolerances=pulses,
        exclusions=exclusions,
        useless_below=useless,
        inconclusive_below=inconclusive,
        pinned_artifacts=tuple(
            _parse_pin(item) for item in _require_list(doc["pinned_artifacts"], "pinned_artifacts")
        ),
        real_swing_ud_commits=tuple(
            _require_revision(item, "real_swing_ud_commits entry")
            for item in _require_list(doc["real_swing_ud_commits"], "real_swing_ud_commits")
        ),
        unavailable_boundaries=tuple(
            _require_text(item, "unavailable_boundaries entry")
            for item in _require_list(doc["unavailable_boundaries"], "unavailable_boundaries")
        ),
    )


def load_stage1(record_path: Path = RECORD_PATH, root: Path = REPO_ROOT) -> Stage1Protocol:
    """Load, parse and byte-verify the Stage-1 preregistration record."""
    record = load_json(record_path)
    if not isinstance(record, dict):
        _fail("Stage-1 record", "must be an object")
    pins = _require_list(record.get("pinned_artifacts"), "pinned_artifacts")
    if not pins:
        raise DirectionalTorqueProtocolError(_MISSING_PIN)
    path = str(_require_keys(pins[0], ("path", "sha256"), "digest pin")["path"])
    thresholds = load_json(checked_file(root, path, "thresholds document"))
    protocol = parse_stage1(record, thresholds)
    findings = _pin_findings(protocol, root)
    if findings:
        raise DirectionalTorqueProtocolError("; ".join(findings))
    return protocol


def _pin_findings(protocol: Stage1Protocol, root: Path) -> list[str]:
    """Return one finding per pinned artifact whose bytes no longer match."""
    findings: list[str] = []
    for pin in protocol.pinned_artifacts:
        try:
            path = checked_file(root, pin.path, "pinned Stage-1 artifact")
        except ResearchReadinessError as exc:
            findings.append(str(exc))
            continue
        if digest(path) != pin.sha256:
            findings.append(f"Stage-1 artifact digest mismatch: {pin.path}")
    return findings


def _require_gate_inputs(
    protocol: Stage1Protocol, is_ancestor: object, records_digest: object
) -> None:
    """Reject malformed predicates or identifiers before any gate question is asked.

    ``Stage1Protocol`` can be built without ``parse_stage1``, so its identifiers are
    checked again here rather than trusted.
    """
    for name, predicate in (("is_ancestor", is_ancestor), ("records_digest", records_digest)):
        if not callable(predicate):
            _fail(name, "must be callable")
    _require_revision(protocol.protocol_revision, "protocol_revision")
    for pin in protocol.pinned_artifacts:
        _require_sha256(pin.sha256, "digest pin sha256")
    for commit in protocol.real_swing_ud_commits:
        _require_revision(commit, "real_swing_ud_commits entry")


def stage2_blockers(
    protocol: Stage1Protocol,
    is_ancestor: AncestorPredicate,
    root: Path = REPO_ROOT,
    *,
    records_digest: DigestPredicate,
) -> tuple[str, ...]:
    """List every reason Stage-2 publication is not yet cleared.

    ``records_digest(revision, sha256)`` says whether an UpstreamDrift revision already
    records a pinned digest. Without it, ancestry to a revision older than the thresholds
    would clear swings that ran before anything was preregistered. Only a literal ``True``
    from either predicate clears its gate.
    """
    _require_gate_inputs(protocol, is_ancestor, records_digest)
    blockers = _pin_findings(protocol, root)
    if not protocol.pinned_artifacts:
        blockers.append(_MISSING_PIN)
    blockers.extend(
        f"protocol_revision {protocol.protocol_revision} does not record the pinned "
        f"digest of {pin.path}, so ancestry to it proves no preregistration"
        for pin in protocol.pinned_artifacts
        if records_digest(protocol.protocol_revision, pin.sha256) is not True
    )
    if protocol.empirical_status != _MEASURED:
        blockers.append(
            f"empirical status is {protocol.empirical_status}; real-swing evidence is unavailable"
        )
    if not protocol.real_swing_ud_commits:
        blockers.append("no real-swing UpstreamDrift revision is registered")
    for commit in protocol.real_swing_ud_commits:
        if is_ancestor(protocol.protocol_revision, commit) is not True:
            blockers.append(
                f"protocol_revision {protocol.protocol_revision} is not an ancestor "
                f"of real-swing revision {commit}"
            )
    return tuple(blockers)


def require_stage2_clearance(
    protocol: Stage1Protocol,
    is_ancestor: AncestorPredicate,
    root: Path = REPO_ROOT,
    *,
    records_digest: DigestPredicate,
) -> None:
    """Fail closed unless every Stage-2 gate, including git ancestry, is satisfied."""
    blockers = stage2_blockers(protocol, is_ancestor, root, records_digest=records_digest)
    if blockers:
        raise Stage2NotClearedError("; ".join(blockers))


def dead_zone_verdict(protocol: Stage1Protocol, relative_gain: float) -> DeadZoneVerdict:
    """Adjudicate a measured gain against the pre-declared dead zone.

    The gain is ``|dyn| / |null| - 1``, so it spans [-1, inf). An effect smaller than the
    null has a negative gain and is adjudicated ``useless``, the machine-readable null
    verdict. The gain and the bands are checked in every status, measured or not.
    """
    if (
        # NumPy 1 names its boolean scalar "bool_"; NumPy 2 names it "bool".
        type(relative_gain).__name__ in {"bool", "bool_"}
        or not isinstance(relative_gain, (int, float))
        or not isfinite(relative_gain)
        or relative_gain < _LOWEST_GAIN
    ):
        _fail("relative gain", "must be a finite number no smaller than -1")
    useless_below, inconclusive_below = _require_dead_zone(
        protocol.useless_below, protocol.inconclusive_below
    )
    if protocol.empirical_status != _MEASURED:
        return _UNAVAILABLE
    if relative_gain < useless_below:
        return _USELESS
    if relative_gain < inconclusive_below:
        return _INCONCLUSIVE
    return _INFORMATIVE
