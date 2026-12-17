"""Fail-closed gates for ZTCF fixture parity and raw notation links (#5587).

Two read-only checks back the technical-accuracy review:

* :func:`verify_ztcf_fixture_parity` validates the published ZTCF v2 fixture
  against its normative schema and pins the rigid three-link model it
  describes: version ``2.0``, three generalized coordinates, no integrated
  flexible states, and strictly positive finite segment parameters.
* :func:`audit_rendered_notation_links` finds reader-surface links to the raw
  ``NOTATION.md`` source. Quarto neither renders nor copies that file, so such
  links 404 on the site; readers must reach ``pages/notation.qmd`` instead.

Every contract raises :class:`ZtcfNotationGateError` explicitly, so the checks
remain active under ``python -O``.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, NoReturn

import numpy as np
from jsonschema import Draft202012Validator

SCHEMA_RELPATH: Final[str] = "data/ztcf/ztcf_intervention_v1.schema.json"
FIXTURE_RELPATH: Final[str] = "data/ztcf/planar_golf_forward_fixture_v2.json"
DEFAULT_SCAN_ROOTS: Final[tuple[str, ...]] = (
    "articles",
    "books",
    "models",
    "pages",
    "repositories",
    "resources",
)
EXPECTED_MODEL_VERSION: Final[str] = "2.0"
RIGID_LINK_COUNT: Final[int] = 3
LINK_PARAMETER_KEYS: Final[tuple[str, ...]] = ("masses", "inertias", "lengths")
RIGID_STATE_PREFIX: Final[str] = "no "
RULE_RAW_NOTATION_MD: Final[str] = "RAW_NOTATION_MD_LINK"

_LINK_TARGET = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_RAW_NOTATION = re.compile(r"(?:^|/)NOTATION\.md(?:#.*)?$", re.IGNORECASE)
_FENCE = re.compile(r"^\s*(```|~~~)")


class ZtcfNotationGateError(ValueError):
    """Raised when a ZTCF parity or notation-link contract is violated."""


@dataclass(frozen=True)
class ZtcfParityReport:
    """Outcome of :func:`verify_ztcf_fixture_parity` (``ok`` is always True)."""

    ok: bool
    model_version: str
    dof: int
    flexible_state_count: int
    checked_float_count: int


@dataclass(frozen=True)
class NotationLinkFinding:
    """One raw ``NOTATION.md`` link on a reader surface."""

    rule_id: str
    source_path: str
    line: int
    target: str


@dataclass(frozen=True)
class NotationLinkReport:
    """Outcome of :func:`audit_rendered_notation_links`; findings are sorted."""

    ok: bool
    scanned_files: int
    findings: tuple[NotationLinkFinding, ...]


def _fail(message: str) -> NoReturn:
    """Raise :class:`ZtcfNotationGateError` with ``message``."""
    raise ZtcfNotationGateError(message)


def _check_number(value: Any, path: str) -> None:
    """Reject bool, complex and non-finite values at ``path``."""
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        _fail(f"{path}: {type(value).__name__} is not a real float64 value")
    if not math.isfinite(float(np.float64(value))):
        _fail(f"{path}: non-finite value {value!r}")


def validate_float64_payload(payload: Any, *, path: str = "$") -> int:
    """Return the count of numeric leaves after proving each is finite float64.

    Preconditions: every numeric leaf is a real ``int``/``float``/NumPy number
    (never ``bool`` or complex) whose float64 image is finite. Strings and
    ``None`` are skipped. The payload is never mutated.
    """
    if isinstance(payload, dict):
        return sum(validate_float64_payload(v, path=f"{path}.{k}") for k, v in payload.items())
    if isinstance(payload, (list, tuple)):
        return sum(validate_float64_payload(v, path=f"{path}[{i}]") for i, v in enumerate(payload))
    if isinstance(payload, (bool, np.bool_, complex, np.complexfloating)):
        _check_number(payload, path)
    if isinstance(payload, (int, float, np.number)):
        _check_number(payload, path)
        return 1
    return 0


def _resolve_inside(repo_root: Path, relpath: str) -> Path:
    """Resolve ``relpath`` under ``repo_root``, refusing any escape from it."""
    root = repo_root.resolve()
    if not root.is_dir():
        _fail(f"repo root is not a directory: {repo_root}")
    target = (root / relpath).resolve()
    if not target.is_relative_to(root):
        _fail(f"{relpath} escapes repo root {root}")
    return target


def _reject_constant(name: str) -> NoReturn:
    """``json`` hook that refuses NaN, Infinity and -Infinity."""
    _fail(f"non-standard JSON constant {name}")


def _load_strict_json(repo_root: Path, relpath: str) -> dict[str, Any]:
    """Load a JSON object under ``repo_root`` with non-standard constants refused."""
    path = _resolve_inside(repo_root, relpath)
    if not path.is_file():
        _fail(f"missing required file {relpath}")
    data = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    if not isinstance(data, dict):
        _fail(f"{relpath} must decode to a JSON object")
    return data


def _check_schema(schema: dict[str, Any], fixture: dict[str, Any]) -> None:
    """Raise if ``fixture`` violates ``schema``, naming the first error."""
    errors = sorted(Draft202012Validator(schema).iter_errors(fixture), key=str)
    if errors:
        _fail(f"fixture violates schema: {errors[0].message}")


def _check_link_parameters(parameters: dict[str, Any]) -> None:
    """Require each link parameter to be a positive finite float64."""
    for key in LINK_PARAMETER_KEYS:
        values = parameters.get(key)
        if not isinstance(values, list) or len(values) != RIGID_LINK_COUNT:
            _fail(f"model.parameters.{key} must list {RIGID_LINK_COUNT} link values")
        validate_float64_payload(values, path=f"$.model.parameters.{key}")
        if not all(float(np.float64(v)) > 0.0 for v in values):
            _fail(f"model.parameters.{key} must be strictly positive: {values}")


def _flexible_state_count(retained: dict[str, Any]) -> int:
    """Count integrated internal states; rigid fixtures only declare negations."""
    states: list[Any] = retained.get("internal_states") or []
    return sum(not str(s).lower().startswith(RIGID_STATE_PREFIX) for s in states)


def verify_ztcf_fixture_parity(repo_root: Path) -> ZtcfParityReport:
    """Validate the ZTCF v2 fixture against its schema and rigid-model invariants.

    Postcondition: returns a frozen report with ``ok=True``; any breach raises
    :class:`ZtcfNotationGateError`. Performs no writes.
    """
    schema = _load_strict_json(repo_root, SCHEMA_RELPATH)
    fixture = _load_strict_json(repo_root, FIXTURE_RELPATH)
    _check_schema(schema, fixture)
    float_count = validate_float64_payload(fixture)
    model = fixture["model"]
    if model["version"] != EXPECTED_MODEL_VERSION:
        _fail(f"model.version must be {EXPECTED_MODEL_VERSION!r}, got {model['version']!r}")
    _check_link_parameters(model["parameters"])
    dof = len(fixture["state"]["q"])
    if dof != RIGID_LINK_COUNT:
        _fail(f"state.q must have {RIGID_LINK_COUNT} coordinates, got {dof}")
    flexible = _flexible_state_count(fixture["retained"])
    if flexible != 0:
        _fail(f"rigid fixture integrates {flexible} flexible internal state(s)")
    return ZtcfParityReport(True, model["version"], dof, flexible, float_count)


def _iter_unmasked_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yield ``(line_number, line)`` pairs that sit outside fenced code blocks."""
    fence: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = _FENCE.match(line)
        if match:
            fence = None if fence == match.group(1) else (fence or match.group(1))
            continue
        if fence is None:
            yield number, line


