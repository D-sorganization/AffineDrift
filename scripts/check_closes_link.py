"""Closes-link check for feat/fix PRs (issue #6174, report-only rollout).

The single parser reused by ``.github/workflows/pr-body-lint.yml``:
design-by-contract inputs (title/body/labels/author/event) in,
an immutable verdict out. Wrong-type inputs (including bool, which is
an ``int`` subclass, and ``None``) are rejected before any coercion.
Non-counting markdown (html comments, fenced/inline code, blockquote
lines) is stripped before any keyword scan, and only same-repo or
``D-sorganization``-qualified targets inside GitHub's id range count.
A declaration is bound to its leading target (GitHub documents
``KEYWORD reference``, repeated in full per issue), and rejected members
are reported as a fixed reason code plus a count, never as their text.
"""

import argparse
import logging
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

logger = logging.getLogger(__name__)

WAIVER_LABEL = "closes-waiver"
MERGE_GROUP_EVENT = "merge_group"
SUPPORTED_EVENTS = frozenset({"pull_request", "pull_request_target"})
BOT_AUTHORS = frozenset({"dependabot", "renovate"})
MAX_TITLE_LEN = 1024
MAX_BODY_LEN = 262_144
MAX_ISSUE_ID = 2_147_483_647
REJECTED_TARGET_REASON = "invalid_target_member"
WARNING_PREFIX = "::warning title=Closes-Link Check (Report-Only)::"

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
_TARGET_SEPARATOR = r",|\band\b"
_REPO_NAME = r"[A-Za-z0-9_.-]+"
_OWNER_REPO = rf"{_REPO_NAME}/{_REPO_NAME}"
_TARGET_NUMBER = r"[1-9][0-9]{0,9}"
# Shape only: any owner/repo and any digit run reach _valid_target(), which
# owns the org and id-range rules. A target ends at end of string or at any
# character outside the ascii word class, so trailing prose, punctuation,
# dashes and non-ascii text are never captured as part of it. A run followed
# directly by an ascii word character ("#6174abc") is captured *whole* and
# then refused by _valid_target(): truncating it to "#6174" would report a
# link GitHub does not resolve and the author never wrote.
_TARGET = rf"(?:{_OWNER_REPO})?#[0-9]+[A-Za-z0-9_]*"
_TARGET_LIST = rf"{_TARGET}(?:[ \t]*(?:{_TARGET_SEPARATOR})[ \t]*{_TARGET})*"
_CLOSING_RE = re.compile(
    rf"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?[ \t]+({_TARGET_LIST})", re.IGNORECASE
)
_REFS_RE = re.compile(rf"\b(?:refs?|references)\s*:?[ \t]+({_TARGET_LIST})", re.IGNORECASE)
_SAME_REPO_TARGET_RE = re.compile(rf"#({_TARGET_NUMBER})")
_ORG_TARGET_RE = re.compile(rf"(?i:d-sorganization)/({_REPO_NAME})#({_TARGET_NUMBER})")
_TARGET_RE = re.compile(_TARGET)
_TARGET_SEPARATOR_AT_RE = re.compile(rf"[ \t]*(?:{_TARGET_SEPARATOR})[ \t]*", re.IGNORECASE)

# Blockquote lines are stripped before the positional scan in
# sanitize_markdown(), so a marker inside a quoted example can neither open
# nor close a span over later author prose; fences, inline code spans and
# html comments in the remaining text are resolved by position. Each
# stripped span becomes "\n" so neighbouring tokens cannot concatenate into
# a synthetic link. The "\r?" keeps CRLF bodies verdict-identical to LF.
# Indentation is measured in characters of " \t", a tab counting as one
# character rather than as a tab stop, and MAX_FENCE_INDENT is that
# character budget for openers and closers alike: four indenting
# characters open no fence and close none.
MAX_FENCE_INDENT = 3
_FENCE_OPENER_RE = re.compile(rf"[ \t]{{0,{MAX_FENCE_INDENT}}}(`{{3,}}|~{{3,}})([^\r\n]*)")
_INLINE_CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)")
_BLOCKQUOTE_RE = re.compile(r"(?m)^[ \t]{0,3}>[^\r\n]*\r?$")


