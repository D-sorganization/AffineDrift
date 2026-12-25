"""Typed YAML errors for Quarto frontmatter parsing (#6269).

A malformed later metadata block must raise ``QuartoFrontmatterError``
instead of being silently skipped, so the unpublished guard fails loudly.
"""

from __future__ import annotations

import pytest
import yaml

from src.alpha_war.quarto_frontmatter import (
    QuartoFrontmatterError,
    parse_frontmatter_flags,
    validate_unpublished_frontmatter,
)

GOOD_FRONTMATTER = (
    "---\ntitle: Alpha War\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
)
MALFORMED_LATER = "---\ntitle: ok\ndraft: true\n---\n" "---\ntitle: [unclosed\n---\n" "Body text.\n"


def test_malformed_later_block_raises_not_skips() -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(MALFORMED_LATER)
    assert excinfo.value.block_index == 1
    assert excinfo.value.line_offset == 5
    assert excinfo.value.parser_message


def test_malformed_first_block_raises_typed_error() -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags("---\ntitle: [unclosed\n---\n")
    assert excinfo.value.block_index == 0
    assert excinfo.value.line_offset == 1
    assert excinfo.value.parser_message


def test_missing_closing_fence_first_block_raises() -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags("---\ntitle: x\n")
    assert excinfo.value.block_index == 0


def test_missing_closing_fence_later_block_raises() -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(GOOD_FRONTMATTER + "---\ntitle: later\n")
    assert excinfo.value.block_index == 1


def test_duplicate_keys_last_wins_for_valid_blocks() -> None:
    doc = GOOD_FRONTMATTER + "---\ntitle: Later Title\ndraft: false\n---\n"
    flags = parse_frontmatter_flags(doc)
    assert flags["title"] == "Later Title"
    assert flags["draft"] is False


@pytest.mark.parametrize(
    "block",
    ["\n", "- a\n- b\n", "just text\n", "~\n", "42\n"],
)
def test_non_mapping_first_block_raises(block: str) -> None:
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags(f"---\n{block}---\n")


@pytest.mark.parametrize(
    "block",
    ["\n", "- a\n- b\n", "just text\n", "~\n"],
)
def test_non_mapping_later_block_raises(block: str) -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(GOOD_FRONTMATTER + f"---\n{block}---\n")
    assert excinfo.value.block_index == 1


@pytest.mark.parametrize(
    "gap",
    ["", "\n", "   \n", "\n\n"],
)
def test_empty_later_block_raises_not_skips(gap: str) -> None:
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(GOOD_FRONTMATTER + f"---\n{gap}---\n")
    assert excinfo.value.block_index == 1
    assert "mapping" in str(excinfo.value)


@pytest.mark.parametrize(
    "doc",
    [
        "---\ntitle: first\ntitle: second\ndraft: true\n---\n",
        GOOD_FRONTMATTER + "---\ndraft: false\ndraft: true\n---\n",
        GOOD_FRONTMATTER.replace("draft: true\n", "draft: false\ndraft: true\n"),
    ],
    ids=["first-block-dup", "later-block-dup-draft", "forged-first-block-dup"],
)
def test_duplicate_key_within_one_block_raises(doc: str) -> None:
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags(doc)


def test_empty_block_raises() -> None:
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags("---\n\n---\n")


@pytest.mark.parametrize(
    "body",
    [
        "\nIntro.\n\n---\n\nNote: a: b\n",
        "\n---\n\nProse: with: colons\n\n---\n\nMore.\n",
        "\nHeading\n---\nText: a: b\n",
        "\n```yaml\n\n---\ntitle: [unclosed\n```\n",
    ],
    ids=["single-rule", "paired-rules", "setext-heading", "code-fence"],
)
def test_body_horizontal_rules_are_not_metadata(body: str) -> None:
    assert parse_frontmatter_flags(GOOD_FRONTMATTER + body)["title"] == "Alpha War"


