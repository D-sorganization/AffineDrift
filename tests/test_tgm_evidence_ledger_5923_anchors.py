"""Failing-first offline TDD & DbC tests for #6209 evidence-ledger anchor verification."""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import pytest

from src.tools.code_quality.pattern_checker import check_banned_patterns
from src.tools.tgm_evidence_ledger_5923 import (
    EXIT_AUDIT_FAILED,
    EXIT_CONTRACT_ERROR,
    EXIT_OK,
    CitationSource,
    LedgerContractError,
    LedgerTypeError,
    build_evidence_ledger,
)
from src.tools.tgm_evidence_ledger_5923_anchors import (
    AnchorRegistry,
    AnchorVerificationError,
    evaluate_ledger_with_anchors,
    load_repo_anchor_registry,
    verify_chapter_page_anchor,
    verify_citation_anchor,
    verify_ledger_anchors,
    verify_simulation_ref,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_FILE = REPO_ROOT / "src" / "tools" / "tgm_evidence_ledger_5923_anchors.py"
VALID_FM = "---\ntitle: TGM Scientific Review\ndraft: true\n---\nBody.\n"

ROBERTS_EXACT = {
    "bib_key": "roberts2001contacttime",
    "bib_path": "references/affine-drift.bib",
    "line_start": 1286,
    "line_end": 1296,
    "access_tier": "full-text",
}
BIB_LINE_COUNT = 1510


def _claim(claim_id: str, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "claim_id": claim_id,
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p102",
        "verdict": "Contradicted",
        "falsification_label": "refuted",
        "citation_keys": ("roberts2001contacttime",),
    }
    payload.update(overrides)
    return payload


def _registry(**overrides: object) -> AnchorRegistry:
    base: dict[str, object] = {
        "repo_root": REPO_ROOT,
        "section_labels": frozenset({"@sec-ch03:constraints", "@sec-transport"}),
        "sim_ids": frozenset({"sim:cg03_inertial_angular_impulse"}),
        "chapter_pages": {
            "ch07": frozenset({"6th-ed-p102"}),
            "ch08": frozenset({"6th-ed-p142"}),
            "ch12": frozenset({"6th-ed-p190"}),
        },
    }
    base.update(overrides)
    return AnchorRegistry(**base)  # type: ignore[arg-type]


def test_real_roberts_2001_anchor_passes_and_report_succeeds() -> None:
    ledger = build_evidence_ledger(
        [_claim("C07-02", simulation_refs=("@sec-ch03:constraints",))],
        [ROBERTS_EXACT],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    registry = load_repo_anchor_registry(
        REPO_ROOT,
        sim_ids=("sim:cg03_inertial_angular_impulse",),
        chapter_pages={"ch07": ("6th-ed-p102",)},
    )
    assert "@sec-ch03:constraints" in registry.section_labels
    verify_ledger_anchors(ledger, registry)
    assert evaluate_ledger_with_anchors(ledger, registry) == EXIT_OK


def test_roberts_wrong_line_range_fails_closed() -> None:
    bad_bib = {**ROBERTS_EXACT, "line_start": 1, "line_end": 2}
    ledger = build_evidence_ledger(
        [_claim("C07-02")], [bad_bib], row_id_map={}, frontmatter_text=VALID_FM
    )
    registry = _registry()
    with pytest.raises(AnchorVerificationError) as exc_info:
        verify_ledger_anchors(ledger, registry)
    assert isinstance(exc_info.value, LedgerContractError)
    assert "roberts2001contacttime" in str(exc_info.value)
    assert evaluate_ledger_with_anchors(ledger, registry) == EXIT_CONTRACT_ERROR


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (1287, 1296),  # misses @article{roberts2001contacttime, line
        (1286, 1295),  # cuts off closing brace line
        (1, BIB_LINE_COUNT),  # whole-file cheat spanning multiple entries
        (1286, 9999),  # exceeds file length
    ],
)
def test_bib_boundary_and_range_cheats_fail_closed(start: int, end: int) -> None:
    source = CitationSource(
        bib_key="roberts2001contacttime",
        bib_path="references/affine-drift.bib",
        line_start=start,
        line_end=end,
        access_tier="full-text",
    )
    with pytest.raises(AnchorVerificationError):
        verify_citation_anchor(source, REPO_ROOT)


def test_bib_key_only_mentioned_in_note_text_fails_closed(tmp_path: Path) -> None:
    bib = tmp_path / "references" / "sample.bib"
    bib.parent.mkdir(parents=True)
    bib.write_text(
        "@article{other2020,\n  note = {roberts2001contacttime},\n}\n",
        encoding="utf-8",
    )
    source = CitationSource(
        bib_key="roberts2001contacttime",
        bib_path="references/sample.bib",
        line_start=1,
        line_end=3,
        access_tier="full-text",
    )
    with pytest.raises(AnchorVerificationError):
        verify_citation_anchor(source, tmp_path)


