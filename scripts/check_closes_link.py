"""Closes-link check for feat/fix PRs (issue #6174, report-only rollout).

The single parser reused by ``.github/workflows/pr-body-lint.yml``:
design-by-contract inputs (title/body/labels/author/event) in,
an immutable verdict out. Wrong-type inputs (including bool, which is
an ``int`` subclass, and ``None``) are rejected before any coercion.
"""

import argparse
import logging
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

logger = logging.getLogger(__name__)

WAIVER_LABEL = "closes-waiver"
MERGE_GROUP_EVENT = "merge_group"
BOT_AUTHORS = frozenset({"dependabot", "renovate"})

_EXEMPT_PREFIXES = (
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
)
_REQUIRED_PREFIXES = ("feat", "fix")
_PREFIX_RE = re.compile(r"^\s*([A-Za-z]+)(?:\([^)\r\n]*\))?!?:")
_ISSUE_REF = r"(?:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#\d+"
_CLOSING_RE = re.compile(
    r"\b(?:closes?|closed|fixes|fixed|resolves?|resolved)\s*:?\s*" + _ISSUE_REF,
    re.IGNORECASE,
)
_REFS_RE = re.compile(r"\brefs?\s*:?\s*" + _ISSUE_REF, re.IGNORECASE)


@dataclass(frozen=True)
class ClosesVerdict:
    """Immutable verdict: ``passed`` plus a machine-stable ``reason``."""

    passed: bool
    reason: str


def _require_str(name: str, value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, str):
        raise TypeError(f"{name} must be str, got {type(value).__name__}")
    return value


def _require_labels(value: object) -> tuple[str, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise TypeError("labels must be a sequence of str, not a string or scalar")
    labels = tuple(value)
    for label in labels:
        _require_str("label", label)
    return labels


def _prefix_of(title: str) -> str:
    match = _PREFIX_RE.match(title)
    return match.group(1).lower() if match else ""


def _is_bot_author(author: str) -> bool:
    normalized = author.strip().lower()
    return any(normalized == name or normalized.startswith(f"{name}[") for name in BOT_AUTHORS)


def evaluate_closes_link(
    *,
    title: str,
    body: str,
    labels: Sequence[str],
    author: str = "",
    event_name: str = "pull_request",
) -> ClosesVerdict:
    """Evaluate the closes-link rule for one PR.

    Preconditions: title/body/author/event_name are ``str`` and labels is
    a sequence of ``str``; a non-empty title is required. Violations
    raise ``TypeError``/``ValueError`` rather than being coerced.
    """
    title = _require_str("title", title)
    body = _require_str("body", body)
    author = _require_str("author", author)
    event_name = _require_str("event_name", event_name)
    labels = _require_labels(labels)
    if not title.strip():
        raise ValueError("title must be non-empty")
    if event_name == MERGE_GROUP_EVENT:
        return ClosesVerdict(True, "merge_group_noop")
    if _is_bot_author(author):
        return ClosesVerdict(True, "bot_author_exempt")
    prefix = _prefix_of(title)
    if prefix in _EXEMPT_PREFIXES:
        return ClosesVerdict(True, "exempt_prefix")
    if prefix not in _REQUIRED_PREFIXES:
        return ClosesVerdict(True, "not_feat_or_fix")
    if _CLOSING_RE.search(body):
        return ClosesVerdict(True, "closing_link_present")
    if WAIVER_LABEL in labels:
        return ClosesVerdict(True, "closes_waiver_label")
    if _REFS_RE.search(body):
        return ClosesVerdict(False, "refs_only_without_waiver")
    return ClosesVerdict(False, "missing_issue_link")


def verify_closes_verdict(record: object) -> bool:
    """Recompute the verdict from record inputs; reject forged records.

    Returns ``False`` for malformed records or any claimed
    ``passed``/``reason`` that does not match the recomputation.
    """
    if not isinstance(record, Mapping):
        return False
    try:
        verdict = evaluate_closes_link(
            title=cast(str, record["title"]),
            body=cast(str, record["body"]),
            labels=cast(Sequence[str], record["labels"]),
            author=cast(str, record.get("author", "")),
            event_name=cast(str, record.get("event_name", "pull_request")),
        )
    except (KeyError, TypeError, ValueError):
        return False
    claimed = record.get("passed")
    if not isinstance(claimed, bool) or claimed != verdict.passed:
        return False
    claimed_reason = record.get("reason")
    return isinstance(claimed_reason, str) and claimed_reason == verdict.reason


_VALUE_OPTIONS = frozenset({"--title", "--body", "--label", "--author", "--event-name"})


def _normalize_argv(argv: Sequence[str]) -> list[str]:
    """Bind ``--opt val`` into ``--opt=val`` so leading-dash values are not parsed as flags."""
    normalized: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in _VALUE_OPTIONS and index + 1 < len(argv):
            normalized.append(f"{token}={argv[index + 1]}")
            index += 2
        else:
            normalized.append(token)
            index += 1
    return normalized


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", required=True)
    parser.add_argument("--body", default="")
    parser.add_argument("--label", action="append", default=[])
    parser.add_argument("--author", default="")
    parser.add_argument("--event-name", default="pull_request")
    parser.add_argument("--report-only", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; report-only mode warns but exits 0."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raw_argv = sys.argv[1:] if argv is None else argv
    for item in raw_argv:
        _require_str("argv item", item)
    args = _build_parser().parse_args(_normalize_argv(raw_argv))
    verdict = evaluate_closes_link(
        title=args.title,
        body=args.body,
        labels=args.label,
        author=args.author,
        event_name=args.event_name,
    )
    level = logging.INFO if verdict.passed else logging.WARNING
    logger.log(level, "closes-link verdict: passed=%s reason=%s", verdict.passed, verdict.reason)
    if verdict.passed or args.report_only:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