def test_crlf_parity_with_lf() -> None:
    crlf = MALFORMED_LATER.replace("\n", "\r\n")
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(crlf)
    assert excinfo.value.block_index == 1
    assert excinfo.value.line_offset == 5
    good_crlf = GOOD_FRONTMATTER.replace("\n", "\r\n")
    assert parse_frontmatter_flags(good_crlf) == parse_frontmatter_flags(GOOD_FRONTMATTER)


def test_bom_prefix_parity() -> None:
    assert parse_frontmatter_flags("\ufeff" + GOOD_FRONTMATTER) == parse_frontmatter_flags(
        GOOD_FRONTMATTER
    )


@pytest.mark.parametrize("bad", [None, b"---\ndraft: true\n---\n", 42, ["---"]])
def test_wrong_type_argument_raises_type_error(bad: object) -> None:
    with pytest.raises(TypeError):
        parse_frontmatter_flags(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("text", ["", "   \n\t\n", "no frontmatter here\n"])
def test_empty_or_missing_block_raises(text: str) -> None:
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags(text)


@pytest.mark.parametrize("literal", [".nan", "-.inf", ".inf"])
def test_nonfinite_numeric_value_raises(literal: str) -> None:
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags(f"---\ndraft: true\nscore: {literal}\n---\n")


def test_nonfinite_later_block_raises_with_index() -> None:
    doc = GOOD_FRONTMATTER + "---\nscore: .nan\n---\n"
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(doc)
    assert excinfo.value.block_index == 1


def test_alias_cycle_raises_typed_error_not_hang() -> None:
    doc = "---\ndraft: true\nnode: &x {self: *x}\n---\n"
    with pytest.raises(QuartoFrontmatterError):
        parse_frontmatter_flags(doc)


def test_bool_flag_is_real_bool_not_int() -> None:
    flags = parse_frontmatter_flags(GOOD_FRONTMATTER)
    assert flags["draft"] is True
    assert type(flags["draft"]) is bool


def test_validate_rejects_int_where_bool_required() -> None:
    bad = GOOD_FRONTMATTER.replace("draft: true", "draft: 1")
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(bad)


def test_validate_accepts_good_and_rejects_forged_later_flip() -> None:
    validate_unpublished_frontmatter(GOOD_FRONTMATTER)
    forged = GOOD_FRONTMATTER + "\nBody.\n\n---\ndraft: false\n---\n"
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(forged)


def test_forged_later_malformed_block_fails_validation() -> None:
    forged = GOOD_FRONTMATTER + "---\ntitle: [unclosed\n---\n"
    with pytest.raises(QuartoFrontmatterError):
        validate_unpublished_frontmatter(forged)


def test_error_constructor_validates_contract() -> None:
    with pytest.raises(TypeError):
        QuartoFrontmatterError("m", block_index=True, line_offset=1, parser_message="p")
    with pytest.raises(ValueError):
        QuartoFrontmatterError("m", block_index=-1, line_offset=1, parser_message="p")
    with pytest.raises(ValueError):
        QuartoFrontmatterError("m", block_index=0, line_offset=0, parser_message="p")
    with pytest.raises(TypeError):
        QuartoFrontmatterError("m", block_index=0, line_offset=1, parser_message=3)  # type: ignore[arg-type]
    err = QuartoFrontmatterError("m", block_index=2, line_offset=7, parser_message="p")
    assert isinstance(err, ValueError)
    assert (err.block_index, err.line_offset, err.parser_message) == (2, 7, "p")


@pytest.mark.parametrize(
    ("line", "cause"),
    [
        ("date: 2026-13-45", ValueError),
        ("n: !!int abc", ValueError),
        ("n: !!bool abc", KeyError),
        ('n: !!int ""', IndexError),
        ("n: !!timestamp abc", AttributeError),
    ],
)
@pytest.mark.parametrize("block_index", [0, 1])
def test_constructor_failures_raise_typed_error(
    line: str, cause: type[Exception], block_index: int
) -> None:
    doc = (GOOD_FRONTMATTER if block_index else "") + f"---\n{line}\n---\n"
    with pytest.raises(QuartoFrontmatterError) as excinfo:
        parse_frontmatter_flags(doc)
    assert excinfo.value.block_index == block_index
    assert excinfo.value.parser_message
    assert isinstance(excinfo.value.__cause__, cause)


@pytest.mark.parametrize(
    "doc",
    [
        GOOD_FRONTMATTER + "\n---\nJust prose here.\n",
        GOOD_FRONTMATTER + "\n<!--\n\n---\ndraft: false\n-->\n\nBody.\n",
        GOOD_FRONTMATTER.removesuffix("---\n") + "...\nBody.\n",
    ],
    ids=["rule-then-prose", "html-comment", "dots-close-first-block"],
)
def test_pandoc_accepted_shapes_parse(doc: str) -> None:
    assert parse_frontmatter_flags(doc)["draft"] is True


FLIP = "\n---\ndraft: false\n---\n"


@pytest.mark.parametrize(
    "body",
    [
        "\n``` not a fence ```\n" + FLIP,
        "\n```\n" + FLIP,
        "\n~~~\n" + FLIP,
        "\n```\ncode\n```\n---\ndraft: false\n---\n",
        "\n<!-- note -->\n---\ndraft: false\n---\n",
        "\nUse `<!--` here.\n" + FLIP + "-->\n",
        "\n<!-- never closed\n" + FLIP,
        "\n```\n<!--\n```\n" + FLIP + "-->\n",
    ],
    ids=[
        "inline-code",
        "unclosed-backtick-fence",
        "unclosed-tilde-fence",
        "block-after-code-fence",
        "block-after-comment",
        "inline-code-comment-opener",
        "unclosed-comment",
        "comment-opener-in-code",
    ],
)
def test_later_block_is_not_hidden(body: str) -> None:
    with pytest.raises(ValueError, match="draft|fence"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


def test_inline_code_line_does_not_hide_adjacent_later_block() -> None:
    body = "``` x ``` is inline code.\n---\ndraft: false\n---\n"
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


def test_tilde_fence_in_paragraph_does_not_hide_later_block() -> None:
    """Pandoc keeps a ``~~~`` line that follows prose inside that paragraph.

    Measured with pandoc 3.8.2.1: ``draft: false`` in the later block is the
    document's real metadata, so the guard must read it and reject.
    """
    body = "text\n~~~\n\n---\ndraft: false\n---\n"
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


def test_tilde_fence_in_paragraph_exposes_later_block_contents() -> None:
    """The block behind a prose ``~~~`` is parsed, not swallowed."""
    body = "text\n~~~\n\n---\nnote: later\n---\n"
    assert parse_frontmatter_flags(GOOD_FRONTMATTER + body)["note"] == "later"


@pytest.mark.parametrize(
    "body",
    [
        "\n``` foo bar\n\n---\ndraft: false\n---\n\n```\n",
        "\ntext <!--\n```\n-->\n\n---\ndraft: false\n---\n\n```\n",
        "\n$$\n```\n$$\n\n---\ndraft: false\n---\n\n```\n",
        "\ntext <pre>\n```\n</pre>\n\n---\ndraft: false\n---\n\n```\n",
    ],
    ids=[
        "two-word-info-string",
        "comment-opening-mid-paragraph",
        "fence-inside-math",
        "pre-starting-mid-line",
    ],
)
def test_pandoc_visible_block_behind_misclassified_span_raises(body: str) -> None:
    """Spans Pandoc does not open must not hide a later published block."""
    with pytest.raises(ValueError, match="draft|fence"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


def test_tilde_fence_after_list_item_still_hides_later_block() -> None:
    """A ``~~~`` after a completed list item does open a code fence in Pandoc."""
    body = "- item\n~~~\n\n---\ndraft: false\n---\n~~~\n"
    assert parse_frontmatter_flags(GOOD_FRONTMATTER + body)["draft"] is True


def test_backtick_fence_in_paragraph_still_hides_later_block() -> None:
    """Pandoc lets a backtick fence interrupt a paragraph (unlike ``~~~``)."""
    body = "text\n```\n\n---\ndraft: false\n---\n```\n"
    assert parse_frontmatter_flags(GOOD_FRONTMATTER + body)["draft"] is True


def test_bad_yaml_reports_parse_failure_not_non_mapping() -> None:
    with pytest.raises(QuartoFrontmatterError, match="is not valid YAML") as excinfo:
        parse_frontmatter_flags(GOOD_FRONTMATTER + "---\ntitle: [unclosed\n---\n")
    assert isinstance(excinfo.value.__cause__, yaml.YAMLError)


def test_alias_fan_out_is_walked_once_per_node() -> None:
    lines = ["a0: &a0 [x, x]"]
    lines += [f"a{i}: &a{i} [{', '.join([f'*a{i - 1}'] * 10)}]" for i in range(1, 12)]
    doc = "---\n" + "\n".join(lines) + "\n---\n"
    assert "a11" in parse_frontmatter_flags(doc)


@pytest.mark.parametrize(
    "body",
    [
        "\n<pre>\n```\n</pre>\n" + FLIP + "\n```\n",
        "\n<div>\n```\n\n" + FLIP + "```\n",
        "\n<p>\n```\n\n" + FLIP + "```\n",
        "\n<?php\n```\n?>\n\n" + FLIP + "```\n",
        "\n> ---\n> draft: false\n> ---\n",
        "\n- item\n\n  ---\n  draft: false\n  ---\n",
        "\n[^1]: a\n\n    ---\n    draft: false\n    ---\n",
        '\n> ---\n> {"listing": true}\n> ---\n',
        "\n> ---\n> status: published\n> ---\n",
        "\n> ---\n> draft: false\n> draft: true\n> ---\n",
        "\n> ---\n> draft: false\n> title: [unclosed\n> ---\n",
    ],
    ids=[
        "fence-inside-raw-pre",
        "fence-inside-html-block-div",
        "fence-inside-html-block-p",
        "fence-inside-processing-instruction",
        "blockquote",
        "list-item",
        "footnote",
        "flow-mapping",
        "status-flip",
        "duplicate-key",
        "malformed-flag-block",
    ],
)
def test_nested_or_raw_block_cannot_hide_flag_flip(body: str) -> None:
    with pytest.raises(ValueError, match="draft|listing|status|fence"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


@pytest.mark.parametrize(
    "prefix",
    [
        "\nUse `<pre>` tags.\n\n```\n</pre>\n```\n",
        "\nUse \\<!-- here.\n\n```\n-->\n```\n",
        "\n$$ x\n\n```\n$$\n```\n",
        "\n```\n$$\n```\n\n```\n$$\n```\n",
        '\ntext <a title="<pre>">l</a>\n\n```\n</pre>\n```\n',
    ],
    ids=["pre-in-inline-code", "escaped-comment", "stray-math", "math-across-code", "attribute"],
)
def test_span_ending_inside_code_block_cannot_hide_flip(prefix: str) -> None:
    with pytest.raises(ValueError, match="draft|fence"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + prefix + FLIP + "\n```\n")
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + prefix + FLIP)


@pytest.mark.parametrize(
    "body",
    ["\n<!--\n" + FLIP + "-->\n", "\n```\n" + FLIP + "```\n"],
    ids=["html-comment", "code-fence"],
)
def test_guard_refuses_flip_even_when_hidden(body: str) -> None:
    """The guard does not model what Pandoc hides; it fails closed."""
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


@pytest.mark.parametrize(
    "body",
    [
        "\n>---\n> draft: false\n> ---\n",
        "\n>---\n> listing: true\n> ---\n",
        "\n>---\n> status: published\n> ---\n",
        "\n>---\n> draft: false\n> ...\n",
        "\n>---\n> draft: false\n>...\n",
    ],
    ids=[
        "spaced-closer-draft",
        "spaced-closer-listing",
        "spaced-closer-status",
        "dotdot-spaced",
        "dotdot",
    ],
)
def test_blockquote_spaced_closer_cannot_hide_flip(body: str) -> None:
    with pytest.raises(ValueError, match="draft|listing|status"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


@pytest.mark.parametrize(
    "block",
    [
        "---\n{a: 1, draft: false, date: 2026-13-45}\n---\n",
        "---\n{a: 1, listing: true, date: 2026-13-45}\n---\n",
        "---\n{a: 1, status: published, date: 2026-13-45}\n---\n",
        "---\n? draft\n: false\ndate: 2026-13-45\n---\n",
        '---\n"\\u0064raft": false\ndate: 2026-13-45\n---\n',
        "---\n!!str draft: false\ndate: 2026-13-45\n---\n",
    ],
    ids=["flow-draft", "flow-listing", "flow-status", "explicit-key", "escaped-key", "tagged-key"],
)
def test_unreadable_block_mentioning_publish_key_fails_closed(block: str) -> None:
    """A PyYAML-only error (bad date) must not hide a publish key from the fallback."""
    prefix = "\n$$\n```\n$$\n"
    with pytest.raises(ValueError, match="draft|listing|status|unreadable"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + prefix + block + "```\n")


_HIDE = "\n$$\n```\n$$\n\n"


@pytest.mark.parametrize(
    "body",
    [
        "\niv. ---\n    draft: false\n    ---\n",
        "\na) ---\n   draft: false\n   ---\n",
        "\n#. ---\n   draft: false\n   ---\n",
        "\n(@abcdefghijklmnop) ---\n    draft: false\n    ---\n",
        "\n> - > ---\n>   > draft: false\n>   > ---\n",
        _HIDE + '---\n"\\U00000064raft": false\ndate: 2026-13-45\n---\n\n```\n',
        _HIDE + '---\n{"\\U00000064raft": false, date: 2026-13-45}\n---\n\n```\n',
        _HIDE + '---\n? "dra\\\n  ft"\n: false\ndate: 2026-13-45\n---\n\n```\n',
    ],
    ids=["roman", "alpha", "hash", "long-example", "nested", "U-escape", "U-flow", "folded-key"],
)
def test_any_prefixed_fence_followed_by_publish_key_fails_closed(body: str) -> None:
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)


def test_body_repeating_unpublished_values_is_accepted() -> None:
    body = "\n---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
    assert validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)["draft"] is True


@pytest.mark.parametrize(
    "block",
    [
        "---\n&k draft: true\n*k: false\n---\n",
        "---\n{&k draft: true, *k: false}\n---\n",
        "---\ndraft: true\n  false\n---\n",
        "---\ndraft: true\n\n  false\n---\n",
        "---\nlisting: false\n  yes\n---\n",
        "---\nstatus: do-not-publish\n  published\n---\n",
        "---\ndraft: true, false\n---\n",
        "---\ndraft: true}oops\n---\n",
        "---\nlisting: false, yes\n---\n",
        "---\nstatus: do-not-publish, nope\n---\n",
        "---\n{\ndraft: true\nfalse\n}\n---\n",
        "---\ndraft: \\x74rue\n---\n",
        "---\ndraft: \\u0074rue\n---\n",
        "---\ndraft: tru\\\n  e\n---\n",
        "---\ndraft: true\r  false\n---\n",
        "---\ndraft: true\u2028  false\n---\n",
        "---\rdraft: false\r---\n",
    ],
    ids=[
        "anchor-key-flip",
        "flow-anchor-key-flip",
        "indented-continuation",
        "blank-indented-continuation",
        "listing-indented-continuation",
        "status-indented-continuation",
        "comma-plain-scalar",
        "brace-plain-scalar",
        "listing-comma-plain-scalar",
        "status-comma-plain-scalar",
        "flow-col0-continuation",
        "hex-escape-plain-value",
        "unicode-escape-plain-value",
        "backslash-newline-plain-value",
        "cr-continuation",
        "u2028-continuation",
        "bare-cr-opener",
    ],
)
def test_safe_line_exemption_cannot_be_bypassed_by_yaml_continuations_or_anchors(
    block: str,
) -> None:
    """Only raw column-0 unpublished lines followed by a key/fence/EOF pass."""
    with pytest.raises(ValueError, match="draft|listing|status"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + _HIDE + block + "\n```\n")


def test_blockquote_anchor_key_flip_fails_closed() -> None:
    body = "\n> ---\n> &k draft: true\n> *k: false\n> ---\n"
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER + body)
