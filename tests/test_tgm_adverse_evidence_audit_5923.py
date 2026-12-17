"""Tests for the TGM adverse-verdict evidence auditor (#5923 citation-access slice)."""

from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import pytest

from src.tools.tgm_adverse_evidence_audit import (
    AdverseEvidenceError,
    audit_adverse_evidence,
    is_adverse,
    main,
    verify_metrics,
)

FIELDS = ("claim_id", "verdict", "evidence_refs", "evidence_artifact", "artifact_sha256", "excerpt")
BIB = """@article{fullKey, access = {full-text},
}
@article{absKey, access = {abstract-only},
}
@book{unverifiedKey, note = {full-text, unverified},
}
@misc{noteKey, keywords = {mechanics, Full-Text},
}
"""
CLOSED = {
    "total_claims": 2.0,
    "adverse_count": 1.0,
    "non_adverse_count": 1.0,
    "verified_adverse_count": 1.0,
    "adverse_fraction": 0.5,
    "coverage_ratio": 1.0,
}


def _repo(tmp_path: Path, rows: list[dict[str, str]]) -> tuple[Path, Path, Path]:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "check.py").write_text("x = 1\n", encoding="utf-8")
    claims = tmp_path / "claims.csv"
    with claims.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({name: row.get(name, "") for name in FIELDS} for row in rows)
    bib = tmp_path / "refs.bib"
    bib.write_text(BIB, encoding="utf-8")
    return tmp_path, claims, bib


def _adverse(claim_id: str = "C01", **fields: str) -> dict[str, str]:
    row = {
        "claim_id": claim_id,
        "verdict": "Contradicted",
        "evidence_refs": "fullKey",
        "evidence_artifact": "models/check.py",
    }
    return row | fields


def _audit(tmp_path: Path, rows: list[dict[str, str]]):  # type: ignore[no-untyped-def]
    root, claims, bib = _repo(tmp_path, rows)
    return audit_adverse_evidence(claims, [bib], root)


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [(" Contradicted ", True), ("MISAPPLIED PHYSICS", True), ("adverse", True)]
    + [("Partly supported", False), ("Unfalsifiable", False)],
)
def test_adverse_verdicts_are_trimmed_and_case_folded(verdict: str, expected: bool) -> None:
    assert is_adverse(verdict) is expected


def test_verified_adverse_row_passes_and_metrics_close(tmp_path: Path) -> None:
    report = _audit(tmp_path, [_adverse(), {"claim_id": "C02", "verdict": "Supported"}])
    assert report.findings == ()
    assert report.metrics == CLOSED
    assert all(type(value) is float for value in report.metrics.values())


def test_keyword_full_text_tag_counts_as_verified(tmp_path: Path) -> None:
    assert _audit(tmp_path, [_adverse(evidence_refs="noteKey")]).findings == ()


@pytest.mark.parametrize(
    ("refs", "reason"),
    [
        ("absKey", "not full-text"),
        ("unverifiedKey", "not full-text"),
        ("missingKey", "missing"),
        ("fullKey; absKey", "not full-text"),
        ("", "no BibTeX key"),
    ],
)
def test_bib_access_fails_closed_with_claim_and_key(tmp_path: Path, refs: str, reason: str) -> None:
    report = _audit(tmp_path, [_adverse("C07", evidence_refs=refs)])
    assert len(report.findings) == 1
    assert "C07" in report.findings[0] and reason in report.findings[0]
    if refs and refs != "fullKey; absKey":
        assert refs in report.findings[0]
    assert report.metrics["coverage_ratio"] == 0.0


@pytest.mark.parametrize(
    ("artifact", "reason"),
    [
        ("", "evidence_artifact"),
        ("models/check.txt", "extension"),
        ("../outside.py", "outside the repo root"),
        ("models/absent.json", "does not exist"),
        ("models/ocr_page.png", "page token"),
        ("models/page_photo-12.pdf", "page token"),
        ("figures/scan/p3.svg", "page token"),
    ],
)
def test_artifact_path_contract(tmp_path: Path, artifact: str, reason: str) -> None:
    report = _audit(tmp_path, [_adverse("C09", evidence_artifact=artifact)])
    assert len(report.findings) == 1 and "C09" in report.findings[0]
    assert reason in report.findings[0]


