"""A bundle may declare each result name and each artifact path only once (#5915).

Two entries named ``peak force`` with different units or values both verified,
so ``ingest_bundle`` handed the article two facts under one name and left the
choice to whichever consumer read first. A repeated artifact path was folded
into a set and reported as one verified artifact.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import BundleVerificationError, verify_bundle_dir
from tests.test_reproducibility_bundle_verifier import _art, _bundle, _finalize

Mutation = Callable[[Path, dict[str, Any]], None]


def _repeat_result(**changes: object) -> Mutation:
    def mutate(root: Path, manifest: dict[str, Any]) -> None:
        twin = copy.deepcopy(manifest["declared_results"][0])
        twin.update(changes)
        manifest["declared_results"].append(twin)

    return mutate


def _second_evidence_key(root: Path, manifest: dict[str, Any]) -> None:
    """Same name backed by a different evidence key holding a different number."""
    data = json.dumps({"peak_force_n": 12.5, "peak_force_kn": 0.0125}).encode("utf-8")
    (root / "results" / "metrics.json").write_bytes(data)
    manifest["artifacts"][1] = _art("results/metrics.json", data, "result")
    _repeat_result(value=0.0125, unit="kN", evidence_key="peak_force_kn")(root, manifest)


@pytest.mark.parametrize(
    "mutation",
    [_repeat_result(), _repeat_result(unit="kN"), _second_evidence_key],
    ids=["identical-twin", "same-name-other-unit", "same-name-other-evidence"],
)
def test_repeated_declared_result_name_is_refused(tmp_path: Path, mutation: Mutation) -> None:
    root, manifest = _bundle(tmp_path)
    mutation(root, manifest)
    with pytest.raises(BundleVerificationError, match="declared result 'peak force' is repeated"):
        verify_bundle_dir(_finalize(root, manifest))


@pytest.mark.parametrize("spelling", ["data/inputs.csv", "data//inputs.csv", "./data/inputs.csv"])
def test_repeated_artifact_path_is_refused(tmp_path: Path, spelling: str) -> None:
    root, manifest = _bundle(tmp_path)
    twin = copy.deepcopy(manifest["artifacts"][0])
    twin["path"] = spelling
    manifest["artifacts"].append(twin)
    with pytest.raises(BundleVerificationError, match="artifact path is repeated: data/inputs.csv"):
        verify_bundle_dir(_finalize(root, manifest))


def test_distinct_names_on_one_evidence_file_still_verify(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    data = json.dumps({"peak_force_n": 12.5, "mean_force_n": 7.0}).encode("utf-8")
    (root / "results" / "metrics.json").write_bytes(data)
    manifest["artifacts"][1] = _art("results/metrics.json", data, "result")
    _repeat_result(name="mean force", value=7.0, evidence_key="mean_force_n")(root, manifest)
    report = verify_bundle_dir(_finalize(root, manifest))
    assert (report.artifacts_verified, report.results_checked) == (2, 2)
