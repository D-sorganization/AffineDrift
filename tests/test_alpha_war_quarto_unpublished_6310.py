"""Quoted-bool contract for ``parse_frontmatter_flags`` (#6310, Option A).

The parser must reject quoted ``draft``/``listing`` booleans instead of
returning them as strings, while the unpublished guard keeps failing
closed on every malformed fixture.
"""

from __future__ import annotations

import pytest

from src.alpha_war import quarto_unpublished as guard_module
from src.alpha_war.quarto_unpublished import (
    parse_frontmatter_flags,
    validate_unpublished_frontmatter,
)

GOOD = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\nbody\n"


def _with(flag_line: str) -> str:
    return GOOD.replace("draft: true\n", f"{flag_line}\n")


def test_quoted_true_rejected() -> None:
    with pytest.raises(ValueError, match=r"draft.*quoted boolean.*true"):
        parse_frontmatter_flags(_with("draft: 'true'"))


def test_quoted_false_rejected() -> None:
    with pytest.raises(ValueError, match=r"listing.*quoted boolean.*false"):
        parse_frontmatter_flags(GOOD.replace("listing: false", "listing: 'false'"))


@pytest.mark.parametrize("spelling", ["'True'", "'False'", "'TRUE'", '"true"'])
def test_quoted_capitalised_or_double_quoted_rejected(spelling: str) -> None:
    with pytest.raises(ValueError, match="quoted boolean"):
        parse_frontmatter_flags(_with(f"draft: {spelling}"))


def test_unquoted_bools_parse_as_bool() -> None:
    flags = parse_frontmatter_flags(GOOD)
    assert type(flags["draft"]) is bool and flags["draft"] is True
    assert type(flags["listing"]) is bool and flags["listing"] is False


@pytest.mark.parametrize(
    "line",
    [
        "draft: 1",
        "draft: 0",
        "draft: yes",
        "draft: no",
        "draft: on",
        "draft: off",
        "draft: ''",
        "draft: null",
        "draft: ~",
        "draft:",
        "draft: 'maybe'",
        "draft: maybe",
        "draft: True",
        "draft: FALSE",
        "draft: TrUe",
        "draft: .nan",
        "draft: .inf",
        "draft: [true]",
        "draft: {x: 1}",
    ],
)
def test_noncanonical_draft_spellings_rejected(line: str) -> None:
    with pytest.raises(ValueError, match="draft"):
        parse_frontmatter_flags(_with(line))


def test_absent_flags_are_not_bool_errors() -> None:
    flags = parse_frontmatter_flags("---\ntitle: hello\n---\nbody\n")
    assert flags == {"title": "hello"}


def test_no_frontmatter_is_not_a_bool_error() -> None:
    with pytest.raises(ValueError, match="missing YAML frontmatter"):
        parse_frontmatter_flags("body without frontmatter\n")


@pytest.mark.parametrize("bad", [True, 1, 1.5, None, b"---\ndraft: true\n---\n"])
def test_wrong_type_input_rejected(bad: object) -> None:
    with pytest.raises(TypeError):
        parse_frontmatter_flags(bad)  # type: ignore[arg-type]


def test_duplicate_bad_spelling_rejected() -> None:
    with pytest.raises(ValueError, match="quoted boolean"):
        parse_frontmatter_flags("---\ndraft: true\ndraft: 'true'\n---\nbody\n")


def test_deeply_nested_value_is_typed_refusal() -> None:
    nested = "[" * 400 + "]" * 400
    with pytest.raises(ValueError, match="draft"):
        parse_frontmatter_flags(_with(f"draft: {nested}"))


def test_documented_exception_set_matches_observed() -> None:
    """T-DOC: every rejected spelling token is named in the docstring."""
    doc = parse_frontmatter_flags.__doc__ or ""
    assert "Rejected spellings:" in doc
    for token in (
        "quoted 'true'/'false'",
        "'True'/'False'",
        "yes/no/on/off",
        "1/0",
        "''",
        "null/~",
        "'maybe'",
        ".nan/.inf",
        "list/mapping",
    ):
        assert token in doc


