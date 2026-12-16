"""Failing-first, zero-mock, zero-RNG suite for the GRF rank bundle provenance (Epic #5968)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.rank_bundle_provenance import (
    BUNDLE_SCHEMA_VERSION,
    ProvenanceError,
    RankBundleContractError,
    RankCaseSpec,
    build_rank_reproducibility_bundle,
    verify_rank_bundle_provenance,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CLI_PATH = REPO_ROOT / "scripts" / "grf_observability" / "rank_bundle_provenance.py"
VALID_UD_SHA = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
CLEAN_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40">' '<path d="M0 0L10 10"/></svg>\n'
)
UD_URL = "https://github.com/D-sorganization/UpstreamDrift/blob"
DEFAULT_ARTICLE = (
    "---\ntitle: GRF Observability\ndraft: true\n---\n"
    "![Rank](grf-observability-and-loop-decoupling/figures/rank-conditioning.svg)\n"
    f"[UD]({UD_URL}/{VALID_UD_SHA}/src/lower_body_counts.py)\n"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_nullspace(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lead = {"lead_plate_detected": 3, "lead_plate_total": 3}
    trail = {"trail_plate_detected": 0, "trail_plate_total": 3}
    payload = {"schema_version": "v1", "one_sided_feasibility": {**lead, **trail}}
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _make_workspace(
    tmp_path: Path, svg_body: str = CLEAN_SVG, article_body: str = DEFAULT_ARTICLE
) -> dict[str, Path]:
    nullspace = tmp_path / "docs" / "development" / "grf-observability" / "nullspace-counts.json"
    _write_nullspace(nullspace)
    figs = tmp_path / "articles" / "grf-observability-and-loop-decoupling" / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    (fig_path := figs / "rank-conditioning.svg").write_text(svg_body, encoding="utf-8")
    article = figs.parent.with_suffix(".qmd")
    article.write_text(article_body, encoding="utf-8")
    return dict(root=tmp_path, nullspace=nullspace, figs=figs, fig=fig_path, article=article)


def _bilateral(name: str, rows: int) -> RankCaseSpec:
    # G = [I | I]: G G^T = 2 I, so every singular value is sqrt(2); rank = nullity = rows.
    g_b = np.hstack([np.eye(rows, dtype=np.float64)] * 2)
    return RankCaseSpec(name=name, matrix=g_b, expected_rank=rows, expected_nullity=rows)


def _canonical_rank_cases() -> list[RankCaseSpec]:
    return [_bilateral("planar_bilateral", 3), _bilateral("spatial_bilateral", 6)]


def _build(ws: dict[str, Path], out: Path, cases=None, commit: str = VALID_UD_SHA) -> dict:
    cases = _canonical_rank_cases() if cases is None else cases
    args = (ws["nullspace"], cases, ws["figs"], commit, out)
    return build_rank_reproducibility_bundle(*args, repo_root=ws["root"])


def _verify(ws: dict[str, Path], bundle: Path):
    return verify_rank_bundle_provenance(bundle, repo_root=ws["root"], article_qmd=ws["article"])


def _cli(ws: dict[str, Path], bundle: Path) -> int:
    argv = [sys.executable, str(CLI_PATH), "--check", "--bundle", str(bundle)]
    argv += ["--repo-root", str(ws["root"]), "--article", str(ws["article"])]
    return subprocess.run(argv, capture_output=True, text=True, check=False).returncode


def test_ac01_ac02_bundle_determinism_and_exact_rank_parity(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    out_a, out_b = tmp_path / "bundle_a.json", tmp_path / "bundle_b.json"
    rep_a, rep_b = _build(ws, out_a), _build(ws, out_b)
    assert rep_a == rep_b and rep_a["schema_version"] == BUNDLE_SCHEMA_VERSION
    assert _sha256(out_a) == _sha256(out_b)
    ranks = {c["name"]: (c["computed_rank"], c["computed_nullity"]) for c in rep_a["rank_cases"]}
    assert ranks == {"planar_bilateral": (3, 3), "spatial_bilateral": (6, 6)}
    assert abs(rep_a["rank_cases"][0]["sigma_max"] - np.sqrt(2.0)) <= 1e-12
    pins = (rep_a["inputs"][0]["sha256"], rep_a["figures"][0]["sha256"])
    assert pins == (_sha256(ws["nullspace"]), _sha256(ws["fig"]))
    res = _verify(ws, out_a)
    checked = (res.checked_inputs, res.checked_figures, res.checked_rank_cases)
    assert res.passed is True and checked == (1, 1, 2)
    assert _cli(ws, out_a) == 0
    assert _cli(ws, tmp_path / "missing.json") == 2


def test_ac03_tampered_figure_or_input_json_fails_closed(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    bundle = tmp_path / "bundle.json"
    _build(ws, bundle)
    ws["fig"].write_text(CLEAN_SVG + " ", encoding="utf-8")
    with pytest.raises(ProvenanceError, match="sha256|figure"):
        _verify(ws, bundle)
    assert _cli(ws, bundle) == 1
    ws["fig"].write_text(CLEAN_SVG, encoding="utf-8")
    text = ws["nullspace"].read_text(encoding="utf-8")
    ws["nullspace"].write_text(text.replace(": 0,", ": 1,"), encoding="utf-8")
    with pytest.raises(ProvenanceError, match="sha256|input"):
        _verify(ws, bundle)


def test_ac02_ac03_rank_mismatch_bad_commit_and_path_escape_rejected(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path / "repo")
    wrong = RankCaseSpec(name="wrong", matrix=np.eye(2), expected_rank=1, expected_nullity=1)
    with pytest.raises(ProvenanceError, match="rank"):
        _build(ws, tmp_path / "b.json", [wrong])
    with pytest.raises(RankBundleContractError, match="40-hex"):
        _build(ws, tmp_path / "b.json", commit="27b6eea")
    _write_nullspace(tmp_path / "outside.json")
    with pytest.raises(RankBundleContractError, match="escapes"):
        _build({**ws, "nullspace": tmp_path / "outside.json"}, tmp_path / "b.json")


@pytest.mark.parametrize(
    "bad_svg",
    [
        "<svg><metadata><dc:date>2026-12-16</dc:date></metadata></svg>",
        '<svg><image href="data:image/png;base64,AAAA"/></svg>',
        '<svg><a href="https://cdn.example.com/x.js"/></svg>',
        "<html>not a figure</html>",
    ],
)
def test_ac04_forbidden_svg_payloads_rejected(tmp_path: Path, bad_svg: str) -> None:
    ws = _make_workspace(tmp_path, svg_body=bad_svg)
    with pytest.raises(ProvenanceError, match="svg|forbidden|timestamp|raster|external"):
        _build(ws, tmp_path / "b.json")


@pytest.mark.parametrize(
    "bad_article",
    [
        "Ref panel th_a48f2b9c13c0.\n",
        "See [notation](../../../NOTATION.md).\n",
        f"{UD_URL}/main/src/lower_body_counts.py\n",
        f"{UD_URL}/27b6eea/src/lower_body_counts.py\n",
        f"http://github.com/D-sorganization/UpstreamDrift/blob/{VALID_UD_SHA}/x.py\n",
    ],
)
def test_ac05_article_hygiene_and_unpinned_links_rejected(tmp_path: Path, bad_article: str) -> None:
    ws = _make_workspace(tmp_path, article_body=bad_article)
    _build(ws, tmp_path / "bundle.json")
    with pytest.raises(ProvenanceError, match="panel|NOTATION|unpinned|sha|manifest"):
        _verify(ws, tmp_path / "bundle.json")


@pytest.mark.parametrize(
    ("matrix", "pattern"),
    [
        (np.array([[True, False]], dtype=object), "bool|float64"),
        (np.array([[True, False]]), "bool|float64"),
        (np.array([[1.0 + 0j, 2.0]]), "complex|float64"),
        (np.array([[1.0, np.nan]], dtype=np.float64), "finite|NaN"),
        (np.array([[1.0, np.inf]], dtype=np.float64), "finite|NaN"),
        (np.array([1.0, 2.0]), "2-D"),
    ],
)
def test_ac06_pre_coercion_numeric_safety(tmp_path: Path, matrix: np.ndarray, pattern: str) -> None:
    bad = RankCaseSpec(name="bad", matrix=matrix, expected_rank=1, expected_nullity=1)
    with pytest.raises(RankBundleContractError, match=pattern):
        _build(_make_workspace(tmp_path), tmp_path / "b.json", [bad])
