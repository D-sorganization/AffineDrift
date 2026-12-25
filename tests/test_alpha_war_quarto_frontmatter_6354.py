"""Pins multiline plain-scalar continuations after a safe line (#6354).

Exact-head-review follow-up to #6296: the ``_reject_published_spans`` allowlist
masks only a raw, unescaped column-0 unpublished assignment, so an indented
plain-scalar continuation on the following line must keep the mention visible
and refused. The guard landed in #6296's final round; these tests pin it (the
mutant that drops the next-line check reddens every refusal row here) and the
documented ``listing`` scope of ``parse_frontmatter_flags``.
"""

from __future__ import annotations

import pytest

from src.alpha_war.quarto_frontmatter import parse_frontmatter_flags
from src.alpha_war.quarto_unpublished import validate_unpublished_frontmatter

_GOOD = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\nbody\n"
_EXPECTED = {"draft": True, "listing": False, "status": "do-not-publish"}


def _hidden(inner: str) -> str:
    """Return a valid draft whose body hides ``inner`` behind a rule ``---``.

    An unclosed ``---`` after a blank line is a horizontal rule skipped by
    ``_later_blocks``, so only ``_reject_published_spans`` can see the block.
    """
    return _GOOD + "\n" + inner


@pytest.mark.parametrize(
    ("assignment", "key"),
    [
        ("draft: true\n  false\n", "draft"),
        ("listing: false\n  true\n", "listing"),
        ("status: do-not-publish\n  published\n", "status"),
    ],
)
def test_continuation_after_safe_line_is_refused(assignment: str, key: str) -> None:
    with pytest.raises(ValueError, match=f"body mentions '{key}'"):
        validate_unpublished_frontmatter(_hidden(f"---\n{assignment}"))


@pytest.mark.parametrize("continuation", ["  .nan\n", "  .inf\n", "  -.inf\n", "  null\n"])
def test_status_continuation_variants_are_refused(continuation: str) -> None:
    text = _hidden(f"---\nstatus: do-not-publish\n{continuation}")
    with pytest.raises(ValueError, match="body mentions 'status'"):
        validate_unpublished_frontmatter(text)


def test_tab_continuation_and_blank_separator_are_refused() -> None:
    for text in (
        _hidden("---\nstatus: do-not-publish\n\tpublished\n"),
        _hidden("---\nstatus: do-not-publish\n\n  published\n"),
    ):
        with pytest.raises(ValueError, match="body mentions 'status'"):
            validate_unpublished_frontmatter(text)


def test_quoted_or_capital_head_with_continuation_is_refused() -> None:
    for text in (
        _hidden('---\nstatus: "do-not-publish"\n  published\n'),
        _hidden("---\ndraft: True\n  false\n"),
    ):
        with pytest.raises(ValueError, match="body mentions"):
            validate_unpublished_frontmatter(text)


def test_blockquote_span_continuation_is_refused() -> None:
    text = _GOOD + "\n> ---\n> status: do-not-publish\n>   published\n> ---\n"
    with pytest.raises(ValueError, match="body mentions 'status'"):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize("inner", ["draft: true\n  false\n", "listing: false\n  true\n"])
def test_unclosed_math_code_fence_span_is_typed_refusal(inner: str) -> None:
    # The #6296 review example: the span never reaches the allowlist because
    # the unclosed fence itself is a typed refusal.
    text = _GOOD + "\n$$\n```\n$$\n---\n" + inner + "---\ntail\n"
    with pytest.raises(ValueError, match="code fence before frontmatter .* never closed"):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize(
    ("prefix", "assignment", "refusal"),
    [
        ("", "draft: true\n  false", r"boolean 'true false' is not accepted"),
        (
            "draft: true\n",
            "listing: false\n  true",
            r"boolean 'false true' is not accepted",
        ),
        (
            "draft: true\nlisting: false\n",
            "status: do-not-publish\n  published",
            r"frontmatter 'status' must be 'do-not-publish'",
        ),
    ],
)
def test_top_level_continuation_is_refused(prefix: str, assignment: str, refusal: str) -> None:
    text = f"---\n{prefix}{assignment}\n---\nbody\n"
    with pytest.raises(ValueError, match=refusal):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize(
    "inner",
    [
        "---\nstatus: do-not-publish\n",
        "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n",
        "---\nstatus: do-not-publish\n\ntitle: x\n",
    ],
)
def test_standalone_safe_lines_still_pass(inner: str) -> None:
    assert validate_unpublished_frontmatter(_hidden(inner)) == _EXPECTED


def test_listing_configuration_mapping_is_refused() -> None:
    # The scope note pinned with the #6354 docstring change: a general Quarto
    # listing configuration (as in resources/articles.qmd) fails the strict
    # listing boolean rule, not just the alpha-war drafts.
    text = "---\ndraft: true\nlisting:\n  contents: [a.qmd]\nstatus: do-not-publish\n---\nbody\n"
    with pytest.raises(ValueError, match="listing: boolean must be unquoted true/false"):
        validate_unpublished_frontmatter(text)


def test_parse_flags_docstring_notes_listing_scope() -> None:
    doc = parse_frontmatter_flags.__doc__ or ""
    assert "resources/articles.qmd" in doc