class ClosesLinkContractError(Exception):
    """Base contract violation; the CLI maps it to exit code 2."""


class ClosesLinkTypeError(ClosesLinkContractError, TypeError):
    """Rejected runtime type (bool as int, non-string title/body/labels)."""


class ClosesLinkValueError(ClosesLinkContractError, ValueError):
    """Rejected value (NUL bytes, oversize field, bad event, bad id range)."""


@dataclass(frozen=True)
class ClosesVerdict:
    """Immutable verdict: ``passed``, a machine-stable ``reason`` and a redacted tally.

    ``rejected_reason`` is the fixed code ``invalid_target_member`` and
    ``rejected_count`` the number of listed target members that were not valid
    links (foreign org, out-of-range id, glued suffix). The offending text is
    deliberately never stored: a rejected value must not reappear in a record,
    a log line or an exception message. A declaration is bound to its leading
    member, so a tally can accompany ``passed=True`` when a later member was
    invalid; it is diagnostic, never part of the pass/fail decision.
    """

    passed: bool
    reason: str
    rejected_reason: str = ""
    rejected_count: int = 0

    def __post_init__(self) -> None:
        expected = REJECTED_TARGET_REASON if self.rejected_count else ""
        if self.rejected_count < 0 or self.rejected_reason != expected:
            raise ClosesLinkValueError("rejected_reason must match a non-negative rejected_count")


def _require_str(name: str, value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, str):
        raise ClosesLinkTypeError(f"{name} must be str, got {type(value).__name__}")
    return value


def _require_title(value: object) -> str:
    title = _require_str("title", value)
    if "\x00" in title or len(title) > MAX_TITLE_LEN:
        raise ClosesLinkValueError("title must be NUL-free and at most 1024 characters")
    if not title.strip():
        raise ClosesLinkValueError("title must be non-empty")
    return title


def _require_body(value: object) -> str:
    if value is None:
        return ""
    body = _require_str("body", value)
    if "\x00" in body or len(body) > MAX_BODY_LEN:
        raise ClosesLinkValueError("body must be NUL-free and at most 262144 characters")
    return body


def _label_name(item: object) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, Mapping) and isinstance(item.get("name"), str):
        return cast(str, item["name"])
    raise ClosesLinkTypeError("label must be a str or a mapping with a str 'name'")


