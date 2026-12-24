"""A bundle may declare each result name and each artifact path only once (#5915).

Two entries named ``peak force`` with different units or values both verified,
so ``ingest_bundle`` handed the article two facts under one name and left the
choice to whichever consumer read first. A repeated artifact path was folded
into a set and reported as one verified artifact. A repeated JSON key is the same
ambiguity one level down: ``json.loads`` keeps the last value without a word.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import (
    BundleVerificationError,
    main,
    validate_against_schema,
    verify_bundle_dir,
)
from tests.test_reproducibility_bundle_nonfinite_5915 import _with_evidence, _write_manifest_text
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


@pytest.mark.parametrize("spelling", ["data/inputs.csv", "./data/inputs.csv"])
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


@pytest.mark.parametrize(
    ("where", "old", "new", "key"),
    [
        ("manifest", '"bundle_id":', '"bundle_id": "other", "bundle_id":', "bundle_id"),
        ("manifest", '"unit":', '"unit": "kN", "unit":', "unit"),
        ("evidence", "", '{"peak_force_n": 99.0, "peak_force_n": 12.5}', "peak_force_n"),
        ("evidence", "", '{"peak_force_n": 12.5, "trace": [{"t": 1, "t": 2}]}', "t"),
    ],
    ids=["manifest-top", "manifest-nested", "evidence-top", "evidence-nested"],
)
def test_repeated_json_key_is_refused(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    where: str,
    old: str,
    new: str,
    key: str,
) -> None:
    root, manifest = _bundle(tmp_path)
    if where == "manifest":
        bundle, file_name = _write_manifest_text(root, manifest, old, new), "bundle_manifest.json"
    else:
        bundle, file_name = _with_evidence(root, manifest, new), "results/metrics.json"
    with pytest.raises(BundleVerificationError, match=rf"{file_name} repeats .*'{key}'"):
        verify_bundle_dir(bundle)
    assert main([str(bundle)]) == 1
    assert "ERROR:" in capsys.readouterr().err


def test_repeated_key_in_the_schema_is_refused(tmp_path: Path) -> None:
    schema_path = tmp_path / "schema.json"
    schema_path.write_text('{"type": "array", "type": "object"}', encoding="utf-8")
    with pytest.raises(BundleVerificationError, match="schema.json repeats .*'type'"):
        validate_against_schema({}, schema_path)


@pytest.mark.parametrize(
    "data",
    [b'{"n": 1' + b"0" * 5000 + b"}", b"[" * 200_000, b'{"n": "\xff"}'],
    ids=["integer-past-the-digit-limit", "too-deep", "not-utf8"],
)
def test_undecodable_manifest_is_refused_not_crashed(tmp_path: Path, data: bytes) -> None:
    (tmp_path / "bundle_manifest.json").write_bytes(data)
    with pytest.raises(BundleVerificationError, match="not valid JSON"):
        verify_bundle_dir(tmp_path)
    assert main([str(tmp_path)]) == 1
