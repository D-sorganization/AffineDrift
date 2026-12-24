"""A real, committed GRF rank bundle pins the article's evidence (#5968).

The provenance verifier existed, but no bundle was ever committed, so nothing
tied the article to SHA-256 pinned inputs outside test fixtures. The generator
now writes ``rank-bundle.json`` from the exact heel-lift contact maps, and the
committed copy must verify against the committed article and artifacts.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from scripts.grf_observability.constants import FRAME_3D, FRAMES
from scripts.grf_observability.contacts import (
    FULL_WRENCH,
    HEEL_LIFT_PROGRESSION,
    LIFTED,
    TWO_POINT,
    contact_account,
    contact_basis,
    independent_basis,
    independent_contact_map,
    stacked_contact_map,
)
from scripts.grf_observability.rank_bundle import (
    BUNDLE_NAME,
    heel_lift_rank_cases,
    write_rank_bundle,
)
from scripts.grf_observability.rank_bundle_provenance import (
    SIGMA_TOLERANCE,
    RankBundleContractError,
    canonical_text,
    main,
    pinned_upstream_commit,
    verify_rank_bundle_provenance,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path("docs/development/grf-observability")
REAL_ARTICLE = Path("articles/grf-observability-and-loop-decoupling.qmd")
BUNDLE = REAL_DIR / BUNDLE_NAME
# (name, columns, rank, nullity): lead foot full wrench, trail foot degrading.
GOLDEN = (
    ("3d_trail_full_wrench", 12, 6, 6),
    ("3d_trail_two_point", 11, 6, 5),
    ("3d_trail_one_point", 9, 6, 3),
    ("3d_trail_lifted", 6, 6, 0),
    ("planar_trail_full_wrench", 6, 3, 3),
    ("planar_trail_two_point", 6, 3, 3),
    ("planar_trail_one_point", 5, 3, 2),
    ("planar_trail_lifted", 3, 3, 0),
)
UD_URL = "https://github.com/D-sorganization/UpstreamDrift/blob/{ref}/README.md"


def _committed() -> dict[str, Any]:
    document: dict[str, Any] = json.loads((REPO_ROOT / BUNDLE).read_text(encoding="utf-8"))
    return document


def _workspace(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / REAL_DIR, root / REAL_DIR)
    (root / REAL_ARTICLE).parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / REAL_ARTICLE, root / REAL_ARTICLE)
    return root


def _article(tmp_path: Path, *refs: str) -> Path:
    article = tmp_path / "article.qmd"
    article.write_text("\n".join(UD_URL.format(ref=ref) for ref in refs), encoding="utf-8")
    return article


def test_committed_bundle_verifies_against_the_committed_article() -> None:
    report = verify_rank_bundle_provenance(
        REPO_ROOT / BUNDLE, repo_root=REPO_ROOT, article_qmd=REPO_ROOT / REAL_ARTICLE
    )
    assert report.passed
    assert (report.checked_inputs, report.checked_figures) == (1, 1)
    assert report.checked_rank_cases == len(GOLDEN)


def test_cli_check_passes_on_the_committed_bundle(capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["--check", "--bundle", str(REPO_ROOT / BUNDLE), "--repo-root", str(REPO_ROOT)]
    assert main([*argv, "--article", str(REPO_ROOT / REAL_ARTICLE)]) == 0
    assert "8 rank cases, 1 figures" in capsys.readouterr().out


def test_committed_bundle_pins_the_articles_upstream_commit() -> None:
    commit = pinned_upstream_commit(REPO_ROOT / REAL_ARTICLE)
    assert len(commit) == 40
    assert _committed()["upstream_commit"] == commit


def test_committed_rank_cases_are_the_heel_lift_sequence() -> None:
    rows = [
        (case["name"], len(case["matrix"][0]), case["computed_rank"], case["computed_nullity"])
        for case in _committed()["rank_cases"]
    ]
    assert tuple(rows) == GOLDEN


def test_generated_cases_carry_the_exact_counts_as_expectations() -> None:
    cases = heel_lift_rank_cases()
    rows = [(c.name, c.matrix.shape[1], c.expected_rank, c.expected_nullity) for c in cases]
    assert tuple(rows) == GOLDEN
    assert all(case.matrix.dtype == np.float64 for case in cases)


def test_regenerating_reproduces_the_committed_bundle(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    (root / BUNDLE).unlink()
    written = write_rank_bundle(root)
    assert written == root / BUNDLE
    fresh = json.loads(written.read_text(encoding="utf-8"))
    committed = _committed()
    for fresh_case, old_case in zip(fresh["rank_cases"], committed["rank_cases"], strict=True):
        sigma = np.asarray(fresh_case.pop("singular_values"), dtype=np.float64)
        old_sigma = np.asarray(old_case.pop("singular_values"), dtype=np.float64)
        assert np.max(np.abs(sigma - old_sigma)) <= SIGMA_TOLERANCE
        assert abs(fresh_case.pop("sigma_max") - old_case.pop("sigma_max")) <= SIGMA_TOLERANCE
    assert fresh == committed


def test_regenerated_bundle_never_pins_itself(tmp_path: Path) -> None:
    root = _workspace(tmp_path)
    first = write_rank_bundle(root).read_bytes()
    assert write_rank_bundle(root).read_bytes() == first
    pinned = [entry["rel_path"] for entry in json.loads(first)["inputs"]]
    assert pinned == [(REAL_DIR / "nullspace-counts.json").as_posix()]


@pytest.mark.parametrize("refs", [(), ("a" * 40, "b" * 40), ("main",)])
def test_article_must_pin_exactly_one_upstream_commit(tmp_path: Path, refs: tuple[str]) -> None:
    with pytest.raises(RankBundleContractError, match="exactly one UpstreamDrift commit"):
        pinned_upstream_commit(_article(tmp_path, *refs))


def test_one_commit_repeated_across_links_is_accepted(tmp_path: Path) -> None:
    assert pinned_upstream_commit(_article(tmp_path, "c" * 40, "c" * 40)) == "c" * 40


@pytest.mark.parametrize("frame", FRAMES)
@pytest.mark.parametrize("trail", HEEL_LIFT_PROGRESSION)
def test_independent_map_nullity_is_the_exact_account(frame: str, trail: str) -> None:
    account = contact_account(frame, FULL_WRENCH, trail)
    matrix = independent_contact_map(frame, FULL_WRENCH, trail_model=trail)
    assert matrix.cols == account.lead_components + account.trail_components
    assert matrix.rank() == account.balance_rank
    assert matrix.cols - matrix.rank() == account.nullity
    assert matrix.rank() == stacked_contact_map(frame, FULL_WRENCH, trail_model=trail).rank()


def test_two_point_raw_basis_has_the_redundant_column_the_bundle_drops() -> None:
    assert contact_basis(FRAME_3D, TWO_POINT).cols == 6
    reduced = independent_basis(FRAME_3D, TWO_POINT)
    assert (reduced.cols, reduced.rank()) == (5, 5)
    assert independent_basis(FRAME_3D, LIFTED).shape == (6, 0)


def test_independent_map_refuses_two_lifted_feet() -> None:
    with pytest.raises(ValueError, match="both feet are lifted"):
        independent_contact_map(FRAME_3D, LIFTED)


def test_committed_bundle_is_in_the_canonical_layout() -> None:
    text = (REPO_ROOT / BUNDLE).read_text(encoding="utf-8")
    assert text == canonical_text(_committed())
    assert '"singular_values": [1.' in text
    assert len(text.splitlines()) < 200


@pytest.mark.parametrize("value", ["case [ 1, 2 ]", "[\n  1,\n  2\n]", "a [1.0,\n 2e5 ] b"])
def test_text_that_looks_like_a_number_row_is_written_verbatim(value: str) -> None:
    document = {"name": value, "rows": [[1.0, 2.0], [3.0, -4e-5]]}
    assert json.loads(canonical_text(document)) == document


def test_canonical_layout_collapses_only_rows_of_numbers() -> None:
    document = {"b": [[1.0, 2], []], "a": {"flags": [True, 1], "empty": {}, "none": None}}
    text = canonical_text(document)
    assert json.loads(text) == document
    assert text.index('"a"') < text.index('"b"')
    assert "[1.0, 2]" in text
    assert "[True, 1]" not in text and "[true, 1]" not in text
    assert text.endswith("}\n")


def test_canonical_layout_refuses_non_finite_numbers() -> None:
    with pytest.raises(ValueError, match="Out of range float"):
        canonical_text({"sigma": [1.0, float("nan")]})
