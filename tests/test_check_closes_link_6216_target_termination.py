"""Regression tests for closes-link target termination (#6216, PR #6218).

A closing or refs keyword is followed by one or more target fields, and a
target ends at the first character that cannot belong to it. Trailing
prose, a parenthetical, an em dash, a hyphen or non-ASCII text after a
valid target must not invalidate the link; a keyword with no valid target
must still be refused.
"""

import logging

import pytest

from scripts.check_closes_link import (
    ClosesLinkValueError,
    ClosesVerdict,
    evaluate_closes_link,
    main,
)


def _verdict(body: str, *, title: str = "fix: probe") -> ClosesVerdict:
    return evaluate_closes_link(title=title, body=body, labels=())


@pytest.mark.parametrize(
    "body",
    [
        "Résumé — 日本語 🚀\nCloses #6174 — café naïve 中文\n```\n<!-- 日本語 -->\nCloses #9999\n```",
        "Closes #6174 (fixes the bug)",
        "Closes #6174 - fix bug",
    ],
    ids=["em-dash-accented-prose", "parenthetical-note", "hyphen-and-prose"],
)
def test_prose_after_a_valid_target_does_not_invalidate_the_link(body):
    """A target ends at the first non-target character; the prose after it is not parsed."""
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


@pytest.mark.parametrize(
    "body",
    [
        "Closes",
        "Closes nothing at all",
        "Closes #",
        "Closes #0",
        "Closes #04",
        "Closes #2147483648",
        "Closes other-org/repo#9",
    ],
)
def test_a_keyword_with_no_valid_target_still_refuses(body):
    """Termination must not loosen the validator into 'contains #digits'."""
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


@pytest.mark.parametrize(
    "body",
    [
        "Closes #6174abc",
        "Closes #6174_abc",
        "Closes #6174a",
        "Closes #6174android",
        "Closes #6174and #6175",
        "Closes D-sorganization/AffineDrift#6174abc",
        "Refs #6174abc",
    ],
    ids=[
        "ascii-letters",
        "underscore",
        "single-letter",
        "glued-and-word",
        "glued-and-separator-lookalike",
        "org-qualified",
        "refs-keyword",
    ],
)
def test_glued_suffix_is_refused_not_truncated(body):
    """A digit run followed immediately by an ascii word character is not a target.

    ``#6174abc`` is not an issue reference GitHub resolves, so reading it as
    ``#6174`` would report a link the author never wrote.
    """
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


@pytest.mark.parametrize(
    "body",
    [
        "Closes #6174",
        "Closes #6174 ",
        "Closes #6174 fix the bug",
        "Closes #6174-fix",
        "Closes #6174, #6175",
        "Closes #6174 (fixes the bug)",
        "Closes #6174\u00e9t\u00e9",
        "Closes #6174\u2014caf\u00e9",
        "Closes #6174\u3002",
    ],
    ids=[
        "end-of-string",
        "trailing-space",
        "space-and-prose",
        "dash",
        "comma",
        "parenthetical",
        "non-ascii-letter",
        "em-dash",
        "non-ascii-punctuation",
    ],
)
def test_a_separator_terminates_the_target(body):
    """Whitespace, punctuation and non-ASCII prose all end a target; only ascii word chars glue."""
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


@pytest.mark.parametrize(
    "body",
    [
        "Closes #0, #6174",
        "Closes other-org/repo#9, #6174",
        "Closes #2147483648, #6174",
    ],
    ids=["zero-id", "foreign-org", "out-of-range"],
)
def test_a_list_led_by_an_invalid_member_is_refused(body: str) -> None:
    """One rule: the first member is the one bound to the closing keyword.

    GitHub documents ``KEYWORD reference`` and, for several issues, repeating
    the full syntax per issue; a list whose leading member is not a valid
    reference is not a well-formed closing instruction.
    """
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
    assert verdict.rejected_reason == "invalid_target_member"
    assert verdict.rejected_count == 1


def test_a_valid_leading_member_counts_even_when_a_later_one_is_invalid() -> None:
    """The leading member decides; a later invalid member is only tallied."""
    verdict = _verdict("Closes #6174, #6175abc")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"
    assert verdict.rejected_reason == "invalid_target_member"
    assert verdict.rejected_count == 1


