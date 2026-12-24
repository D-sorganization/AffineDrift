"""DbC closes-link evaluator for feat/fix PRs (#6174, report-only rollout).

Inputs are validated explicitly (never ``assert``): bool/int confusion,
non-string fields, NUL bytes, oversize or cyclic payloads all raise
:class:`ClosesLinkContractError` so callers fail closed with exit code 2.
Markdown sanitization is delegated to the single parser in
``scripts/check_closes_link.py`` so both checkers can never drift apart.
"""

from __future__ import annotations

import importlib.util
import json
import math
import re
import sys
from collections.abc import Callable, Mapping, Sequence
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
WAIVER_LABEL = "closes-waiver"
_REQUIRED = frozenset({"feat", "fix"})
_EXEMPT = frozenset(
    {
        "chore",
        "docs",
        "ci",
        "meta",
        "test",
        "refactor",
        "build",
        "style",
        "perf",
        "revert",
        "release",
    }
)
_BOTS = frozenset({"dependabot", "renovate"})
_TITLE_RE = re.compile(r"^\s*([A-Za-z]+)(?:\([^)\r\n]*\))?!?:")
_HEAD_RE = re.compile(r"(feat|fix)/[a-z0-9][a-z0-9._-]*")
_REPO_RE = re.compile(r"[^/\s]+/[^/\s#]+")
_NUMBER_RE = re.compile(r"[1-9][0-9]{0,6}")
_TARGET_PATTERN = r"(?:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9A-Za-z_]*"
_CLOSING_RE = re.compile(
    rf"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?[ \t]+({_TARGET_PATTERN})", re.IGNORECASE
)
_REFS_RE = re.compile(rf"\b(?:refs?|references):?[ \t]+({_TARGET_PATTERN})", re.IGNORECASE)


class ClosesLinkContractError(ValueError):
    """Fail-closed DbC violation (maps to CLI exit code 2)."""


def _load_sanitizer() -> Callable[[str], str]:
    """Return ``sanitize_markdown`` from the shared checker script."""
    try:
        from scripts.check_closes_link import sanitize_markdown

        return sanitize_markdown
    except ImportError:
        path = Path(__file__).resolve().parents[2] / "scripts" / "check_closes_link.py"
        spec = importlib.util.spec_from_file_location("check_closes_link_shared", path)
        if spec is None or spec.loader is None:
            raise ClosesLinkContractError("shared sanitizer script is unavailable") from None
        module: ModuleType = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return cast("Callable[[str], str]", module.sanitize_markdown)


_sanitize_markdown: Callable[[str], str] = _load_sanitizer()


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
    if _REPO_RE.fullmatch(repo) is None:
        raise ClosesLinkContractError("target_repo must match '<owner>/<repo>'")
    return repo


def _require_labels(value: object) -> tuple[str, ...]:
    """Return the labels as a bounded tuple of NUL-free strings."""
    if (
        isinstance(value, (str, bytes))
        or not isinstance(value, Sequence)
        or len(value) > MAX_LABELS
    ):
        raise ClosesLinkContractError("labels must be a sequence of at most 100 items")
    for item in value:
        if not isinstance(item, str) or "\x00" in item:
            raise ClosesLinkContractError("each label must be a NUL-free str")
    return tuple(value)


def _prefix_gate(
    title_prefix: str, head_ref: str, number: int, line_count: int, advisory: tuple[str, ...]
) -> ClosesLinkVerdict | None:
    """Return a terminal verdict for exempt/not-enforced/misaligned prefixes."""
    head_prefix = head_ref.split("/", 1)[0].lower() if "/" in head_ref else ""
    match = _HEAD_RE.fullmatch(head_ref)
    aligned = match is not None and (not title_prefix or match.group(1) == title_prefix)
    exempt = title_prefix in _EXEMPT and head_prefix in _EXEMPT
    unenforced = title_prefix not in _REQUIRED and head_prefix not in _REQUIRED
    if exempt:
        return ClosesLinkVerdict(
            number,
            True,
            "EXEMPT_PREFIX",
            exempt=True,
            body_line_count=line_count,
            advisory_warnings=advisory,
        )
    if unenforced:
        return ClosesLinkVerdict(
            number, True, "NOT_ENFORCED", body_line_count=line_count, advisory_warnings=advisory
        )
    if not aligned:
        return ClosesLinkVerdict(
            number,
            False,
            "WRONG_BRANCH_PREFIX",
            body_line_count=line_count,
            advisory_warnings=advisory,
        )
    return None


def _scan(
    pattern: re.Pattern[str], text: str, repo: str
) -> tuple[tuple[int, ...], tuple[str, ...]]:
    """Split keyword targets into valid same-repo refs and cross-repo mismatches."""
    closing: list[int] = []
    cross: list[str] = []
    for found in pattern.finditer(text):
        token = found.group(1)
        owner_repo, _, digits = token.partition("#")
        if owner_repo and owner_repo.lower() != repo.lower():
            cross.append(token)
        elif _NUMBER_RE.fullmatch(digits) and int(digits) not in closing:
            closing.append(int(digits))
    return tuple(closing), tuple(cross)


