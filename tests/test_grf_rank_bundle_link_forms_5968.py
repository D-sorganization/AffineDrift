"""Every revisioned UpstreamDrift link form must be commit-pinned (#5968).

The provenance gate only inspected ``blob``, ``tree`` and ``raw`` links, so a
``blame`` or ``commits`` link, or a ``raw.githubusercontent.com`` URL, could
track a moving branch without the gate noticing.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.rank_bundle_provenance import (
    ProvenanceError,
    RankCaseSpec,
    build_rank_reproducibility_bundle,
    verify_rank_bundle_provenance,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path("docs/development/grf-observability")
ARTICLE = Path("articles/grf.qmd")
SHA = "c" * 40
GITHUB = "https://github.com/D-sorganization/UpstreamDrift"
RAW_HOST = "https://raw.githubusercontent.com/D-sorganization/UpstreamDrift"
PINNED = f"[pinned]({GITHUB}/blob/{SHA}/x.py)\n"
FORMS = [
    GITHUB + "/blame/{ref}/x.py",
    GITHUB + "/commits/{ref}/x.py",
    GITHUB + "/commits/{ref}",
    GITHUB + "/commit/{ref}",
    GITHUB + "/commit/{ref}#diff-0",
    RAW_HOST + "/{ref}/x.py",
    RAW_HOST + "/refs/heads/{ref}/x.py",
]


def _verify(tmp_path: Path, link: str) -> bool:
    root = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / REAL_DIR, root / REAL_DIR)
    (root / ARTICLE).parent.mkdir(parents=True)
    (root / ARTICLE).write_text(f"{PINNED}[other]({link})\n", encoding="utf-8")
    g_b = np.hstack([np.eye(6, dtype=np.float64)] * 2)
    case = RankCaseSpec(name="spatial_bilateral", matrix=g_b, expected_rank=6, expected_nullity=6)
    out = root / "bundle.json"
    counts = root / REAL_DIR / "nullspace-counts.json"
    build_rank_reproducibility_bundle(counts, [case], root / REAL_DIR, SHA, out, repo_root=root)
    report = verify_rank_bundle_provenance(out, repo_root=root, article_qmd=root / ARTICLE)
    return report.passed


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("ref", ["main", "v1.2.0", SHA[:7]])
def test_moving_ref_is_refused_in_every_link_form(tmp_path: Path, form: str, ref: str) -> None:
    with pytest.raises(ProvenanceError, match="unpinned UpstreamDrift URL"):
        _verify(tmp_path, form.format(ref=ref))


@pytest.mark.parametrize("form", FORMS[:-1])
def test_full_commit_is_accepted_in_every_link_form(tmp_path: Path, form: str) -> None:
    assert _verify(tmp_path, form.format(ref=SHA))


@pytest.mark.parametrize("path", ["", "/", "/issues/12", "/pull/7", "/releases", "/wiki/Home"])
def test_links_that_name_no_revision_are_left_alone(tmp_path: Path, path: str) -> None:
    assert _verify(tmp_path, GITHUB + path)
