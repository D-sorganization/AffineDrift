"""Test depth ported from #6125 onto the shared-oracle delegation (#6305).

The retired PR tested its own glob/sitemap interpreter; main delegates to
src.tools.quarto_render_scope and adds only the AST taint check. These rows
pin the guard at the delegation boundary, including the divergence rows where
#6125's interpreter answered differently. Not ported, with reason:
- later-metadata-block rows: PR #6296 owns that frontmatter rewrite; pinning
  either today's ignore or the future refusal here would re-decide it.
- non-canonical bool spellings (draft: yes / listing: no pass on main today
  because PyYAML resolves them); the refusal belongs inside #6296's module.
- Windows 8.3 short-name sitemap entries: resolving a short alias is a
  physical filesystem property, not a string rule a normalizer can pin.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.alpha_war.quarto_unpublished import (
    DEFAULT_V0_DRAFT_REL,
    DEFAULT_V1_DRAFT_REL,
    check_unpublished_render_contract,
    extract_quarto_render_patterns,
    extract_sitemap_content_dirs,
    render_includes,
    validate_unpublished_frontmatter,
)
from src.tools.quarto_render_scope import quarto_glob_matches
from src.tools.quarto_render_scope import render_includes as oracle_render_includes

DRAFT = DEFAULT_V0_DRAFT_REL.as_posix()
GOOD_FRONTMATTER = (
    "---\ntitle: Alpha War\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
)
SAMPLE_DRAFT = (
    GOOD_FRONTMATTER
    + "\n::: {.callout-warning}\nUnpublished draft.\n:::\n\n"
    + "$$C_{\\alpha,\\text{net}} = 1$$\n\n"
    + "| Term | Value |\n| --- | --- |\n| Rebound | -35.4 |\n"
)
SITEMAP_OK = 'SITEMAP_CONTENT_DIRS = [".", "articles"]\n'
QUARTO_OK = 'project:\n  render:\n    - "*.qmd"\n    - "articles/**/*.qmd"\n'
_BASE_SITEMAP = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'


def _make_repo(
    root: Path,
    *,
    quarto: str = QUARTO_OK,
    sitemap: str = SITEMAP_OK,
    draft: str | None = None,
) -> Path:
    """Build one minimal repository tree for the contract checks (shared builder, DRY)."""
    (root / "scripts").mkdir(parents=True)
    (root / "research" / "alpha-war").mkdir(parents=True)
    (root / "_quarto.yml").write_text(quarto, encoding="utf-8")
    (root / "scripts" / "generate_sitemap.py").write_text(sitemap, encoding="utf-8")
    (root / "research" / "alpha-war" / "references.bib").write_text(
        "@article{key1,\n  title={T}\n}\n",
        encoding="utf-8",
    )
    if draft is not None:
        (root / DEFAULT_V1_DRAFT_REL.parent).mkdir(parents=True, exist_ok=True)
        (root / DEFAULT_V1_DRAFT_REL).write_text(draft, encoding="utf-8")
    return root


def _sitemap_script(tmp_path: Path, name: str, source: str) -> Path:
    script = tmp_path / f"generate_sitemap_{name}.py"
    script.write_text(source, encoding="utf-8")
    return script


# T-DUP (spec section 4): guard verdicts equal the oracle's, and the divergence
# rows pin answers #6125's retired interpreter would not have given. A guard
# that regrew its own interpreter disagrees exactly on those rows.

_AGREE_ROWS: list[tuple[list[str], str, bool]] = [
    (["**/*.md"], DRAFT, True),
    (["research/**/*.md", "!research/alpha-war/**"], DRAFT, False),
    # B2: the exclusion wins over the include overlap, and scan order cannot
    # change that (excludes are a separate pass, as in Quarto's resolvePathGlobs).
    (["!research/alpha-war/**", "research/**/*.md"], DRAFT, False),
    (["**/*.md", "!research/alpha-war/draft/**"], DRAFT, False),
    # W2 ruling: the draft-directory exclusion must not swallow the published
    # sibling that shares the directory tree.
    (["**/*.md", "!research/alpha-war/draft/**"], "research/alpha-war/notes.md", True),
    (["research/**/*.md", "!..research/**"], DRAFT, True),
    (["*.qmd", "!articles/**/*.qmd", "!critiques/*.md"], DRAFT, False),
    ([], DRAFT, False),  # section 5: empty scope means nothing renders; pinned.
    (["research/alpha-war/"], DRAFT, True),  # trailing separator normalizes
    (["research/alpha-war"], DRAFT, True),
]

_DIVERGENT_ROWS: list[tuple[list[str], str, bool]] = [
    # The retired interpreter raised "ambiguous" on case variants; the oracle
    # answers case-sensitively, which here fails safe (draft reported rendered).
    (["*.md", "!RESEARCH/**"], DRAFT, True),
    # Raised "dot-segment" in #6125; the oracle answers a plain non-match.
    (["research/./alpha-war/**"], DRAFT, False),
    # #6125 stripped YAML quote characters; Quarto treats them as literals, so
    # a quoted pattern selects nothing.
    (['"research/**/*.md"'], DRAFT, False),
]


@pytest.mark.parametrize("patterns,rel,expected", _AGREE_ROWS + _DIVERGENT_ROWS)
def test_guard_verdicts_agree_with_shared_oracle(
    patterns: list[str], rel: str, expected: bool
) -> None:
    assert render_includes(patterns, rel) is expected
    assert oracle_render_includes(patterns, rel) is expected


@pytest.mark.parametrize(
    "patterns",
    [
        ["research/{alpha-war,x}/**"],
        ["research/[a]lpha-war/**"],
        ["research/alpha-war/draft/alpha-war-v[01].md"],
        ["research/@(alpha-war)/**"],
        ["research/+(alpha-war)/**"],
        ["research/alpha\\-war/**"],
        ["research//alpha-war/**"],
        ["*.md", "!"],
        ["*.md", "!research/{a,b}/**"],
        ["!research/{a,b}/**"],
        ["**/*.md", "!research/alpha-war/**", "!research/{a,b}/**"],
    ],
)
def test_unsupported_globs_fail_closed_identically_in_guard_and_oracle(
    patterns: list[str],
) -> None:
    """Extglob/brace/escape/doubled-separator/empty entries raise in both paths (#6125 menu).

    The last three rows are the short-circuit discriminators: an uninterpretable
    exclude must raise even when an earlier exclude already removed the draft.
    """
    with pytest.raises(ValueError, match="unsupported"):
        render_includes(patterns, DRAFT)
    with pytest.raises(ValueError, match="unsupported"):
        oracle_render_includes(patterns, DRAFT)


@pytest.mark.parametrize(
    "pattern",
    ["*.md", "./*.md", "draft/*.md", "alpha-war-v?.md", "research/**/*.md", "research/**"],
)
def test_draft_including_globs_stay_true_under_the_oracle(pattern: str) -> None:
    assert quarto_glob_matches(pattern, DRAFT) is True


@pytest.mark.parametrize(
    "pattern",
    ["/.md", "*.qmd", "articles/**/*.qmd", "draft", "..research/**", "research/*.md", "pages/**"],
)
def test_draft_excluding_globs_stay_false_under_the_oracle(pattern: str) -> None:
    assert quarto_glob_matches(pattern, DRAFT) is False


@pytest.mark.parametrize("pattern", ['"."', '"./"', '"/"'])
def test_quoted_root_spellings_select_nothing(tmp_path: Path, pattern: str) -> None:
    """#6125 flipped the flag for these; Quarto treats the quotes as literal text."""
    quarto = f"project:\n  render:\n    - '*.qmd'\n    - {pattern!r}\n"
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path / "site", quarto=quarto), sample_markdown=SAMPLE_DRAFT
    )
    assert report.site_render_excluded is True


