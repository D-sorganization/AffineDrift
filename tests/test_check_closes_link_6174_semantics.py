"""Failing-first tests for the #6174 gate-semantics slice (spec sections 2.3-2.5, table T06-T16).

The evaluator in ``scripts/check_closes_link.py`` must ignore non-counting
markdown regions, accept only the spec's target grammar, honour the
``closes-waiver`` label as the exemption it is in #6174, reject unsupported
events, and map contract violations to CLI exit code 2.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.check_closes_link import (
    ClosesLinkContractError,
    ClosesLinkTypeError,
    ClosesLinkValueError,
    evaluate_closes_link,
    main,
)


def _evaluate(body, *, title="feat: x", labels=(), event_name="pull_request", author=""):
    return evaluate_closes_link(
        title=title, body=body, labels=labels, author=author, event_name=event_name
    )


@pytest.mark.parametrize("event_name", ["push", "schedule", "workflow_dispatch", "issue_comment"])
def test_unsupported_event_names_are_contract_violations(event_name):
    """T06: only pull_request/pull_request_target evaluate; others are exit 2."""
    with pytest.raises(ClosesLinkValueError):
        _evaluate("Closes #6174", event_name=event_name)


def test_pull_request_target_evaluates_like_pull_request():
    """T06: pull_request_target is a supported PR trigger."""
    assert _evaluate("no link", event_name="pull_request_target").passed is False


@pytest.mark.parametrize(
    "body",
    [
        "<!-- Closes #6174 -->",
        "<!--\nCloses #6174\n-->",
        "<!-- Closes #6174",
    ],
)
def test_html_comments_do_not_count(body):
    """T12: html comments (including unclosed ones) are stripped before scanning."""
    assert not _evaluate(body).passed


@pytest.mark.parametrize(
    "body",
    [
        "```\nFixes #6174\n```",
        "~~~~\nResolves #6174\n~~~~",
        "```text\nCloses #6174",
        "`Resolves #6174`",
        "``Closes `6174` ``",
    ],
)
def test_fenced_and_inline_code_do_not_count(body):
    """T13: fenced blocks and inline code spans are stripped before scanning."""
    assert not _evaluate(body, title="fix: x").passed


@pytest.mark.parametrize("body", ["> Closes #6174", ">> Closes #6174", "   > Resolves #6174"])
def test_blockquoted_text_does_not_count(body):
    """T14: blockquoted lines are stripped before scanning."""
    assert not _evaluate(body).passed


@pytest.mark.parametrize(
    "body",
    [
        "Closes other-org/repo#9",
        "Closes #0",
        "Closes #04",
        "Closes #2147483648",
        "Refs other-org/repo#9",
    ],
)
def test_invalid_targets_do_not_satisfy_the_check(body):
    """T11: foreign orgs, #0, leading zeros and out-of-range ids never match."""
    assert not _evaluate(body).passed


@pytest.mark.parametrize(
    "body",
    [
        "Closes #6174",
        "closes: #6174, #6175",
        "fixes: D-sorganization/AffineDrift#6174 and #6175",
        "FIXED d-sorganization/UpstreamDrift#16925",
        "Resolves #2147483647",
    ],
)
def test_accepted_closing_and_target_grammar(body):
    """T10/T11: same-repo and org-qualified targets within range pass."""
    assert _evaluate(body, title="fix: edge").passed


def test_waiver_alone_passes_because_the_label_is_the_exemption():
    """T15/T16: #6174 says a feat:/fix: PR with neither link passes with the label."""
    waived = {"labels": ("closes-waiver",)}
    assert _evaluate("Refs D-sorganization/AffineDrift#6174", **waived).passed
    assert not _evaluate("Refs #6174").passed
    bare_waiver = _evaluate("no link at all", **waived)
    assert bare_waiver.passed
    assert bare_waiver.reason == "closes_waiver_label"
    assert _evaluate("Refs #0", **waived).passed


@pytest.mark.parametrize("body", ["prefs #6174", "xrefs #6174", "norefs: #6174"])
def test_refs_keyword_needs_a_word_boundary(body):
    """A word merely ending in 'refs' is not a Refs keyword (pre-change regex anchored it)."""
    verdict = _evaluate(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_merge_group_is_a_noop_even_for_a_malformed_payload():
    """T06: the merge_group path must not fail the check, so it precedes payload validation."""
    assert _evaluate(None, title=None, labels=None, event_name="merge_group").passed
    assert _evaluate(None, title=None, labels=None, event_name="merge_group").reason == (
        "merge_group_noop"
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "feat: x\x00y"),
        ("body", "Closes #6174\x00"),
        ("labels", ("ok", "\x00")),
    ],
)
def test_nul_bytes_are_value_errors(field, value):
    """P1: NUL bytes are contract violations, never coerced."""
    kwargs = {"title": "feat: x", "body": "Closes #6174", "labels": ()}
    kwargs[field] = value
    with pytest.raises(ClosesLinkValueError):
        evaluate_closes_link(**kwargs)


def test_oversized_title_and_body_are_value_errors():
    """P1: GitHub's field ceilings are enforced as contract violations."""
    with pytest.raises(ClosesLinkValueError):
        evaluate_closes_link(title="f" * 1025, body="Closes #6174", labels=())
    with pytest.raises(ClosesLinkValueError):
        evaluate_closes_link(title="feat: x", body="x" * 262_145, labels=())


def test_none_body_normalizes_to_empty_string():
    """P1: an empty GitHub PR description (None) normalizes to ''."""
    assert not evaluate_closes_link(title="feat: x", body=None, labels=()).passed


def test_cli_maps_contract_violations_to_exit_two():
    """P8: contract violations exit 2, isolated from gate outcomes."""
    assert main(["--title", "feat: x", "--body", "Closes #6174", "--event-name", "push"]) == 2
    assert main(["--title", "", "--body", "Closes #6174"]) == 2
    assert issubclass(ClosesLinkTypeError, ClosesLinkContractError)
    assert issubclass(ClosesLinkValueError, ClosesLinkContractError)


def test_guards_fire_under_python_optimized(tmp_path):
    """P1: the DbC guards are explicit raises, so ``python -O`` cannot strip them."""
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_closes_link.py"
    completed = subprocess.run(
        [sys.executable, "-O", str(script), "--title", "feat: x", "--event-name", "push"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 2
    assert "contract violation" in completed.stderr


def test_report_only_emits_annotation_and_step_summary(tmp_path, monkeypatch, caplog):
    """P8: report-only warnings carry the spec's annotation and step summary line."""
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    with caplog.at_level("WARNING"):
        assert main(["--title", "feat: x", "--body", "no link", "--report-only"]) == 0
    assert "::warning title=Closes-Link Check (Report-Only)::" in caplog.text
    assert summary.read_text(encoding="utf-8").strip()
