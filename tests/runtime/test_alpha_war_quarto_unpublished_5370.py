"""Runtime contract: Alpha War drafts stay out of the Quarto render and sitemap (#5370).

Lives beside the VIS-SITE-4 draft-page contract (#5426): both pin that a draft
stays unpublished and unlisted until the owner signs off on publication. The
guardrail tests here include negative cases, so a render pattern that would
publish a draft, or a sitemap directory that would list it, must flip the flag.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from src.alpha_war.quarto_unpublished import (
    DEFAULT_V0_DRAFT_REL,
    DEFAULT_V1_DRAFT_REL,
    check_unpublished_render_contract,
    extract_quarto_render_patterns,
    extract_sitemap_content_dirs,
    parse_frontmatter_flags,
    quarto_glob_matches,
    render_includes,
    validate_unpublished_frontmatter,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DRAFT = DEFAULT_V0_DRAFT_REL.as_posix()
GOOD_FRONTMATTER = (
    "---\ntitle: Alpha War\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
)
SAMPLE_DRAFT = (
    GOOD_FRONTMATTER
    + "\n::: {.callout-warning}\nUnpublished draft.\n:::\n\n"
    + "$$C_{\\alpha,\\text{net}} = C_{\\text{rebound}} + \\tau_{\\text{wrist}}$$\n\n"
    + "| Term | Value |\n| --- | --- |\n| Rebound | -35.4 |\n"
)
SITEMAP_OK = 'SITEMAP_CONTENT_DIRS = [".", "articles", "books"]\n'
QUARTO_OK = 'project:\n  render:\n    - "*.qmd"\n    - "articles/**/*.qmd"\n'


def _make_repo(
    tmp_path: Path,
    *,
    quarto: str = QUARTO_OK,
    sitemap: str = SITEMAP_OK,
    draft: str | None = None,
) -> Path:
    """Build a minimal repository tree for the contract check."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "research" / "alpha-war").mkdir(parents=True)
    (tmp_path / "_quarto.yml").write_text(quarto, encoding="utf-8")
    (tmp_path / "scripts" / "generate_sitemap.py").write_text(sitemap, encoding="utf-8")
    (tmp_path / "research" / "alpha-war" / "references.bib").write_text(
        "@article{key1,\n  title={T}\n}\n", encoding="utf-8"
    )
    if draft is not None:
        folder = tmp_path / DEFAULT_V1_DRAFT_REL.parent
        folder.mkdir(parents=True)
        (tmp_path / DEFAULT_V1_DRAFT_REL).write_text(draft, encoding="utf-8")
    return tmp_path


def test_quarto_yml_excludes_alpha_war_drafts_from_site_render() -> None:
    """The real _quarto.yml render list must not include the v0 or v1 drafts."""
    patterns = extract_quarto_render_patterns(REPO_ROOT / "_quarto.yml")
    assert len(patterns) >= 5
    for rel in (DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL):
        assert render_includes(patterns, rel.as_posix()) is False, rel


def test_sitemap_excludes_research_and_alpha_war() -> None:
    """The real sitemap content directories must exclude research/ and alpha-war."""
    dirs = extract_sitemap_content_dirs(REPO_ROOT / "scripts" / "generate_sitemap.py")
    assert "articles" in dirs
    assert "research" not in dirs
    assert not any("alpha-war" in d for d in dirs)


@pytest.mark.parametrize(
    "pattern",
    [
        "*.md",
        "./*.md",
        "draft/*.md",
        "alpha-war-v?.md",
        "research/**/*.md",
        "research/**",
        "research/alpha-war/**",
        "research/alpha-war/draft/*.md",
        "research/alpha-war/draft/alpha-war-v0.md",
        "research/alpha-war",
        "research/alpha-war/",
        "**/*.md",
        "**/alpha-war-v0.md",
        "research/**/draft/*.md",
    ],
)
def test_glob_matches_the_draft_with_quarto_semantics(pattern: str) -> None:
    """Smart globs without a leading ``/`` and ``**`` patterns would publish the draft."""
    assert quarto_glob_matches(pattern, DRAFT) is True


@pytest.mark.parametrize(
    "pattern",
    [
        "/*.md",
        "*.qmd",
        "articles/**/*.qmd",
        "draft",
        "..research/**",
        "research/alpha-war/draft/alpha-war-v1.md",
        "research/*.md",
        "research/alpha-war/*.md",
        "pages/**",
    ],
)
def test_glob_does_not_match_the_draft_when_quarto_would_not(pattern: str) -> None:
    """Root-anchored patterns, unmatched literals, and narrower dirs do not reach the draft."""
    assert quarto_glob_matches(pattern, DRAFT) is False


@pytest.mark.parametrize(
    "pattern",
    [
        "research/{alpha-war,x}/**",
        "research/[a]lpha-war/**",
        "research/alpha-war/draft/alpha-war-v[01].md",
    ],
)
def test_extended_glob_syntax_fails_closed(pattern: str) -> None:
    """Unsupported brace or character-class syntax raises ValueError instead of failing open."""
    with pytest.raises(ValueError, match="unsupported glob"):
        quarto_glob_matches(pattern, DRAFT)