@pytest.mark.parametrize("pattern", ["research/@(alpha-war)/**", "research/alpha\\-war/**"])
def test_extglob_fails_closed_through_the_whole_contract(tmp_path: Path, pattern: str) -> None:
    """A render entry with unsupported syntax raises; it never reports "excluded"."""
    quarto = f"project:\n  render:\n    - '*.qmd'\n    - '{pattern}'\n"
    with pytest.raises(ValueError, match="unsupported"):
        check_unpublished_render_contract(
            repo_root=_make_repo(tmp_path / "site", quarto=quarto), sample_markdown=SAMPLE_DRAFT
        )


def test_non_ascii_paths_are_matched_code_point_exact() -> None:
    """Encoding-assumption mutants fail here; the oracle answers with real str compare."""
    assert quarto_glob_matches("r\u00e9sum\u00e9s/**", "r\u00e9sum\u00e9s/page.md") is True
    assert quarto_glob_matches("r\u00e9sum\u00e9s/**", "research/alpha-war/notes.md") is False


# Sitemap escapes (spec B4/W3): the exec oracle answers what the import
# produces, and the taint check refuses uncopied parameter returns.

_LIVE = ["pages", "research"]
_REBOUND = ["research"]
_ALIAS_EXTRA = '_d = SITEMAP_CONTENT_DIRS\n_d.append("research")\n'
_LISTCOPY_EXTRA = '_d = list(SITEMAP_CONTENT_DIRS)\n_d.append("research")\n'

