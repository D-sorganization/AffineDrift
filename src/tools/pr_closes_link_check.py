"""DbC closes-link event adapter for feat/fix PRs (#6174, report-only rollout).

This module adds only what the checker already on ``main`` lacks: bounded
GitHub event-payload loading (size, depth, cycle and non-finite guards) and
a single request record. The verdict itself is always recomputed by the
one shared engine in ``scripts/check_closes_link.py`` (``evaluate_closes_link``
plus its sanitizer), so the two surfaces can never drift: exempt titles
always pass regardless of branch, branch alignment is not a rule, and
same-repo or ``D-sorganization``-qualified targets count per #6174.
Inputs are validated explicitly (never ``assert``): bool/int confusion,
non-string fields, NUL bytes, oversize or cyclic payloads all raise
:class:`ClosesLinkContractError` so callers fail closed with exit code 2.
"""

from __future__ import annotations

import importlib.util
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from types import ModuleType
from typing import cast

MAX_PR_NUMBER = 9_999_999
MAX_PAYLOAD_BYTES = 1_048_576
MAX_DEPTH = 32
MAX_LABELS = 100
ADVISORY_LINE_LIMIT = 500
DEFAULT_TARGET_REPO = "D-sorganization/AffineDrift"
_REASON_MAP = {
    "exempt_prefix": "EXEMPT_PREFIX",
    "not_feat_or_fix": "NOT_ENFORCED",
    "bot_author_exempt": "BOT_AUTHOR_EXEMPT",
    "closing_link_present": "CLOSING_LINK_PRESENT",
    "closes_waiver_label": "CLOSING_LINK_WAIVED",
    "refs_only_without_waiver": "REFS_WITHOUT_WAIVER",
    "missing_issue_link": "MISSING_CLOSES_LINK",
    "merge_group_noop": "MERGE_GROUP_NOOP",
}


class ClosesLinkContractError(ValueError):
    """Fail-closed DbC violation (maps to CLI exit code 2)."""


def _load_shared_module() -> ModuleType:
    """Load ``scripts/check_closes_link.py`` (the single verdict engine)."""
    try:
        from scripts import check_closes_link

        return check_closes_link
    except ImportError:
        path = Path(__file__).resolve().parents[2] / "scripts" / "check_closes_link.py"
        spec = importlib.util.spec_from_file_location("check_closes_link_shared", path)
        if spec is None or spec.loader is None:
            raise ClosesLinkContractError("shared checker script is unavailable") from None
        module: ModuleType = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module


_SHARED = _load_shared_module()


@dataclass(frozen=True)
class ClosesLinkRequest:
    """One PR evaluation request; many inputs travel as a single record."""

    pr_number: int
    title: str
    body: str
    head_ref: str
    labels: Sequence[str] = ()
    author: str = ""
    event_name: str = "pull_request"
    target_repo: str = DEFAULT_TARGET_REPO


@dataclass(frozen=True)
class ClosesLinkVerdict:
    """Immutable verdict: pass/fail, stable reason code, and redacted tallies."""

    pr_number: int
    passed: bool
    reason: str
    exempt: bool = False
    waived: bool = False
    skipped_event: bool = False
    closing_refs: tuple[int, ...] = ()
    cross_repo_mismatches: tuple[str, ...] = ()
    body_line_count: int = 0
    advisory_warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable copy for the CLI's canonical stdout."""
        return cast("dict[str, object]", asdict(self))


def _require_pr_number(value: object) -> int:
    """Return a valid PR number; reject bools and out-of-range values."""
    if type(value) is not int or not 1 <= value <= MAX_PR_NUMBER:
        raise ClosesLinkContractError("pr_number must be an int in [1, 9999999] (bool rejected)")
    return value


def _require_str(name: str, value: object, *, non_empty: bool) -> str:
    """Return a NUL-free string, optionally required to be non-blank."""
    if not isinstance(value, str) or "\x00" in value:
        raise ClosesLinkContractError(f"{name} must be a NUL-free str")
    if non_empty and not value.strip():
        raise ClosesLinkContractError(f"{name} must be non-empty")
    return value


def _require_repo(value: object) -> str:
    """Return a validated ``<owner>/<repo>`` slug."""
    repo = _require_str("target_repo", value, non_empty=True)
    if re.fullmatch(r"[^/\s]+/[^/\s#]+", repo) is None:
        raise ClosesLinkContractError("target_repo must match '<owner>/<repo>'")
    return repo


