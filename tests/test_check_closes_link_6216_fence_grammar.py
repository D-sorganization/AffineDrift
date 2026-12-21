"""Failing-first tests for the fence/comment grammar of the closes-link sanitizer (#6216).

The scanner must resolve fences and html comments by position in one
left-to-right pass: whichever construct starts first owns the span, a
fence closes on a run of the same character at least as long as its
opener, and an unclosed fence or comment runs to end of body (an
unmatched backtick run is not a code span and stays literal). Indent is
counted in whitespace characters, a tab counting as one. Blockquoted
lines are stripped before the scan, so a quoted example can neither open
nor close a span over later author prose. All tests go through the
public ``evaluate_closes_link``/``verify_closes_verdict`` API.
"""

import pytest

from scripts.check_closes_link import evaluate_closes_link, verify_closes_verdict


def _verdict(body, *, title="feat: x", labels=()):
    return evaluate_closes_link(title=title, body=body, labels=labels)


def test_four_tick_closer_closes_three_tick_fence():
    """Defect 1: a longer closing run still closes the fence; the link after counts."""
    verdict = _verdict("```\ncode\n````\nCloses #6174")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_matching_fence_run_still_closes():
    """Regression guard: an exact-length closer keeps working."""
    assert _verdict("```\ncode\n```\nCloses #6174").passed


