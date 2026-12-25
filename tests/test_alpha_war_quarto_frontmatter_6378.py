"""Tests for multiline plain-scalar continuations and listing scope (#6354)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.alpha_war.quarto_frontmatter import (
    QuartoFrontmatterError,
    _reject_published_spans,
    parse_frontmatter_flags,
    validate_unpublished_frontmatter,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_GOOD = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
_EXPECTED = {"draft": True, "listing": False, "status": "do-not-publish"}
_FENCED_PREFIX = "\n$$\n```\n$$\n\n"


def _wrap_fenced(snippet: str) -> str:
    return _GOOD + _FENCED_PREFIX + "---\n" + snippet + "\n---\n\n```\n"


def _wrap_blockquote(snippet: str) -> str:
    quoted = "\n".join(f"> {line}" if line else ">" for line in snippet.split("\n"))
    return _GOOD + "\n> ---\n" + quoted + "\n> ---\n"


def _wrap_lazy_blockquote(snippet: str) -> str:
    return _GOOD + "\n> ---\n" + snippet + "\n---\n"


@pytest.mark.parametrize(
    ("wrapper_name", "wrapper"),
    [
        ("fenced", _wrap_fenced),
        ("blockquote", _wrap_blockquote),
        ("lazy_blockquote", _wrap_lazy_blockquote),
    ],
)
@pytest.mark.parametrize(
    ("snippet", "key"),
    [
        ("status: do-not-publish\n  published", "status"),
        ("draft: true\n  false", "draft"),
        ("listing: false\n  true", "listing"),
        ("status: do-not-publish\n\tpublished", "status"),
        ("draft: true\n\tfalse", "draft"),
        ("listing: false\n\ttrue", "listing"),
        ("status: do-not-publish\n\n  published", "status"),
        ("draft: true\n\n  false", "draft"),
        ("listing: false\n\n  true", "listing"),
    ],
)
def test_ascii_multiline_continuation_in_skipped_spans_is_rejected(
    wrapper_name: str,
    wrapper: object,
    snippet: str,
    key: str,
) -> None:
    """Indented YAML plain-scalar continuations after a safe line must fail closed."""
    assert callable(wrapper)
    doc: str = wrapper(snippet)
    with pytest.raises(ValueError, match=key):
        validate_unpublished_frontmatter(doc)


@pytest.mark.parametrize(
    ("wrapper_name", "wrapper"),
    [
        ("fenced", _wrap_fenced),
        ("lazy_blockquote", _wrap_lazy_blockquote),
    ],
)
@pytest.mark.parametrize(
    ("safe_line", "key"),
    [
        ("draft: true", "draft"),
        ("listing: false", "listing"),
        ("status: do-not-publish", "status"),
    ],
)
@pytest.mark.parametrize(
    "ws_line",
    [
        "  \u00a0",
        "  \u2003",
        "  \u3000",
        "\n  \u00a0",
    ],
    ids=["nbsp", "em-space", "ideographic-space", "blank-then-nbsp"],
)
def test_unicode_whitespace_continuation_in_skipped_spans_is_rejected(
    wrapper_name: str,
    wrapper: object,
    safe_line: str,
    key: str,
    ws_line: str,
) -> None:
    """Non-ASCII Unicode whitespace is nb-char in YAML, not a blank line (s-white)."""
    assert callable(wrapper)
    doc: str = wrapper(f"{safe_line}\n{ws_line}\ntitle: follow")
    with pytest.raises(ValueError, match=key):
        _reject_published_spans(doc)


def test_yaml_folds_unicode_nbsp_continuation_into_string_scalar() -> None:
    """Pin the YAML rule: indented U+00A0 folds onto the preceding plain scalar."""
    assert yaml.safe_load("draft: true\n  \u00a0\n") == {"draft": "true \xa0"}
    assert yaml.safe_load("listing: false\n  \u00a0\n") == {"listing": "false \xa0"}


@pytest.mark.parametrize(
    ("safe_line", "key"),
    [
        ("draft: true", "draft"),
        ("listing: false", "listing"),
        ("status: do-not-publish", "status"),
    ],
)
@pytest.mark.parametrize(
    "continuation",
    ["  True", "  False", "  .nan", "  .inf", "  -.inf", "  null"],
)
def test_literal_continuations_after_safe_line_are_rejected(
    safe_line: str,
    key: str,
    continuation: str,
) -> None:
    """Bool, NaN, inf, and null continuation tokens invalidate the safe match."""
    doc = _wrap_fenced(f"{safe_line}\n{continuation}")
    with pytest.raises(ValueError, match=key):
        _reject_published_spans(doc)


@pytest.mark.parametrize(
    ("body_frontmatter", "match"),
    [
        ("---\ndraft: true\n  false\nlisting: false\nstatus: do-not-publish\n---\n", "draft"),
        ("---\ndraft: true\nlisting: false\n  true\nstatus: do-not-publish\n---\n", "listing"),
        (
            "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n  published\n---\n",
            "status",
        ),
        ("---\ndraft: true\n  \u00a0\nlisting: false\nstatus: do-not-publish\n---\n", "draft"),
    ],
)
def test_top_level_multiline_continuations_fail(body_frontmatter: str, match: str) -> None:
    """Top-level multiline plain-scalar continuations fail validation."""
    with pytest.raises(ValueError, match=match):
        validate_unpublished_frontmatter(body_frontmatter)


@pytest.mark.parametrize(
    "span",
    [
        "---\ndraft: true\ntitle: Note\n---\n",
        "---\nlisting: false\ntitle: Note\n---\n",
        "---\nstatus: do-not-publish\ntitle: Note\n---\n",
        "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n",
        "---\ndraft: true\n...\n",
        "---\nlisting: false\n...\n",
        "---\nstatus: do-not-publish\n...\n",
        "---\r\ndraft: true\r\nlisting: false\r\nstatus: do-not-publish\r\n---\r\n",
        "---\r\ndraft: true\r\n...\r\n",
        "---\ndraft: true\n\n   \n\t\n\r\ntitle: Note\n---\n",
        "---\nlisting: false\n\n   \n\t\n---\n",
        "---\nstatus: do-not-publish\n\n   \n\t\n...\n",
        "---\ndraft: true\n",
        "---\nlisting: false\n\n   \n\t",
        "---\nstatus: do-not-publish",
    ],
    ids=[
        "draft-then-key",
        "listing-then-key",
        "status-then-key",
        "all-three-lf",
        "draft-dotdotdot",
        "listing-dotdotdot",
        "status-dotdotdot",
        "all-three-crlf",
        "draft-crlf-dotdotdot",
        "ascii-blanks-then-key",
        "ascii-blanks-then-dashes",
        "ascii-blanks-then-dotdotdot",
        "draft-eof",
        "listing-blanks-eof",
        "status-eof",
    ],
)
def test_genuine_safe_unpublished_lines_still_pass(span: str) -> None:
    """Allowlisted standalone values followed by key, fence, ASCII blanks, or EOF pass."""
    _reject_published_spans(_GOOD + _FENCED_PREFIX + span)


def test_validate_allows_clean_later_block_with_unpublished_values() -> None:
    """End-to-end validation keeps genuine standalone unpublished values green."""
    body = "\n---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
    assert validate_unpublished_frontmatter(_GOOD + body) == _EXPECTED


@pytest.mark.parametrize(
    "bad",
    [
        True,
        False,
        None,
        0,
        1,
        float("nan"),
        float("inf"),
        float("-inf"),
        b"---\ndraft: true\n---\n",
    ],
)
def test_non_str_inputs_raise_type_error(bad: object) -> None:
    """Public and span validators reject non-str inputs (bool, NaN, inf, bytes, None)."""
    with pytest.raises(TypeError, match="text must be a str"):
        _reject_published_spans(bad)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="text must be a str"):
        parse_frontmatter_flags(bad)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="text must be a str"):
        validate_unpublished_frontmatter(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("literal", [".nan", ".inf", "-.inf"])
def test_non_finite_scalars_raise_quarto_frontmatter_error(literal: str) -> None:
    """Non-finite floats are rejected in parse_frontmatter_flags."""
    doc = f"---\ndraft: true\nlisting: false\nstatus: do-not-publish\nmetric: {literal}\n---\n"
    with pytest.raises(QuartoFrontmatterError, match="non-finite"):
        parse_frontmatter_flags(doc)


@pytest.mark.parametrize(
    "spelling",
    ["True", "False", '"true"', '"false"', "yes", "no", "1", "0"],
)
def test_noncanonical_bool_spellings_raise_quarto_frontmatter_error(spelling: str) -> None:
    """Non-canonical bool spellings on draft and listing raise QuartoFrontmatterError."""
    for key in ("draft", "listing"):
        doc = f"---\n{key}: {spelling}\n---\n"
        with pytest.raises(QuartoFrontmatterError):
            parse_frontmatter_flags(doc)


def test_parse_frontmatter_flags_docstring_notes_listing_scope() -> None:
    """Docstring documents that listing enforces publish-flag bool syntax."""
    doc = parse_frontmatter_flags.__doc__
    assert doc is not None
    assert "listing" in doc
    assert "resources/articles.qmd" in doc
    assert "boolean" in doc.lower() or "bool" in doc.lower()


def test_parse_frontmatter_flags_rejects_general_listing_mapping_and_articles_qmd() -> None:
    """General Quarto listing configuration mappings intentionally raise."""
    mapping_doc = "---\ntitle: Index\nlisting:\n  type: default\n  contents: '*.qmd'\n---\n"
    with pytest.raises(QuartoFrontmatterError, match="listing"):
        parse_frontmatter_flags(mapping_doc)
    articles_text = (_REPO_ROOT / "resources" / "articles.qmd").read_text(encoding="utf-8")
    with pytest.raises(QuartoFrontmatterError, match="listing"):
        parse_frontmatter_flags(articles_text)