_LIVE_ESCAPE_VECTORS = [
    ("alias-append", _ALIAS_EXTRA, _LIVE),
    ("globals-lookup", 'globals()["SITEMAP_CONTENT_DIRS"].append("research")\n', _LIVE),
    ("eval-alias", '_d = eval("SITEMAP_CONTENT_DIRS")\n_d.append("research")\n', _LIVE),
    ("getattr-append", 'getattr(SITEMAP_CONTENT_DIRS, "append")("research")\n', _LIVE),
    (
        "operator-iadd",
        'import operator\noperator.iadd(SITEMAP_CONTENT_DIRS, ["research"])\n',
        _LIVE,
    ),
    ("walrus-rebind", '(SITEMAP_CONTENT_DIRS := ["research"])\n', _REBOUND),
    ("slice-store", 'SITEMAP_CONTENT_DIRS[:] = ["research"]\n', _REBOUND),
    ("lambda-return", '_f = lambda: SITEMAP_CONTENT_DIRS\n_f().append("research")\n', _LIVE),
    (
        "partial-append",
        'import functools\nfunctools.partial(list.append, SITEMAP_CONTENT_DIRS)("research")\n',
        _LIVE,
    ),
]


@pytest.mark.parametrize("name,extra,expected", _LIVE_ESCAPE_VECTORS)
def test_live_mutation_escapes_are_answered_not_refused(
    tmp_path: Path, name: str, extra: str, expected: list[str]
) -> None:
    """The oracle must report the mutated live list, so the guard still sees research.

    #6125 refused these statically; under delegation the answer itself is the
    guard signal: any stale "pages"-only answer is the silent-drop disease.
    """
    script = _sitemap_script(tmp_path, name, _BASE_SITEMAP + extra)
    assert extract_sitemap_content_dirs(script, root=tmp_path) == expected


_COPY_VECTORS = [
    ("star-copy", '_d = [*SITEMAP_CONTENT_DIRS]\n_d.append("research")\n'),
    ("list-copy", _LISTCOPY_EXTRA),
    ("slice-copy", '_d = SITEMAP_CONTENT_DIRS[:]\n_d.append("research")\n'),
    (
        "read-only",
        "def size(dirs):\n    return len(dirs)\n\n\n"
        'size(SITEMAP_CONTENT_DIRS)\nSITEMAP_CONTENT_DIRS.index("pages")\n',
    ),
    (
        "iterated-entries",
        "for entry in SITEMAP_CONTENT_DIRS:\n    entry = entry.strip()\n    print(entry)\n",
    ),
]


@pytest.mark.parametrize("name,extra", _COPY_VECTORS)
def test_copies_and_read_only_uses_leave_the_answer_intact(
    tmp_path: Path, name: str, extra: str
) -> None:
    script = _sitemap_script(tmp_path, name, _BASE_SITEMAP + extra)
    assert extract_sitemap_content_dirs(script, root=tmp_path) == ["pages"]


_RETURN_LEAK_VECTORS = [
    ("param-return", "def scan(dirs):\n    return dirs\n\n\nscan(SITEMAP_CONTENT_DIRS)\n"),
    (
        "two-hop",
        "def scan(d):\n    return d\n\n\ndef relay(x):\n    return scan(x)\n\n\n"
        "relay(SITEMAP_CONTENT_DIRS)\n",
    ),
    (
        "keyword-return",
        "def scan(*, dirs):\n    return dirs\n\n\nscan(dirs=SITEMAP_CONTENT_DIRS)\n",
    ),
    ("yield-return", "def scan(d):\n    yield d\n\n\nnext(scan(SITEMAP_CONTENT_DIRS))\n"),
]


@pytest.mark.parametrize("name,extra", _RETURN_LEAK_VECTORS)
def test_uncopied_parameter_returns_are_refused(tmp_path: Path, name: str, extra: str) -> None:
    """B4 ported: the identity helper that hands the live list back fails closed."""
    script = _sitemap_script(tmp_path, name, _BASE_SITEMAP + extra)
    with pytest.raises(ValueError, match="must not escape"):
        extract_sitemap_content_dirs(script, root=tmp_path)


_UNANSWERABLE_VECTORS = [
    ("name-delete", _BASE_SITEMAP + "del SITEMAP_CONTENT_DIRS\n"),
    ("import-alias", _BASE_SITEMAP + "from os import sep as SITEMAP_CONTENT_DIRS\n"),
    ("def-name", _BASE_SITEMAP + "def SITEMAP_CONTENT_DIRS():\n    pass\n"),
    ("syntax-error", 'SITEMAP_CONTENT_DIRS = ["pages"\n'),
]


