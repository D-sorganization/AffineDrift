"""NOTATION.md must cite the MATLAB ZVCF generator by a governed UpstreamDrift pin (#5601).

Reviewer record mech-ref U3 / pog-a F9 left ``SCRIPT_ZVCF_GENERATOR.m`` unlocated.
The script exists in UpstreamDrift; this guard keeps the citation a full-SHA
permalink that the article link-pin contract also verifies remotely.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.tools import upstream_article_ud_links as article_links

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "data/companion/upstream_article_link_pins.json"
NOTATION = ROOT / "NOTATION.md"
ZVCF_COMMIT = "b700e58941205af6f673f13ebbffcd30f8cca9d8"
ZVCF_PATH = (
    "src/engines/Simscape_Multibody_Models/2D_Golf_Model/matlab/Scripts/SCRIPT_ZVCF_GENERATOR.m"
)
ZVCF_URL = f"https://github.com/D-sorganization/UpstreamDrift/blob/{ZVCF_COMMIT}/{ZVCF_PATH}"


def _notation_entry() -> dict[str, object]:
    document = article_links.load_contract(CONTRACT)
    entries = [e for e in document["governed_sources"] if e["path"] == "NOTATION.md"]
    assert len(entries) == 1, "NOTATION.md must be exactly one governed source"
    return entries[0]


@pytest.mark.unit
def test_notation_cites_zvcf_generator_by_full_sha_permalink() -> None:
    text = NOTATION.read_text(encoding="utf-8")
    assert f"[`SCRIPT_ZVCF_GENERATOR.m`]({ZVCF_URL})" in text


@pytest.mark.unit
def test_contract_governs_notation_zvcf_pin() -> None:
    entry = _notation_entry()
    assert entry["canonical_commit"] == ZVCF_COMMIT
    assert {"commit": ZVCF_COMMIT, "path": ZVCF_PATH} in entry["remote_paths"]


@pytest.mark.unit
def test_notation_passes_governed_source_check() -> None:
    assert article_links.verify_governed_source(ROOT, _notation_entry()) == []
