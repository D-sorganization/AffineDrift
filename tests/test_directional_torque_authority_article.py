"""Stage-1 article and bibliography contracts for issue #6401 (Directional Torque Authority).

The theory page and its companion bibliography must stay bound to the machine-readable
preregistration shipped in #6403: every declared number in the prose is checked against
``load_stage1`` (the production contract), and the published gate must read ``unavailable``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema
import pytest
import yaml

from scripts.check_directional_torque_authority_stage1 import UD_MANIFEST_PATH
from scripts.claim_audit_evidence import file_sha256
from scripts.claim_audit_ids import stable_audit_id
from src.affine_control.directional_torque_protocol import load_stage1
from src.tools.site_page_scan import page_body, parse_front_matter
from src.tools.utils.frontmatter_schema import (
    SCHEMA_PATH,
    load_article_frontmatter_schema,
    validate_article_frontmatter,
)

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles" / "directional-torque-authority.qmd"
BIBLIOGRAPHY = ROOT / "articles" / "directional-torque-authority-bibliography.md"
SIBLING_BIBS = (
    "force-mobility-matrices-bibliography.md",
    "controllability-drift-ratio-bibliography.md",
    "affine-nature-golf-swing-bibliography.md",
)
INVENTORY = ROOT / "data" / "trust" / "claim_audit_inventory.json"
ROUTE = "/articles/directional-torque-authority.html"
FENCE = re.compile(r"^(```|~~~)")


def _text(path: Path) -> str:
    assert path.is_file(), f"missing published file: {path}"
    return path.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def article_text() -> str:
    return _text(ARTICLE)


@pytest.fixture(scope="module")
def article_front_matter(article_text: str) -> dict[str, object]:
    return parse_front_matter(article_text)


def test_article_satisfies_shared_front_matter_rules(
    article_front_matter: dict[str, object],
) -> None:
    rel = "articles/directional-torque-authority.qmd"
    schema = load_article_frontmatter_schema(SCHEMA_PATH)
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(article_front_matter))
    assert not errors, [error.message for error in errors]
    cfg = {"core_pages": [rel], "allowlist": []}
    assert validate_article_frontmatter(article_front_matter, rel, allowlist_config=cfg) == []


def test_related_section_links_resolve(article_text: str) -> None:
    body = page_body(article_text)
    section = body.split("## Related Articles", 1)
    assert len(section) == 2, "article needs a Related Articles section"
    links = re.findall(r"\]\(([^)]+\.html)\)", section[1])
    assert len(links) >= 3, "Related Articles needs at least three links"
    for link in links:
        assert not link.startswith("/") and not link.endswith(".qmd")
        target = (ARTICLE.parent / link.split("#")[0]).resolve()
        assert target.is_file() or target.with_suffix(".qmd").is_file(), link


def test_article_declares_the_unavailable_gate_from_the_protocol(
    article_text: str, article_front_matter: dict[str, object]
) -> None:
    protocol = load_stage1()
    assert protocol.empirical_status == "unavailable"
    assert protocol.stage2_publication_allowed is False
    assert article_front_matter["evidence-rung"] == "mathematical-identity"
    assert "## Empirical Status: Unavailable" in article_text
    for token in (
        protocol.protocol_id,
        protocol.protocol_revision,
        str(protocol.useless_below),
        str(protocol.inconclusive_below),
        str(protocol.fraction),
        str(protocol.seed),
        str(protocol.minimum_swings),
        str(protocol.pulse_tolerances[0].absolute),
    ):
        assert token in article_text, f"article omits the preregistered value {token}"


def test_article_states_the_null_verdict_and_the_blocked_digest_gate(article_text: str) -> None:
    assert "In the machine record that verdict is spelled `useless`" in article_text
    assert UD_MANIFEST_PATH in article_text
    assert "carries no manifest, so it does not clear the gate either" in article_text
    boundaries = " ".join(load_stage1().unavailable_boundaries)
    assert "the digest gate stays blocked" in boundaries


def test_bibliography_keeps_the_companion_shape() -> None:
    text = _text(BIBLIOGRAPHY)
    assert text.startswith("---\n") and "\ntitle:" in text.split("\n---\n", 1)[0]
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence and re.match(r"^# ", line):
            pytest.fail(f"body H1 in bibliography: {line!r}")
    for sibling in SIBLING_BIBS:
        assert sibling in text, f"bibliography is not cross-linked to {sibling}"


def test_bibliography_catalog_parses_and_stays_out_of_the_published_registry() -> None:
    text = _text(BIBLIOGRAPHY)
    blocks = re.findall(r"```yaml\n(.*?)\n```", text, re.DOTALL)
    assert blocks, "bibliography needs a YAML catalog block"
    entries: list[dict[str, object]] = []
    for block in blocks:
        data = yaml.safe_load(block)
        assert isinstance(data, list)
        entries += [item for item in data if isinstance(item, dict) and "id" in item]
    assert len(entries) >= 5
    required = {"id", "title", "authors", "year", "venue", "scholar_link", "related_ids"}
    ids = [str(entry["id"]) for entry in entries]
    assert len(ids) == len(set(ids)), "duplicate catalog ids"
    published = json.loads((ROOT / "data" / "bibliography.json").read_text(encoding="utf-8"))
    published_ids = {str(item.get("id")) for item in published}
    assert not set(ids) & published_ids, "catalog ids must not shadow published records"
    for entry in entries:
        missing = required - set(entry)
        assert not missing, f"{entry.get('id')} lacks {sorted(missing)}"


def _catalog_entries(text: str) -> dict[str, dict[str, object]]:
    blocks = re.findall(r"```yaml\n(.*?)\n```", text, re.DOTALL)
    return {str(item["id"]): item for block in blocks for item in yaml.safe_load(block)}


def test_bibliography_motor_control_identities_are_corrected() -> None:
    text = _text(BIBLIOGRAPHY)
    entries = _catalog_entries(text)
    assert entries["scholz1999ucm"]["title"] == (
        "The uncontrolled manifold concept: identifying control variables " "for a functional task"
    )
    assert entries["gomi1996equilibrium"]["title"] == (
        "Equilibrium-point control hypothesis examined by measured arm stiffness "
        "during multijoint movement"
    )
    assert entries["gomi1996equilibrium"]["venue"] == "Science"
    assert entries["gomi1996equilibrium"]["authors"] == [
        "Hiroaki Gomi",
        "Mitsuo Kawato",
    ]
    assert entries["uno1989trajectories"]["authors"] == [
        "Yoji Uno",
        "Mitsuo Kawato",
        "Ryoji Suzuki",
    ]
    assert entries["uno1989trajectories"]["title"] == (
        "Formation and control of optimal trajectory in human multijoint arm "
        "movement: minimum torque-change model"
    )
    assert "flash1991equilibrium" not in entries
    for wrong in (
        "Yoshiiko Uno",
        "Masao Suzuki",
        "principal component analysis of multijoint movements in man",
        "evidence from standing persons in response to lateral perturbations",
        "organization of shoulder movements",
        "Hiroshi Gomi",
    ):
        assert wrong not in text
    for entry in entries.values():
        related = entry.get("related_ids", [])
        assert isinstance(related, list)
        for rel in related:
            assert rel in entries, f"dangling related_id {rel}"


def test_bibliography_metascience_identities_are_verified() -> None:
    text = _text(BIBLIOGRAPHY)
    entries = _catalog_entries(text)
    assert entries["nosek2015open"]["authors"] == [
        "Brian A. Nosek",
        "George Alter",
        "and colleagues",
    ]
    assert entries["nosek2015open"]["venue"] == "Science"
    assert entries["lakens2017equivalence"]["venue"] == (
        "Social Psychological and Personality Science"
    )
    assert entries["kaufman2012leakage"]["authors"] == [
        "Shachar Kaufman",
        "Saharon Rosset",
        "Claudia Perlich",
        "Ori Stitelman",
    ]
    for wrong in (
        "Charles R. Ebersole",
        "Advances in Methods and Practices in Psychological Science",
        "Cynthia Perlich",
    ):
        assert wrong not in text


def test_search_maturity_index_and_claim_audit_cover_the_route(
    article_front_matter: dict[str, object],
) -> None:
    maturity = json.loads((ROOT / "data" / "search-maturity.json").read_text(encoding="utf-8"))
    page = maturity["articles/directional-torque-authority.html"]
    assert page["label"] == article_front_matter["status"]
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    records = {record["route"]: record for record in inventory["routes"]}
    assert ROUTE in records, "the rendered route needs a claim-audit record"
    record = records[ROUTE]
    assert record["audit_id"] == stable_audit_id(ROUTE)
    assert record["status"] == "reviewed"
    review = record["review"]
    assert review["source_path"] == "articles/directional-torque-authority.qmd"
    for path, digest in review["evidence_sha256"].items():
        assert file_sha256(ROOT / path) == digest, f"stale audit digest: {path}"
