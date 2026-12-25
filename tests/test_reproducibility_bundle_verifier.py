"""Contracts for the reproducibility bundle schema and standalone verifier (#5916)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import (
    BUNDLE_SCHEMA_VERSION,
    BundleVerificationError,
    digest_matches_declared,
    main,
    manifest_sha256,
    verify_bundle_dir,
)

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas" / "reproducibility-bundle-v1.schema.json"
)
CSV = b"player,club,peak_force_n\npro,driver,12.5\n"
METRICS = json.dumps({"peak_force_n": 12.5}, indent=2).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _art(path: str, data: bytes, kind: str) -> dict[str, Any]:
    return {"path": path, "sha256": _sha(data), "byte_size": len(data), "kind": kind}


def _bundle(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    root = tmp_path / "bundle"
    (root / "data").mkdir(parents=True)
    (root / "results").mkdir()
    (root / "data" / "inputs.csv").write_bytes(CSV)
    (root / "results" / "metrics.json").write_bytes(METRICS)
    manifest: dict[str, Any] = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle_id": "cf-cp-wp5",
        "protocol_id": "cf-cp-protocol",
        "source": {"repository": "D-sorganization/AffineDrift", "commit": "e" * 40},
        "environment_pins": {"python": "3.12.14"},
        "artifacts": [
            _art("data/inputs.csv", CSV, "data"),
            _art("results/metrics.json", METRICS, "result"),
        ],
        "declared_results": [
            {
                "name": "peak force",
                "value": 12.5,
                "absolute_tolerance": 1e-9,
                "unit": "N",
                "evidence_path": "results/metrics.json",
                "evidence_key": "peak_force_n",
            }
        ],
    }
    return root, manifest


def _finalize(root: Path, manifest: dict[str, Any]) -> Path:
    (root / "bundle_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def _field(keys: tuple[Any, ...], value: Any) -> Callable[[Path, dict[str, Any]], None]:
    """Build a mutation that writes a value into a nested manifest location."""

    def mutate(root: Path, manifest: dict[str, Any]) -> None:
        node: Any = manifest
        for key in keys[:-1]:
            node = node[key]
        node[keys[-1]] = value

    return mutate


def _tamper_file(root: Path, manifest: dict[str, Any]) -> None:
    (root / "data" / "inputs.csv").write_bytes(CSV + b"tampered\n")


def _drop_artifact_file(root: Path, manifest: dict[str, Any]) -> None:
    (root / "data" / "inputs.csv").unlink()


def _add_undeclared_file(root: Path, manifest: dict[str, Any]) -> None:
    (root / "data" / "surprise.csv").write_bytes(b"1\n")


MUTATIONS: list[tuple[str, Callable[..., None]]] = [
    ("schema-version", _field(("schema_version",), "affinedrift.reproducibility-bundle/v0")),
    ("commit-format", _field(("source", "commit"), "deadbeef")),
    ("unknown-field", _field(("surprise",), 1)),
    ("path-traversal", _field(("artifacts", 0, "path"), "../outside.csv")),
    ("negative-size", _field(("artifacts", 0, "byte_size"), -1)),
    ("wrong-digest", _field(("artifacts", 0, "sha256"), "0" * 64)),
    ("undeclared-evidence", _field(("declared_results", 0, "evidence_path"), "results/x.json")),
    ("missing-evidence-key", _field(("declared_results", 0, "evidence_key"), "absent")),
    ("result-drift", _field(("declared_results", 0, "value"), 13.0)),
    ("tampered-bytes", _tamper_file),
    ("missing-file", _drop_artifact_file),
    ("undeclared-file", _add_undeclared_file),
]


@pytest.mark.parametrize("mutation", [m[1] for m in MUTATIONS], ids=[m[0] for m in MUTATIONS])
def test_mutated_bundle_fails_closed(tmp_path: Path, mutation: Callable[..., None]) -> None:
    root, manifest = _bundle(tmp_path)
    mutation(root, manifest)
    with pytest.raises(BundleVerificationError):
        verify_bundle_dir(_finalize(root, manifest))


def test_valid_bundle_reports_every_artifact_and_declared_result(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    report = verify_bundle_dir(_finalize(root, manifest))
    assert report == ("cf-cp-wp5", 2, 1)
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["properties"]["schema_version"]["const"] == BUNDLE_SCHEMA_VERSION


def test_line_ending_forms_are_tolerated_but_corruption_is_not(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    (root / "results" / "metrics.json").write_bytes(METRICS.replace(b"\n", b"\r\n"))
    assert verify_bundle_dir(_finalize(root, manifest)).artifacts_verified == 2
    (root / "data" / "inputs.csv").write_bytes(CSV.replace(b"\n", b"\r"))
    with pytest.raises(BundleVerificationError):
        verify_bundle_dir(root)


def test_digest_match_helper_accepts_declared_line_ending_forms() -> None:
    crlf = METRICS.replace(b"\n", b"\r\n")
    assert digest_matches_declared(crlf, _sha(METRICS), len(METRICS))
    assert not digest_matches_declared(crlf, _sha(METRICS), len(METRICS), text=False)
    assert not digest_matches_declared(METRICS + b"x", _sha(METRICS), len(METRICS))


def test_cli_reports_success_then_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, manifest = _bundle(tmp_path)
    assert main([str(_finalize(root, manifest))]) == 0
    assert "verified" in capsys.readouterr().out.lower()
    _tamper_file(root, manifest)
    assert main([str(root)]) == 1
    assert "ERROR:" in capsys.readouterr().err


def test_manifest_sha256_hashes_the_stored_manifest_bytes(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    manifest_path = root / "bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    assert manifest_sha256(root) == _sha(manifest_path.read_bytes())
    manifest_path.write_bytes(manifest_path.read_bytes() + b"\n")
    assert manifest_sha256(root) == _sha(manifest_path.read_bytes())
