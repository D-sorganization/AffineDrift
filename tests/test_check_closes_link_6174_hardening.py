"""Failing-first hardening tests for the closes-link gate (#6174, PR #6206).

The exact-head review at c7d48818 confirmed the Refs word boundary and the
bare ``closes-waiver`` label, and left three blockers: the fenced-block
sanitizer backtracked quadratically on one long backtick line, a target list
that starts with a separator produced a false pass, and the change fragment
still claimed a waiver needs ``Refs``.

The fenced-block tests pin a CommonMark subset: an opening fence is 0-3
whitespace characters of indent plus a run of at least three backticks or
tildes, a closing fence is the same character with a run at least as long as
the opener and nothing but spaces or tabs after it, and an unclosed fence
runs to the end of the body.
"""

import random
import time
from pathlib import Path

import pytest

from scripts.check_closes_link import MAX_BODY_LEN, evaluate_closes_link, sanitize_markdown
from shared_scripts.changes_fragment import load_fragment

FRAGMENT = (
    Path(__file__).resolve().parents[1]
    / "changes"
    / "6174-enforce-closes-link-gate-semantics-strip.md"
)


def _evaluate(body):
    return evaluate_closes_link(title="feat: x", body=body, labels=())


@pytest.mark.parametrize(
    "body",
    [
        "```\nCloses #6174\n```",
        "~~~~\nResolves #6174\n~~~~",
        "```text\nCloses #6174\n```",
        "```\r\nFixes #6174\r\n```\r\n",
        "   ```\nCloses #6174\n   ```",
        "```\nCloses #6174\n```   ",
        "```\nCloses #6174",
        "````\n```\nCloses #6174\n````",
        "~~~~\nCloses #6174\n```\n~~~~",
        "    ```\nCloses #6174\n    ```",
    ],
)
def test_fenced_blocks_hide_their_contents(body):
    """Every fenced-block spelling above hides the Closes link it contains."""
    assert not _evaluate(body).passed


def test_a_longer_closing_fence_ends_the_block():
    """CommonMark: the closing fence must be at least as long as the opener."""
    body = "```\nCloses #6174\n````\nCloses #6175"
    assert _evaluate(body).passed


def test_a_shorter_fence_run_is_content_not_a_closer():
    """A run shorter than the opener never closes the block."""
    assert not _evaluate("````\n```\nCloses #6174\n````").passed


def test_backticks_in_a_backtick_info_string_do_not_open_a_fence():
    """CommonMark: a backtick fence's info string may not contain backticks."""
    assert _evaluate("```code``` Closes #6175").passed


def test_sanitize_markdown_is_total_on_adversarial_inputs():
    """DbC: the sanitizer is a total function and never grows its input."""
    samples = [
        "",
        "`",
        "```",
        "```\r\n",
        "```\r",
        "~~~~\n```",
        "```\n```\n```",
        "<!--",
        "<!-- ```",
        "``` <!--",
        "> ```",
        "\x00`\n```\x00",
        "```" + "`" * 64,
        ("```\n" * 3) + "Closes #6174",
    ]
    rng = random.Random(6174)  # noqa: S311 -- deterministic fuzz seed, not cryptography.
    alphabet = "`~<>-! \t\n\r#abc\x00"
    samples.extend(
        "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 80))) for _ in range(200)
    )
    for sample in samples:
        result = sanitize_markdown(sample)
        assert isinstance(result, str)
        assert len(result) <= len(sample)


@pytest.mark.parametrize("char", ["`", "~"])
def test_sanitizing_a_maximum_length_body_finishes_far_inside_the_job_timeout(char):
    """A hostile maximum-length body must not make the 5-minute job hang."""
    body = char * MAX_BODY_LEN
    started = time.monotonic()
    sanitize_markdown(body)
    assert time.monotonic() - started < 2.0


@pytest.mark.parametrize(
    "body",
    [
        "Closes and#6174",
        "Closes , #6174",
        "Closes 42, and #6174",
    ],
)
def test_a_target_list_starting_with_a_separator_never_passes(body):
    """GitHub closes none of these, so a false pass is worse than a false red."""
    verdict = _evaluate(body)
    assert not verdict.passed
    assert verdict.reason == "missing_issue_link"


def test_a_target_list_led_by_a_valid_target_still_passes():
    """Anchoring the split keeps genuine multi-target lists working."""
    assert _evaluate("Closes #6174 and #6175").passed


def test_change_fragment_describes_the_waiver_as_an_exemption():
    """The fragment feeds the SPEC.md row, so it must match the live semantics."""
    summary = load_fragment(FRAGMENT).summary
    assert "waiver needs Refs" not in summary
    assert "closes-waiver" in summary
