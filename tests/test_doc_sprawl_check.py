"""Unit and fixture tests for the #6395 doc-sprawl pilot."""

from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from src.tools import doc_sprawl_check as mod

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "doc_sprawl"
POLICY_PATH = ROOT / "config" / "doc_sprawl_policy.json"
SUPERSEDED = (
    "docs/development/adversarial-review/2026-10-16/README.md",
    "docs/development/adversarial-review/2026-10-16/baseline.md",
    "docs/development/adversarial-review/2026-10-16/fleet-synthesis.md",
    "docs/development/adversarial-review/2026-12-02/README.md",
)
SUCCESSOR_DIR = "docs/development/technical-scientific-audit/2026-12-22/"


def test_superseded_docs_and_ignore_safety() -> None:
    """Superseded docs declare metadata in place; ignore files exclude them and keep active docs."""
    policy = mod.load_policy(POLICY_PATH)
    tokens = ("Status: Superseded", "Owner:", "Superseded By:", SUCCESSOR_DIR)
    for rel in SUPERSEDED:
        header = "\n".join((ROOT / rel).read_text(encoding="utf-8").splitlines()[:20])
        assert all(tok in header for tok in tokens), f"Missing banner fields in {rel}"
    assert (ROOT / "docs/development/motion-measurement/REFERENCES.md").is_file()
    assert (ROOT / "docs/development/historical-docs-search.md").is_file()
    for name in (".cursorignore", ".agyignore", ".ignore"):
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        assert "docs/development/adversarial-review/2026-10-16/" in lines
        assert "docs/development/adversarial-review/2026-12-02/" in lines
        assert mod.check_ignore_safety(lines, policy) == []
    assert mod.check_ignore_safety(["docs/development/motion-measurement/"], policy)


def test_root_markdown_and_temp_note_fixtures() -> None:
    """Allowlist, valid/violation fixtures, and expiry-review warning behave as contracted."""
    policy = mod.load_policy(POLICY_PATH)
    assert mod.check_root_markdown(["README.md", "SPEC.md", "docs/development/a.md"], policy) == []
    got = [(f.rule, f.path, f.severity) for f in mod.check_root_markdown(["SCRATCH.md"], policy)]
    assert got == [("root_markdown_sprawl", "SCRATCH.md", "warning")]
    valid_text = (FIXTURES / "valid_note.md").read_text(encoding="utf-8")
    bad_text = (FIXTURES / "missing_metadata_note.md").read_text(encoding="utf-8")
    note = "docs/development/pilot-temp-note.md"
    assert mod.check_temp_note_metadata(note, valid_text, policy, today=date(2026, 12, 25)) == []
    exp = mod.check_temp_note_metadata(note, valid_text, policy, today=date(2027, 4, 1))
    assert [f.rule for f in exp] == ["temp_note_review_due"]
    assert "never auto-delete" in exp[0].message.lower()
    miss = mod.check_temp_note_metadata(note, bad_text, policy, today=date(2026, 12, 25))
    assert {f.rule for f in miss} == {"temp_note_missing_owner", "temp_note_missing_review_date"}


def test_cli_warn_only_and_strict_modes(tmp_path: Path) -> None:
    """CLI emits GitHub warning annotations and exits 0 in --warn-only, 1 in --strict."""
    (tmp_path / "UNLISTED.md").write_text("# Stray\n", encoding="utf-8")
    nd = tmp_path / "docs" / "development"
    nd.mkdir(parents=True)
    for dst, src in (("bad.md", "missing_metadata_note.md"), ("good.md", "valid_note.md")):
        (nd / dst).write_text((FIXTURES / src).read_text(encoding="utf-8"), encoding="utf-8")
    script = str(ROOT / "scripts/check_doc_sprawl.py")
    paths = ["UNLISTED.md", "docs/development/bad.md", "docs/development/good.md"]
    cmd = [sys.executable, script, "--repo-root", str(tmp_path), "--policy", str(POLICY_PATH)]
    cmd += ["--paths", *paths]
    warn = subprocess.run([*cmd, "--warn-only"], capture_output=True, text=True, check=False)
    assert warn.returncode == 0 and "::warning file=UNLISTED.md::" in warn.stdout
    assert (
        "::warning file=docs/development/bad.md::" in warn.stdout and "good.md" not in warn.stdout
    )
    assert (
        subprocess.run([*cmd, "--strict"], capture_output=True, text=True, check=False).returncode
        == 1
    )


def test_dbc_rejects_invalid_inputs(tmp_path: Path) -> None:
    """DbC guards reject bool, NaN, inf, NUL, wrong types, and invalid policy payloads."""
    policy = mod.load_policy(POLICY_PATH)
    for bad in (True, 123, float("nan"), float("inf"), "README.md", ["a\x00b.md"], [float("nan")]):
        with pytest.raises(mod.DocSprawlContractError):
            mod.check_root_markdown(bad, policy)  # type: ignore[arg-type]
    with pytest.raises(mod.DocSprawlContractError):
        mod.check_temp_note_metadata("docs/development/x.md", "ok", policy, today=True)  # type: ignore[arg-type]
    bad_pol = tmp_path / "bad.json"
    bad_pol.write_text('{"allowed_root_markdown": [true]}', encoding="utf-8")
    with pytest.raises(mod.DocSprawlContractError):
        mod.load_policy(bad_pol)


