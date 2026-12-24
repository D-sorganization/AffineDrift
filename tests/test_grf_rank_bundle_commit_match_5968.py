"""The GRF rank bundle and the article must name the same upstream commit (#5968).

The verifier checked that the bundle's ``upstream_commit`` was 40 hex digits
and that every UpstreamDrift link in the article was pinned, but never that
the two agreed. A bundle could therefore certify the article against a
revision its prose does not cite.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.rank_bundle_provenance import (
    ProvenanceError,
    RankCaseSpec,
    build_rank_reproducibility_bundle,
    main,
    verify_rank_bundle_provenance,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path("docs/development/grf-observability")
REAL_COUNTS = REAL_DIR / "nullspace-counts.json"
ARTICLE = Path("articles/grf.qmd")
CITED = "c" * 40
OTHER = "d" * 40
UD_LINK = "[x](https://github.com/D-sorganization/UpstreamDrift/blob/{ref}/x.py)\n"


def _workspace(tmp_path: Path, *article_refs: str) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / REAL_DIR, root / REAL_DIR)
    (root / ARTICLE).parent.mkdir(parents=True)
    body = "Prose.\n" + "".join(UD_LINK.format(ref=ref) for ref in article_refs)
    (root / ARTICLE).write_text(body, encoding="utf-8")
    return root


def _build(root: Path, commit: str) -> Path:
    out = root / "bundle.json"
    g_b = np.hstack([np.eye(6, dtype=np.float64)] * 2)
    case = RankCaseSpec(name="spatial_bilateral", matrix=g_b, expected_rank=6, expected_nullity=6)
    build_rank_reproducibility_bundle(
        root / REAL_COUNTS, [case], root / REAL_DIR, commit, out, repo_root=root
    )
    return out


def _verify(root: Path, bundle: Path) -> bool:
    report = verify_rank_bundle_provenance(bundle, repo_root=root, article_qmd=root / ARTICLE)
    return report.passed


def test_matching_commit_passes(tmp_path: Path) -> None:
    root = _workspace(tmp_path, CITED, CITED)
    assert _verify(root, _build(root, CITED))


def test_bundle_naming_a_commit_the_article_does_not_cite_is_refused(tmp_path: Path) -> None:
    root = _workspace(tmp_path, CITED)
    with pytest.raises(ProvenanceError, match="differs from the bundle's upstream_commit"):
        _verify(root, _build(root, OTHER))


def test_one_stray_link_among_matching_links_is_refused(tmp_path: Path) -> None:
    root = _workspace(tmp_path, CITED, OTHER, CITED)
    with pytest.raises(ProvenanceError, match="differs from the bundle's upstream_commit"):
        _verify(root, _build(root, CITED))


def test_retargeting_a_built_bundle_is_refused(tmp_path: Path) -> None:
    root = _workspace(tmp_path, CITED)
    bundle = _build(root, CITED)
    document = json.loads(bundle.read_text(encoding="utf-8"))
    document["upstream_commit"] = OTHER
    bundle.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ProvenanceError, match="differs from the bundle's upstream_commit"):
        _verify(root, bundle)


def test_article_citing_no_upstream_commit_is_refused(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    with pytest.raises(ProvenanceError, match="cites no UpstreamDrift commit"):
        _verify(root, _build(root, CITED))


def test_cli_reports_a_commit_mismatch_as_drift(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _workspace(tmp_path, CITED)
    argv = ["--check", "--bundle", str(_build(root, OTHER)), "--repo-root", str(root)]
    assert main([*argv, "--article", str(root / ARTICLE)]) == 1
    assert "upstream_commit" in capsys.readouterr().err
