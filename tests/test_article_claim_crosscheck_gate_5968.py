from __future__ import annotations

import ast
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts.grf_observability.article_claim_crosscheck_gate import (
    REQUIRED_CLAIM_IDS,
    ArticleCrosscheckContractError,
    ArticleHygieneError,
    EvidenceMismatchError,
    validate_tolerance,
    verify_article_claim_crosscheck,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO_ROOT / "scripts/grf_observability/article_claim_crosscheck_gate.py"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _build_valid_workspace(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    art_dir = tmp_path / "articles"
    fig_dir = art_dir / "grf-observability-and-loop-decoupling/figures"
    ev_dir = tmp_path / "docs/development/grf-observability"
    fig_dir.mkdir(parents=True)
    ev_dir.mkdir(parents=True)

    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>'
    fig_path = fig_dir / "fig_decoupling.svg"
    fig_path.write_bytes(svg_bytes)

    qmd_text = (
        "---\ntitle: GRF Observability\ndraft: true\n---\n\n"
        "Net 6D GRF observability {#eq-grf_row_blocks}.\n"
        "Bilateral double-support nullspace n_diff=6 {#eq-grf_differential_family}.\n"
        "Upper/lower cut-set decoupling J_GRF,U=0 {#eq-grf_null_split}.\n"
        "Channel accounting and detector asymmetry {#eq-grf_channel_accounting}.\n\n"
        "![Decoupling](grf-observability-and-loop-decoupling/figures/fig_decoupling.svg)\n"
    )
    qmd_path = art_dir / "grf-observability-and-loop-decoupling.qmd"
    qmd_path.write_text(qmd_text, encoding="utf-8")

    anchors = {
        "net_6d_grf_observability": "#eq-grf_row_blocks",
        "bilateral_double_support_nullspace": "#eq-grf_differential_family",
        "upper_lower_cut_set_decoupling": "#eq-grf_null_split",
        "single_plate_detector_asymmetry": "#eq-grf_channel_accounting",
    }
    claims: list[dict[str, Any]] = []
    for cid in sorted(REQUIRED_CLAIM_IDS):
        ev_file = ev_dir / f"{cid}.json"
        payload = json.dumps({"claim_id": cid, "passed": True}, sort_keys=True).encode("utf-8")
        ev_file.write_bytes(payload)
        claims.append(
            {
                "claim_id": cid,
                "anchor": anchors[cid],
                "evidence_path": f"docs/development/grf-observability/{cid}.json",
                "sha256": _sha256_bytes(payload),
                "passed": True,
                "residual": 1e-13,
            }
        )

    manifest = {
        "schema_version": "affinedrift/grf-article-crosscheck/v1",
        "claims": claims,
        "figures": [
            {
                "path": "articles/grf-observability-and-loop-decoupling/figures/fig_decoupling.svg",
                "sha256": _sha256_bytes(svg_bytes),
            }
        ],
    }
    return qmd_path, manifest


def test_valid_dict_and_json_manifest_pass_and_stay_immutable(tmp_path: Path) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    snapshot = copy.deepcopy(manifest)

    report = verify_article_claim_crosscheck(qmd_path, manifest, tmp_path, residual_tol=1e-11)
    assert report.ok is True
    assert set(report.checked_claims) == REQUIRED_CLAIM_IDS
    assert report.checked_figures == (
        "articles/grf-observability-and-loop-decoupling/figures/fig_decoupling.svg",
    )
    assert report.max_residual == pytest.approx(1e-13, abs=0.0)
    assert manifest == snapshot
    with pytest.raises(AttributeError):
        report.ok = False  # type: ignore[misc]

    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    report_from_file = verify_article_claim_crosscheck(qmd_path, manifest_path, tmp_path)
    assert report_from_file == report


def test_missing_required_claim_or_failing_evidence_rejected(tmp_path: Path) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    manifest_missing = copy.deepcopy(manifest)
    manifest_missing["claims"].pop()
    with pytest.raises(EvidenceMismatchError):
        verify_article_claim_crosscheck(qmd_path, manifest_missing, tmp_path)

    manifest_failed = copy.deepcopy(manifest)
    manifest_failed["claims"][0]["passed"] = False
    with pytest.raises(EvidenceMismatchError):
        verify_article_claim_crosscheck(qmd_path, manifest_failed, tmp_path)


@pytest.mark.parametrize(
    "bad_token",
    [
        "th_a48f2b9c13c0",
        "th_A48F2B9C13C0",
        "TO" + "DO",
        "todo: fill in",
        "Todo later",
        "TBD",
        "tbd",
        "FIX" + "ME",
        "X" + "XX",
        "x" + "xx",
        "???",
    ],
)
def test_rejects_internal_panel_id_and_placeholders_in_prose(
    tmp_path: Path, bad_token: str
) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    qmd_path.write_text(
        qmd_path.read_text(encoding="utf-8") + f"\nNote: {bad_token} pending.\n",
        encoding="utf-8",
    )
    with pytest.raises(ArticleHygieneError):
        verify_article_claim_crosscheck(qmd_path, manifest, tmp_path)


def test_rejects_stale_sha256_missing_figure_and_path_escape(tmp_path: Path) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    bad_hash = copy.deepcopy(manifest)
    bad_hash["claims"][0]["sha256"] = "0" * 64
    with pytest.raises(EvidenceMismatchError):
        verify_article_claim_crosscheck(qmd_path, bad_hash, tmp_path)

    escape = copy.deepcopy(manifest)
    escape["claims"][0]["evidence_path"] = "../outside.json"
    with pytest.raises(ArticleCrosscheckContractError):
        verify_article_claim_crosscheck(qmd_path, escape, tmp_path)

    fig = tmp_path / "articles/grf-observability-and-loop-decoupling/figures/fig_decoupling.svg"
    fig.unlink()
    with pytest.raises(EvidenceMismatchError):
        verify_article_claim_crosscheck(qmd_path, manifest, tmp_path)


@pytest.mark.parametrize(
    "bad_val",
    [True, False, float("nan"), float("inf"), float("-inf"), -1e-12, 1.5, "1e-11", None, 1 + 0j],
)
def test_rejects_bool_nan_inf_out_of_range_and_wrong_type_numerics(
    tmp_path: Path, bad_val: object
) -> None:
    with pytest.raises(ArticleCrosscheckContractError):
        validate_tolerance(bad_val, name="residual_tol")

    qmd_path, manifest = _build_valid_workspace(tmp_path)
    manifest["claims"][0]["residual"] = bad_val
    with pytest.raises(ArticleCrosscheckContractError):
        verify_article_claim_crosscheck(qmd_path, manifest, tmp_path)


def test_ast_zero_assert_zero_print_and_dash_o_enforcement() -> None:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"), filename=str(MODULE_PATH))
    forbidden_mods = {"urllib", "http", "socket", "requests", "random"}
    for node in ast.walk(tree):
        assert not isinstance(node, ast.Assert), "ast.Assert forbidden for python -O safety"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id != "print", "print() forbidden in verifier module"
        if isinstance(node, ast.Import):
            assert not ({a.name.split(".")[0] for a in node.names} & forbidden_mods)
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_mods

    probe = (
        "from scripts.grf_observability.article_claim_crosscheck_gate import "
        "ArticleCrosscheckContractError, validate_tolerance\n"
        "try:\n"
        "    validate_tolerance(True, name='residual_tol')\n"
        "except ArticleCrosscheckContractError:\n"
        "    raise SystemExit(0)\n"
        "raise SystemExit(1)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-O", "-c", probe], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr


def test_rejects_repointed_claim_anchor(tmp_path: Path) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    repointed = copy.deepcopy(manifest)
    # Swap anchors between two valid equations present in prose.
    repointed["claims"][0]["anchor"], repointed["claims"][1]["anchor"] = (
        repointed["claims"][1]["anchor"],
        repointed["claims"][0]["anchor"],
    )
    with pytest.raises(EvidenceMismatchError):
        verify_article_claim_crosscheck(qmd_path, repointed, tmp_path)


def test_parent_relative_article_image_allowed_but_escape_rejected(tmp_path: Path) -> None:
    qmd_path, manifest = _build_valid_workspace(tmp_path)
    shared_dir = tmp_path / "docs/development/grf-observability"
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg"><circle r="5"/></svg>'
    (shared_dir / "shared.svg").write_bytes(svg_bytes)
    manifest["figures"].append(
        {
            "path": "docs/development/grf-observability/shared.svg",
            "sha256": _sha256_bytes(svg_bytes),
        }
    )
    qmd_path.write_text(
        qmd_path.read_text(encoding="utf-8")
        + "\n![Shared](../docs/development/grf-observability/shared.svg)\n",
        encoding="utf-8",
    )
    report = verify_article_claim_crosscheck(qmd_path, manifest, tmp_path)
    assert "docs/development/grf-observability/shared.svg" in report.checked_figures

    qmd_path.write_text(
        qmd_path.read_text(encoding="utf-8") + "\n![Escape](../../outside.svg)\n",
        encoding="utf-8",
    )
    with pytest.raises(ArticleCrosscheckContractError):
        verify_article_claim_crosscheck(qmd_path, manifest, tmp_path)


def test_real_article_and_committed_manifest_pass() -> None:
    article_path = REPO_ROOT / "articles/grf-observability-and-loop-decoupling.qmd"
    manifest_path = (
        REPO_ROOT / "docs/development/grf-observability/article-crosscheck-manifest.json"
    )
    report = verify_article_claim_crosscheck(article_path, manifest_path, REPO_ROOT)
    assert report.ok is True
    assert set(report.checked_claims) == REQUIRED_CLAIM_IDS
    assert "docs/development/grf-observability/plate-schematic.svg" in report.checked_figures
