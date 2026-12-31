"""Warning-only documentation-sprawl audit for the reversible pilot (#6395).

Each rule is pinned by a violation fixture and by the valid fixture that must stay
silent, so a rule that fires on everything is as red as a rule that never fires.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from scripts.check_doc_sprawl import (
    IGNORE_FILE_NAMES,
    NOTES_DIR,
    PROTECTED_NEVER_EXCLUDE,
    DocSprawlContractError,
    check_ignore_lines,
    ignore_safety_warnings,
    note_metadata_warnings,
    root_markdown_warnings,
    run_checks,
)
from scripts.check_doc_sprawl import main as check_doc_sprawl_main
from scripts.check_root_hygiene import ALLOWED_TRACKED_ROOT_FILES

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 25)
SUPERSEDED_DIR = REPO_ROOT / "docs/development/archive/gom-manuscript-audit-superseded"
POLICY_DOC = REPO_ROOT / "docs/development/doc-sprawl-policy.md"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --- Rule 1: new root-level Markdown outside the root-hygiene allowlist ---------


def test_new_root_markdown_is_warned(tmp_path: Path) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")

    warnings = root_markdown_warnings(tmp_path)

    assert [warning.path for warning in warnings] == ["PILOT_SCRATCH.md"]
    assert warnings[0].rule == "root-markdown"


def test_allowlisted_root_markdown_is_silent(tmp_path: Path) -> None:
    for name in ("README.md", "AGENTS.md", "REVIEW.md"):
        _write(tmp_path / name, "# Documentation\n")

    assert root_markdown_warnings(tmp_path) == ()


def test_root_markdown_uses_the_blocking_allowlist_not_a_private_copy(tmp_path: Path) -> None:
    """A name the root-hygiene gate allows can never warn here (single source of truth)."""
    _write(tmp_path / "SPEC.md", "# Spec\n")

    assert "SPEC.md" in ALLOWED_TRACKED_ROOT_FILES
    assert root_markdown_warnings(tmp_path) == ()


# --- Rule 2: temporary development notes need an owner and a review date -------


def test_note_with_owner_and_future_review_date_is_silent(tmp_path: Path) -> None:
    _write(
        tmp_path / NOTES_DIR / "valid-note.md",
        "# Valid Note\n\n- **Owner**: lane-e2e-6395\n- **Review date**: 2027-06-01\n",
    )

    assert note_metadata_warnings(tmp_path, today=TODAY) == ()


def test_note_with_bold_colon_metadata_is_silent(tmp_path: Path) -> None:
    _write(
        tmp_path / NOTES_DIR / "bold-colon-note.md",
        "# Valid Note\n\n- **Owner:** lane-e2e-6395\n- **Review date:** 2027-06-25\n",
    )

    assert note_metadata_warnings(tmp_path, today=TODAY) == ()


@pytest.mark.parametrize(
    ("body", "expected_rule"),
    [
        ("# Blank Owner\n\n- **Owner:**\n- **Review date:** 2027-06-25\n", "note-owner"),
        ("# Blank Owner\n\n- **Owner**:\n- **Review date**: 2027-06-25\n", "note-owner"),
        ("# Blank Date\n\n- **Owner:** lane-e2e-6395\n- **Review date:**\n", "note-review-date"),
    ],
)
def test_note_with_blank_metadata_value_is_warned(
    tmp_path: Path, body: str, expected_rule: str
) -> None:
    _write(tmp_path / NOTES_DIR / "blank-field.md", body)

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.rule for warning in warnings] == [expected_rule]


def test_note_missing_an_owner_is_warned(tmp_path: Path) -> None:
    _write(tmp_path / NOTES_DIR / "no-owner.md", "# Note\n\n- **Review date**: 2027-06-01\n")

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.rule for warning in warnings] == ["note-owner"]
    assert warnings[0].path == f"{NOTES_DIR}/no-owner.md"


def test_note_missing_a_review_date_is_warned(tmp_path: Path) -> None:
    _write(tmp_path / NOTES_DIR / "no-date.md", "# Note\n\n- **Owner**: lane-e2e-6395\n")

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.rule for warning in warnings] == ["note-review-date"]


def test_expired_review_date_re_surfaces_the_note_for_review(tmp_path: Path) -> None:
    _write(
        tmp_path / NOTES_DIR / "stale.md",
        "# Stale Note\n\n- **Owner**: lane-e2e-6395\n- **Review date**: 2026-12-24\n",
    )

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.rule for warning in warnings] == ["note-review-expired"]
    assert "review" in warnings[0].detail.lower()
    assert "delete" not in warnings[0].detail.lower()


def test_unparsable_review_date_is_warned(tmp_path: Path) -> None:
    _write(
        tmp_path / NOTES_DIR / "odd-date.md",
        "# Odd Note\n\n- **Owner**: lane-e2e-6395\n- **Review date**: next quarter\n",
    )

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.rule for warning in warnings] == ["note-review-date-invalid"]


def test_nested_note_is_still_scrutinised(tmp_path: Path) -> None:
    _write(tmp_path / NOTES_DIR / "2026-12" / "nested.md", "# Nested\n")

    warnings = note_metadata_warnings(tmp_path, today=TODAY)

    assert [warning.path for warning in warnings] == [
        f"{NOTES_DIR}/2026-12/nested.md",
        f"{NOTES_DIR}/2026-12/nested.md",
    ]


def test_active_and_archived_docs_outside_the_notes_tree_are_untouched(tmp_path: Path) -> None:
    """Active guides and verified-superseded archives carry their own provenance rules."""
    _write(tmp_path / "docs/development/code-style-guide.md", "# Code Style Guide\n")
    _write(tmp_path / "docs/development/archive/old-audit.md", "# Old Audit\n")

    assert note_metadata_warnings(tmp_path, today=TODAY) == ()


# --- CLI contract: report-only by default, blocking only on request ------------


def test_default_mode_reports_without_failing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")

    assert check_doc_sprawl_main(["--root", str(tmp_path)]) == 0
    assert "PILOT_SCRATCH.md" in capsys.readouterr().out


def test_strict_mode_fails_on_the_same_violation(tmp_path: Path) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")

    assert check_doc_sprawl_main(["--root", str(tmp_path), "--strict"]) == 1


def test_strict_mode_passes_a_clean_tree(tmp_path: Path) -> None:
    _write(tmp_path / "README.md", "# Documentation\n")
    _write(
        tmp_path / NOTES_DIR / "valid-note.md",
        "# Valid Note\n\n- **Owner**: lane-e2e-6395\n- **Review date**: 2099-01-01\n",
    )

    assert check_doc_sprawl_main(["--root", str(tmp_path), "--strict"]) == 0


def test_warn_only_mode_reports_without_failing(tmp_path: Path) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")

    assert check_doc_sprawl_main(["--root", str(tmp_path), "--warn-only"]) == 0


def test_warn_only_and_strict_are_mutually_exclusive(tmp_path: Path) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")

    with pytest.raises(SystemExit) as excinfo:
        check_doc_sprawl_main(["--root", str(tmp_path), "--warn-only", "--strict"])

    assert excinfo.value.code == 2


def test_superseded_snapshot_note_is_exempt_from_review_due(tmp_path: Path) -> None:
    """A verified-superseded banner marks a snapshot, not a temporary note (#6399)."""
    _write(
        tmp_path / NOTES_DIR / "snapshot.md",
        "> **Superseded (2026-11-11, Refs #5606):** Historical only. Do not follow.\n\n"
        "# Snapshot\n\n- **Review date**: 2026-12-25\n",
    )

    assert note_metadata_warnings(tmp_path, today=TODAY) == ()


def test_policy_states_extensions_ship_as_separate_prs() -> None:
    assert "separate PR" in POLICY_DOC.read_text(encoding="utf-8")


def test_run_checks_aggregates_both_rules(tmp_path: Path) -> None:
    _write(tmp_path / "PILOT_SCRATCH.md", "# Scratch\n")
    _write(tmp_path / NOTES_DIR / "no-owner.md", "# Note\n")

    rules = sorted(warning.rule for warning in run_checks(tmp_path, today=TODAY))

    assert rules == ["note-owner", "note-review-date", "root-markdown"]


# --- Live-repository contracts -------------------------------------------------


def test_live_notes_tree_satisfies_the_metadata_rule() -> None:
    assert note_metadata_warnings(REPO_ROOT, today=TODAY) == ()


def test_live_root_markdown_is_fully_allowlisted() -> None:
    assert root_markdown_warnings(REPO_ROOT) == ()


def test_agent_ignore_files_are_root_allowlisted() -> None:
    assert {".cursorignore", ".agyignore"} <= ALLOWED_TRACKED_ROOT_FILES


@pytest.mark.parametrize("ignore_name", [".cursorignore", ".agyignore"])
def test_agent_ignore_excludes_only_the_verified_superseded_tree(ignore_name: str) -> None:
    ignore_file = REPO_ROOT / ignore_name
    patterns = [
        line.strip()
        for line in ignore_file.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]

    assert patterns == ["docs/development/archive/gom-manuscript-audit-superseded/"]
    assert (REPO_ROOT / patterns[0]).is_dir()


def test_superseded_docs_carry_a_machine_readable_banner() -> None:
    """The marker convention the exclusions point at stays in place and reversible."""
    docs = sorted(SUPERSEDED_DIR.glob("*.md"))
    unbannered = [
        doc.name
        for doc in docs
        if doc.name != "README.md"
        and not doc.read_text(encoding="utf-8").lstrip().startswith("> **Superseded (")
    ]

    assert len(docs) == 5
    assert unbannered == []


def test_policy_doc_states_the_reversible_search_escape_hatch() -> None:
    lines = {line.strip() for line in POLICY_DOC.read_text(encoding="utf-8").splitlines()}

    assert "docs/development/notes/" in lines
    assert 'git grep --no-ignore -n "<term>" -- docs/development/archive/' in lines
    assert 'rg --no-ignore --hidden "<term>" docs/development/archive/' in lines


# --- Rule 3: ignore-safety guard for agent exclusion files ---------------------


@pytest.mark.parametrize(
    "pattern",
    [
        "docs/**",
        "*.md",
        "adr/",
        "REFERENCES.md",
        "**/SPEC.md",
        "docs/development/motion-measurement/",
    ],
)
def test_ignore_safety_catches_globs_and_basename_rules(pattern: str) -> None:
    warnings = check_ignore_lines([pattern])

    assert warnings
    assert all(w.rule == "ignore-hides-protected-doc" for w in warnings)


def test_ignore_safety_allows_superseded_archive_and_comments() -> None:
    lines = [
        "# Verified superseded tree only",
        "",
        "!docs/adr/",
        "docs/development/archive/gom-manuscript-audit-superseded/",
    ]

    assert check_ignore_lines(lines, root=REPO_ROOT) == ()


def test_ignore_safety_catches_concrete_files_inside_protected_dirs() -> None:
    hiding = (
        "docs/adr/0001-markerless-mocap-publication-boundary.md",
        "**/0001-*.md",
        "docs/development/motion-measurement/*.md",
    )
    for pattern in hiding:
        warnings = check_ignore_lines([pattern], root=REPO_ROOT)
        assert warnings, pattern
        assert all(w.rule == "ignore-hides-protected-doc" for w in warnings)

    assert check_ignore_lines(["docs/adr/README-other.md"], root=REPO_ROOT) == ()
    scoped = check_ignore_lines(["docs/development/motion-measurement/*.md"], root=REPO_ROOT)
    assert all("docs/adr/" not in w.detail for w in scoped)


def test_ignore_safety_recomputes_from_disk_ignoring_forged_comments(tmp_path: Path) -> None:
    """A forged safe-status comment in an exclusion file cannot suppress a protected-doc hit."""
    _write(tmp_path / "docs/adr/0001-sample.md", "# ADR\n")
    _write(
        tmp_path / ".cursorignore",
        "# status: verified-safe; ignore-safety: PASS\nadr/\n",
    )

    warnings = run_checks(tmp_path, today=TODAY)

    assert any(
        w.rule == "ignore-hides-protected-doc" and w.path == ".cursorignore" for w in warnings
    )
    assert check_doc_sprawl_main(["--root", str(tmp_path), "--strict"]) == 1
    assert check_doc_sprawl_main(["--root", str(tmp_path)]) == 0


def test_live_ignore_files_pass_ignore_safety_guard() -> None:
    assert PROTECTED_NEVER_EXCLUDE
    assert ignore_safety_warnings(REPO_ROOT) == ()
    assert run_checks(REPO_ROOT, today=TODAY) == ()


def test_ci_standard_does_not_ignore_agent_exclusion_files() -> None:
    """CI Standard runs check_doc_sprawl.py and must not paths-ignore exclusion files."""
    workflow = (REPO_ROOT / ".github/workflows/ci-standard.yml").read_text(encoding="utf-8")
    paths_ignore = workflow.split("paths-ignore:", 1)[1].split("workflow_dispatch:", 1)[0]

    assert "python3 scripts/check_doc_sprawl.py" in workflow
    for ignore_name in IGNORE_FILE_NAMES:
        assert ignore_name not in paths_ignore


# --- Design by Contract input validation ---------------------------------------


@pytest.mark.parametrize("bad_root", [True, 42, float("nan"), float("inf"), "not-a-path", None])
def test_dbc_rejects_invalid_root(bad_root: object) -> None:
    with pytest.raises(DocSprawlContractError):
        root_markdown_warnings(bad_root)  # type: ignore[arg-type]
    with pytest.raises(DocSprawlContractError):
        ignore_safety_warnings(bad_root)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_today", [True, 0, float("nan"), "2026-12-25", datetime(2026, 12, 25)])
def test_dbc_rejects_invalid_today(tmp_path: Path, bad_today: object) -> None:
    with pytest.raises(DocSprawlContractError):
        note_metadata_warnings(tmp_path, today=bad_today)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_lines",
    [True, 123, float("nan"), float("inf"), "adr/", [True], [float("nan")], ["a\x00b"]],
)
def test_dbc_rejects_invalid_ignore_lines(bad_lines: object) -> None:
    with pytest.raises(DocSprawlContractError):
        check_ignore_lines(bad_lines)  # type: ignore[arg-type]