@pytest.mark.parametrize(
    "pattern",
    [
        "research/@(alpha-war)/**",
        "research/+(alpha-war)/**",
        "research/?(alpha-war)/**",
        "research/*(alpha-war)/**",
        "research/!(x)/**",
        "research/alpha\\-war/**",
    ],
)
def test_extglob_groups_and_escapes_fail_closed(pattern: str) -> None:
    """Deno's extended groups and backslash escapes raise instead of matching literally."""
    with pytest.raises(ValueError, match="unsupported glob"):
        quarto_glob_matches(pattern, DRAFT)


@pytest.mark.parametrize(
    "pattern",
    ["research/@(alpha-war)/**", "research/alpha\\-war/**"],
)
def test_extglob_fails_closed_through_the_contract(tmp_path: Path, pattern: str) -> None:
    """A render entry with extended syntax raises; it never reports the drafts excluded."""
    quarto = f"project:\n  render:\n    - '*.qmd'\n    - '{pattern}'\n"
    with pytest.raises(ValueError, match="unsupported glob"):
        check_unpublished_render_contract(
            repo_root=_make_repo(tmp_path, quarto=quarto), sample_markdown=SAMPLE_DRAFT
        )


def test_doubled_separator_fails_closed() -> None:
    """``research//alpha-war/**`` is rejected rather than assumed to miss the draft."""
    with pytest.raises(ValueError, match="separator"):
        quarto_glob_matches("research//alpha-war/**", DRAFT)


@pytest.mark.parametrize(
    "pattern",
    [
        "/./research/**",
        "research/./alpha-war/**",
        "research/alpha-war/draft/../draft/**",
        "research/../research/**",
        "../research/**",
        ".../research/**",
        ". /research/**",
        "research/. /**",
        ".. /research/**",
        "research/.../**",
        "research/**/. ",
    ],
)
def test_dot_segment_pattern_fails_closed(pattern: str) -> None:
    """Internal ``.``/``..`` segments are rejected, not matched literally and missed."""
    with pytest.raises(ValueError, match="dot-segment"):
        quarto_glob_matches(pattern, DRAFT)


@pytest.mark.parametrize(
    "pattern",
    [
        "RESEARCH/**",
        "Research/**",
        "research/ALPHA-WAR/**",
        "**/*.MD",
        "*.MD",
        "research/alpha-war/draft/alpha-war-v0.MD",
        "research./**",
        "research/alpha-war./**",
        "research/alpha-war/draft/alpha-war-v0.md ",
        "resear~1/alpha-war/**",
        "research/alpha-~1/**",
        "RESEAR~1/**",
    ],
)
def test_case_or_trailing_variant_pattern_fails_closed(pattern: str) -> None:
    """A pattern matching the draft only case-folded / Windows-stripped raises, not excluded."""
    with pytest.raises(ValueError, match="ambiguous"):
        quarto_glob_matches(pattern, DRAFT)


def test_case_variant_exclude_fails_closed() -> None:
    """A case-variant ``!`` exclude is uninterpretable, so it raises instead of excluding."""
    with pytest.raises(ValueError, match="ambiguous"):
        render_includes(["**/*.md", "!RESEARCH/**"], DRAFT)


def test_case_variant_pattern_for_another_path_is_not_ambiguous() -> None:
    """Case variants that do not reach the given path stay ordinary non-matches."""
    assert quarto_glob_matches("RESEARCH/**", "articles/alpha-war-x.md") is False


def test_negated_render_pattern_excludes_a_draft_again() -> None:
    """A later smart ``!`` pattern removes the draft, while ``!..research/**`` does not."""
    assert render_includes(["research/**/*.md"], DRAFT) is True
    assert render_includes(["research/**/*.md", "!research/alpha-war/**"], DRAFT) is False
    assert render_includes(["research/**/*.md", "!alpha-war/**"], DRAFT) is False
    assert render_includes(["research/**/*.md", "!draft"], DRAFT) is False
    assert render_includes(["research/**/*.md", "!..research/**"], DRAFT) is True


@pytest.mark.parametrize("pattern", ["!", "!/", "!./"])
def test_empty_negated_pattern_fails_closed(pattern: str) -> None:
    """A ``!`` with no glob body is uninterpretable, so it raises instead of excluding."""
    with pytest.raises(ValueError, match="empty glob"):
        render_includes(["*.md", pattern], DRAFT)


@pytest.mark.parametrize(
    "pattern,reason",
    [
        ("!", "empty glob"),
        ("!research/{a,b}/**", "unsupported glob"),
        ("!research/alpha-@(war)/**", "unsupported glob"),
        ("!research//alpha-war/**", "separator"),
        ("!research/./alpha-war/**", "dot-segment"),
        ("!RESEARCH/**", "ambiguous"),
        ("!research/alpha-war/draft/alpha-war-v0.MD", "ambiguous"),
    ],
)
def test_unsupported_exclude_fails_closed_without_a_matching_include(
    pattern: str, reason: str
) -> None:
    """An uninterpretable ``!`` entry raises even when no include reaches the draft."""
    with pytest.raises(ValueError, match=reason):
        render_includes(["*.qmd", pattern], DRAFT)


