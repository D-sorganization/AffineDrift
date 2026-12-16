"""Onboarding-gap manifest validator contracts (Refs #5587, slice 4)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from src.tools.upstream_onboarding_gap_validator import (
    OnboardingGapContractError,
    audit_onboarding_gaps,
    compute_coverage_summary,
    load_onboarding_manifest,
    main,
)

VALID_SHA = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL_MANIFEST = REPO_ROOT / "data" / "companion" / "upstream_onboarding_gap_manifest.json"
HELD_DOC = "pages/upstreamdrift-engine-protocol.qmd"


def _entry(capability_id: str, doc: str, status: str, **overrides: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "capability_id": capability_id,
        "upstream_module_path": "src/shared/python/engine_core/interfaces.py",
        "onboarding_doc_path": doc,
        "status": status,
        "hold_ref": "#5781/#5620" if status == "held" else None,
        "llms_txt_indexed": False,
        "last_audited_sha": VALID_SHA,
    }
    entry.update(overrides)
    return entry


def _write_manifest(root: Path, entries: list[dict[str, object]], sha: str = VALID_SHA) -> Path:
    manifest_path = root / "data" / "companion" / "upstream_onboarding_gap_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "affinedrift/upstream-onboarding-gap-manifest/v1",
        "pinned_upstream_sha": sha,
        "capabilities": entries,
    }
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return manifest_path


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_valid_manifest_and_ratio_closure(tmp_path: Path) -> None:
    _write(tmp_path, "pages/upstreamdrift-conventions.qmd", "# UpstreamDrift Conventions\n")
    _write(tmp_path, "llms.txt", "- pages/upstreamdrift-conventions.qmd\n")
    manifest_path = _write_manifest(
        tmp_path,
        [
            _entry(
                "conventions_6d_spatial",
                "pages/upstreamdrift-conventions.qmd",
                "covered",
                llms_txt_indexed=True,
            ),
            _entry("engine_protocol_interface", HELD_DOC, "held"),
            _entry("ztcf_walkthrough", "pages/upstreamdrift-ztcf-walkthrough.qmd", "gap"),
        ],
    )
    summary = compute_coverage_summary(load_onboarding_manifest(manifest_path))
    assert summary.total_capabilities == 3
    ratio_sum = summary.covered_ratio + summary.gap_ratio + summary.held_ratio
    assert math.isclose(ratio_sum, 1.0, rel_tol=0.0, abs_tol=1e-12)
    report = audit_onboarding_gaps(tmp_path, manifest_path)
    assert report.passed is True
    assert report.findings == ()


@pytest.mark.parametrize("bad_sha", ["27b6eea", "main", VALID_SHA.upper(), "z" * 40])
def test_rejects_non_40hex_lowercase_sha(tmp_path: Path, bad_sha: str) -> None:
    manifest_path = _write_manifest(tmp_path, [], sha=bad_sha)
    with pytest.raises(OnboardingGapContractError, match="40-hex"):
        load_onboarding_manifest(manifest_path)


def test_fails_when_covered_guide_missing_on_disk(tmp_path: Path) -> None:
    _write(tmp_path, "llms.txt", "")
    manifest_path = _write_manifest(
        tmp_path, [_entry("getting_started", "pages/upstreamdrift-getting-started.qmd", "covered")]
    )
    report = audit_onboarding_gaps(tmp_path, manifest_path)
    assert report.passed is False
    assert any(f.rule_id == "GAP-DOC-MISSING" for f in report.findings)


def test_fails_when_llms_txt_index_missing_covered_guide(tmp_path: Path) -> None:
    _write(tmp_path, "models/programming/engines.qmd", "# Engines\n")
    _write(tmp_path, "llms.txt", "# Empty index\n")
    manifest_path = _write_manifest(
        tmp_path,
        [
            _entry(
                "engine_tiers", "models/programming/engines.qmd", "covered", llms_txt_indexed=True
            )
        ],
    )
    report = audit_onboarding_gaps(tmp_path, manifest_path)
    assert report.passed is False
    assert any(f.rule_id == "GAP-LLMS-UNINDEXED" for f in report.findings)


def test_standing_hold_quarantine_rejects_held_diff(tmp_path: Path) -> None:
    manifest_path = _write_manifest(tmp_path, [_entry("engine_protocol", HELD_DOC, "held")])
    report = audit_onboarding_gaps(tmp_path, manifest_path, changed_paths=(HELD_DOC,))
    assert report.passed is False
    assert any(f.rule_id == "GAP-HOLD-VIOLATION" for f in report.findings)


def test_canonical_manifest_passes_against_repository() -> None:
    report = audit_onboarding_gaps(REPO_ROOT, CANONICAL_MANIFEST)
    assert (report.passed, report.findings) == (True, ())


@pytest.mark.parametrize(
    ("entries", "match"),
    [
        ([_entry("engine_protocol", HELD_DOC, "held", hold_ref=None)], "hold_ref"),
        ([_entry("dup", "pages/a.qmd", "gap"), _entry("dup", "pages/a.qmd", "gap")], "duplicate"),
        ([_entry("escape", "../outside.qmd", "covered")], "traversal"),
    ],
)
def test_rejects_contract_violations(
    tmp_path: Path, entries: list[dict[str, object]], match: str
) -> None:
    with pytest.raises(OnboardingGapContractError, match=match):
        load_onboarding_manifest(_write_manifest(tmp_path, entries))


def test_rejects_non_finite_json_constants(tmp_path: Path) -> None:
    manifest_path = tmp_path / "m.json"
    manifest_path.write_text('{"schema_version": NaN}', encoding="utf-8")
    with pytest.raises(OnboardingGapContractError, match="non-finite"):
        load_onboarding_manifest(manifest_path)


def test_llms_txt_accepts_rendered_html_route(tmp_path: Path) -> None:
    _write(tmp_path, "pages/guide.qmd", "# Guide\n")
    _write(tmp_path, "llms.txt", "- [Guide](https://example.org/pages/guide.html)\n")
    manifest_path = _write_manifest(
        tmp_path, [_entry("guide", "pages/guide.qmd", "covered", llms_txt_indexed=True)]
    )
    assert audit_onboarding_gaps(tmp_path, manifest_path).passed is True


def test_audit_writes_no_files(tmp_path: Path) -> None:
    manifest_path = _write_manifest(tmp_path, [_entry("gap_only", "pages/x.qmd", "gap")])
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    audit_onboarding_gaps(tmp_path, manifest_path)
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before


def test_cli_exit_codes(tmp_path: Path) -> None:
    assert main(["--repo-root", str(REPO_ROOT)]) == 0
    missing = _write_manifest(tmp_path, [_entry("missing", "pages/none.qmd", "covered")])
    assert main(["--repo-root", str(tmp_path), "--manifest", str(missing)]) == 1
    bad = _write_manifest(tmp_path, [], sha="main")
    assert main(["--repo-root", str(tmp_path), "--manifest", str(bad)]) == 2