def test_all_invalid_members_fail_and_are_counted() -> None:
    """No valid leading member: the declaration fails and every bad member is counted."""
    verdict = _verdict("Closes #0, other-org/repo#9")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
    assert verdict.rejected_reason == "invalid_target_member"
    assert verdict.rejected_count == 2


def test_report_only_warning_records_only_a_code_and_count(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The CLI log carries the fixed reason code and a count, never the member text."""
    with caplog.at_level(logging.INFO):
        assert main(["--title", "feat: x", "--body", "Closes #0", "--report-only"]) == 0
    assert "invalid_target_member" in caplog.text
    assert "1 target member" in caplog.text
    assert "#0" not in caplog.text


SENTINEL = "ZzSentinelQq"


@pytest.mark.parametrize(
    "body",
    [
        f"Closes #6174{SENTINEL}",
        f"Closes other-org/{SENTINEL}#9, #6174",
        f"Refs #6174{SENTINEL}",
    ],
    ids=["glued-suffix", "foreign-org", "refs-keyword"],
)
def test_a_rejected_target_is_never_echoed(body: str, caplog: pytest.LogCaptureFixture) -> None:
    """Negative control: an identifying rejected value appears nowhere in the output."""
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.rejected_count >= 1
    assert SENTINEL not in repr(verdict)
    assert SENTINEL not in str(verdict)
    with caplog.at_level(logging.INFO):
        assert main(["--title", "feat: x", "--body", body, "--report-only"]) == 0
    assert SENTINEL not in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        "Refs #6174 (tracker note)",
        "References #6174 — notes 中文",
        "Refs #6174 AND #6175",
        "Refs #6174 And #6175",
    ],
    ids=[
        "refs-parenthetical-note",
        "refs-em-dash-accented-prose",
        "refs-upper-case-AND-list",
        "refs-title-case-And-list",
    ],
)
def test_refs_declarations_classify_as_refs_only(body: str) -> None:
    """The refs pattern must read the shared separator grammar like the closing one.

    ``_REFS_RE`` compiled only its keyword group with ``(?i:)``, leaving ``and``
    in the shared target list lowercase-only, so an upper-case ``AND`` list lost
    its trailing members. The old to-end-of-line capture rejected the whole
    trailing prose as one token instead.
    """
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "refs_only_without_waiver"


def test_a_refs_list_led_by_an_invalid_member_is_missing_not_refs_only() -> None:
    """The leading rule applies to Refs too: no valid leading ref, no refs verdict."""
    verdict = _verdict("Refs #0 AND #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
    assert verdict.rejected_count == 1


def test_closing_upper_case_AND_list_counts_the_valid_member() -> None:
    """The closing pattern already folds case; pin the symmetric behavior."""
    verdict = _verdict("Closes #6174 AND #6175")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


@pytest.mark.parametrize("separator", ["AND", "And", "and"])
def test_a_mixed_case_separator_is_walked_for_the_rejection_count(separator: str) -> None:
    """Case folding of the member walk is observable through the tally.

    A case-sensitive walk would stop after ``#6174`` and report no rejection.
    """
    verdict = _verdict(f"Closes #6174 {separator} #6175abc")
    assert verdict.passed
    assert verdict.rejected_count == 1


@pytest.mark.parametrize(
    ("rejected_reason", "rejected_count"),
    [
        ("", 1),
        ("invalid_target_member", 0),
        ("other_code", 1),
        ("invalid_target_member", -1),
    ],
    ids=["code-missing", "count-missing", "wrong-code", "negative-count"],
)
def test_an_inconsistent_rejection_tally_is_a_contract_violation(
    rejected_reason: str, rejected_count: int
) -> None:
    """DbC: the code and the count are one contract and cannot disagree."""
    with pytest.raises(ClosesLinkValueError):
        ClosesVerdict(True, "closing_link_present", rejected_reason, rejected_count)


@pytest.mark.parametrize(
    "body",
    [
        "Refs #0 (nothing)",
        "Refs nothing",
    ],
)
def test_a_refs_keyword_with_no_valid_target_still_refuses(body: str) -> None:
    """Refs termination stays fail-closed: prose never manufactures a target."""
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