def test_unsupported_exclude_after_a_matching_exclude_fails_closed() -> None:
    """A valid exclude must not hide a later uninterpretable entry from validation."""
    with pytest.raises(ValueError, match="unsupported glob"):
        render_includes(["**/*.md", "!research/alpha-war/**", "!research/{a,b}/**"], DRAFT)


def test_render_list_of_only_unsupported_excludes_fails_closed() -> None:
    """A render list with no include still cannot report the draft excluded."""
    with pytest.raises(ValueError, match="unsupported glob"):
        render_includes(["!research/{a,b}/**"], DRAFT)


def test_nonmatching_include_with_valid_excludes_stays_false() -> None:
    """Eager validation of the render list must not turn an ordinary non-match into an error."""
    assert render_includes(["*.qmd", "!articles/**/*.qmd", "!critiques/*.md"], DRAFT) is False


@pytest.mark.parametrize(
    "item",
    [
        '"research/**/*.md"',
        "'research/**/*.md'",
        "research/**/*.md",
        '"*.md"',
        '"draft/*.md"',
        '"alpha-war-v?.md"',
        '"."',
        '"./"',
        '"/"',
    ],
)
def test_draft_including_render_pattern_flips_the_flag(tmp_path: Path, item: str) -> None:
    """Quoted or unquoted, any pattern that would render the drafts reports False."""
    quarto = f"project:\n  render:\n    - '*.qmd'\n    - {item}\n"
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, quarto=quarto), sample_markdown=SAMPLE_DRAFT
    )
    assert report.site_render_excluded is False


def test_render_parser_accepts_other_indentation(tmp_path: Path) -> None:
    """Four-space indentation and a trailing ``resources`` key do not hide an include."""
    quarto = (
        "project:\n    type: website\n    render:\n        - research/**\n"
        "    resources:\n        - css\n"
    )
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, quarto=quarto), sample_markdown=SAMPLE_DRAFT
    )
    assert report.site_render_excluded is False


def test_missing_render_section_is_an_error(tmp_path: Path) -> None:
    """No ``project.render`` list means the check cannot pass silently."""
    quarto = tmp_path / "_quarto.yml"
    quarto.write_text("project:\n  type: website\n", encoding="utf-8")
    with pytest.raises(ValueError, match="project.render"):
        extract_quarto_render_patterns(quarto)


@pytest.mark.parametrize(
    "sitemap",
    [
        'SITEMAP_CONTENT_DIRS = [".", "research"]\n',
        "SITEMAP_CONTENT_DIRS = ['.', 'research']\n",
        'SITEMAP_CONTENT_DIRS = (".", "research/alpha-war")\n',
        'SITEMAP_CONTENT_DIRS: list[str] = [\n    ".",\n    "research",\n]\n',
    ],
)
def test_research_sitemap_directory_flips_the_flag(tmp_path: Path, sitemap: str) -> None:
    """A research or alpha-war sitemap directory reports False, in any literal spelling."""
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, sitemap=sitemap), sample_markdown=SAMPLE_DRAFT
    )
    assert report.sitemap_excluded is False


