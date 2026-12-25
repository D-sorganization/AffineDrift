"""Cross-language parity for the canonical CF/CP explorer payload (#5917, WP-6).

``tests/fixtures/cf-cp-explorer.parity.json`` is the one payload document the
Quarto article and the self-hosted OJS explorer both read. The Python side pins
it here: materializing the fixture bundle and projecting it through the real
production entry point must reproduce the committed payload exactly. The
browser side pins the same document in ``tests/cf-cp-explorer-parity.test.js``
against ``js/cf-cp-explorer.js``. Drift in either implementation turns one of
the two suites red instead of shipping a silently divergent explorer.

Regeneration (never hand-edit the payload): materialize ``bundle`` into a
directory with evidence files serialized as ``json.dumps(document,
sort_keys=True)``, set ``bundle.pin.manifest_sha256`` to the SHA-256 of the
materialized ``bundle_manifest.json``, run ``src.tools.build_cf_cp_explorer_payload
.build_explorer_payload`` over it, embed the result as ``payload``, then set
``rows`` to ``comparisonRows(payload)`` from ``js/cf-cp-explorer.js`` under
node and re-serialize the whole document with two-space indent and sorted keys.
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from src.tools.build_cf_cp_explorer_payload import (
    EXPLORER_SCHEMA,
    build_explorer_payload,
    serialize_payload,
)

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "cf-cp-explorer.parity.json"
PARITY_SCHEMA = "affinedrift/cf-cp-explorer-parity/v1"
ROW_FIELDS = ("metric", "cfLabel", "cpLabel", "differenceLabel", "relativeLabel")


@pytest.fixture(scope="module")
def parity_document() -> dict[str, Any]:
    """Load the committed parity document, failing with the regeneration pointer."""
    assert FIXTURE_PATH.is_file(), (
        f"missing {FIXTURE_PATH.relative_to(REPO_ROOT)}; regenerate it as described "
        "in tests/test_cf_cp_explorer_parity.py"
    )
    document: dict[str, Any] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return document


def _materialize_bundle(root: Path, bundle: dict[str, Any]) -> tuple[Path, Path]:
    """Write the fixture bundle exactly as a contributor would stage it for ingestion."""
    bundle_root = root / "bundle"
    bundle_root.mkdir(parents=True)
    for rel_path, document in bundle["evidence_files"].items():
        target = bundle_root.joinpath(*PurePosixPath(rel_path).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(json.dumps(document, sort_keys=True).encode("utf-8"))
    (bundle_root / "bundle_manifest.json").write_text(
        json.dumps(bundle["manifest"]), encoding="utf-8"
    )
    pin_path = root / "approved_bundle_pin.json"
    pin_path.write_text(json.dumps(bundle["pin"], indent=2, sort_keys=True), encoding="utf-8")
    return bundle_root, pin_path


def test_parity_document_declares_the_shared_contract(parity_document: dict[str, Any]) -> None:
    """The fixture names both implementations it pins and the explorer schema."""
    assert parity_document["schema"] == PARITY_SCHEMA
    assert parity_document["source"] == "src/tools/build_cf_cp_explorer_payload.py::project_payload"
    assert parity_document["view_model"] == "js/cf-cp-explorer.js::comparisonRows"
    assert parity_document["payload"]["schema"] == EXPLORER_SCHEMA


def test_production_projection_reproduces_the_canonical_payload(
    tmp_path: Path, parity_document: dict[str, Any]
) -> None:
    """The real emitter, fed the fixture bundle, must return the pinned payload."""
    bundle_root, pin_path = _materialize_bundle(tmp_path, parity_document["bundle"])

    built = build_explorer_payload(bundle_root, pin_path=pin_path)

    assert built == parity_document["payload"]
    assert serialize_payload(built) == serialize_payload(parity_document["payload"])


def test_rows_correspond_one_for_one_with_the_comparisons(
    parity_document: dict[str, Any],
) -> None:
    """Every pinned row belongs to exactly one comparison, in payload order."""
    comparisons = parity_document["payload"]["comparisons"]
    rows = parity_document["rows"]
    assert [row["metric"] for row in rows] == [item["metric"] for item in comparisons]
    assert all(row.keys() == set(ROW_FIELDS) for row in rows)