def test_shorter_closer_does_not_close_the_fence():
    """A shorter run is fence content, so the trailing link stays inside the fence."""
    verdict = _verdict("````\ncode\n```\nCloses #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_unclosed_comment_inside_fence_does_not_eat_the_body():
    """Defect 2: the fence starts first and owns the span; the link after it counts."""
    assert _verdict("```\n<!-- unclosed\n```\nCloses #6174").passed


def test_fence_inside_comment_is_comment_text():
    """A comment that starts first owns the fence markers; the link after it counts."""
    body = "<!--\n```\nCloses #6174\n```\n-->\nCloses #6174"
    assert _verdict(body).passed


def test_unclosed_fence_hides_the_rest_of_the_body():
    """Fail-closed: an unclosed fence removes to end of body."""
    verdict = _verdict("```\nCloses #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_unclosed_comment_hides_the_rest_of_the_body():
    """Fail-closed: an unclosed comment removes to end of body."""
    verdict = _verdict("Summary of the change.\n<!-- unclosed")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_plain_body_without_link_stays_fail_closed():
    """No fence, no comment, no link: the gate still fails."""
    verdict = _verdict("Just a summary.")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_link_only_inside_a_fence_does_not_count():
    """The raw-search false green: a fenced link must not satisfy the gate."""
    verdict = _verdict("```\nCloses #6174\n```")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_refs_outside_fence_keeps_existing_reason():
    """Existing semantics: Refs without a waiver reports refs_only_without_waiver."""
    verdict = _verdict("Refs #6174")
    assert not verdict.passed
    assert verdict.reason == "refs_only_without_waiver"


def test_tilde_fence_around_decoy_then_real_link():
    """Tilde fences strip their content; the real link after them counts."""
    assert _verdict("~~~\nCloses #9999 decoy\n~~~\nCloses #6174").passed


def test_verify_rejects_forged_pass_for_fenced_link():
    """The verifier recomputes through the scanner and rejects a forged pass."""
    forged = {
        "title": "feat: x",
        "body": "```\nCloses #6174\n```",
        "labels": [],
        "passed": True,
        "reason": "closing_link_present",
    }
    assert not verify_closes_verdict(forged)


def test_verify_accepts_genuine_record_for_longer_closer():
    """The verifier inherits the grammar fix for a genuine record."""
    body = "```\ncode\n````\nCloses #6174"
    genuine = _verdict(body)
    record = {
        "title": "feat: x",
        "body": body,
        "labels": [],
        "passed": genuine.passed,
        "reason": genuine.reason,
    }
    assert verify_closes_verdict(record)


def test_empty_body_is_missing_issue_link():
    """An empty body is a valid str and simply has no link."""
    verdict = _verdict("")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


@pytest.mark.parametrize(
    "body",
    [
        "```\ncode\n````\nCloses #6174",
        "````\ncode\n```\nCloses #6174",
        "```\n<!-- unclosed\n```\nCloses #6174",
        "<!--\n```\nCloses #6174\n```\n-->\nCloses #6174",
        "```\nCloses #6174\n```",
        "> Example output: <!-- not closed\nCloses #6174",
        "> quoted ` tick here\nCloses #6174\nand another ` tick\n",
        "> ```sh\n> $ echo hi\n> ```\nCloses #6174",
        "<!-- author comment\n> -->\nCloses #6174",
    ],
)
def test_crlf_and_lf_bodies_get_identical_verdicts(body):
    """The scanner treats \\r\\n exactly like \\n."""
    assert _verdict(body) == _verdict(body.replace("\n", "\r\n"))


@pytest.mark.parametrize(
    ("body", "expected_reason"),
    [
        ("```\nCloses #6174\n```", "missing_issue_link"),
        ("<!-- Closes #6174 -->", "missing_issue_link"),
        ("> Closes #6174", "missing_issue_link"),
        ("```\nCloses #6174", "missing_issue_link"),
        ("```\ncode\n```\nCloses #6174", "closing_link_present"),
        ("<!-- note -->\nCloses #6174", "closing_link_present"),
        ("> quoted line\nCloses #6174", "closing_link_present"),
        ("> Example: <!-- open\nCloses #6174", "closing_link_present"),
        ("> quoted ` tick\nCloses #6174\nanother ` tick", "closing_link_present"),
        ("> ```sh\n> echo hi\n> ```\nCloses #6174", "closing_link_present"),
        ("<!-- open\n> -->\nCloses #6174", "missing_issue_link"),
    ],
    ids=[
        "link-in-fence",
        "link-in-comment",
        "link-in-quote",
        "link-in-unclosed-fence",
        "link-after-fence",
        "link-after-comment",
        "link-after-quote",
        "link-after-quoted-dangling-comment",
        "link-after-quoted-multiline-tick",
        "link-after-quoted-fence",
        "link-after-comment-closed-on-a-quote-line",
    ],
)
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_quote_fence_comment_matrix_has_the_same_expected_verdict_on_both_endings(
    body, expected_reason, newline
):
    """Equality alone is not enough: each probe pins the expected verdict on LF and CRLF."""
    verdict = _verdict(body.replace("\n", newline))
    assert verdict.reason == expected_reason


@pytest.mark.parametrize("body", [123, True, b"Closes #1"])
def test_non_string_body_raises_type_error(body):
    """DbC: non-string bodies are rejected before the scanner sees them."""
    with pytest.raises(TypeError):
        _verdict(body)


def test_none_body_follows_the_base_branch_contract():
    """Base branch (PR 6206) normalizes None to ''; keep that contract."""
    assert _verdict(None) == _verdict("")


def test_huge_fence_runs_are_handled_linearly():
    """10^4 backticks complete without backtracking blowup (suite speed is the assert)."""
    run = "`" * 10_000
    assert _verdict(f"{run}\ncode\n{run}\nCloses #6174").passed
    assert not _verdict(f"{run}\nCloses #6174").passed


def test_deep_marker_runs_do_not_recurse():
    """Comments do not nest: the first --> closes, and an unclosed run is fail-closed."""
    assert _verdict("<!-- " * 200 + "\n-->\nCloses #6174").passed
    assert not _verdict("<!-- " * 200).passed


@pytest.mark.parametrize("indent", [" ", "  ", "   "])
def test_indented_fence_closes_on_matching_indent(indent):
    """An opener indented 1-3 spaces closes on a closer with the same indent."""
    body = f"{indent}```\ncode\n{indent}```\nCloses #6174"
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_indented_closer_with_trailing_spaces_still_closes():
    """Trailing whitespace after an indented closer is not fence content."""
    body = "  ```\ncode\n  ```   \nCloses #6174"
    assert _verdict(body).passed


def test_fence_at_maximum_permitted_indent_closes():
    """Three spaces is the deepest indent the opener grammar permits."""
    assert _verdict("   ```\ncode\n   ```\nCloses #6174").passed


def test_closer_one_space_past_the_indent_limit_does_not_close():
    """A 4-space run is indented code, so the fence stays open over the link."""
    verdict = _verdict("   ```\ncode\n    ```\nCloses #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_opener_one_space_past_the_indent_limit_is_not_a_fence():
    """A 4-space run opens no fence, so the following link still counts."""
    assert _verdict("    ```\nCloses #6174").passed


def test_comment_opener_inside_inline_code_is_inert():
    """A literal ``<!--`` in a code span cannot swallow a link later on the line."""
    body = "Use the literal `<!--` marker here; Closes #6174"
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_real_comment_containing_a_link_does_not_count():
    """A link inside a real html comment stays non-counting."""
    verdict = _verdict("Summary of the change.\n<!-- Closes #6174 -->")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_same_line_without_the_code_span_hides_the_link():
    """Proves the code span is what keeps the comment marker inert."""
    verdict = _verdict("Use the literal <!-- marker here; Closes #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_str_subclass_is_accepted_as_str():
    """Existing _require_str accepts str subclasses; the scanner does too."""

    class Body(str):
        pass

    assert _verdict(Body("Closes #6174")).passed


# --- Indent subset: whitespace characters, one each, tabs not expanded -------


def test_fence_indented_with_one_tab_opens_and_closes():
    """A tab counts as one indent character, so a tabbed fence hides its link and closes."""
    inside = _verdict("\t```\nCloses #6174\n\t```")
    assert not inside.passed
    assert inside.reason == "missing_issue_link"
    after = _verdict("\t```\nCloses #9999\n\t```\nCloses #6174")
    assert after.passed
    assert after.reason == "closing_link_present"


def test_fence_indented_with_a_tab_and_spaces_opens_and_closes():
    """Mixed space/tab indent counts one per character, so two characters open a fence."""
    inside = _verdict(" \t```\nCloses #6174\n\t ```")
    assert not inside.passed
    assert inside.reason == "missing_issue_link"
    after = _verdict(" \t```\nCloses #9999\n\t ```\nCloses #6174")
    assert after.passed
    assert after.reason == "closing_link_present"


def test_fence_at_the_maximum_tab_indent_closes():
    """Three tab characters is exactly MAX_FENCE_INDENT: opener and closer agree."""
    inside = _verdict("\t\t\t```\nCloses #6174\n\t\t\t```")
    assert not inside.passed
    assert inside.reason == "missing_issue_link"
    after = _verdict("\t\t\t```\nCloses #9999\n\t\t\t```\nCloses #6174")
    assert after.passed
    assert after.reason == "closing_link_present"


def test_closer_one_tab_past_the_indent_limit_does_not_close():
    """A four-character tabbed indent is not a closer, so the fence hides the link."""
    verdict = _verdict("\t\t\t```\ncode\n\t\t\t\t```\nCloses #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_opener_one_tab_past_the_indent_limit_opens_no_fence():
    """Four tab characters open no fence, so the line after them is still scanned."""
    verdict = _verdict("\t\t\t\t```\nCloses #6174")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_unmatched_inline_tick_stays_literal():
    """Only a matched backtick pair is a code span; a stray tick hides nothing."""
    stranded = _verdict("Note the stray ` tick; Closes #6174")
    assert stranded.passed
    assert stranded.reason == "closing_link_present"
    paired = _verdict("Note the `Closes #6174` span")
    assert not paired.passed
    assert paired.reason == "missing_issue_link"


# --- Blockquote order: quotes are stripped before the scan, so they cannot
# --- leak forward and hide the author's own unquoted prose below them.


def test_dangling_comment_marker_in_a_quote_does_not_swallow_later_prose():
    """A quoted example ending in an unterminated <!-- must not eat the link after it."""
    body = "> Example output: <!-- not closed\nCloses #6174"
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_multiline_inline_tick_opened_in_a_quote_does_not_swallow_later_prose():
    """A backtick run inside a quote cannot pair with a later one across author prose."""
    body = "> quoted ` tick here\nCloses #6174\nand another ` tick\n"
    verdict = _verdict(body)
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_quoted_fence_cannot_swallow_later_prose():
    """A complete fenced example inside a quote hides nothing below it."""
    verdict = _verdict("> ```sh\n> $ echo hi\n> ```\nCloses #6174")
    assert verdict.passed
    assert verdict.reason == "closing_link_present"


def test_quote_lines_neither_open_nor_close_a_comment():
    """Chosen rule, fail-closed side: a comment opened in prose whose only --> sits on a
    quote line stays unclosed, so the rest of the body hides."""
    verdict = _verdict("<!-- author comment\n> -->\nCloses #6174")
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"
