"""Regression tests for closes-link target termination (#6216, PR #6218).

A closing or refs keyword is followed by one or more target fields, and a
target ends at the first character that cannot belong to it. Trailing
prose, a parenthetical, an em dash, a hyphen or non-ASCII text after a
valid target must not invalidate the link; a keyword with no valid target
must still be refused.
"""

import pytest

from scripts.check_closes_link import evaluate_closes_link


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
