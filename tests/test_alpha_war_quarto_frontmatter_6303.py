"""Frontmatter edge cases for the unpublished guard (#6303).

Pins the clean-room spec (band2-affinedrift-20261223-6668): BOM, CRLF,
HTML-comment markers, indented dash runs, empty-vs-absent blocks, duplicate keys
(the forged-record shape) and non-finite scalars. The public entry point
under test is ``validate_unpublished_frontmatter`` on ``main``; a valid
document needs ``draft: true``, ``listing: false`` and
``status: do-not-publish``.
"""

from __future__ import annotations

import pytest

from src.alpha_war.quarto_unpublished import validate_unpublished_frontmatter

_GOOD = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\nbody\n"
_EXPECTED = {"draft": True, "listing": False, "status": "do-not-publish"}


def test_bom_prefix_recognises_block() -> None:
    assert validate_unpublished_frontmatter("\ufeff" + _GOOD) == _EXPECTED


def test_crlf_twin_parses_identically_to_lf() -> None:
    crlf = _GOOD.replace("\n", "\r\n")
    assert validate_unpublished_frontmatter(crlf) == _EXPECTED
    assert validate_unpublished_frontmatter(crlf) == validate_unpublished_frontmatter(_GOOD)


def test_dotdotdot_close_delimiter_closes_block() -> None:
    text = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n...\nbody\n"
    assert validate_unpublished_frontmatter(text) == _EXPECTED


def test_empty_block_is_mapping_error_not_missing() -> None:
    with pytest.raises(ValueError, match="must be a YAML mapping"):
        validate_unpublished_frontmatter("---\n---\nbody\n")


def test_comment_only_block_is_mapping_error() -> None:
    with pytest.raises(ValueError, match="must be a YAML mapping"):
        validate_unpublished_frontmatter("---\n# only a comment\n---\nbody\n")


def test_absent_block_is_missing_even_with_later_body_rule() -> None:
    with pytest.raises(ValueError, match="missing YAML frontmatter block"):
        validate_unpublished_frontmatter("# Heading\n\ntext\n\n---\n\nrule\n")


def test_leading_blank_lines_are_not_a_block() -> None:
    with pytest.raises(ValueError, match="missing YAML frontmatter block"):
        validate_unpublished_frontmatter("\n\n" + _GOOD)


def test_commented_out_block_before_real_block_is_not_harvested() -> None:
    text = "<!--\n---\ndraft: false\n---\n-->\n" + _GOOD
    with pytest.raises(ValueError, match="missing YAML frontmatter block"):
        validate_unpublished_frontmatter(text)


def test_indented_dash_run_in_block_scalar_does_not_close_block() -> None:
    text = (
        "---\n"
        "draft: true\n"
        "note: |\n"
        "  <!--\n"
        "  ---\n"
        "  -->\n"
        "listing: false\n"
        "status: do-not-publish\n"
        "---\n"
        "body\n"
    )
    flags = validate_unpublished_frontmatter(text)
    assert flags == {**_EXPECTED, "note": "<!--\n---\n-->\n"}


@pytest.mark.parametrize(
    ("line", "extra"),
    [('title: "a <!-- b"', {"title": "a <!-- b"}), ("# <!-- todo", {})],
)
def test_comment_opener_in_yaml_text_does_not_hide_closing_fence(
    line: str, extra: dict[str, str]
) -> None:
    text = f"---\n{line}\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\nbody\n"
    assert validate_unpublished_frontmatter(text) == {**_EXPECTED, **extra}


def test_column_zero_dash_inside_quoted_comment_is_typed_yaml_error() -> None:
    # YAML itself reads a column-0 ``---`` inside a quoted scalar as a
    # document separator, so this shape is malformed YAML: the guard must
    # refuse it typed, never silently accept a truncated verdict.
    text = (
        "---\n"
        "draft: true\n"
        'note: "<!--\n'
        "---\n"
        'still the note -->"\n'
        "listing: false\n"
        "status: do-not-publish\n"
        "---\n"
        "body\n"
    )
    with pytest.raises(ValueError, match="frontmatter is not valid YAML"):
        validate_unpublished_frontmatter(text)


def test_body_rule_and_comment_after_close_are_ignored() -> None:
    text = _GOOD + "\n----\n\n<!--\n---\nbroken: [\n-->\n"
    assert validate_unpublished_frontmatter(text) == _EXPECTED


def test_second_block_publishing_after_close_is_refused() -> None:
    # Pandoc merges later metadata blocks, so this document publishes (#6269).
    text = _GOOD + "---\ndraft: false\n---\n"
    with pytest.raises(ValueError, match="body mentions 'draft'"):
        validate_unpublished_frontmatter(text)


def test_commented_key_inside_block_is_ignored() -> None:
    text = (
        "---\n# draft: false\n# listing: true\ndraft: true\n"
        "listing: false\nstatus: do-not-publish\n---\nbody\n"
    )
    assert validate_unpublished_frontmatter(text) == _EXPECTED


def test_multiline_plain_scalar_ends_at_true_close() -> None:
    text = (
        "---\nnote: first\n  second\ndraft: true\nlisting: false\n"
        "status: do-not-publish\n---\nbody\n"
    )
    flags = validate_unpublished_frontmatter(text)
    assert flags["note"] == "first second"
    assert flags["draft"] is True


def test_non_ascii_value_preserved_codepoint_for_codepoint() -> None:
    title = "caf\u00e9 \u2014 \u4e2d\u6587"
    text = (
        f"---\ntitle: {title}\ndraft: true\nlisting: false\n" "status: do-not-publish\n---\nbody\n"
    )
    assert validate_unpublished_frontmatter(text)["title"] == title


def test_duplicate_key_refused_not_last_wins_forged_record() -> None:
    # Forged-record shape: a reader sees the first value, safe_load the last.
    text = "---\ndraft: false\ndraft: true\nlisting: false\n" "status: do-not-publish\n---\nbody\n"
    with pytest.raises(ValueError, match="duplicate key 'draft'"):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        ("meta:\n  a: 1\n  a: 2\n", "a"),
        ("meta: {a: 1, a: 2}\n", "a"),
        ("items:\n  - k: 1\n    k: 2\n", "k"),
    ],
)
def test_nested_duplicate_key_refused_not_last_wins(extra: str, key: str) -> None:
    text = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n" f"{extra}---\nbody\n"
    with pytest.raises(ValueError, match=f"duplicate key '{key}'"):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize("literal", [".nan", ".inf", "-.inf"])
def test_non_finite_scalar_refused(literal: str) -> None:
    text = (
        f"---\ndraft: true\nlisting: false\nstatus: do-not-publish\n"
        f"score: {literal}\n---\nbody\n"
    )
    with pytest.raises(ValueError, match="non-finite"):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize("bad", [None, True, 1, b"---\ndraft: true\n---\n"])
def test_non_text_input_is_typed_refusal(bad: object) -> None:
    with pytest.raises(TypeError, match="text must be a str"):
        validate_unpublished_frontmatter(bad)  # type: ignore[arg-type]
