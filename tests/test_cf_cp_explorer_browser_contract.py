"""The browser and Python CF/CP payload contracts give the same verdicts (#5917, WP-6).

``tests/fixtures/cf-cp-explorer.contract.json`` maps each case to edits of the
canonical parity payload, grouped by whether the edited document is acceptable. This suite puts each case
through ``assert_explorer_payload`` and through ``assertExplorerPayload`` under node;
``tests/cf-cp-explorer-parity.test.js`` runs the same cases under Jest.
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from src.tools.build_cf_cp_explorer_payload import ExplorerPayloadError, assert_explorer_payload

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
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is unavailable; Jest runs the same cases")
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