def _require_labels(value: object) -> tuple[str, ...]:
    """Return the labels as a bounded tuple of NUL-free strings."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ClosesLinkContractError("labels must be a sequence of at most 100 items")
    if len(value) > MAX_LABELS:
        raise ClosesLinkContractError("labels must be a sequence of at most 100 items")
    for item in value:
        if not isinstance(item, str) or "\x00" in item:
            raise ClosesLinkContractError("each label must be a NUL-free str")
    return tuple(value)


def _scan(text: str, repo: str) -> tuple[tuple[int, ...], tuple[str, ...]]:
    """Split closing targets into valid refs and foreign-org mismatches.

    The declaration grammar (keyword, colon spacing, target lists and target
    validity) is the shared engine's, so the tallies cannot drift from the
    verdict. A declaration led by an invalid member contributes no refs. A
    foreign owner is a mismatch tally, never a veto when a valid link exists.
    """
    org = repo.split("/", 1)[0].lower()
    closing: dict[int, None] = {}
    cross: list[str] = []
    for found in _SHARED._CLOSING_RE.finditer(text):
        members = _SHARED._declaration_members(found.group(1))
        counts = bool(members) and _SHARED._valid_target(members[0])
        for token in members:
            owner_repo, _, digits = token.partition("#")
            if owner_repo and owner_repo.split("/", 1)[0].lower() != org:
                cross.append(token)
            elif counts and _SHARED._valid_target(token):
                closing[int(digits)] = None
    return tuple(closing), tuple(cross)


def _shared_verdict(request: ClosesLinkRequest, labels: tuple[str, ...]) -> object:
    """Recompute the verdict with the single engine on ``main``."""
    try:
        return _SHARED.evaluate_closes_link(
            title=request.title,
            body=request.body,
            labels=labels,
            author=request.author,
            event_name=request.event_name,
        )
    except Exception as exc:  # shared contract errors fail closed as ours
        raise ClosesLinkContractError(str(exc)) from exc


def evaluate_pr_closes_link(request: ClosesLinkRequest) -> ClosesLinkVerdict:
    """Evaluate the closes-link rule for one PR from a validated request.

    Raises :class:`ClosesLinkContractError` on any contract violation.
    ``merge_group`` short-circuits to a no-op pass before body fields are
    required, so merge queues never stall on a missing PR body. ``head_ref``
    is contract-validated but never gates the verdict (#6174 has no branch
    rule).
    """
    if not isinstance(request, ClosesLinkRequest):
        raise ClosesLinkContractError("request must be a ClosesLinkRequest")
    number = _require_pr_number(request.pr_number)
    if _require_str("event_name", request.event_name, non_empty=True) == "merge_group":
        return ClosesLinkVerdict(number, True, "MERGE_GROUP_NOOP", skipped_event=True)
    _require_str("title", request.title, non_empty=True)
    _require_str("body", request.body, non_empty=False)
    _require_str("head_ref", request.head_ref, non_empty=True)
    _require_str("author", request.author, non_empty=False)
    repo = _require_repo(request.target_repo)
    labels = _require_labels(request.labels)
    normalized = request.body.replace("\r\n", "\n").replace("\r", "\n")
    line_count = len(normalized.splitlines())
    advisory = (
        ("body exceeds 500 lines (advisory only)",) if line_count > ADVISORY_LINE_LIMIT else ()
    )
    shared = _shared_verdict(request, labels)
    passed = bool(shared.passed)  # type: ignore[attr-defined]
    reason = _REASON_MAP.get(str(shared.reason), "MISSING_CLOSES_LINK")  # type: ignore[attr-defined]
    sanitized = cast("str", _SHARED.sanitize_markdown(normalized))
    closing_refs, cross = _scan(sanitized, repo)
    if not passed and reason == "MISSING_CLOSES_LINK" and cross and not closing_refs:
        reason = "CROSS_REPO_MISMATCH"
    return ClosesLinkVerdict(
        number,
        passed,
        reason,
        exempt=reason in {"EXEMPT_PREFIX", "BOT_AUTHOR_EXEMPT"},
        waived=reason == "CLOSING_LINK_WAIVED",
        closing_refs=closing_refs,
        cross_repo_mismatches=cross,
        body_line_count=line_count,
        advisory_warnings=advisory,
    )


def _reject_constant(value: str) -> object:
    """Reject ``NaN`` and ``Infinity`` JSON constants."""
    raise ClosesLinkContractError(f"non-finite JSON constant rejected: {value}")


def _validate_structure(value: object, depth: int, ancestors: set[int]) -> None:
    """Reject over-deep, cyclic or non-finite payload structures."""
    if depth > MAX_DEPTH:
        raise ClosesLinkContractError("event payload nesting exceeds 32 levels")
    if isinstance(value, float) and not math.isfinite(value):
        raise ClosesLinkContractError("event payload contains a non-finite number")
    if isinstance(value, Mapping):
        children: tuple[object, ...] = (*value.keys(), *value.values())
    elif isinstance(value, (list, tuple, set, frozenset)):
        children = tuple(value)
    else:
        return
    if id(value) in ancestors:
        raise ClosesLinkContractError("event payload contains a reference cycle")
    ancestors.add(id(value))
    for item in children:
        _validate_structure(item, depth + 1, ancestors)
    ancestors.discard(id(value))


def _payload_object(payload: object) -> Mapping[str, object]:
    """Return the payload as a mapping, enforcing size/depth/cycle caps."""
    try:
        if isinstance(payload, (str, bytes, bytearray)):
            raw = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
            if len(raw) > MAX_PAYLOAD_BYTES:
                raise ClosesLinkContractError("event payload exceeds 1048576 bytes")
            parsed: object = json.loads(raw.decode("utf-8-sig"), parse_constant=_reject_constant)
        else:
            parsed = payload
        _validate_structure(parsed, 0, set())
    except ClosesLinkContractError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ClosesLinkContractError(f"event payload is not valid bounded JSON: {exc}") from exc
    if not isinstance(parsed, Mapping):
        raise ClosesLinkContractError("event payload must be a JSON object or mapping")
    return cast("Mapping[str, object]", parsed)


def _request_labels(pr: Mapping[str, object]) -> tuple[str, ...]:
    """Extract label names (objects with ``name`` or bare strings) fail-closed."""
    raw = pr.get("labels", ())
    if isinstance(raw, (str, bytes, bytearray)) or not isinstance(raw, Sequence):
        raise ClosesLinkContractError("labels must be a sequence of at most 100 items")
    if len(raw) > MAX_LABELS:
        raise ClosesLinkContractError("labels must be a sequence of at most 100 items")
    extracted = tuple(
        item["name"] if isinstance(item, Mapping) and "name" in item else item for item in raw
    )
    return _require_labels(extracted)


def _request_author(pr: Mapping[str, object]) -> str:
    """Extract ``pull_request.user.login`` fail-closed; absent/null normalizes to ''."""
    user = pr.get("user")
    if user is None:
        return ""
    if not isinstance(user, Mapping):
        raise ClosesLinkContractError("pull_request.user must be a mapping or null")
    login = user.get("login")
    if login is None:
        return ""
    return _require_str("author", login, non_empty=False)


def _resolve_event_name(obj: Mapping[str, object], default_event: str) -> str:
    """Return validated embedded ``event_name`` when present, else ``default_event``."""
    if "event_name" not in obj or obj["event_name"] is None:
        return default_event
    return _require_str("event_name", obj["event_name"], non_empty=True)


def evaluate_pr_event_payload(
    payload: object,
    target_repo: str = DEFAULT_TARGET_REPO,
    event_name: str = "pull_request",
) -> ClosesLinkVerdict:
    """Evaluate a GitHub event payload (JSON text/bytes or mapping) fail-closed.

    Preconditions: ``payload`` is bounded UTF-8 JSON (<= 1 MiB) or a cyclic-free,
    finite-valued mapping (depth <= 32); ``pull_request.labels`` is a bounded
    sequence (never a bare string); ``pull_request.user`` is absent/null or a
    mapping whose ``login`` is absent/null or a NUL-free string; an embedded
    ``event_name`` (when present and non-null) is a non-empty NUL-free string.
    Postconditions: returns a :class:`ClosesLinkVerdict` recomputed by the
    shared checker, or raises :class:`ClosesLinkContractError`.
    """
    repo = _require_repo(target_repo)
    event = _require_str("event_name", event_name, non_empty=True)
    obj = _payload_object(payload)
    event = _resolve_event_name(obj, event)
    pr = obj.get("pull_request")
    if event == "merge_group":
        number = _require_pr_number(pr.get("number", 1)) if isinstance(pr, Mapping) else 1
        return ClosesLinkVerdict(number, True, "MERGE_GROUP_NOOP", skipped_event=True)
    if not isinstance(pr, Mapping):
        raise ClosesLinkContractError("event payload must contain a pull_request object")
    head = pr.get("head")
    body = pr.get("body")
    request = ClosesLinkRequest(
        pr_number=_require_pr_number(pr.get("number")),
        title=cast(str, pr.get("title")),
        body="" if body is None else cast(str, body),
        head_ref=cast(str, head.get("ref") if isinstance(head, Mapping) else None),
        labels=_request_labels(pr),
        author=_request_author(pr),
        event_name=event,
        target_repo=repo,
    )
    return evaluate_pr_closes_link(request)
