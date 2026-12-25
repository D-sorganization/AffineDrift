"""The browser and Python CF/CP payload contracts give the same verdicts (#5917, WP-6).

``tests/fixtures/cf-cp-explorer.contract.json`` maps each case to edits of the
canonical parity payload, grouped by whether the edited document is acceptable. This suite puts each case
through ``assert_explorer_payload`` and through ``assertExplorerPayload`` under node;
``tests/cf-cp-explorer-parity.test.js`` runs the same cases under Jest.
"""

from __future__ import annotations

import copy
import json
import math
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import BundleVerificationError, parse_strict_json
from src.tools.build_cf_cp_explorer_payload import ExplorerPayloadError, assert_explorer_payload
from tests.helpers.node import require_node

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
CONTRACT: dict[str, Any] = json.loads(
    (FIXTURES / "cf-cp-explorer.contract.json").read_text(encoding="utf-8")
)
CASES: list[tuple[str, bool, dict[str, Any]]] = [
    (case_id, verdict == "accepted", edits)
    for verdict in ("accepted", "rejected")
    for case_id, edits in CONTRACT[verdict].items()
]
CANONICAL: dict[str, Any] = json.loads(
    (FIXTURES / "cf-cp-explorer.parity.json").read_text(encoding="utf-8")
)["payload"]
NODE_PROGRAM = """
const EX = require('./js/cf-cp-explorer.js');
const documents = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const accepted = (document) => {
  try { EX.assertExplorerPayload(document); return true; } catch { return false; }
};
process.stdout.write(JSON.stringify(documents.map(accepted)));
"""


def _edited_payload(edits: dict[str, Any]) -> dict[str, Any]:
    """Set each dotted path (digits index arrays) in a copy of the canonical payload."""
    payload = copy.deepcopy(CANONICAL)
    for path, value in edits.items():
        *parents, key = [int(part) if part.isdigit() else part for part in path.split(".")]
        target: Any = payload
        for part in parents:
            target = target[part]
        target[key] = value
    return payload


@pytest.mark.parametrize("case_id,accepted,edits", CASES, ids=[case[0] for case in CASES])
def test_python_contract_gives_the_pinned_verdict(
    case_id: str, accepted: bool, edits: dict[str, Any]
) -> None:
    payload = _edited_payload(edits)
    if accepted:
        assert_explorer_payload(payload)
    else:
        with pytest.raises(ExplorerPayloadError):
            assert_explorer_payload(payload)


def test_browser_contract_gives_the_pinned_verdicts() -> None:
    """A document Python refuses must never be displayed by the browser."""
    node = require_node("node is unavailable; Jest runs the same cases")
    result = subprocess.run(
        [node, "-e", NODE_PROGRAM],
        input=json.dumps([_edited_payload(edits) for _, _, edits in CASES]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=REPO_ROOT,
        timeout=60,
        check=True,
    )
    verdicts = json.loads(result.stdout)
    assert len(verdicts) == len(CASES)
    wrong = [
        case_id
        for (case_id, accepted, _), verdict in zip(CASES, verdicts, strict=True)
        if verdict != accepted
    ]
    assert wrong == [], f"browser verdict differs from the Python contract: {wrong}"


STRICT_JSON_NODE_PROGRAM = """
const EX = require('./js/cf-cp-explorer.js');
const rawTexts = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const accepted = (raw) => {
  try { EX.parseStrictJson(raw); return true; } catch { return false; }
};
process.stdout.write(JSON.stringify(rawTexts.map(accepted)));
"""


def _python_strict_json_accepts(raw: str) -> bool:
    """True iff parse_strict_json accepts *raw* and every numeric leaf fits in float64."""
    try:
        parsed = parse_strict_json(raw, "parity-case")
    except BundleVerificationError:
        return False

    def _finite_leaves(node: object) -> bool:
        if isinstance(node, bool) or node is None or isinstance(node, str):
            return True
        if isinstance(node, (int, float)):
            try:
                return math.isfinite(float(node))
            except OverflowError:
                return False
        if isinstance(node, list):
            return all(_finite_leaves(item) for item in node)
        if isinstance(node, dict):
            return all(_finite_leaves(value) for value in node.values())
        return False

    return _finite_leaves(parsed)


def test_strict_json_decoder_matches_python_contract() -> None:
    """Browser strict JSON decoding agrees with Python on duplicates and float64 overflow."""
    node = require_node("node is unavailable; Jest runs the same cases")
    canonical_text = json.dumps(CANONICAL)
    cases = [
        ("canonical", canonical_text, True),
        ("duplicate-top-level", canonical_text[:-1] + ',"bundle_id":"forged"}', False),
        (
            "duplicate-nested",
            canonical_text.replace('"value": 12.5', '"value": 999, "value": 12.5', 1),
            False,
        ),
        (
            "duplicate-unicode-escape",
            '{"value": 1, "\\u0076alue": 2}',
            False,
        ),
        ("nan-constant", '{"a": NaN}', False),
        ("infinity-constant", '{"a": Infinity}', False),
        ("overflow-exponent", '{"a": 1e400}', False),
        ("overflow-integer", '{"a": 1' + "0" * 400 + "}", False),
        ("trailing-garbage", '{"a": 1} extra', False),
    ]
    python_verdicts = [_python_strict_json_accepts(raw) for _, raw, _ in cases]
    expected = [want for _, _, want in cases]
    assert python_verdicts == expected

    result = subprocess.run(
        [node, "-e", STRICT_JSON_NODE_PROGRAM],
        input=json.dumps([raw for _, raw, _ in cases]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=REPO_ROOT,
        timeout=60,
        check=True,
    )
    js_verdicts = json.loads(result.stdout)
    assert (
        js_verdicts == expected
    ), f"JS strict JSON verdicts diverged: {list(zip(cases, js_verdicts, strict=True))}"