def test_artifact_sha256_must_match_when_declared(tmp_path: Path) -> None:
    digest = hashlib.sha256(b"x = 1\n").hexdigest()
    assert _audit(tmp_path, [_adverse(artifact_sha256=digest)]).findings == ()
    (tmp_path / "w").mkdir()
    wrong = _audit(tmp_path / "w", [_adverse(artifact_sha256="0" * 64)])
    assert "sha256 mismatch" in wrong.findings[0]


@pytest.mark.parametrize("declared", ["ABC", "A" * 64, "g" * 64])
def test_artifact_sha256_must_be_lowercase_64_hex(tmp_path: Path, declared: str) -> None:
    report = _audit(tmp_path, [_adverse(artifact_sha256=declared)])
    assert "lowercase 64-hex" in report.findings[0]


def test_quoted_excerpt_is_at_most_25_words(tmp_path: Path) -> None:
    ok = " ".join(["w"] * 25)
    assert _audit(tmp_path, [_adverse(excerpt=ok)]).findings == ()
    long_dir = tmp_path / "long"
    long_dir.mkdir()
    report = _audit(long_dir, [_adverse("C11", excerpt=ok + " extra")])
    assert "C11" in report.findings[0] and "25 words" in report.findings[0]


def test_empty_claims_file_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(AdverseEvidenceError, match="no claims"):
        _audit(tmp_path, [])


@pytest.mark.parametrize("bad", [True, math.nan, math.inf, "3"], ids=["bool", "nan", "inf", "str"])
def test_metrics_reject_bool_nan_inf_before_conversion(bad: object) -> None:
    metrics: dict[str, object] = {**CLOSED, "adverse_count": bad}
    with pytest.raises(AdverseEvidenceError, match="adverse_count"):
        verify_metrics(metrics)


def test_metrics_must_close(tmp_path: Path) -> None:
    metrics = _audit(tmp_path, [_adverse()]).metrics | {"non_adverse_count": 1.0}
    with pytest.raises(AdverseEvidenceError, match="total_claims"):
        verify_metrics(metrics)


def test_cli_exits_zero_on_pass_and_one_on_findings(tmp_path: Path) -> None:
    root, claims, bib = _repo(tmp_path, [_adverse()])
    args = ["--claims", str(claims), "--bib", str(bib), "--root", str(root)]
    assert main(args) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    root, claims, bib = _repo(bad, [_adverse(evidence_refs="absKey")])
    assert main(["--claims", str(claims), "--bib", str(bib), "--root", str(root)]) == 1


@pytest.mark.parametrize("column", ["claim_id", "verdict", "evidence_refs", "evidence_artifact"])
def test_missing_required_column_fails_closed(tmp_path: Path, column: str) -> None:
    root, claims, bib = _repo(tmp_path, [_adverse(), _adverse("C02")])
    with claims.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    kept = [name for name in FIELDS if name != column]
    with claims.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=kept)
        writer.writeheader()
        writer.writerows({name: row[name] for name in kept} for row in rows)
    with pytest.raises(AdverseEvidenceError, match=rf"missing required column.*{column}"):
        audit_adverse_evidence(claims, [bib], root)
    assert main(["--claims", str(claims), "--bib", str(bib), "--root", str(root)]) == 1


def test_zero_byte_claims_file_fails_closed_on_missing_columns(tmp_path: Path) -> None:
    root, claims, bib = _repo(tmp_path, [_adverse()])
    claims.write_text("", encoding="utf-8")
    with pytest.raises(AdverseEvidenceError, match="missing required column"):
        audit_adverse_evidence(claims, [bib], root)


def test_optional_columns_may_be_absent(tmp_path: Path) -> None:
    root, claims, bib = _repo(tmp_path, [_adverse()])
    claims.write_text(
        "claim_id,verdict,evidence_refs,evidence_artifact\nC01,Contradicted,fullKey,models/check.py\n",
        encoding="utf-8",
    )
    report = audit_adverse_evidence(claims, [bib], root)
    assert report.findings == () and report.metrics["coverage_ratio"] == 1.0
