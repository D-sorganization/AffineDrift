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


def test_superseded_adversarial_review_docs_marked_in_place() -> None:
    """Marked superseded docs keep their paths and declare status, owner, and successor."""
    tokens = ("Status: Superseded", "Owner:", "Superseded By:", SUCCESSOR_DIR)
    for rel in SUPERSEDED:
        header = "\n".join((ROOT / rel).read_text(encoding="utf-8").splitlines()[:20])
        assert all(tok in header for tok in tokens), f"Missing banner fields in {rel}"


def test_ignore_files_exclude_superseded_and_keep_active_docs() -> None:
    """Agent/search ignore files exclude superseded snapshots and never hide protected docs."""
    policy = mod.load_policy(POLICY_PATH)
    assert (ROOT / "docs/development/motion-measurement/REFERENCES.md").is_file()
    assert (ROOT / "docs/development/historical-docs-search.md").is_file()
    for name in (".cursorignore", ".agyignore", ".ignore"):
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        assert "docs/development/adversarial-review/2026-10-16/" in lines
        assert "docs/development/adversarial-review/2026-12-02/" in lines
        assert mod.check_ignore_safety(lines, policy) == []
    assert mod.check_ignore_safety(["docs/development/motion-measurement/"], policy)


def test_root_markdown_allowlist_violation_and_valid() -> None:
    """Unallowlisted root .md files trigger a warning; allowlisted root files pass."""
    policy = mod.load_policy(POLICY_PATH)
    assert mod.check_root_markdown(["README.md", "SPEC.md", "docs/development/a.md"], policy) == []
    got = [(f.rule, f.path, f.severity) for f in mod.check_root_markdown(["SCRATCH.md"], policy)]
    assert got == [("root_markdown_sprawl", "SCRATCH.md", "warning")]


def test_temp_note_fixtures_valid_violation_and_expiry() -> None:
    """Fixture notes validate owner/review_date presence and warn without deleting on expiry."""
    policy = mod.load_policy(POLICY_PATH)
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
    assert "::warning file=docs/development/bad.md::" in warn.stdout
    assert "good.md" not in warn.stdout
    strict = subprocess.run([*cmd, "--strict"], capture_output=True, text=True, check=False)
    assert strict.returncode == 1


def test_dbc_rejects_invalid_inputs(tmp_path: Path) -> None:
    """DbC guards reject bool, NaN, inf, NUL, wrong types, and invalid policy payloads."""
    policy = mod.load_policy(POLICY_PATH)
    bad_inputs = (True, 123, float("nan"), float("inf"), "README.md", ["a\x00b.md"], [float("nan")])
    for bad in bad_inputs:
        with pytest.raises(mod.DocSprawlContractError):
            mod.check_root_markdown(bad, policy)  # type: ignore[arg-type]
    with pytest.raises(mod.DocSprawlContractError):
        mod.check_temp_note_metadata("docs/development/x.md", "ok", policy, today=True)  # type: ignore[arg-type]
    bad_pol = tmp_path / "bad.json"
    bad_pol.write_text('{"allowed_root_markdown": [true]}', encoding="utf-8")
    with pytest.raises(mod.DocSprawlContractError):
        mod.load_policy(bad_pol)