@pytest.mark.parametrize("name,source", _UNANSWERABLE_VECTORS)
def test_unanswerable_constant_shapes_refuse_typed(tmp_path: Path, name: str, source: str) -> None:
    script = _sitemap_script(tmp_path, name, source)
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS|valid Python"):
        extract_sitemap_content_dirs(script, root=tmp_path)


def test_sitemap_literal_spellings_all_answer_the_same_dirs(tmp_path: Path) -> None:
    """Single/double quotes, tuples, and an annotated binding are one answer (#6125 port)."""
    spellings = [
        'SITEMAP_CONTENT_DIRS = [".", "research"]\n',
        "SITEMAP_CONTENT_DIRS = ['.', 'research']\n",
        'SITEMAP_CONTENT_DIRS = (".", "research/alpha-war")\n',
        'SITEMAP_CONTENT_DIRS: list[str] = [\n    ".",\n    "research",\n]\n',
    ]
    for index, source in enumerate(spellings):
        script = _sitemap_script(tmp_path, f"spelling{index}", source)
        dirs = extract_sitemap_content_dirs(script, root=tmp_path)
        assert any("research" in entry for entry in dirs), dirs


# Contract-level listing behaviour (spec B1/B6, section 5, section 6).


_DOT_QUARTO = 'project:\n  render:\n    - "."\n'
_INDENT_QUARTO = (
    "project:\n    type: website\n    render:\n        - research/**\n"
    "    resources:\n        - css\n"
)
_LITERAL_QUARTO = (
    'project:\n  render:\n    - "*.qmd"\n    - "research/alpha-war/draft/alpha-war-v0.md"\n'
)

_CONTRACT_ROWS = [
    # name, quarto, sitemap, site_render_excluded, sitemap_excluded
    ("baseline", QUARTO_OK, SITEMAP_OK, True, True),
    ("dot-renders-all", _DOT_QUARTO, SITEMAP_OK, False, True),
    ("four-space-indent", _INDENT_QUARTO, SITEMAP_OK, False, True),
    ("literal-draft-path", _LITERAL_QUARTO, SITEMAP_OK, False, True),
    ("alias-mutation-exposes", QUARTO_OK, _BASE_SITEMAP + _ALIAS_EXTRA, True, False),
    ("copy-mutation-stays-clean", QUARTO_OK, _BASE_SITEMAP + _LISTCOPY_EXTRA, True, True),
    ("empty-dirs", QUARTO_OK, "SITEMAP_CONTENT_DIRS = []\n", True, True),
]


@pytest.mark.parametrize("name,quarto,sitemap,render_excluded,sitemap_excluded", _CONTRACT_ROWS)
def test_contract_reports_exposure_for_every_shape(
    tmp_path: Path,
    name: str,
    quarto: str,
    sitemap: str,
    render_excluded: bool,
    sitemap_excluded: bool,
) -> None:
    """B1/B6: the boolean omits the exposure entirely; a mutant that drops the
    published sibling too is killed by the clean rows keeping both flags True."""
    report = check_unpublished_render_contract(
        repo_root=_make_repo(tmp_path / name, quarto=quarto, sitemap=sitemap),
        sample_markdown=SAMPLE_DRAFT,
    )
    assert report.site_render_excluded is render_excluded
    assert report.sitemap_excluded is sitemap_excluded


@pytest.mark.parametrize(
    "entry,exposes",
    [("", True), ("research.", True), ("RESEARCH", True)],  # dot-slash/parent rows live in #6293
)
def test_sitemap_entry_normalization_verdicts(tmp_path: Path, entry: str, exposes: bool) -> None:
    """Root-normalising, parent-traversing, and case-folded entries flip the flag."""
    report = check_unpublished_render_contract(
        repo_root=_make_repo(
            tmp_path / "site", sitemap=f'SITEMAP_CONTENT_DIRS = ["pages", "{entry}"]\n'
        ),
        sample_markdown=SAMPLE_DRAFT,
    )
    assert report.sitemap_excluded is not exposes


def test_missing_render_section_is_a_refusal(tmp_path: Path) -> None:
    quarto = tmp_path / "_quarto.yml"
    quarto.write_text("project:\n  type: website\n", encoding="utf-8")
    with pytest.raises(ValueError, match="project.render"):
        extract_quarto_render_patterns(quarto)


