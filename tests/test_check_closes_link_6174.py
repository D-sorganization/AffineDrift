"""Failing-first tests for the closes-link parser (#6174 slice 2811)."""

import math

import pytest

from scripts.check_closes_link import evaluate_closes_link, main, verify_closes_verdict


@pytest.mark.parametrize(
    ("body", "title"),
    [
        ("Closes #6174", "feat: add parser"),
        ("closes #6174", "fix(core): repair gate"),
        ("Fixes D-sorganization/AffineDrift#6174", "feat!: change gate"),
        ("Resolves #6174\r\n\r\nDetails.", "fix: repair\r\n"),
    ],
)
def test_feat_fix_with_closing_link_passes(body, title):
    """feat/fix with a closing synonym link passes."""
    verdict = evaluate_closes_link(title=title, body=body, labels=())
    assert verdict.passed


@pytest.mark.parametrize(
    "title",
    [
        "chore: bump pin",
        "docs: clarify",
        "ci: pin linter",
        "meta: board",
        "test: cover parser",
        "refactor: parser",
        "build: deps",
        "style: format",
        "perf: speed",
        "revert: bad change",
        "release: 1.0",
    ],
)
def test_exempt_prefixes_pass_without_link(title):
    """Exempt conventional prefixes always pass."""
    verdict = evaluate_closes_link(title=title, body="no link", labels=())
    assert verdict.passed


def test_feat_without_link_fails():
    """feat without any issue link fails."""
    verdict = evaluate_closes_link(title="feat: x", body="summary", labels=())
    assert not verdict.passed


def test_refs_only_needs_waiver():
    """Refs alone passes only with the closes-waiver label."""
    assert not evaluate_closes_link(title="feat: x", body="Refs #6174", labels=()).passed
    assert evaluate_closes_link(
        title="feat: x", body="Refs #6174", labels=("closes-waiver",)
    ).passed
    assert evaluate_closes_link(title="feat: x", body="summary", labels=("closes-waiver",)).passed


def test_bot_author_substring_lookalikes_are_not_exempt():
    """Only real bot logins are exempt; lookalike substrings are not."""
    for author in ("evil-dependabot-fan", "myrenovatebot", "notdependabot[bot]"):
        verdict = evaluate_closes_link(title="feat: x", body="", labels=(), author=author)
        assert not verdict.passed


def test_merge_group_is_noop_and_bot_authors_pass():
    """merge_group never fails; bot authors are exempt."""
    assert evaluate_closes_link(
        title="feat: x", body="", labels=(), event_name="merge_group"
    ).passed
    for author in ("dependabot[bot]", "renovate[bot]"):
        assert evaluate_closes_link(title="feat: x", body="", labels=(), author=author).passed


@pytest.mark.parametrize(
    "kwargs",
    [
        {"title": True, "body": "x", "labels": ()},
        {"title": None, "body": "x", "labels": ()},
        {"title": 42, "body": "x", "labels": ()},
        {"title": math.nan, "body": "x", "labels": ()},
        {"title": "feat: x", "body": None, "labels": ()},
        {"title": "feat: x", "body": b"Closes #1", "labels": ()},
        {"title": "feat: x", "body": "x", "labels": "closes-waiver"},
        {"title": "feat: x", "body": "x", "labels": None},
        {"title": "feat: x", "body": "x", "labels": (True,)},
        {"title": "feat: x", "body": "x", "labels": (1,)},
        {"title": "feat: x", "body": "x", "labels": (), "author": 3.5},
        {"title": "feat: x", "body": "x", "labels": (), "event_name": False},
    ],
)
def test_wrong_types_raise_type_error(kwargs):
    """DbC: bool/None/non-string inputs are rejected, never coerced."""
    with pytest.raises(TypeError):
        evaluate_closes_link(**kwargs)


@pytest.mark.parametrize("title", ["", "   ", "\r\n"])
def test_empty_title_raises_value_error(title):
    """DbC: an empty title is a precondition violation."""
    with pytest.raises(ValueError):
        evaluate_closes_link(title=title, body="Closes #1", labels=())


def test_verify_recomputes_and_rejects_forged_record():
    """Verifier recomputes the verdict; a forged pass is rejected."""
    genuine = evaluate_closes_link(title="feat: x", body="Closes #6174", labels=())
    record = {
        "title": "feat: x",
        "body": "Closes #6174",
        "labels": [],
        "author": "",
        "event_name": "pull_request",
        "passed": genuine.passed,
        "reason": genuine.reason,
    }
    assert verify_closes_verdict(record)
    forged = {**record, "body": "no link", "passed": True}
    assert not verify_closes_verdict(forged)
    assert not verify_closes_verdict({**record, "passed": "yes"})
    missing_reason = {key: value for key, value in record.items() if key != "reason"}
    assert not verify_closes_verdict(missing_reason)
    assert not verify_closes_verdict({**record, "reason": True})


def test_cli_report_only_and_strict_exit_codes():
    """Report-only mode warns but exits 0; strict mode exits 1 on fail."""
    failing = ["--title", "feat: x", "--body", "no link"]
    assert main([*failing, "--report-only"]) == 0
    assert main(failing) == 1
    assert main(["--title", "feat: x", "--body", "Closes #6174"]) == 0


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--title", "feat: x", "--body", "---\nSummary", "--report-only"], 0),
        (["--title", "feat: x", "--body", "--note\nCloses #6174"], 0),
        (["--title", "-feat: x", "--body", "no link", "--report-only"], 0),
        (
            [
                "--title",
                "feat: x",
                "--body",
                "no link",
                "--author",
                "-bot",
                "--label",
                "-triage",
                "--report-only",
            ],
            0,
        ),
    ],
)
def test_cli_leading_dash_values_do_not_crash_argparse(argv, expected):
    """Leading-dash PR title/body/author/label values must not trigger SystemExit(2)."""
    assert main(argv) == expected
