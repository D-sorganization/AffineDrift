"""The GRF rank bundle is built from the committed counts artifact (#5968).

``build_rank_reproducibility_bundle`` read a ``one_sided_feasibility`` key that
only its own test fixture wrote, so it refused the real
``nullspace-counts.json`` and no bundle could ever pin the article. The 3/3
lead versus 0/3 trail verdict is now derived from the artifact's ``detectors``
rows, and the verifier recomputes it instead of trusting the bundle's copy.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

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
REAL_COUNTS = REAL_DIR / "nullspace-counts.json"
REAL_ARTICLE = Path("articles/grf-observability-and-loop-decoupling.qmd")
# The commit every UpstreamDrift link in the committed article pins.
UD_SHA = "9d781853e5a6f5b8e9f3c52b31019e263e6059f9"
EXPECTED = {
    "lead_plate_detected": 3,
    "lead_plate_total": 3,
    "trail_plate_detected": 0,
    "trail_plate_total": 3,
}
Mutation = Callable[[dict[str, Any]], None]


def _cases() -> list[RankCaseSpec]:
    g_b = np.hstack([np.eye(6, dtype=np.float64)] * 2)
    return [RankCaseSpec(name="spatial_bilateral", matrix=g_b, expected_rank=6, expected_nullity=6)]


def _workspace(tmp_path: Path, mutate: Mutation | None = None) -> Path:
    """Copy the committed artifact directory and article into an isolated root."""
    root = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / REAL_DIR, root / REAL_DIR)
    (root / REAL_ARTICLE).parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / REAL_ARTICLE, root / REAL_ARTICLE)
    if mutate is not None:
        counts = root / REAL_COUNTS
        document = json.loads(counts.read_text(encoding="utf-8"))
        mutate(document)
        counts.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return root


def _build(root: Path, out: Path) -> dict[str, Any]:
    return build_rank_reproducibility_bundle(
        root / REAL_COUNTS, _cases(), root / REAL_DIR, UD_SHA, out, repo_root=root
    )


def _row(document: dict[str, Any], plate: str, index: int = 0) -> dict[str, Any]:
    rows = [row for row in document["detectors"] if row["plate_under"] == plate]
    return rows[index]


def test_bundle_builds_from_the_committed_counts_artifact(tmp_path: Path) -> None:
    out = tmp_path / "bundle.json"
    bundle = build_rank_reproducibility_bundle(
        REPO_ROOT / REAL_COUNTS,
        _cases(),
        REPO_ROOT / REAL_DIR,
        UD_SHA,
        out,
        repo_root=REPO_ROOT,
    )
    assert bundle["one_sided_feasibility"] == EXPECTED
    assert [entry["rel_path"] for entry in bundle["inputs"]] == [REAL_COUNTS.as_posix()]
    report = verify_rank_bundle_provenance(out, repo_root=REPO_ROOT, article_qmd=REAL_ARTICLE)
    assert (report.passed, report.checked_inputs, report.checked_rank_cases) == (True, 1, 1)


def _trail_plate_trips(document: dict[str, Any]) -> None:
    _row(document, "trail")["cop_inside"] = False


def _lead_plate_stops_tripping(document: dict[str, Any]) -> None:
    _row(document, "lead").update(fz_nonnegative=True, cop_inside=True, friction_cone=True)


def _drop_a_trail_row(document: dict[str, Any]) -> None:
    document["detectors"].remove(_row(document, "trail"))


def _repeat_a_lead_row(document: dict[str, Any]) -> None:
    document["detectors"].append(dict(_row(document, "lead")))


DRIFTS: list[tuple[str, Mutation, str]] = [
    ("trail-plate-trips", _trail_plate_trips, "drifted"),
    ("lead-plate-stops-tripping", _lead_plate_stops_tripping, "drifted"),
    ("trail-row-dropped", _drop_a_trail_row, "drifted"),
    ("lead-row-repeated", _repeat_a_lead_row, "malformed or repeated"),
    ("flag-is-an-int", lambda d: _row(d, "trail").update(cop_inside=1), "malformed"),
    ("flag-is-missing", lambda d: _row(d, "lead").pop("friction_cone"), "malformed"),
    ("unknown-plate", lambda d: _row(d, "lead").update(plate_under="both"), "malformed"),
    ("row-is-not-an-object", lambda d: d["detectors"].append("lead"), "malformed"),
    ("detectors-missing", lambda d: d.pop("detectors"), "non-empty list"),
    ("detectors-empty", lambda d: d.update(detectors=[]), "non-empty list"),
    (
        "legacy-summary-only",
        lambda d: d.update(detectors=None, one_sided_feasibility=EXPECTED),
        "non-empty",
    ),
]


@pytest.mark.parametrize(("mutate", "message"), [d[1:] for d in DRIFTS], ids=[d[0] for d in DRIFTS])
def test_drifted_or_malformed_detector_rows_refuse_the_build(
    tmp_path: Path, mutate: Mutation, message: str
) -> None:
    root = _workspace(tmp_path, mutate)
    out = tmp_path / "bundle.json"
    with pytest.raises(ProvenanceError, match=message):
        _build(root, out)
    assert not out.exists()


def _edit_bundle(path: Path, **changes: object) -> None:
    bundle = json.loads(path.read_text(encoding="utf-8"))
    bundle.update(changes)
    path.write_text(json.dumps(bundle, sort_keys=True, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "forged",
    [
        {**EXPECTED, "trail_plate_detected": 3},
        {**EXPECTED, "lead_plate_detected": True, "lead_plate_total": 3.0},
        {},
        None,
    ],
    ids=["symmetric-verdict", "bool-and-float-counts", "empty", "absent"],
)
def test_verifier_recomputes_the_verdict_instead_of_trusting_the_bundle(
    tmp_path: Path, forged: object
) -> None:
    root = _workspace(tmp_path)
    out = tmp_path / "bundle.json"
    _build(root, out)
    assert verify_rank_bundle_provenance(out, repo_root=root, article_qmd=REAL_ARTICLE).passed
    _edit_bundle(out, one_sided_feasibility=forged)
    with pytest.raises(ProvenanceError, match="one_sided_feasibility"):
        verify_rank_bundle_provenance(out, repo_root=root, article_qmd=REAL_ARTICLE)


def test_verifier_refuses_a_bundle_whose_pinned_input_lost_the_asymmetry(tmp_path: Path) -> None:
    root = _workspace(tmp_path, _trail_plate_trips)
    honest = _workspace(tmp_path / "honest")
    out = tmp_path / "bundle.json"
    _build(honest, out)
    bundle = json.loads(out.read_text(encoding="utf-8"))
    digest = hashlib.sha256((root / REAL_COUNTS).read_bytes()).hexdigest()
    repinned = [{"rel_path": REAL_COUNTS.as_posix(), "sha256": digest}]
    _edit_bundle(out, inputs=repinned, figures=bundle["figures"])
    with pytest.raises(ProvenanceError, match="drifted"):
        verify_rank_bundle_provenance(out, repo_root=root, article_qmd=REAL_ARTICLE)


@pytest.mark.parametrize(
    "forged",
    [{**EXPECTED, "lead_plate_detected": 0, "trail_plate_detected": 3}, EXPECTED, None],
    ids=["reversed-verdict", "true-verdict-with-no-input", "absent"],
)
def test_bundle_with_no_pinned_input_cannot_carry_a_verdict(tmp_path: Path, forged: object) -> None:
    """With ``inputs: []`` there is nothing to recompute from, so nothing may pass."""
    root = _workspace(tmp_path)
    out = tmp_path / "bundle.json"
    _build(root, out)
    _edit_bundle(out, inputs=[], one_sided_feasibility=forged)
    with pytest.raises(ProvenanceError, match="inputs must be a non-empty list"):
        verify_rank_bundle_provenance(out, repo_root=root, article_qmd=REAL_ARTICLE)


def test_whitespace_only_residual_name_is_malformed(tmp_path: Path) -> None:
    root = _workspace(tmp_path, lambda d: _row(d, "lead").update(residual="  "))
    with pytest.raises(ProvenanceError, match="malformed"):
        _build(root, tmp_path / "bundle.json")
