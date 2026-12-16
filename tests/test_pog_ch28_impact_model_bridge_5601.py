"""ch28 names the impact model the UpstreamDrift suite uses (#5601 pog-c, ch28 part).

At the site's active UpstreamDrift pin, ``ImpactSolverAPI`` defaults to
``ImpactModelType.RIGID_BODY``, which builds ``RigidBodyImpactModel``: an
instantaneous impulse-momentum collision with a coefficient of restitution and
an effective club mass at the contact point. The swing-to-ball-flight pipeline
and the shot-pattern physics both construct the solver with that default. These
tests require the chapter's "In UpstreamDrift" callout and its bridge include to
name that model with blob links pinned to the ledger commit, and require that
commit to be the site's active pin.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from src.tools import upstream_implementation_bridge as bridge

REPO_ROOT = Path(__file__).resolve().parents[1]
LEDGER = REPO_ROOT / "data/companion/upstream_implementation_links.json"
ACTIVE_LOCK = REPO_ROOT / "data/companion/active-lock.json"
CHAPTER = REPO_ROOT / "articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd"
BRIDGE_INCLUDE = REPO_ROOT / "articles/_includes/upstream-implementation/pog-ch28.qmd"
MODELS = "src/shared/python/physics/impact_model/models.py"
SOLVER = "src/shared/python/physics/impact_model/solver.py"
CAPABILITIES = "src/shared/python/physics/impact_model_capabilities.py"
REQUIRED_PATHS = (MODELS, SOLVER, CAPABILITIES)
NAMES = ("RigidBodyImpactModel", "ImpactSolverAPI", "ImpactModelType.RIGID_BODY")
CALLOUT = re.compile(
    r"::: \{\.callout-note[^}]*\}\n## In UpstreamDrift\n(?P<body>.*?)\n:::", re.DOTALL
)


def _entry() -> dict[str, object]:
    document = bridge.load_ledger(LEDGER)
    return {entry["id"]: entry for entry in document["bridges"]}["pog-ch28-impact"]


def _active_commit() -> str:
    lock = json.loads(ACTIVE_LOCK.read_text(encoding="utf-8"))
    commit = lock.get("commit") or lock.get("provider", {}).get("commit")
    assert isinstance(commit, str) and len(commit) == 40, lock
    return commit


@pytest.mark.unit
def test_ledger_bridges_ch28_to_the_suite_impact_model_at_the_active_pin() -> None:
    entry = _entry()
    assert set(REQUIRED_PATHS) <= set(entry["paths"])
    assert entry["commit"] == _active_commit()
    assert bridge.verify_bridge(entry, REPO_ROOT) == []


@pytest.mark.unit
def test_chapter_has_an_in_upstreamdrift_callout_naming_the_model() -> None:
    match = CALLOUT.search(CHAPTER.read_text(encoding="utf-8"))
    assert match is not None, "ch28 has no '## In UpstreamDrift' callout-note"
    body = match.group("body")
    for name in NAMES:
        assert f"`{name}`" in body, f"callout does not name {name}"
    linked = {path: commit for commit, path in bridge._blob_links(body)}
    assert linked.get(MODELS) == _entry()["commit"], "callout must link models.py at the pin"


@pytest.mark.unit
def test_bridge_include_names_the_model_and_its_default_selection() -> None:
    text = BRIDGE_INCLUDE.read_text(encoding="utf-8")
    for name in NAMES:
        assert f"`{name}`" in text, f"bridge include does not name {name}"


@pytest.mark.unit
def test_every_ch28_cross_reference_resolves_for_the_xref_checker() -> None:
    """The Static checks xref gate does not follow includes; ch28 refs must resolve."""
    from scripts import check_quarto_xrefs as xrefs

    defined: set[str] = set()
    for path in sorted(CHAPTER.parent.glob("*.qmd")):
        defined.update(xrefs.scan(path)[0])
    _, referenced, _ = xrefs.scan(CHAPTER)
    unresolved = [(key, line) for key, line in referenced if key not in defined]
    assert unresolved == [], f"ch28 cross-references with no definition: {unresolved}"