def _scan_file(path: Path, relpath: str) -> list[NotationLinkFinding]:
    """Return the raw ``NOTATION.md`` link findings in one file."""
    return [
        NotationLinkFinding(RULE_RAW_NOTATION_MD, relpath, number, target)
        for number, line in _iter_unmasked_lines(path.read_text(encoding="utf-8"))
        for target in _LINK_TARGET.findall(line)
        if _RAW_NOTATION.search(target)
    ]


def audit_rendered_notation_links(
    repo_root: Path, *, scan_roots: tuple[str, ...] = DEFAULT_SCAN_ROOTS
) -> NotationLinkReport:
    """Report Markdown links to raw ``NOTATION.md`` in ``.qmd`` reader sources.

    Absent scan roots are skipped; a root escaping ``repo_root`` raises.
    Postcondition: findings are sorted by ``(source_path, line)``; no writes.
    """
    root = repo_root.resolve()
    files = sorted(
        {
            path
            for scan_root in scan_roots
            if (base := _resolve_inside(root, scan_root)).is_dir()
            for path in base.rglob("*.qmd")
        }
    )
    findings = sorted(
        (f for path in files for f in _scan_file(path, path.relative_to(root).as_posix())),
        key=lambda f: (f.source_path, f.line, f.target),
    )
    return NotationLinkReport(not findings, len(files), tuple(findings))
