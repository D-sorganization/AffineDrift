"""Closes-link check for feat/fix PRs (issue #6174, report-only rollout).

The single parser reused by ``.github/workflows/pr-body-lint.yml``:
design-by-contract inputs (title/body/labels/author/event) in,
an immutable verdict out. Wrong-type inputs (including bool, which is
an ``int`` subclass, and ``None``) are rejected before any coercion.
Non-counting markdown (html comments, fenced/inline code, blockquote
lines) is stripped before any keyword scan, and only same-repo or
``D-sorganization``-qualified targets inside GitHub's id range count.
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
_CLOSING_RE = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?[ \t]+([^\r\n]+)", re.IGNORECASE
)
_REFS_RE = re.compile(r"(?i:\b(?:refs?|references))\s*:?[ \t]+([^\r\n]+)")
_SAME_REPO_TARGET_RE = re.compile(r"#([1-9][0-9]{0,9})")
_ORG_TARGET_RE = re.compile(r"(?i:d-sorganization)/([A-Za-z0-9_.-]+)#([1-9][0-9]{0,9})")
_TARGET_SEPARATOR_RE = re.compile(r",|\band\b", re.IGNORECASE)

# Ordered non-counting markdown regions; each stripped span becomes "\n"
# so neighbouring tokens cannot concatenate into a synthetic link. Fenced
# code blocks are stripped by _strip_fenced_blocks between the comment and
# inline-code passes, in the same fixed order.
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?(?:-->|\Z)")
_INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)")
_BLOCKQUOTE_RE = re.compile(r"(?m)^[ \t]{0,3}>[^\r\n]*$")

MAX_FENCE_INDENT = 3
_FENCE_CHARS = frozenset({"`", "~"})


class ClosesLinkContractError(Exception):
    """Base contract violation; the CLI maps it to exit code 2."""


class ClosesLinkTypeError(ClosesLinkContractError, TypeError):
    """Rejected runtime type (bool as int, non-string title/body/labels)."""


class ClosesLinkValueError(ClosesLinkContractError, ValueError):
    """Rejected value (NUL bytes, oversize field, bad event, bad id range)."""


@dataclass(frozen=True)
class ClosesVerdict:
    """Immutable verdict: ``passed`` plus a machine-stable ``reason``."""

    passed: bool
    reason: str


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


def _fence_indent(line: str) -> int:
    """Leading whitespace budget shared by fence openers and closers (0-3 chars)."""
    indent = 0
    while indent < len(line) and indent < MAX_FENCE_INDENT and line[indent] in " \t":
        indent += 1
    return indent


def _fence_run(text: str, char: str) -> int:
    """Length of the leading run of ``char`` in ``text``."""
    return len(text) - len(text.lstrip(char))


def _strip_fenced_blocks(body: str) -> str:
    """Replace fenced code blocks with one newline in a single linear pass.

    Total over every string: each line is inspected once, so no input can
    make it backtrack, and an unclosed fence runs to the end of the body.
    It mirrors a CommonMark subset: an opener is 0-3 whitespace characters of
    indent plus a run of at least three backticks or tildes (a backtick
    opener's info string may not contain a backtick), and a closer is the
    opener's character with a run at least as long as the opener, followed
    only by spaces or tabs.
    """
    kept: list[str] = []
    lines = body.split("\n")
    fence_char = ""
    fence_len = 0
    for line in lines:
        content = line[:-1] if line.endswith("\r") else line
        content = content[_fence_indent(content) :]
        if fence_char:
            run = _fence_run(content, fence_char)
            if run >= fence_len and not content[run:].strip(" \t"):
                fence_char = ""
                kept.append("")
            continue
        char = content[:1]
        if char in _FENCE_CHARS:
            run = _fence_run(content, char)
            if run >= 3 and not (char == "`" and "`" in content[run:]):
                fence_char, fence_len = char, run
                continue
        kept.append(line)
    if fence_char:
        kept.append("")
    return "\n".join(kept)


def sanitize_markdown(body: str) -> str:
    """Strip non-counting markdown regions in the spec's fixed order."""
    body = _HTML_COMMENT_RE.sub("\n", body)
    body = _strip_fenced_blocks(body)
    body = _INLINE_CODE_RE.sub("\n", body)
    return _BLOCKQUOTE_RE.sub("\n", body)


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


def _leading_target(raw_targets: str) -> str:
    """First entry of a separator-joined target list (``and``/comma)."""
    return _TARGET_SEPARATOR_RE.split(raw_targets, maxsplit=1)[0]


def _has_valid_target(pattern: re.Pattern[str], text: str) -> bool:
    """True when a keyword is followed by a list led by a valid target.

    A list that starts with a separator (``Closes and#6174``) or an invalid
    token (``Closes 42, and #6174``) never counts: GitHub closes none of
    those, and a false pass is worse than a false red.
    """
    return any(_valid_target(_leading_target(match.group(1))) for match in pattern.finditer(text))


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
    if _has_valid_target(_CLOSING_RE, sanitized):
        return ClosesVerdict(True, "closing_link_present")
    if WAIVER_LABEL in labels:
        return ClosesVerdict(True, "closes_waiver_label")
    if _has_valid_target(_REFS_RE, sanitized):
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
