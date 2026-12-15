"""Failing-first link-surface gates for AffineDrift#5587 / #5601.

Audit cluster 4 requires every D-sorganization/UpstreamDrift and
D-sorganization/Tools permalink on the reader surfaces to use HTTPS and a
lowercase 40-hex commit, across blob/tree/commit/raw and
raw.githubusercontent.com forms, matched case-insensitively.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.tools import dbc_contracts
from src.tools import upstream_pinned_links as links

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "data/companion/upstream_pinned_links.json"
COMMIT_A = "a" * 40
INDEX = ROOT / "articles/proximal_distal_energy_transfer/chapters/_ch05a_interactive_workbench.qmd"
DOSSIER = (
    ROOT
    / "articles/Launch_Monitor_Technology_Review/research/validation-program-review-20261003.md"
)


@pytest.mark.unit
def test_extracts_tools_and_case_variant_permalinks() -> None:
    text = (
        f"https://github.com/d-sorganization/tools/tree/{COMMIT_A}/src/pendulum_simulator\n"
        f"https://github.com/D-Sorganization/Tools/raw/{COMMIT_A}/docs/x.md\n"
        f"https://github.com/D-sorganization/UpstreamDrift/commit/{COMMIT_A}\n"
        f"https://raw.githubusercontent.com/D-sorganization/Tools/{COMMIT_A}/README.md\n"
    )

    found = links.extract_links(text)

    assert [(link.repo, link.ref, link.commit) for link in found] == [
        ("Tools", "tree", COMMIT_A),
        ("Tools", "raw", COMMIT_A),
        ("UpstreamDrift", "commit", COMMIT_A),
        ("Tools", "raw", COMMIT_A),
    ]
    assert all(link.secure for link in found)


@pytest.mark.unit
def test_rejects_http_uppercase_floating_and_abbreviated_refs(tmp_path: Path) -> None:
    text = (
        f"http://github.com/D-sorganization/Tools/blob/{COMMIT_A}/a.py\n"
        f"https://github.com/D-sorganization/Tools/blob/{COMMIT_A.upper()}/b.py\n"
        "https://github.com/D-sorganization/Tools/tree/main/src\n"
        "https://github.com/D-sorganization/UpstreamDrift/tree/master/docs\n"
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A[:8]}/c.py\n"
    )
    (tmp_path / "doc.qmd").write_text(text, encoding="utf-8")

    findings = links.verify_links({"scan_roots": ["doc.qmd"]}, tmp_path)

    joined = "\n".join(findings)
    assert "insecure http://" in joined
    assert "non-lowercase Tools pin" in joined
    assert "unpinned Tools ref 'main'" in joined
    assert "unpinned UpstreamDrift ref 'master'" in joined
    assert "abbreviated UpstreamDrift pin" in joined


@pytest.mark.unit
def test_reader_surfaces_have_no_noncompliant_org_links() -> None:
    document = links.load_contract(CONTRACT)

    findings = links.verify_links(document, ROOT)

    assert findings == [], "\n".join(findings)


@pytest.mark.unit
def test_tools_links_in_articles_are_pinned_not_floating() -> None:
    index_text = INDEX.read_text(encoding="utf-8")
    dossier_text = DOSSIER.read_text(encoding="utf-8")

    assert "Tools/tree/main" not in index_text
    assert "Tools/blob/main" not in dossier_text
    assert "cf5a3d8775c8fcd3e71aff16f663f73d0701b500" in index_text
    assert "3229d840aa932b56f0dd260ae72b4ebaff36f161" in dossier_text


@pytest.mark.unit
def test_dbc_require_and_ensure_raise_contract_error() -> None:
    with pytest.raises(dbc_contracts.ContractError, match="precondition"):
        dbc_contracts.require(False, "bad input")
    with pytest.raises(dbc_contracts.ContractError, match="postcondition"):
        dbc_contracts.ensure(False, "bad output")
    with pytest.raises(ValueError):
        dbc_contracts.require(False, "subclass")