def test_bib_quoted_brace_does_not_close_truncated_entry(tmp_path: Path) -> None:
    bib = tmp_path / "refs" / "q.bib"
    bib.parent.mkdir(parents=True)
    bib.write_text(
        '@article{k2001,\n  title = "A } inside a quoted title",\n  year  = {2001},\n}\n',
        encoding="utf-8",
    )
    truncated = CitationSource(
        bib_key="k2001",
        bib_path="refs/q.bib",
        line_start=1,
        line_end=2,
        access_tier="full-text",
    )
    with pytest.raises(AnchorVerificationError):
        verify_citation_anchor(truncated, tmp_path)
    complete = CitationSource(
        bib_key="k2001",
        bib_path="refs/q.bib",
        line_start=1,
        line_end=4,
        access_tier="full-text",
    )
    verify_citation_anchor(complete, tmp_path)


def test_bib_quoted_open_brace_does_not_block_closure(tmp_path: Path) -> None:
    bib = tmp_path / "refs" / "q.bib"
    bib.parent.mkdir(parents=True)
    bib.write_text(
        '@article{k2001,\n  title = "A { inside a quoted title",\n  year  = {2001},\n}\n',
        encoding="utf-8",
    )
    complete = CitationSource(
        bib_key="k2001",
        bib_path="refs/q.bib",
        line_start=1,
        line_end=4,
        access_tier="full-text",
    )
    verify_citation_anchor(complete, tmp_path)


@pytest.mark.parametrize(
    "bad_value",
    [True, False, 1.0, "1", None, float("nan"), float("inf"), float("-inf")],
)
def test_bib_line_bounds_reject_bool_non_int_and_non_finite(bad_value: object) -> None:
    for start, end in [(bad_value, 2), (1, bad_value)]:
        source = CitationSource(
            bib_key="roberts2001contacttime",
            bib_path="references/affine-drift.bib",
            line_start=start,  # type: ignore[arg-type]
            line_end=end,  # type: ignore[arg-type]
            access_tier="full-text",
        )
        with pytest.raises((LedgerTypeError, AnchorVerificationError)):
            verify_citation_anchor(source, REPO_ROOT)


def test_bib_path_traversal_and_non_bib_suffix_fail_closed(tmp_path: Path) -> None:
    secret = tmp_path / "outside.bib"
    secret.write_text("@article{k,\n}\n", encoding="utf-8")
    root = tmp_path / "repo"
    root.mkdir()
    (root / "notes.txt").write_text("@article{k,\n}\n", encoding="utf-8")
    for bad_path in ("../outside.bib", str(secret), "notes.txt", "", "a\x00.bib", "missing.bib"):
        source = CitationSource(
            bib_key="k",
            bib_path=bad_path,
            line_start=1,
            line_end=2,
            access_tier="full-text",
        )
        with pytest.raises(AnchorVerificationError):
            verify_citation_anchor(source, root)


