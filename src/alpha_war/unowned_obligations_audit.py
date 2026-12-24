"""DbC verifier for the five unowned #5371 -> #5395 obligation gaps (pure, offline).

Precondition (Design by Contract): caller-supplied ``diff_changed_lines``,
``changed_paths`` and ``publication_gate_locked`` must be *measured* by the
caller from ``git diff`` and the layout, not merely asserted; this module
validates their shape and policy consistency but does not read the repo.
It is a state audit: an all-``v0_hold`` payload is accepted, so acceptance
does not by itself prove any obligation was rehomed. A destination in
``LOCKED_GATE_IDS`` (e.g. 5403) is intended: locked means its publication
gate must stay locked, not that it is excluded as a destination.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

EXPECTED_GAP_ORIGINS: Mapping[str, int] = {
    "steelman_check": 5365,
    "lay_reader_check": 5369,
    "fig_11_replot": 5368,
    "figure_5_1_mixed_evidence": 5368,
    "owner_clearance_items": 5366,
}
VALID_5395_DESTINATIONS = frozenset({5396, 5397, 5400, 5403})
VALID_V0_HOLD_ORIGINS = frozenset({5365, 5366, 5368, 5369})
LOCKED_GATE_IDS = frozenset({5327, 5403, 5977})
FORBIDDEN_EXACT_PATHS = frozenset(
    {
        "src/alpha_war/quarto_unpublished.py",
        "tests/runtime/test_alpha_war_quarto_unpublished_5370.py",
        "changes/5370-add-alpha-war-quarto-unpublished-render.md",
        "src/tools/alpha_war_closure_matrix.py",
        "_quarto.yml",
    }
)
MAX_DIFF_CHANGED_LINES = 399
HELD_DIR_COMPONENTS = ("research", "alpha-war")
CLR_ID_PATTERN = re.compile(r"^CLR-[0-9]{2}$")
_ISSUE_REF_5371 = r"(?:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#5371"
# Superset of scripts/check_closes_link.py _CLOSING_RE: also bare ``fix``,
# which GitHub auto-closes on. Guard must never fail open on a closing form.
REFS_5371_PATTERN = re.compile(r"\brefs?\s*:?\s*" + _ISSUE_REF_5371 + r"\b", re.I)
CLOSES_5371_PATTERN = re.compile(
    r"\b(?:closes?|closed|fix(?:es|ed)?|resolves?|resolved)\s*:?\s*" + _ISSUE_REF_5371 + r"\b",
    re.I,
)
FORBIDDEN_COMPONENT_TUPLES = frozenset(
    tuple(part.lower() for part in p.replace("\\", "/").split("/")) for p in FORBIDDEN_EXACT_PATHS
)


class UnownedObligationsContractError(ValueError):
    """Base error for every unowned-obligations contract violation."""


def _make_error(name: str, doc: str) -> type[UnownedObligationsContractError]:
    """Create a named contract-error subclass with the given docstring."""
    return type(name, (UnownedObligationsContractError,), {"__doc__": doc})


NumericContractError = _make_error("NumericContractError", "Numeric hygiene failed.")
GapRegistryError = _make_error("GapRegistryError", "Gap registry bijection failed.")
UnauthorizedDispositionError = _make_error("UnauthorizedDispositionError", "Bad disposition.")
InvalidDestinationChildError = _make_error("InvalidDestinationChildError", "Bad destination.")
ClearanceCountError = _make_error("ClearanceCountError", "Bad clearance count.")
HoldOrOverlapError = _make_error("HoldOrOverlapError", "Gate unlocked or overlap.")


@dataclass(frozen=True)
class GapAssignment:
    """One validated gap routing."""

    gap_key: str
    origin_issue: int
    disposition: Literal["rehomed_5395", "v0_hold"]
    destination_issue: int
    clearance_item_count: int
    clearance_ids: tuple[str, ...]
    owner_signoff_required: bool
    hold_rationale: str


@dataclass(frozen=True)
class UnownedObligationsReport:
    """Validated verdict; counts derive from assignments.

    ``publication_gate_locked`` echoes the validated caller claim (see the
    module precondition); ``ok``/``epic_5371_closeable`` are constants on
    the only non-raising path and carry policy, not measured state.
    """

    ok: bool
    epic_v0: int
    epic_v1: int
    assignments: tuple[GapAssignment, ...]
    rehomed_count: int
    v0_hold_count: int
    owner_clearance_count: int
    publication_gate_locked: bool
    epic_5371_closeable: bool


def _strict_int(value: object, field: str) -> int:
    """Return value only when it is a strict int (bool excluded)."""
    if type(value) is not int:
        raise NumericContractError(f"{field} must be a strict int, got {type(value).__name__}")
    return value


def _finite_float(value: object, field: str) -> float:
    """Return value as float only when finite, non-bool, and not -0.0."""
    if type(value) is bool or not isinstance(value, (int, float)):
        raise NumericContractError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number) or (number == 0.0 and math.copysign(1.0, number) < 0.0):
        raise NumericContractError(f"{field} must be finite and not -0.0")
    return number


def _check_gate_and_paths(payload: Mapping[str, object]) -> None:
    """Validate the locked publication gate and held-path quarantine."""
    if payload.get("publication_gate_locked") is not True:
        raise HoldOrOverlapError("publication_gate_locked must be strictly True")
    locked = payload.get("locked_gate_ids")
    if not isinstance(locked, (list, tuple)) or any(type(v) is not int for v in locked):
        raise HoldOrOverlapError("locked_gate_ids must be a sequence of strict ints")
    if frozenset(locked) != LOCKED_GATE_IDS or len(locked) != len(LOCKED_GATE_IDS):
        raise HoldOrOverlapError("locked_gate_ids must equal {5327, 5403, 5977}")
    paths = payload.get("changed_paths")
    if not isinstance(paths, (list, tuple)) or len(paths) == 0:
        raise HoldOrOverlapError("changed_paths must be a non-empty sequence")
    for path in paths:
        if not isinstance(path, str) or not path.strip():
            raise HoldOrOverlapError("changed_paths entries must be non-empty strings")
        raw_parts = path.strip().replace("\\", "/").split("/")
        if ".." in raw_parts:
            raise HoldOrOverlapError(f"changed path overlaps a held slice: {path}")
        parts = tuple(p.casefold() for p in raw_parts if p not in ("", "."))
        pairs = tuple(zip(parts, parts[1:], strict=False))
        forbidden = (
            parts in FORBIDDEN_COMPONENT_TUPLES
            or HELD_DIR_COMPONENTS in pairs
            or parts == HELD_DIR_COMPONENTS
            or "_quarto.yml" in parts
            or any("sidekick" in part for part in parts)
        )
        if forbidden:
            raise HoldOrOverlapError(f"changed path overlaps a held slice: {path}")


def _validate_clearance(key: str, raw: Mapping[str, object]) -> tuple[int, tuple[str, ...], bool]:
    """Validate clearance count, ids, and signoff for one gap."""
    count = _strict_int(raw.get("clearance_item_count"), "clearance_item_count")
    raw_ids = raw.get("clearance_ids")
    if isinstance(raw_ids, str) or not isinstance(raw_ids, (list, tuple)):
        raise ClearanceCountError(f"{key} clearance_ids must be a sequence of strings")
    ids = tuple(raw_ids)
    if any(not isinstance(item, str) for item in ids):
        raise ClearanceCountError(f"{key} clearance_ids must be strings")
    signoff = raw.get("owner_signoff_required")
    if key == "owner_clearance_items":
        if count != 4 or len(ids) != 4 or len(set(ids)) != 4:
            raise ClearanceCountError("owner clearance must have exactly 4 distinct items")
        if any(CLR_ID_PATTERN.match(item) is None for item in ids):
            raise ClearanceCountError("clearance_ids must match ^CLR-[0-9]{2}$")
        if signoff is not True:
            raise ClearanceCountError("owner_signoff_required must be True for clearance_items")
    elif count != 0 or ids != () or signoff is not False:
        raise ClearanceCountError(f"{key} must carry no clearance items")
    return count, ids, bool(signoff)


def _route_gap(key: str, raw: Mapping[str, object], origin: int) -> GapAssignment:
    """Validate disposition routing and clearance for one gap."""
    raw_disposition = raw.get("disposition")
    if raw_disposition not in ("rehomed_5395", "v0_hold"):
        raise UnauthorizedDispositionError(f"unauthorized disposition: {raw_disposition!r}")
    disposition: Literal["rehomed_5395", "v0_hold"] = (
        "rehomed_5395" if raw_disposition == "rehomed_5395" else "v0_hold"
    )
    destination = _strict_int(raw.get("destination_issue"), "destination_issue")
    rationale = raw.get("hold_rationale")
    if not isinstance(rationale, str):
        raise InvalidDestinationChildError(f"{key} hold_rationale must be a string")
    if disposition == "rehomed_5395":
        if destination not in VALID_5395_DESTINATIONS:
            raise InvalidDestinationChildError(f"{key} destination {destination} not in v1 set")
    elif destination != origin or origin not in VALID_V0_HOLD_ORIGINS or not rationale.strip():
        raise InvalidDestinationChildError(f"{key} v0_hold routing invalid")
    count, ids, signoff = _validate_clearance(key, raw)
    return GapAssignment(key, origin, disposition, destination, count, ids, signoff, rationale)


def _validate_gaps(payload: Mapping[str, object]) -> tuple[GapAssignment, ...]:
    """Validate exact five-gap key set plus per-key origin equality; route gaps."""
    gaps = payload.get("gaps")
    if not isinstance(gaps, (list, tuple)) or len(gaps) != len(EXPECTED_GAP_ORIGINS):
        raise GapRegistryError("gaps must contain exactly the 5 expected items")
    by_key: dict[str, Mapping[str, object]] = {}
    for raw in gaps:
        if not isinstance(raw, Mapping):
            raise GapRegistryError("each gap must be a mapping")
        key = raw.get("gap_key")
        if not isinstance(key, str) or key in by_key:
            raise GapRegistryError(f"duplicate or invalid gap_key: {key!r}")
        by_key[key] = raw
    if set(by_key) != set(EXPECTED_GAP_ORIGINS):
        raise GapRegistryError(f"gap keys must be exactly {sorted(EXPECTED_GAP_ORIGINS)}")
    assignments = []
    for key, expected in EXPECTED_GAP_ORIGINS.items():
        origin = _strict_int(by_key[key].get("origin_issue"), "origin_issue")
        if origin != expected:
            raise GapRegistryError(f"{key} origin must be {expected}")
        assignments.append(_route_gap(key, by_key[key], origin))
    return tuple(assignments)


def audit_unowned_obligations(
    payload: Mapping[str, object], *, max_evidence_age_days: float = 30.0
) -> UnownedObligationsReport:
    """Validate the payload and return a recomputed report; input is not mutated."""
    if not isinstance(payload, Mapping):
        raise NumericContractError("payload must be a mapping")
    max_age = _finite_float(max_evidence_age_days, "max_evidence_age_days")
    if max_age <= 0.0 or max_age > 365.0:
        raise NumericContractError("max_evidence_age_days must be within (0.0, 365.0]")
    for field, want in (("epic_v0", 5371), ("epic_v1", 5395)):
        if _strict_int(payload.get(field), field) != want:
            raise NumericContractError(f"{field} must be {want}")
    lines = _strict_int(payload.get("diff_changed_lines"), "diff_changed_lines")
    if not 0 <= lines <= MAX_DIFF_CHANGED_LINES:
        raise NumericContractError(f"diff_changed_lines must be within 0..{MAX_DIFF_CHANGED_LINES}")
    age = _finite_float(payload.get("evidence_age_days"), "evidence_age_days")
    if age < 0.0 or age > max_age:
        raise NumericContractError("evidence_age_days is negative or stale")
    _check_gate_and_paths(payload)
    assignments = _validate_gaps(payload)
    rehomed = sum(1 for a in assignments if a.disposition == "rehomed_5395")
    values = (
        True,
        5371,
        5395,
        assignments,
        rehomed,
        len(assignments) - rehomed,
        sum(a.clearance_item_count for a in assignments),
        True,
        False,
    )
    return UnownedObligationsReport(*values)


def validate_pr_trailer_refs_only(pr_body: str) -> None:
    """Require ``Refs #5371`` and forbid any ``Closes #5371``-style trailer."""
    if not isinstance(pr_body, str):
        raise UnownedObligationsContractError("pr_body must be a string")
    if CLOSES_5371_PATTERN.search(pr_body) is not None:
        raise UnownedObligationsContractError("PR trailer must use Refs #5371, never Closes #5371")
    if REFS_5371_PATTERN.search(pr_body) is None:
        raise UnownedObligationsContractError("PR trailer must contain Refs #5371")