def test_missing_sitemap_constant_is_an_error(tmp_path: Path) -> None:
    """A sitemap script without the constant cannot pass silently."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text("OTHER = []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


def test_frontmatter_validator_requires_unpublished_flags() -> None:
    """Frontmatter must enforce draft: true, listing: false, and status: do-not-publish."""
    flags = parse_frontmatter_flags(GOOD_FRONTMATTER)
    assert flags["draft"] is True
    validate_unpublished_frontmatter(GOOD_FRONTMATTER)

    bad = GOOD_FRONTMATTER.replace("draft: true", "draft: false")
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(bad)


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("listing: false", "listing: true", "listing"),
        ("status: do-not-publish", "status: published", "status"),
        ("listing: false\n", "", "listing"),
        ("status: do-not-publish\n", "", "status"),
        ("draft: true\n", "", "draft"),
    ],
)
def test_frontmatter_validator_rejects_each_flag(old: str, new: str, key: str) -> None:
    """Every one of the three flags has its own failure branch."""
    with pytest.raises(ValueError, match=key):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER.replace(old, new))


@pytest.mark.parametrize(
    "good",
    [
        GOOD_FRONTMATTER.replace("status: do-not-publish", 'status: "do-not-publish"'),
        GOOD_FRONTMATTER.replace("draft: true", "draft: true # keep unpublished"),
        GOOD_FRONTMATTER.replace("\n", "\r\n"),
    ],
)
def test_frontmatter_parser_reads_valid_yaml(good: str) -> None:
    """A quoted string status, an inline comment and CRLF line endings are valid YAML."""
    validate_unpublished_frontmatter(good)


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("draft: true", 'draft: "true"', "draft"),
        ("listing: false", "listing: 'false'", "listing"),
    ],
)
def test_frontmatter_rejects_quoted_bool_spellings(old: str, new: str, key: str) -> None:
    """Quarto reads a quoted true/false as a string, so only a real YAML boolean passes."""
    with pytest.raises(ValueError, match=key):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER.replace(old, new))


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("draft: true", "draft: yes", "draft"),
        ("draft: true", "draft: on", "draft"),
        ("draft: true", "draft: True", "draft"),
        ("listing: false", "listing: no", "listing"),
        ("listing: false", "listing: off", "listing"),
        ("listing: false", "listing: False", "listing"),
        ("listing: false", "listing: FALSE", "listing"),
    ],
)
def test_frontmatter_rejects_noncanonical_bool_spellings(old: str, new: str, key: str) -> None:
    """PyYAML reads yes/no/on/off and capitalised forms as booleans, but YAML 1.2
    (Quarto) reads them as strings; ``listing: no`` would be a truthy string there,
    so only the canonical ``true``/``false`` spellings may pass."""
    with pytest.raises(ValueError, match=key):
        validate_unpublished_frontmatter(GOOD_FRONTMATTER.replace(old, new))


def test_later_block_noncanonical_listing_spelling_is_rejected() -> None:
    """A forged later block with ``listing: no`` must not pass as ``listing: false``."""
    forged = GOOD_FRONTMATTER + "\nBody text.\n\n---\nlisting: no\n---\n"
    with pytest.raises(ValueError, match="listing"):
        validate_unpublished_frontmatter(forged)


def test_later_metadata_block_cannot_flip_unpublished_flags() -> None:
    """Quarto merges every metadata block last-wins, so a forged later block must fail.

    The first block is fully unpublished, then a second ``---`` block in the body
    sets ``draft: false`` / ``listing: true`` / ``status: published``. Pandoc and
    Quarto merge the blocks with the later one winning, so validating only the
    first block would report ``frontmatter_unpublished=True`` on rendered
    metadata that publishes the draft.
    """
    forged = (
        GOOD_FRONTMATTER
        + "\nBody text.\n\n---\ndraft: false\nlisting: true\nstatus: published\n---\n"
    )
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(forged)


def test_later_metadata_block_merges_its_own_keys_last_wins() -> None:
    """A later block that only sets other keys merges without breaking the flags."""
    text = GOOD_FRONTMATTER + "\nBody text.\n\n---\ntitle: Later Title\n---\n"
    flags = parse_frontmatter_flags(text)
    assert flags["title"] == "Later Title"
    assert flags["draft"] is True
    validate_unpublished_frontmatter(text)


@pytest.mark.parametrize("text", ["title: no block\n", "---\ndraft: [unclosed\n---\n"])
def test_frontmatter_without_a_valid_block_is_an_error(text: str) -> None:
    """A missing or unparsable block is a ValueError, never a pass."""
    with pytest.raises(ValueError, match="frontmatter"):
        validate_unpublished_frontmatter(text)


def test_contract_reports_render_tokens_for_a_sample_draft() -> None:
    """With sample text the real repo files pass and the report names each token found.

    This does not render the draft: no Quarto run or render log is part of this check,
    and ``research/alpha-war/draft/`` does not exist yet.
    """
    report = check_unpublished_render_contract(repo_root=REPO_ROOT, sample_markdown=SAMPLE_DRAFT)
    assert report.site_render_excluded is True
    assert report.sitemap_excluded is True
    assert report.frontmatter_unpublished is True
    assert report.has_display_math is True
    assert report.has_callout is True
    assert report.has_markdown_table is True
    assert report.bib_entry_count > 0


def test_contract_without_a_draft_or_sample_is_an_error(tmp_path: Path) -> None:
    """With no sample text and no draft on disk the check refuses instead of passing."""
    with pytest.raises(ValueError, match="no draft markdown"):
        check_unpublished_render_contract(repo_root=_make_repo(tmp_path))


def test_contract_validates_the_draft_found_on_disk(tmp_path: Path) -> None:
    """A draft that exists is read and checked; one that is not unpublished is rejected."""
    (tmp_path / "ok").mkdir()
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path / "ok", draft=SAMPLE_DRAFT)
    )
    assert report.has_display_math is True

    (tmp_path / "published").mkdir()
    published = SAMPLE_DRAFT.replace("draft: true", "draft: false")
    with pytest.raises(ValueError, match="draft"):
        check_unpublished_render_contract(
            repo_root=_make_repo(tmp_path / "published", draft=published)
        )


@pytest.mark.parametrize(
    "sitemap",
    [
        'SITEMAP_CONTENT_DIRS = [""]\n',
        'SITEMAP_CONTENT_DIRS = ["./"]\n',
    ],
)
def test_root_recursive_sitemap_directory_flips_the_flag(tmp_path: Path, sitemap: str) -> None:
    """Empty string or ``./`` triggers recursive rglob in generate_sitemap, so report False."""
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, sitemap=sitemap), sample_markdown=SAMPLE_DRAFT
    )
    assert report.sitemap_excluded is False


@pytest.mark.parametrize(
    "sitemap",
    [
        'SITEMAP_CONTENT_DIRS = [".//"]\n',
        'SITEMAP_CONTENT_DIRS = ["pages/../research"]\n',
        'SITEMAP_CONTENT_DIRS = ["Research"]\n',
        'SITEMAP_CONTENT_DIRS = ["research."]\n',
        'SITEMAP_CONTENT_DIRS = ["Research."]\n',
        'SITEMAP_CONTENT_DIRS = ["research./alpha-war"]\n',
        'SITEMAP_CONTENT_DIRS = ["..."]\n',
        'SITEMAP_CONTENT_DIRS = [".../research"]\n',
        'SITEMAP_CONTENT_DIRS = [". /research"]\n',
        'SITEMAP_CONTENT_DIRS = [".. /research"]\n',
        'SITEMAP_CONTENT_DIRS = [".. ./research"]\n',
        'SITEMAP_CONTENT_DIRS = ["resear~1"]\n',
        'SITEMAP_CONTENT_DIRS = ["RESEAR~1/alpha-war"]\n',
        'SITEMAP_CONTENT_DIRS = ["research/alpha-~1"]\n',
    ],
)
def test_sitemap_entries_are_compared_as_paths(tmp_path: Path, sitemap: str) -> None:
    """Root-normalising, parent-traversing, or case-folded entries report False.

    Windows also trims trailing dots from every component, so ``"research."``
    scans the very same directory as ``"research"`` (verified with
    ``Path("research.").rglob("*.qmd")`` on the fleet's Windows runners).
    """
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, sitemap=sitemap), sample_markdown=SAMPLE_DRAFT
    )
    assert report.sitemap_excluded is False


@pytest.mark.parametrize(
    "sitemap",
    [
        'SITEMAP_CONTENT_DIRS = ["/"]\n',
        'SITEMAP_CONTENT_DIRS = ["/home/u/repo"]\n',
        'SITEMAP_CONTENT_DIRS = [".."]\n',
        'SITEMAP_CONTENT_DIRS = ["../repo"]\n',
        r'SITEMAP_CONTENT_DIRS = ["research\\notes"]',
    ],
)
def test_path_like_sitemap_entries_flip_the_flag(tmp_path: Path, sitemap: str) -> None:
    """Absolute, parent, and Windows-separator entries scan research/, so report False."""
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path, sitemap=sitemap), sample_markdown=SAMPLE_DRAFT
    )
    assert report.sitemap_excluded is False


@pytest.mark.parametrize(
    "sitemap",
    [
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS = ["research"]\n',
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS += ["research"]\n',
        'SITEMAP_CONTENT_DIRS = ["pages"]\nSITEMAP_CONTENT_DIRS.append("research")\n',
    ],
)
def test_sitemap_constant_rebound_or_mutated_is_an_error(tmp_path: Path, sitemap: str) -> None:
    """A second binding, ``+=``, or ``append`` changes what the script scans."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(sitemap, encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


_BASE_SITEMAP = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'


@pytest.mark.parametrize(
    "rebinding",
    [
        pytest.param('if True:\n    SITEMAP_CONTENT_DIRS = ["research"]\n', id="nested-if"),
        pytest.param(
            'try:\n    SITEMAP_CONTENT_DIRS = ["research"]\nexcept OSError:\n    pass\n',
            id="nested-try",
        ),
        pytest.param('SITEMAP_CONTENT_DIRS[0] = "research"\n', id="subscript-store"),
        pytest.param('SITEMAP_CONTENT_DIRS[:] = ["research"]\n', id="slice-store"),
        pytest.param('SITEMAP_CONTENT_DIRS, other = ["research"], 1\n', id="tuple-target"),
        pytest.param('(SITEMAP_CONTENT_DIRS := ["research"])\n', id="walrus"),
        pytest.param('for SITEMAP_CONTENT_DIRS in [["research"]]:\n    pass\n', id="for-target"),
        pytest.param('with open("x") as SITEMAP_CONTENT_DIRS:\n    pass\n', id="with-target"),
        pytest.param(
            "def reset():\n    global SITEMAP_CONTENT_DIRS\n"
            '    SITEMAP_CONTENT_DIRS = ["research"]\n\n\nreset()\n',
            id="global-in-function",
        ),
        pytest.param("from os import sep as SITEMAP_CONTENT_DIRS\n", id="import-alias"),
        pytest.param('SITEMAP_CONTENT_DIRS.__iadd__(["research"])\n', id="dunder-iadd"),
        pytest.param("del SITEMAP_CONTENT_DIRS[0]\n", id="subscript-delete"),
        pytest.param("del SITEMAP_CONTENT_DIRS\n", id="name-delete"),
        pytest.param('SITEMAP_CONTENT_DIRS[0] += "/research"\n', id="subscript-augassign"),
        pytest.param(
            "try:\n    pass\nexcept OSError as SITEMAP_CONTENT_DIRS:\n    pass\n",
            id="except-as",
        ),
        pytest.param("def SITEMAP_CONTENT_DIRS():\n    pass\n", id="def-name"),
    ],
)
def test_sitemap_constant_rebound_anywhere_in_the_tree_is_an_error(
    tmp_path: Path, rebinding: str
) -> None:
    """Any second binding, delete, or mutating call, at any depth, is rejected (#6125)."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(_BASE_SITEMAP + rebinding, encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


@pytest.mark.parametrize(
    "rebinding",
    [
        pytest.param('_d = SITEMAP_CONTENT_DIRS\n_d.append("research")\n', id="alias-append"),
        pytest.param('_d = SITEMAP_CONTENT_DIRS\n_d[0:0] = ["research"]\n', id="alias-slice-store"),
        pytest.param('_d = SITEMAP_CONTENT_DIRS\n_d[0] = "research"\n', id="alias-item-store"),
        pytest.param('_d = SITEMAP_CONTENT_DIRS\n_d += ["research"]\n', id="alias-augassign"),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS\n_a = _d\n_a.append("research")\n', id="chained-alias"
        ),
        pytest.param(
            "def leak(_d=SITEMAP_CONTENT_DIRS):\n" '    _d.append("research")\n\n\n' "leak()\n",
            id="default-arg",
        ),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS if True else []\n_d.append("research")\n',
            id="ifexp-alias",
        ),
        pytest.param('_d = SITEMAP_CONTENT_DIRS or []\n_d.append("research")\n', id="boolop-alias"),
        pytest.param(
            'if (_d := SITEMAP_CONTENT_DIRS if True else []):\n    _d.append("research")\n',
            id="walrus-ifexp-alias",
        ),
        pytest.param(
            '(_d := SITEMAP_CONTENT_DIRS if True else []).append("research")\n',
            id="conditional-call",
        ),
        pytest.param(
            'def _f():\n    return SITEMAP_CONTENT_DIRS\n\n\n_f().append("research")\n',
            id="function-return",
        ),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS\ndef _f():\n    return _d\n\n\n_f().append("research")\n',
            id="alias-function-return",
        ),
        pytest.param(
            "_d = SITEMAP_CONTENT_DIRS\ndef _gen():\n    yield _d\n\n\n"
            'next(_gen()).append("research")\n',
            id="alias-function-yield",
        ),
        pytest.param(
            "_d = SITEMAP_CONTENT_DIRS\n_e = _d\n\n\n"
            'def _f():\n    return _e\n\n\n_f().append("research")\n',
            id="chained-alias-return",
        ),
        pytest.param(
            '_f = lambda: SITEMAP_CONTENT_DIRS\n_f().append("research")\n',
            id="lambda-return",
        ),
        pytest.param(
            'globals()["SITEMAP_CONTENT_DIRS"].append("research")\n', id="globals-subscript"
        ),
        pytest.param('_d = eval("SITEMAP_CONTENT_DIRS")\n_d.append("research")\n', id="eval-alias"),
        pytest.param(
            "import contextlib\nwith contextlib.nullcontext(SITEMAP_CONTENT_DIRS) as _d:\n"
            '    _d.append("research")\n',
            id="with-as-alias",
        ),
        pytest.param(
            'match SITEMAP_CONTENT_DIRS:\n    case _d:\n        _d.append("research")\n',
            id="match-capture-alias",
        ),
        pytest.param('getattr(SITEMAP_CONTENT_DIRS, "append")("research")\n', id="getattr-append"),
        pytest.param(
            "try:\n    raise RuntimeError(SITEMAP_CONTENT_DIRS)\n"
            'except RuntimeError as _e:\n    _e.args[0].append("research")\n',
            id="raise-except-alias",
        ),
        pytest.param(
            'import operator\noperator.iadd(SITEMAP_CONTENT_DIRS, ["research"])\n',
            id="operator-iadd",
        ),
        pytest.param(
            'import operator\noperator.setitem(SITEMAP_CONTENT_DIRS, 0, "research")\n',
            id="operator-setitem",
        ),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS\nimport operator\noperator.iadd(_d, ["research"])\n',
            id="alias-operator-iadd",
        ),
        pytest.param('list.append(SITEMAP_CONTENT_DIRS, "research")\n', id="unbound-list-append"),
        pytest.param(
            'getattr(SITEMAP_CONTENT_DIRS, "app" + "end")("research")\n', id="getattr-concat"
        ),
        pytest.param(
            '_m = "append"\ngetattr(SITEMAP_CONTENT_DIRS, _m)("research")\n', id="getattr-var"
        ),
        pytest.param(
            'globals().get("SITEMAP_" + "CONTENT_DIRS").append("research")\n',
            id="globals-get-concat",
        ),
        pytest.param(
            '_d = eval("SITEMAP_" + "CONTENT_DIRS")\n_d.append("research")\n', id="eval-concat"
        ),
        pytest.param(
            '_d = eval(f"SITEMAP_CONTENT_DIRS")\n_d.append("research")\n', id="eval-fstring"
        ),
        pytest.param('_s = "x"\nexec(_s)\n', id="exec-var"),
        pytest.param(
            'import operator\noperator.attrgetter("append")' '(SITEMAP_CONTENT_DIRS)("research")\n',
            id="attrgetter-append",
        ),
        pytest.param(
            'import operator\noperator.methodcaller("append", "research")'
            "(SITEMAP_CONTENT_DIRS)\n",
            id="methodcaller-append",
        ),
        pytest.param(
            "import operator\n_mc = operator.methodcaller\n"
            '_mc("append", "research")(SITEMAP_CONTENT_DIRS)\n',
            id="methodcaller-alias",
        ),
        pytest.param(
            'SITEMAP_CONTENT_DIRS.__class__.append(SITEMAP_CONTENT_DIRS, "research")\n',
            id="dunder-class-append",
        ),
        pytest.param(
            'type(SITEMAP_CONTENT_DIRS).append(SITEMAP_CONTENT_DIRS, "research")\n',
            id="type-append",
        ),
        pytest.param(
            '[].__class__.append(SITEMAP_CONTENT_DIRS, "research")\n', id="list-class-append"
        ),
        pytest.param(
            'object.__getattribute__(SITEMAP_CONTENT_DIRS, "append")("research")\n',
            id="getattribute-append",
        ),
        pytest.param(
            '_f = list.append\n_f(SITEMAP_CONTENT_DIRS, "research")\n', id="mutator-alias"
        ),
        pytest.param(
            "import functools\n"
            'functools.partial(list.append, SITEMAP_CONTENT_DIRS)("research")\n',
            id="partial-append",
        ),
        pytest.param(
            'import builtins\ngetattr(builtins, "ev" + "al")'
            "(\"SITEMAP_CONTENT_DIRS.append('research')\")\n",
            id="getattr-eval",
        ),
        pytest.param(
            'import builtins\nbuiltins["ev" + "al"]'
            "(\"SITEMAP_CONTENT_DIRS.append('research')\")\n",
            id="subscript-eval",
        ),
        pytest.param(
            'def _m(x):\n    x.append("research")\n\n\n_m(SITEMAP_CONTENT_DIRS)\n',
            id="helper-mutates-param",
        ),
        pytest.param(
            "def scan(dirs):\n    return dirs\n\n\n"
            'scan(SITEMAP_CONTENT_DIRS).append("research")\n',
            id="parameter-return",
        ),
        pytest.param(
            "def scan(d):\n    return d\n\n\n"
            "def relay(x):\n    return scan(x)\n\n\n"
            'relay(SITEMAP_CONTENT_DIRS).append("research")\n',
            id="two-hop-parameter-return",
        ),
        pytest.param(
            "def scan(*, dirs):\n    return dirs\n\n\n"
            'scan(dirs=SITEMAP_CONTENT_DIRS).append("research")\n',
            id="keyword-parameter-return",
        ),
        pytest.param(
            "def scan(d):\n    return d\n\n\n"
            '_e = SITEMAP_CONTENT_DIRS\nscan(_e).append("research")\n',
            id="alias-to-parameter-return",
        ),
    ],
)
def test_sitemap_constant_mutated_through_an_alias_is_an_error(
    tmp_path: Path, rebinding: str
) -> None:
    """An alias shares the list object, so mutation through it must fail closed (#6125)."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(_BASE_SITEMAP + rebinding, encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


@pytest.mark.parametrize(
    "rebinding",
    [
        pytest.param(
            '_d, = (SITEMAP_CONTENT_DIRS,)\n_d.append("research")\n', id="tuple-unpack-alias"
        ),
        pytest.param('[_d] = [SITEMAP_CONTENT_DIRS]\n_d.append("research")\n', id="list-unpack"),
        pytest.param(
            '_a, _d = 0, SITEMAP_CONTENT_DIRS\n_d.append("research")\n', id="nested-unpack"
        ),
        pytest.param(
            'for _d in [SITEMAP_CONTENT_DIRS]:\n    _d.append("research")\n', id="for-alias"
        ),
        pytest.param(
            '[_d for _d in [SITEMAP_CONTENT_DIRS]][0].append("research")\n',
            id="comprehension-alias",
        ),
    ],
)
def test_sitemap_constant_mutated_through_a_destructured_alias_is_an_error(
    tmp_path: Path, rebinding: str
) -> None:
    """Unpacking and display iteration bind the same list object, not a copy (#6125)."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(_BASE_SITEMAP + rebinding, encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


def test_sitemap_constant_destructured_rebind_stays_an_error(tmp_path: Path) -> None:
    """Alias tracking must not whitelist a destructured rebinding of the constant itself."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(
        _BASE_SITEMAP + "if True:\n    SITEMAP_CONTENT_DIRS, _a = SITEMAP_CONTENT_DIRS, 0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


def test_sitemap_constant_iterated_entries_are_not_aliases(tmp_path: Path) -> None:
    """Looping over the constant yields its strings, so the loop variable is not an alias."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(
        _BASE_SITEMAP + "for entry in SITEMAP_CONTENT_DIRS:\n    entry = entry.strip()\n"
        "    print(entry)\n",
        encoding="utf-8",
    )
    assert extract_sitemap_content_dirs(script) == ["pages"]


@pytest.mark.parametrize(
    "copy",
    [
        pytest.param('_d = [*SITEMAP_CONTENT_DIRS]\n_d.append("research")\n', id="star-copy"),
        pytest.param('_d = list(SITEMAP_CONTENT_DIRS)\n_d.append("research")\n', id="list-copy"),
        pytest.param('_d = SITEMAP_CONTENT_DIRS[:]\n_d.append("research")\n', id="slice-copy"),
        pytest.param(
            '_d = list(SITEMAP_CONTENT_DIRS) if True else []\n_d.append("research")\n',
            id="ifexp-copy",
        ),
        pytest.param(
            'def _f():\n    return list(SITEMAP_CONTENT_DIRS)\n\n\n_f().append("research")\n',
            id="function-return-copy",
        ),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS\ndef _f():\n    return list(_d)\n\n\n_f().append("research")\n',
            id="alias-return-copy",
        ),
        pytest.param(
            '_d = SITEMAP_CONTENT_DIRS\ndef _f():\n    return [*_d]\n\n\n_f().append("research")\n',
            id="alias-return-star-copy",
        ),
        pytest.param(
            "def scan(dirs):\n    return list(dirs)\n\n\n"
            'scan(SITEMAP_CONTENT_DIRS).append("research")\n',
            id="parameter-copy-return",
        ),
    ],
)
def test_sitemap_constant_copies_may_mutate_freely(tmp_path: Path, copy: str) -> None:
    """A copy is a different object; mutating it cannot change what the script scans."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(_BASE_SITEMAP + copy, encoding="utf-8")
    assert extract_sitemap_content_dirs(script) == ["pages"]


@pytest.mark.parametrize(
    "sitemap",
    [
        pytest.param('if True:\n    SITEMAP_CONTENT_DIRS = ["pages"]\n', id="only-nested"),
        pytest.param('SITEMAP_CONTENT_DIRS = other = ["pages"]\n', id="chained-target"),
    ],
)
def test_sitemap_constant_without_a_single_top_level_binding_is_an_error(
    tmp_path: Path, sitemap: str
) -> None:
    """The one binding must be a plain top-level ``NAME = literal`` assignment."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(sitemap, encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        extract_sitemap_content_dirs(script)


def test_sitemap_constant_read_only_uses_are_accepted(tmp_path: Path) -> None:
    """Reading, passing, and non-mutating calls on the constant stay allowed.

    ``def scan(dirs): return dirs`` deliberately no longer appears here: handing
    the live list back through a parameter is the #6212 leak, now rejected.
    """
    script = tmp_path / "generate_sitemap.py"
    script.write_text(
        _BASE_SITEMAP
        + "def size(dirs):\n    return len(dirs)\n\n\n"
        + 'size(SITEMAP_CONTENT_DIRS)\nSITEMAP_CONTENT_DIRS.index("pages")\n'
        + "def local():\n    other = SITEMAP_CONTENT_DIRS\n    return list(other)\n",
        encoding="utf-8",
    )
    assert extract_sitemap_content_dirs(script) == ["pages"]


def test_sitemap_script_syntax_error_is_a_value_error(tmp_path: Path) -> None:
    """A syntax error surfaces as the module's ValueError, never a raw SyntaxError."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text('SITEMAP_CONTENT_DIRS = ["pages"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="generate_sitemap.py"):
        extract_sitemap_content_dirs(script)


@pytest.mark.parametrize("bad", ["**/*.md", [1], None])
def test_render_includes_requires_a_list_of_strings(bad: object) -> None:
    """A str, a non-str element, or None is a TypeError, not a silent True or AttributeError."""
    with pytest.raises(TypeError, match="patterns"):
        render_includes(bad, DRAFT)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "helper",
    [extract_quarto_render_patterns, extract_sitemap_content_dirs],
)
def test_extractors_require_path_arguments(helper: Callable[[Path], list[str]]) -> None:
    """A str path is a TypeError with a clear message, not AttributeError."""
    with pytest.raises(TypeError, match="Path"):
        helper("_quarto.yml")  # type: ignore[arg-type]


def test_frontmatter_closing_delimiter_must_end_line() -> None:
    """A closing line like ``---more text`` must not terminate the frontmatter block."""
    bad = "---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---more text\n"
    with pytest.raises(ValueError, match="frontmatter"):
        validate_unpublished_frontmatter(bad)


def test_contract_requires_path_repo_root() -> None:
    """Passing a non-Path repo_root fails with TypeError up front."""
    with pytest.raises(TypeError, match="repo_root"):
        check_unpublished_render_contract(
            repo_root=".",  # type: ignore[arg-type]
            sample_markdown=SAMPLE_DRAFT,
        )


@pytest.mark.parametrize("bad", [1, None, True, float("nan"), float("inf"), b"---\n", 1.5])
def test_frontmatter_helpers_require_str_text(bad: object) -> None:
    """Non-str frontmatter text (incl. bool/NaN/inf/bytes) is a named TypeError."""
    with pytest.raises(TypeError, match="text"):
        parse_frontmatter_flags(bad)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="text"):
        validate_unpublished_frontmatter(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_rel",
    [
        "",
        "/abs.md",
        "../a.md",
        "a/../b.md",
        "a/./b.md",
        "a//b.md",
        "a\\b.md",
        "C:/a.md",
        "C:a.md",
        "a/b.md/",
        ".",
        "..",
    ],
)
def test_glob_helpers_reject_malformed_rel_path(bad_rel: str) -> None:
    """A non-normalized rel_path fails closed instead of silently matching."""
    with pytest.raises((TypeError, ValueError), match="rel_path"):
        quarto_glob_matches("**/*.md", bad_rel)
    with pytest.raises((TypeError, ValueError), match="rel_path"):
        render_includes(["**/*.md"], bad_rel)
