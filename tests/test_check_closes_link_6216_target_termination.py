"""Regression tests for closes-link target termination (#6216, PR #6218).

A closing or refs keyword is followed by one or more target fields, and a
target ends at the first character that cannot belong to it. Trailing
prose, a parenthetical, an em dash, a hyphen or non-ASCII text after a
valid target must not invalidate the link; a keyword with no valid target
must still be refused.
"""

import logging

import pytest

from scripts.check_closes_link import evaluate_closes_link, main


def _verdict(body, *, title="fix: probe"):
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
    ("body", "rejected"),
    [
        ("Closes #0, #6174", "#0"),
        ("Closes other-org/repo#9, #6174", "other-org/repo#9"),
        ("Closes #2147483648, #6174", "#2147483648"),
        ("Closes #6174, #6175abc", "#6175abc"),
    ],
    ids=["zero-id", "foreign-org", "out-of-range", "glued-second-member"],
)
def test_valid_member_counts_while_the_invalid_one_is_recorded(body, rejected):
    """Defined outcome for a mixed declaration: the valid member counts, the bad one is kept."""
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"
    assert verdict.rejected == (rejected,)


def test_all_invalid_members_fail_and_are_recorded_in_order():
    """No valid member: the declaration fails and every rejected member is kept."""
    verdict = _verdict("Closes #0, other-org/repo#9")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
    assert verdict.rejected == ("#0", "other-org/repo#9")


def test_report_only_warning_records_the_rejected_member(caplog):
    """The CLI log names the rejected member so the author can fix it."""
    with caplog.at_level(logging.INFO):
        assert main(["--title", "feat: x", "--body", "Closes #0", "--report-only"]) == 0
    assert "#0" in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        "Refs #6174 (tracker note)",
        "References #6174 — notes 中文",
        "Refs #0 AND #6174",
        "Refs #0 And #6174",
    ],
    ids=[
        "refs-parenthetical-note",
        "refs-em-dash-accented-prose",
        "refs-upper-case-AND-list",
        "refs-title-case-And-list",
    ],
)
def test_refs_declarations_classify_as_refs_only(body):
    """The refs pattern must read the shared separator grammar like the closing one.

    ``_REFS_RE`` compiled only its keyword group with ``(?i:)``, leaving ``and``
    in the shared target list lowercase-only: ``Refs #0 AND #6174`` captured
    just ``#0``, lost the valid member and misclassified as
    ``missing_issue_link``. The old to-end-of-line capture rejected the whole
    trailing prose as one token instead.
    """
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "refs_only_without_waiver"


def test_closing_upper_case_AND_list_counts_the_valid_member():
    """The closing pattern already folds case; pin the symmetric behavior."""
    verdict = _verdict("Closes #0 AND #6174")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


@pytest.mark.parametrize(
    "body",
    [
        "Refs #0 (nothing)",
        "Refs nothing",
    ],
)
def test_a_refs_keyword_with_no_valid_target_still_refuses(body):
    """Refs termination stays fail-closed: prose never manufactures a target."""
    verdict = _verdict(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