def evaluate_pr_closes_link(
    pr_number: int,
    title: str,
    body: str,
    head_ref: str,
    labels: Sequence[str] = (),
    author: str = "",
    event_name: str = "pull_request",
    target_repo: str = DEFAULT_TARGET_REPO,
) -> ClosesLinkVerdict:
    """Evaluate the closes-link rule for one PR from explicit DbC inputs.

    Raises :class:`ClosesLinkContractError` on any contract violation.
    ``merge_group`` short-circuits to a no-op pass before body fields are
    required, so merge queues never stall on a missing PR body.
    """
    number = _require_pr_number(pr_number)
    if _require_str("event_name", event_name, non_empty=True) == "merge_group":
        return ClosesLinkVerdict(number, True, "MERGE_GROUP_NOOP", skipped_event=True)
    clean_title = _require_str("title", title, non_empty=True)
    clean_body = _require_str("body", body, non_empty=False)
    clean_head = _require_str("head_ref", head_ref, non_empty=True)
    clean_author = _require_str("author", author, non_empty=False)
    repo = _require_repo(target_repo)
    label_tuple = _require_labels(labels)
    normalized = clean_body.replace("\r\n", "\n").replace("\r", "\n")
    line_count = len(normalized.splitlines())
    advisory = (
        ("body exceeds 500 lines (advisory only)",) if line_count > ADVISORY_LINE_LIMIT else ()
    )

    def verdict(
        passed: bool,
        reason: str,
        *,
        exempt: bool = False,
        waived: bool = False,
        closing_refs: tuple[int, ...] = (),
        cross_repo_mismatches: tuple[str, ...] = (),
    ) -> ClosesLinkVerdict:
        """Build a verdict carrying the shared line count and advisories."""
        return ClosesLinkVerdict(
            number,
            passed,
            reason,
            exempt=exempt,
            waived=waived,
            closing_refs=closing_refs,
            cross_repo_mismatches=cross_repo_mismatches,
            body_line_count=line_count,
            advisory_warnings=advisory,
        )

    bot = clean_author.strip().lower().removesuffix("[bot]")
    if bot in _BOTS:
        return verdict(True, "BOT_AUTHOR_EXEMPT", exempt=True)
    prefix_match = _TITLE_RE.match(clean_title)
    title_prefix = prefix_match.group(1).lower() if prefix_match else ""
    gate = _prefix_gate(title_prefix, clean_head, number, line_count, advisory)
    if gate is not None:
        return gate
    sanitized = _sanitize_markdown(normalized)
    closing_refs, cross = _scan(_CLOSING_RE, sanitized, repo)
    if cross:
        return verdict(
            False, "CROSS_REPO_MISMATCH", closing_refs=closing_refs, cross_repo_mismatches=cross
        )
    if closing_refs:
        return verdict(True, "CLOSING_LINK_PRESENT", closing_refs=closing_refs)
    if WAIVER_LABEL in label_tuple:
        return verdict(True, "CLOSING_LINK_WAIVED", waived=True)
    refs, _ = _scan(_REFS_RE, sanitized, repo)
    if refs:
        return verdict(False, "REFS_WITHOUT_WAIVER")
    return verdict(False, "MISSING_CLOSES_LINK")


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
        children: tuple[object, ...] = tuple(value.values())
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
    """Return the payload as a mapping, enforcing size/depth/cycle/constant caps."""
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


def evaluate_pr_event_payload(
    payload: object,
    target_repo: str = DEFAULT_TARGET_REPO,
    event_name: str = "pull_request",
) -> ClosesLinkVerdict:
    """Evaluate a GitHub event payload (JSON text/bytes or mapping) fail-closed.

    Caps payload size and nesting depth, rejects ``NaN``/``Infinity``
    constants and reference cycles, then delegates to
    :func:`evaluate_pr_closes_link` with the extracted PR fields.
    """
    repo = _require_repo(target_repo)
    event = _require_str("event_name", event_name, non_empty=True)
    obj = _payload_object(payload)
    if isinstance(obj.get("event_name"), str) and cast(str, obj["event_name"]).strip():
        event = cast(str, obj["event_name"])
    pr = obj.get("pull_request")
    if event == "merge_group":
        number = _require_pr_number(pr.get("number", 1)) if isinstance(pr, Mapping) else 1
        return ClosesLinkVerdict(number, True, "MERGE_GROUP_NOOP", skipped_event=True)
    if not isinstance(pr, Mapping):
        raise ClosesLinkContractError("event payload must contain a pull_request object")
    raw_labels = pr.get("labels", ())
    if isinstance(raw_labels, Sequence) and not isinstance(raw_labels, (str, bytes)):
        labels = tuple(
            (
                item["name"]
                if isinstance(item, Mapping) and isinstance(item.get("name"), str)
                else item
            )
            for item in raw_labels
        )
    else:
        labels = (raw_labels,)
    head = pr.get("head")
    user = pr.get("user")
    body = pr.get("body")
    return evaluate_pr_closes_link(
        _require_pr_number(pr.get("number")),
        cast(str, pr.get("title")),
        "" if body is None else cast(str, body),
        cast(str, head.get("ref") if isinstance(head, Mapping) else None),
        labels=cast("tuple[str, ...]", labels),
        author=cast(str, (user.get("login") if isinstance(user, Mapping) else None) or ""),
        event_name=event,
        target_repo=repo,
    )
