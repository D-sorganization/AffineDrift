"""PoG ch27 and ch31 ZTCF sections must name the UpstreamDrift entry points (#5601, pog-d).

Finding pog-d asks for an "In UpstreamDrift" note at the ZTCF paragraphs themselves,
not only at the chapter-end bridge, naming the module, entry point and the sign and
partition convention. The convention below was checked against UpstreamDrift at the
pinned commit: ``M(q) qdd + bias(q, v) = tau``; ``ztcf_acceleration`` returns
``M^-1 (-bias)``; ``drift_and_control_split`` returns ``(M^-1 (-bias), M^-1 tau)``;
both are pointwise at measured states, not forward-integrated rollouts.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles/The_Physics_of_Golf/quarto"
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
BLOB = f"https://github.com/D-sorganization/UpstreamDrift/blob/{PIN}/"
ZTCF_ZVCF = "src/shared/python/simulation_backends/ztcf_zvcf.py"
BIOMECH_ZTCF = "src/shared/python/biomechanics/ztcf.py"

CASES = {
    "pog-ch27-ztcf": (
        "ch27_passive_distributed_control.qmd",
        "{#passive-control-in-the-ztcf-family-framework}",
        ("ztcf_acceleration", "drift_and_control_split", "compute_ztcf_accelerations"),
    ),
    "pog-ch31-ztcf": (
        "ch31_swing_plane_launch.qmd",
        "{#the-ztcf-family-perspective-on-launch}",
        ("ztcf_acceleration", "drift_and_control_split"),
    ),
}


def _section(chapter: str, anchor: str) -> str:
    """Return the level-2 section that starts at ``anchor``, up to the next anchored ``##``.

    Callout titles are also written as ``## Title`` lines, but only section headings
    carry a ``{#id}`` anchor, so the section ends at the next anchored level-2 heading.
    """
    text = (POG / chapter).read_text(encoding="utf-8")
    start = text.index(anchor) + len(anchor)
    following = re.search(r"^## .*\{#", text[start:], flags=re.MULTILINE)
    return text[start : start + following.start()] if following else text[start:]


def _note(chapter: str, anchor: str) -> str:
    """Return the body of the 'In UpstreamDrift' callout inside the ZTCF section."""
    section = _section(chapter, anchor)
    match = re.search(r"^## In UpstreamDrift\n(.*?)^:::$", section, re.MULTILINE | re.DOTALL)
    assert match, f"{chapter}: no 'In UpstreamDrift' callout in the ZTCF section"
    return match.group(1)


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(CASES))
def test_ztcf_section_names_pinned_entry_points(bridge_id: str) -> None:
    chapter, anchor, entry_points = CASES[bridge_id]
    note = _note(chapter, anchor)
    assert f"{BLOB}{ZTCF_ZVCF}" in note
    for name in entry_points:
        assert f"`{name}`" in note, f"{chapter}: missing entry point {name}"
    if "compute_ztcf_accelerations" in entry_points:
        assert f"{BLOB}{BIOMECH_ZTCF}" in note


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(CASES))
def test_ztcf_note_states_sign_partition_and_pointwise_scope(bridge_id: str) -> None:
    chapter, anchor, _ = CASES[bridge_id]
    note = _note(chapter, anchor)
    assert r"M(q)\ddot q+h(q,v)=\tau" in note
    assert r"M^{-1}(q)\bigl(-h(q,v)\bigr)" in note
    assert r"M^{-1}(q)\tau" in note
    assert "pointwise" in note and "not a forward-integrated rollout" in note
    chapter_key = bridge_id.removesuffix("-ztcf").removeprefix("pog-")
    assert f"](#sec-upstream-implementation-pog-{chapter_key})" in note


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(CASES))
def test_ztcf_note_links_only_ledger_paths_at_the_pin(bridge_id: str) -> None:
    chapter, anchor, _ = CASES[bridge_id]
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    entry = next(b for b in ledger["bridges"] if b["id"] == bridge_id)
    assert entry["commit"] == PIN
    linked = re.findall(r"UpstreamDrift/blob/([0-9a-f]{40})/([^)\s]+)", _note(chapter, anchor))
    assert linked
    for commit, path in linked:
        assert commit == PIN
        assert path in entry["paths"], f"{path} is not in ledger bridge {bridge_id}"