def _require_labels(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise ClosesLinkTypeError("labels must be a list or tuple of labels")
    if len(value) > 256:
        raise ClosesLinkValueError("labels must be at most 256 entries")
    names = tuple(_label_name(item) for item in value)
    if any("\x00" in name for name in names):
        raise ClosesLinkValueError("label must be NUL-free")
    return names


def _require_event_name(value: object) -> str:
    event_name = _require_str("event_name", value)
    if event_name != MERGE_GROUP_EVENT and event_name not in SUPPORTED_EVENTS:
        raise ClosesLinkValueError(f"unsupported event_name: {event_name!r}")
    return event_name


def _prefix_of(title: str) -> str:
    match = _PREFIX_RE.match(title)
    return match.group(1).lower() if match else ""


def _is_bot_author(author: str) -> bool:
    normalized = author.strip().lower()
    return any(normalized == name or normalized.startswith(f"{name}[") for name in BOT_AUTHORS)


def _fence_opener_at(body: str, start: int) -> tuple[str, int] | None:
    """Return the fence character and run length for an opener within the indent budget."""
    match = _FENCE_OPENER_RE.match(body, start)
    if match is None:
        return None
    run = match.group(1)
    if run[0] == "`" and "`" in match.group(2):
        return None
    return run[0], len(run)


def _is_fence_closer(line: str, char: str, run_length: int) -> bool:
    """A closer indents at most MAX_FENCE_INDENT characters and runs at least opener length."""
    trimmed = line.rstrip(" \t\r")
    indent = len(trimmed) - len(trimmed.lstrip(" \t"))
    if indent > MAX_FENCE_INDENT:
        return False
    run = trimmed[indent:]
    return len(run) >= run_length and run == char * len(run)


def _fence_end(body: str, start: int, char: str, run_length: int) -> int:
    """Index just past the closing fence line; unclosed fences run to end of body."""
    position = start
    length = len(body)
    while position < length:
        line_end = body.find("\n", position)
        stop = length if line_end < 0 else line_end
        if _is_fence_closer(body[position:stop], char, run_length):
            return length if line_end < 0 else line_end + 1
        if line_end < 0:
            return length
        position = line_end + 1
    return length


def sanitize_markdown(body: str) -> str:
    """Strip non-counting markdown regions in one left-to-right scan.

    Blockquoted lines are stripped first, before the scan, so quoting
    cannot leak forward: a marker inside a quoted example is inert text
    and can neither open nor close a span over the author's own prose
    below the quote. The trade-off is that a quote line never closes a
    span either, so a real comment whose only "-->" sits on a quote line
    is unclosed and runs to end of body (fail-closed).

    Fences, inline code spans and html comments in the remaining text
    are then resolved by position: whichever starts first owns the span,
    so a comment opened inside a fence or a code span is inert, and a
    fence opened inside a comment is comment text. A fence may be
    indented by at most MAX_FENCE_INDENT whitespace characters, each
    space or tab counting as one character (tabs are not expanded to a
    tab stop), and it closes on a run of its own character at least as
    long as the opener, indented by no more than that same character
    budget. An unclosed fence or comment runs to end of body (less text
    searched, never more); an unmatched backtick run is not a code span,
    so it stays literal and the scan continues past it.
    """
    body = _BLOCKQUOTE_RE.sub("\n", body)
    kept: list[str] = []
    position = 0
    length = len(body)
    while position < length:
        if position == 0 or body[position - 1] == "\n":
            opener = _fence_opener_at(body, position)
            if opener is not None:
                char, run_length = opener
                line_end = body.find("\n", position)
                position = (
                    length if line_end < 0 else _fence_end(body, line_end + 1, char, run_length)
                )
                kept.append("\n")
                continue
        code_span = _INLINE_CODE_SPAN_RE.match(body, position)
        if code_span is not None:
            position = code_span.end()
            kept.append("\n")
            continue
        if body.startswith("<!--", position):
            comment_end = body.find("-->", position + 4)
            position = length if comment_end < 0 else comment_end + 3
            kept.append("\n")
            continue
        kept.append(body[position])
        position += 1
    return "".join(kept)


def _valid_target(token: str) -> bool:
    candidate = token.strip().rstrip(".,;:)]")
    if not candidate:
        return False
    match = _SAME_REPO_TARGET_RE.fullmatch(candidate)
    if match is not None:
        return 1 <= int(match.group(1)) <= MAX_ISSUE_ID
    match = _ORG_TARGET_RE.fullmatch(candidate)
    if match is None:
        return False
    repo = match.group(1)
    if repo.startswith(".") or repo.endswith("."):
        return False
    return 1 <= int(match.group(2)) <= MAX_ISSUE_ID


def _declaration_members(raw_targets: str) -> tuple[str, ...]:
    """Walk one keyword's captured target list and return each member verbatim.

    The walk re-uses the same _TARGET and separator grammar the capture used,
    so a member is exactly what the regex read: ``#6174android`` stays one
    (invalid) member instead of being split at ``and`` into a valid ``#6174``.
    """
    members: list[str] = []
    position = 0
    while position < len(raw_targets):
        target = _TARGET_RE.match(raw_targets, position)
        if target is None:
            break
        members.append(target.group(0))
        position = target.end()
        separator = _TARGET_SEPARATOR_AT_RE.match(raw_targets, position)
        if separator is None:
            break
        position = separator.end()
    return tuple(members)


def _classify_declaration(raw_targets: str) -> tuple[bool, int]:
    """Return ``(leading_member_is_valid, rejected_member_count)`` for one declaration.

    One rule, not two: the declaration counts exactly when its *first* member
    is a valid target. GitHub documents a closing keyword as
    ``KEYWORD reference`` and, for several issues, to repeat the full syntax
    per issue (``Resolves #10, resolves #123``); a list led by an invalid
    member (``Closes #0, #6174``) is therefore not a well-formed closing
    instruction, and treating a later member as independent would report a
    link GitHub may never resolve. A valid leading member still counts when a
    later one is invalid; that later member is only tallied.
    """
    members = _declaration_members(raw_targets)
    if not members:
        return False, 0
    rejected = sum(1 for member in members if not _valid_target(member))
    return _valid_target(members[0]), rejected


def _scan_declarations(pattern: re.Pattern[str], text: str) -> tuple[bool, int]:
    """Evaluate every declaration the pattern finds: any pass, and the rejected tally."""
    accepted = False
    rejected = 0
    for match in pattern.finditer(text):
        declaration_accepted, declaration_rejected = _classify_declaration(match.group(1))
        accepted = accepted or declaration_accepted
        rejected += declaration_rejected
    return accepted, rejected


def _verdict(passed: bool, reason: str, rejected_count: int) -> ClosesVerdict:
    """Build a verdict, translating a tally into the fixed reason code."""
    return ClosesVerdict(
        passed,
        reason,
        REJECTED_TARGET_REASON if rejected_count else "",
        rejected_count,
    )


def evaluate_closes_link(
    *,
    title: str,
    body: str | None,
    labels: Sequence[str],
    author: str = "",
    event_name: str = "pull_request",
) -> ClosesVerdict:
    """Evaluate the closes-link rule for one PR.

    Preconditions: title/author/event_name are ``str``, body is ``str`` or
    ``None`` and labels is a list/tuple of ``str`` (or ``{"name": str}``).
    Violations raise :class:`ClosesLinkContractError` rather than being
    coerced; callers map them to exit code 2. The ``merge_group`` event
    returns its no-op verdict before payload validation, because #6174
    requires that path never to fail the check.
    """
    event_name = _require_event_name(event_name)
    author = _require_str("author", author)
    if event_name == MERGE_GROUP_EVENT:
        return ClosesVerdict(True, "merge_group_noop")
    title = _require_title(title)
    body = _require_body(body)
    labels = _require_labels(labels)
    if _is_bot_author(author):
        return ClosesVerdict(True, "bot_author_exempt")
    prefix = _prefix_of(title)
    if prefix in _EXEMPT_PREFIXES:
        return ClosesVerdict(True, "exempt_prefix")
    if prefix not in _REQUIRED_PREFIXES:
        return ClosesVerdict(True, "not_feat_or_fix")
    sanitized = sanitize_markdown(body)
    closing, rejected = _scan_declarations(_CLOSING_RE, sanitized)
    if closing:
        return _verdict(True, "closing_link_present", rejected)
    if WAIVER_LABEL in labels:
        return _verdict(True, "closes_waiver_label", rejected)
    refs, refs_rejected = _scan_declarations(_REFS_RE, sanitized)
    if refs:
        return _verdict(False, "refs_only_without_waiver", rejected + refs_rejected)
    return _verdict(False, "missing_issue_link", rejected + refs_rejected)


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


def _append_step_summary(line: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"- {line}\n")
    except OSError:
        logger.debug("step summary is not writable", exc_info=True)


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
    """CLI entry point: 0 pass/exempt/report-only, 1 enforced miss, 2 contract."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raw_argv = sys.argv[1:] if argv is None else argv
    for item in raw_argv:
        _require_str("argv item", item)
    args = _build_parser().parse_args(_normalize_argv(raw_argv))
    try:
        verdict = evaluate_closes_link(
            title=args.title,
            body=args.body,
            labels=args.label,
            author=args.author,
            event_name=args.event_name,
        )
    except ClosesLinkContractError as exc:
        logger.error("closes-link contract violation: %s", exc)
        return 2
    if verdict.rejected_count:
        logger.info(
            "closes-link rejected %d target member(s): %s",
            verdict.rejected_count,
            verdict.rejected_reason,
        )
    logger.info("closes-link verdict: passed=%s reason=%s", verdict.passed, verdict.reason)
    if verdict.passed:
        return 0
    if args.report_only:
        line = f"{WARNING_PREFIX}{verdict.reason}"
        logger.warning("%s", line)
        _append_step_summary(line)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