@pytest.mark.parametrize(
    "text",
    [
        GOOD.replace("draft: true", "draft: 'true'"),
        GOOD.replace("listing: false", "listing: 'false'"),
        GOOD.replace("draft: true", "draft: 1"),
        GOOD.replace("listing: false", "listing: yes"),
        GOOD.replace("status: do-not-publish", "status: published"),
        "---\ndraft: true\nlisting: false\n---\nbody\n",
        "no frontmatter\n",
        GOOD.replace("draft: true", "draft: [true]"),
        GOOD.replace("draft: true", "draft: ''"),
        GOOD.replace("draft: true", "draft: null"),
    ],
)
def test_guard_verdict_unchanged_by_parser_option(text: str) -> None:
    """Pre-change guard table: only the good fixture publishes."""
    with pytest.raises(ValueError):
        validate_unpublished_frontmatter(text)
    assert validate_unpublished_frontmatter(GOOD)["draft"] is True


def test_forged_flags_cannot_bypass_guard() -> None:
    """A forged mapping claiming draft bools does not change the verdict."""
    forged = {"draft": True, "listing": False, "status": "do-not-publish"}
    assert forged["draft"] is True  # the forged record itself looks fine
    with pytest.raises(ValueError, match="quoted boolean"):
        validate_unpublished_frontmatter(_with("draft: 'true'"))
    assert "parse_frontmatter_flags" in guard_module.__all__


@pytest.mark.parametrize(
    ("flags", "match"),
    [
        ("<<: {draft: yes, listing: off}", "merge key"),
        ("<<: {draft: 'true', listing: 'false'}", "merge key"),
        ("draft: |-\n  true\nlisting: false", "draft.*block scalar"),
        ("draft: >-\n  true\nlisting: false", "draft.*block scalar"),
        ("draft: !!str true\nlisting: false", "draft.*tag"),
        # The non-specific tag ``!`` makes a plain scalar a string (YAML spec),
        # but PyYAML's composer resolves it as if no tag had been written.
        ("draft: ! true\nlisting: false", "draft.*non-bool tag"),
        ("draft: true\nlisting: ! false", "listing.*non-bool tag"),
        ("draft: ! true\nlisting: ! false", "draft.*non-bool tag"),
        ("draft: !<!> true\nlisting: false", "draft.*non-bool tag"),
        ("draft: !\n  true\nlisting: false", "draft.*non-bool tag"),
        ("draft: &a ! true\nlisting: false", "draft.*non-bool tag"),
        ("x: &a ! true\ndraft: *a\nlisting: false", "draft.*non-bool tag"),
        ("draft: true\ndraft: ! true\nlisting: false", "draft.*non-bool tag"),
        ("! <<: {draft: true, listing: false}", "merge key"),
    ],
)
def test_indirect_bool_spellings_rejected(flags: str, match: str) -> None:
    text = GOOD.replace("draft: true\nlisting: false", flags)
    with pytest.raises(ValueError, match=match):
        parse_frontmatter_flags(text)
    with pytest.raises(ValueError, match=match):
        validate_unpublished_frontmatter(text)


@pytest.mark.parametrize(
    "flags",
    [
        "draft: true\nlisting: false",
        "draft: !!bool true\nlisting: !!bool false",
        "x: &a true\ndraft: *a\nlisting: false",
        "! draft: true\nlisting: false",
        "draft: true\nlisting: false\nmeta: {draft: ! true, listing: 'false'}",
        "draft: true\nlisting: false\nformat:\n  html:\n    draft: false",
        "draft: true\nlisting: false\ntitle: ! true",
    ],
)
def test_legitimate_bool_spellings_still_accepted(flags: str) -> None:
    """Refusing ``!`` on a flag value leaves every accepted control alone."""
    text = GOOD.replace("draft: true\nlisting: false", flags)
    result = validate_unpublished_frontmatter(text)
    assert result["draft"] is True
    assert result["listing"] is False