def test_pathologically_nested_yaml_never_returns_silently(tmp_path: Path) -> None:
    """Section 5: depth blowups must refuse loudly, never answer with an empty scope."""
    quarto = tmp_path / "_quarto.yml"
    quarto.write_text("project:\n  render:\n    - " + "[" * 4000 + "\n", encoding="utf-8")
    with pytest.raises((ValueError, RecursionError)):
        extract_quarto_render_patterns(quarto)


def test_contract_requires_draft_markdown(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no draft markdown"):
        check_unpublished_render_contract(repo_root=_make_repo(tmp_path / "site"))


def test_contract_validates_the_draft_found_on_disk(tmp_path: Path) -> None:
    published = SAMPLE_DRAFT.replace("draft: true", "draft: false")
    repo = _make_repo(tmp_path / "site", draft=published)
    with pytest.raises(ValueError, match="draft"):
        check_unpublished_render_contract(repo_root=repo)


def test_contract_requires_path_repo_root() -> None:
    with pytest.raises(TypeError, match="repo_root"):
        check_unpublished_render_contract(repo_root=".", sample_markdown=SAMPLE_DRAFT)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_patterns", ["**/*.md", None, [None]])
def test_render_includes_requires_a_list_of_strings(bad_patterns: object) -> None:
    with pytest.raises(TypeError, match="patterns"):
        render_includes(bad_patterns, DRAFT)  # type: ignore[arg-type]


def test_render_includes_rejects_empty_rel_path() -> None:
    with pytest.raises(ValueError, match="rel_path"):
        render_includes(["**/*.md"], "")


@pytest.mark.parametrize("helper", [extract_quarto_render_patterns, extract_sitemap_content_dirs])
def test_extractors_require_path_arguments(helper: Callable[[Any], list[str]]) -> None:
    with pytest.raises(TypeError, match="Path"):
        helper("_quarto.yml")


def test_symlinked_script_outside_root_refused_before_it_runs(tmp_path: Path) -> None:
    """B5 ported through the guard: a symlink may not smuggle execution outside root."""
    marker = tmp_path / "executed.marker"
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "generate_sitemap.py"
    target.write_text(
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('ran', encoding='utf-8')\n"
        "SITEMAP_CONTENT_DIRS = ['pages']\n",
        encoding="utf-8",
    )
    root = tmp_path / "root"
    root.mkdir()
    link = root / "generate_sitemap.py"
    try:
        link.symlink_to(target)
    except OSError as exc:  # Windows without Developer Mode
        pytest.skip(f"symlink creation is not permitted here: {exc}")
    with pytest.raises(ValueError, match="outside root"):
        extract_sitemap_content_dirs(link, root=root)
    assert not marker.exists(), "the escaping script ran before it was refused"


# Frontmatter rows that the landed validator already honours.


@pytest.mark.parametrize(
    "good",
    [
        pytest.param(GOOD_FRONTMATTER.replace("\n", "\r\n"), id="crlf"),
        pytest.param(
            GOOD_FRONTMATTER.replace("draft: true", "draft: true # keep"), id="inline-comment"
        ),
        pytest.param(
            GOOD_FRONTMATTER.replace("status: do-not-publish", 'status: "do-not-publish"'),
            id="quoted-status",
        ),
    ],
)
def test_valid_yaml_spellings_still_pass(good: str) -> None:
    validate_unpublished_frontmatter(good)


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (GOOD_FRONTMATTER.replace("draft: true", "draft: 'true'"), "draft"),
        (GOOD_FRONTMATTER.replace("draft: true", "draft: 1"), "draft"),
        (GOOD_FRONTMATTER.replace("listing: false", "listing: true"), "listing"),
        (GOOD_FRONTMATTER.replace("status: do-not-publish", "status: published"), "status"),
        (GOOD_FRONTMATTER.replace("draft: true\n", ""), "draft"),
        (GOOD_FRONTMATTER.replace("listing: false\n", ""), "listing"),
        (GOOD_FRONTMATTER.replace("status: do-not-publish\n", ""), "status"),
        ("no frontmatter at all\n", "frontmatter"),
        ("---\ndraft: [unclosed\n---\n", "frontmatter"),
        ("---\n- a\n- b\n---\n", "mapping"),
        ("---\ndraft: true\nlisting: false\nstatus: do-not-publish\n---tail\n", "frontmatter"),
    ],
)
def test_frontmatter_refusals_have_their_own_branch(bad: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        validate_unpublished_frontmatter(bad)


@pytest.mark.parametrize("bad", [1, None, True, float("nan"), float("inf"), b"---\n"])
def test_frontmatter_helpers_require_str_text(bad: object) -> None:
    with pytest.raises(TypeError, match="text"):
        validate_unpublished_frontmatter(bad)  # type: ignore[arg-type]