def test_fabricated_simulation_ref_fails_closed() -> None:
    ledger = build_evidence_ledger(
        [_claim("C05-11", citation_keys=(), simulation_refs=("sim:made_up",))],
        [],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    registry = load_repo_anchor_registry(REPO_ROOT, chapter_pages={"ch07": ("6th-ed-p102",)})
    with pytest.raises(AnchorVerificationError) as exc_info:
        verify_ledger_anchors(ledger, registry)
    assert "sim:made_up" in str(exc_info.value)
    assert evaluate_ledger_with_anchors(ledger, registry) == EXIT_CONTRACT_ERROR


@pytest.mark.parametrize(
    "bad_ref",
    [
        "@sec-does-not-exist",
        "sim:made_up",
        "arbitrary-free-text",
        "",
        "sim:bad\x00id",
    ],
)
def test_unregistered_or_unknown_scheme_sim_ref_fails_closed(bad_ref: str) -> None:
    with pytest.raises(AnchorVerificationError):
        verify_simulation_ref(bad_ref, "C05-11", _registry())


def test_unknown_chapter_or_page_anchor_fails_closed() -> None:
    ledger = build_evidence_ledger(
        [_claim("C07-01", chapter_anchor="ch99-nonexistent", page_anchor="p-1")],
        [ROBERTS_EXACT],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    registry = _registry()
    with pytest.raises(AnchorVerificationError) as exc_info:
        verify_ledger_anchors(ledger, registry)
    assert "ch99-nonexistent" in str(exc_info.value)
    assert evaluate_ledger_with_anchors(ledger, registry) == EXIT_CONTRACT_ERROR


def test_compound_chapter_anchor_validates_all_parts_and_page() -> None:
    registry = _registry()
    good_ledger = build_evidence_ledger(
        [_claim("C02-19", chapter_anchor="ch08+ch12", page_anchor="6th-ed-p142")],
        [ROBERTS_EXACT],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    verify_chapter_page_anchor(good_ledger.claims_by_id["C02-19"], registry)

    for chapter, page in [
        ("ch08+ch99", "6th-ed-p142"),
        ("ch08+", "6th-ed-p142"),
        ("+ch12", "6th-ed-p190"),
        ("ch08+ch12", "p-wrong"),
        ("", "6th-ed-p142"),
        ("ch07", ""),
    ]:
        bad_ledger = build_evidence_ledger(
            [_claim("C02-19", chapter_anchor=chapter, page_anchor=page)],
            [ROBERTS_EXACT],
            row_id_map={},
            frontmatter_text=VALID_FM,
        )
        with pytest.raises(AnchorVerificationError):
            verify_chapter_page_anchor(bad_ledger.claims_by_id["C02-19"], registry)


def test_registry_is_frozen_and_rejects_bad_types() -> None:
    caller_pages = {"ch07": {"6th-ed-p102"}}
    registry = AnchorRegistry(repo_root=REPO_ROOT, chapter_pages=caller_pages)
    caller_pages["ch07"].add("injected")
    assert registry.chapter_pages["ch07"] == frozenset({"6th-ed-p102"})
    with pytest.raises(dataclasses.FrozenInstanceError):
        registry.sim_ids = frozenset({"sim:x"})  # type: ignore[misc]
    with pytest.raises(TypeError):
        registry.chapter_pages["ch99"] = frozenset({"p-1"})  # type: ignore[index]
    with pytest.raises(LedgerTypeError):
        AnchorRegistry(repo_root="not-a-path")  # type: ignore[arg-type]
    with pytest.raises(LedgerTypeError):
        AnchorRegistry(repo_root=REPO_ROOT, sim_ids="sim:oops")  # type: ignore[arg-type]


def test_missing_quarto_yml_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(AnchorVerificationError):
        load_repo_anchor_registry(tmp_path)


def test_valid_anchors_with_audit_violation_returns_exit_audit_failed() -> None:
    ledger = build_evidence_ledger(
        [
            _claim(
                "C05-01",
                verdict="Contradicted",
                falsification_label="refuted",
                citation_keys=(),
            )
        ],
        [ROBERTS_EXACT],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    assert evaluate_ledger_with_anchors(ledger, _registry()) == EXIT_AUDIT_FAILED


def test_load_repo_anchor_registry_respects_quarto_exclusions(tmp_path: Path) -> None:
    (tmp_path / "_quarto.yml").write_text(
        'project:\n  render:\n    - "articles/**/*.qmd"\n    - "!articles/excluded.qmd"\n',
        encoding="utf-8",
    )
    included = tmp_path / "articles" / "included.qmd"
    included.parent.mkdir(parents=True)
    included.write_text("# Title {#sec-included-ok}\n", encoding="utf-8")
    excluded = tmp_path / "articles" / "excluded.qmd"
    excluded.write_text("# Skip {#sec-excluded-nope}\n", encoding="utf-8")
    registry = load_repo_anchor_registry(tmp_path)
    assert "@sec-included-ok" in registry.section_labels
    assert "@sec-excluded-nope" not in registry.section_labels


def test_render_glob_hit_outside_trusted_root_fails_closed(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.qmd").write_text("# Leak {#sec-leak}\n", encoding="utf-8")
    root = tmp_path / "repo"
    root.mkdir()
    (root / "_quarto.yml").write_text(
        'project:\n  render:\n    - "../outside/*.qmd"\n', encoding="utf-8"
    )
    with pytest.raises(AnchorVerificationError):
        load_repo_anchor_registry(root)


@pytest.mark.parametrize(
    "pattern",
    [
        "/etc/*.qmd",
        "//share/pub/*.qmd",
        "C:\\papers\\*.qmd",
        "C:/papers/*.qmd",
        "\\\\server\\share\\*.qmd",
        "!/etc/drafts/*.qmd",
    ],
)
def test_absolute_render_glob_fails_closed_without_pathlib_leak(
    tmp_path: Path, pattern: str
) -> None:
    """An un-honourable render glob raises the contract error, never a raw pathlib leak."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "_quarto.yml").write_text(f'project:\n  render:\n    - "{pattern}"\n', encoding="utf-8")
    with pytest.raises(AnchorVerificationError) as exc_info:
        load_repo_anchor_registry(root)
    assert isinstance(exc_info.value, LedgerContractError)
    assert "must be relative to the repository root" in str(exc_info.value)


def test_relative_glob_matching_nothing_is_not_refused(tmp_path: Path) -> None:
    """Only un-parseable patterns fail closed; a relative glob with zero hits stays valid."""
    (tmp_path / "_quarto.yml").write_text(
        'project:\n  render:\n    - "missing/**/*.qmd"\n', encoding="utf-8"
    )
    assert load_repo_anchor_registry(tmp_path).section_labels == frozenset()


@pytest.mark.parametrize("pattern", ["!", "**x", ".", "**.qmd", "\\abs\\*.qmd"])
def test_malformed_render_glob_fails_closed_without_pathlib_leak(
    tmp_path: Path, pattern: str
) -> None:
    """A glob ``Path.glob`` cannot honour raises the contract error, never a pathlib leak."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "_quarto.yml").write_text(f'project:\n  render:\n    - "{pattern}"\n', encoding="utf-8")
    with pytest.raises(AnchorVerificationError) as exc_info:
        load_repo_anchor_registry(root)
    assert isinstance(exc_info.value, LedgerContractError)


def test_backslash_rooted_paths_share_one_relative_guard(tmp_path: Path) -> None:
    """One shared relative-path check refuses a ``\\``-rooted glob and bib path alike."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "refs").mkdir()
    (root / "refs" / "q.bib").write_text("@article{k,\n}\n", encoding="utf-8")
    (root / "_quarto.yml").write_text(
        'project:\n  render:\n    - "\\refs\\*.qmd"\n', encoding="utf-8"
    )
    with pytest.raises(AnchorVerificationError) as glob_exc:
        load_repo_anchor_registry(root)
    source = CitationSource(
        bib_key="k",
        bib_path="\\refs\\q.bib",
        line_start=1,
        line_end=2,
        access_tier="full-text",
    )
    with pytest.raises(AnchorVerificationError) as bib_exc:
        verify_citation_anchor(source, root)
    assert "must be relative to the repository root" in str(glob_exc.value)
    assert "must be relative to the repository root" in str(bib_exc.value)


def test_dot_path_component_glob_is_still_honoured(tmp_path: Path) -> None:
    """A ``.`` component mid-pattern parses, so only a terminating ``.`` is refused."""
    (tmp_path / "_quarto.yml").write_text(
        'project:\n  render:\n    - "./articles/*.qmd"\n    - "articles/./*.qmd"\n',
        encoding="utf-8",
    )
    articles = tmp_path / "articles"
    articles.mkdir()
    (articles / "keep.qmd").write_text("# Keep {#sec-dot-kept}\n", encoding="utf-8")
    assert load_repo_anchor_registry(tmp_path).section_labels == frozenset({"@sec-dot-kept"})


def test_symlinked_glob_hit_escaping_trusted_root_fails_closed(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.qmd").write_text("# Leak {#sec-leak}\n", encoding="utf-8")
    root = tmp_path / "repo"
    articles = root / "articles"
    articles.mkdir(parents=True)
    (root / "_quarto.yml").write_text(
        'project:\n  render:\n    - "articles/*.qmd"\n', encoding="utf-8"
    )
    try:
        (articles / "leak.qmd").symlink_to(outside / "leak.qmd")
    except OSError:
        pytest.skip("symlinks are not available on this platform")
    with pytest.raises(AnchorVerificationError):
        load_repo_anchor_registry(root)


def test_section_ids_only_in_raw_text_are_not_anchors(tmp_path: Path) -> None:
    (tmp_path / "_quarto.yml").write_text('project:\n  render:\n    - "*.qmd"\n', encoding="utf-8")
    (tmp_path / "article.qmd").write_text(
        "# Real Section {#sec-real}\n\n"
        "```\n# Fenced {#sec-fenced}\n```\n\n"
        "~~~markdown\n# Tilde Fenced {#sec-tilde}\n~~~\n\n"
        "<!-- # Commented {#sec-commented} -->\n\n"
        "<!--\n# Multi-line Commented {#sec-multiline-comment}\n-->\n\n"
        "Inline `{#sec-inline-code}` code.\n\n"
        "# After Fences {#sec-after}\n\n"
        "```\n# Unclosed Fence {#sec-unclosed}\n",
        encoding="utf-8",
    )
    registry = load_repo_anchor_registry(tmp_path)
    assert registry.section_labels == frozenset({"@sec-real", "@sec-after"})


def test_module_source_passes_repo_banned_pattern_gate() -> None:
    """The module must stay clean for the banned-pattern gate the CI quality step runs."""
    lines = SRC_FILE.read_text(encoding="utf-8").splitlines()
    assert check_banned_patterns(lines, SRC_FILE) == []


def test_ast_hygiene_zero_bare_assert_and_zero_print() -> None:
    tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))
    assert not any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
        for node in ast.walk(tree)
    )