TEMP_NOTE = "docs/development/pilot-temp-note.md"
TODAY = date(2026, 12, 25)


def _rules(text: str, *, today: date = TODAY) -> list[str]:
    """Return the rule ids the metadata check reports for a temporary-note body."""
    policy = mod.load_policy(POLICY_PATH)
    return [f.rule for f in mod.check_temp_note_metadata(TEMP_NOTE, text, policy, today=today)]


def test_metadata_accepts_bold_and_inline_banner_forms() -> None:
    """Bold, blockquoted and mid-line banner metadata parse exactly as this pilot writes them."""
    forms = (
        "# Note\n\n**Owner:** Dieter (D-sorganization)\n**Review Date:** 2027-01-01\n",
        "# Note\n\n> **Owner:** Dieter (D-sorganization)\n> **Review Date:** 2027-01-01\n",
        "> **Status: Superseded** (pilot #6395) · **Owner:** Dieter (D-sorganization)"
        " · **Review Date:** 2027-01-01\n",
    )
    for text in forms:
        assert _rules(text) == [], text


def test_metadata_expiry_and_placeholder_values_still_warn() -> None:
    """Banner dates still expire; an empty owner or a non-ISO date still counts as missing."""
    banner = (
        "> **Status: Superseded** · **Owner:** Dieter (D-sorganization)"
        " · **Review Date:** 2026-01-05\n"
    )
    assert _rules(banner) == ["temp_note_review_due"]
    empty_owner = "# Note\n\n**Owner:** \n**Review Date:** 2027-01-01\n"
    assert _rules(empty_owner) == ["temp_note_missing_owner"]
    vague_date = "# Note\n\n**Owner:** Dieter\n**Review Date:** after the audit\n"
    assert _rules(vague_date) == ["temp_note_missing_review_date"]


def test_ignore_safety_catches_globs_and_basename_rules() -> None:
    """Globs and basename rules that can hide protected docs warn; exact superseded dirs do not."""
    policy = mod.load_policy(POLICY_PATH)
    for pattern in ("docs/**", "*.md", "adr/", "REFERENCES.md", "**/SPEC.md"):
        assert mod.check_ignore_safety([pattern], policy), pattern
    for safe in ("docs/development/adversarial-review/2026-10-16/", "docs/development/archive/"):
        assert mod.check_ignore_safety([safe], policy) == [], safe


def test_ignore_safety_catches_files_inside_protected_dirs() -> None:
    """Rules that hide a single file under a protected directory warn, too."""
    policy = mod.load_policy(POLICY_PATH)
    hiding = (
        "docs/adr/0001-markerless-mocap-publication-boundary.md",
        "**/0001-*.md",
        "docs/development/motion-measurement/*.md",
    )
    for pattern in hiding:
        findings = mod.check_ignore_safety([pattern], policy, repo_root=ROOT)
        assert findings, pattern
        assert all(f.rule == "ignore_hides_protected_doc" for f in findings)
    assert mod.check_ignore_safety(["docs/adr/README-other.md"], policy, repo_root=ROOT) == []
    leak = mod.check_ignore_safety(
        ["docs/development/motion-measurement/*.md"], policy, repo_root=ROOT
    )
    assert all("docs/adr/" not in f.message for f in leak), [f.message for f in leak]


def test_doc_sprawl_workflow_watches_the_exclusion_files() -> None:
    """The warning-only workflow must run when an exclusion file changes, or its guard never fires."""
    text = (ROOT / ".github" / "workflows" / "doc-sprawl-check.yml").read_text(encoding="utf-8")
    paths_block = text.split("paths:", 1)[1].split("]", 1)[0]
    for name in mod.IGNORE_FILE_NAMES:
        assert name in paths_block, name


def test_cli_scans_repo_ignore_files(tmp_path: Path) -> None:
    """The CLI enforces ignore-safety against the repo exclusion files, not only unit tests."""
    (tmp_path / ".ignore").write_text("adr/\n", encoding="utf-8")
    cmd = [
        sys.executable,
        str(ROOT / "scripts/check_doc_sprawl.py"),
        "--repo-root",
        str(tmp_path),
        "--policy",
        str(POLICY_PATH),
        "--paths",
    ]
    warn = subprocess.run([*cmd, "--warn-only"], capture_output=True, text=True, check=False)
    assert warn.returncode == 0
    assert "::warning file=.ignore::" in warn.stdout
    strict = subprocess.run([*cmd, "--strict"], capture_output=True, text=True, check=False)
    assert strict.returncode == 1
