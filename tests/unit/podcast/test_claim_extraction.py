"""Claims are extracted from allowlisted articles as verbatim passage-level quotes (#6275)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.tools.podcast import claim_extraction as ce
from src.tools.podcast.allowlist import SITE_PREFIX, SourceAllowlist, load_allowlist
from src.tools.podcast.episode_script import Claim, EpisodeScript, Turn, load_script
from src.tools.podcast.source_passages import bind_passages

pytestmark = pytest.mark.unit

REPO = Path(__file__).resolve().parents[3]
ALLOWLIST = REPO / "podcast" / "allowlist.yaml"
PAGE = "/articles/demo.html"
URL = f"{SITE_PREFIX}{PAGE}"
DOCUMENT = """---
title: "Only in Front Matter"
---

# The ZTCF Demo

Drift is the motion left when every input is zero.

The ZVCF term decays exponentially once the input stops.

The sample holds 0.42 as its nominal value.

The club head arrives at 45 m/s before impact, which the model treats as steady.

The residual is \u2248 zero for the nominal swing.

A coefficient of 0.42 is quoted `inline` here.

The roll model reads *emphasised* prose for the reader.

The aerodynamic term $F_{aero}(q)$ is strictly state dependent.
"""
QUOTED = (
    "The ZVCF term decays exponentially once the input stops.",
    "The club head arrives at 45 m/s before impact, which the model treats as steady.",
    "The residual is \u2248 zero for the nominal swing.",
)


def page_tree(root: Path, text: str = DOCUMENT, page: str = PAGE) -> Path:
    """Write one site page's Quarto source under ``root`` and return ``root``."""
    path = root / (page.removeprefix("/").removesuffix(".html") + ".qmd")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return root


def allowlist(*pages: str) -> SourceAllowlist:
    """Return an in-memory allowlist admitting exactly ``pages``."""
    return SourceAllowlist(frozenset(pages), frozenset(), frozenset(), ())


def extract(root: Path, pages: tuple[str, ...] = (PAGE,), **limits: int) -> tuple[Claim, ...]:
    """Extract with the given page set and limits."""
    return ce.extract_claims(root, allowlist(*pages), ce.ExtractionLimits(**limits))


def test_extracts_anchor_sentences_verbatim_in_order(tmp_path: Path) -> None:
    """Only anchor-bearing prose sentences are quoted, each verbatim and page-addressed."""
    claims = extract(page_tree(tmp_path))

    assert tuple(claim.passage for claim in claims) == QUOTED
    assert tuple(claim.text for claim in claims) == QUOTED
    assert tuple(claim.ref for claim in claims) == (
        "articles-demo-01",
        "articles-demo-02",
        "articles-demo-03",
    )
    assert {claim.source_url for claim in claims} == {URL}


def test_extraction_is_deterministic(tmp_path: Path) -> None:
    """Two runs over the same tree produce identical claims."""
    root = page_tree(tmp_path)

    assert extract(root) == extract(root)


def test_honours_the_claim_budget(tmp_path: Path) -> None:
    """``max_claims`` bounds one run, keeping the earliest sentences."""
    claims = extract(page_tree(tmp_path), max_claims=2)

    assert tuple(claim.passage for claim in claims) == QUOTED[:2]


def test_refuses_a_page_with_no_quotable_claim(tmp_path: Path) -> None:
    """A page whose prose carries no equation, unit or identifier is refused, not skipped."""
    root = page_tree(tmp_path, "Plain prose about a nice walk in the park today.\n")

    with pytest.raises(ce.ExtractionError, match="no quotable claim"):
        extract(root)


@pytest.mark.parametrize(
    "text",
    [
        "Shaft modes stay in the fuller balance of @eq-appendix_com.",
        "The _declared_ ZTCF model holds the plant fixed for this comparison.",
        "The ZTCF model keeps __bold__ emphasis in the quoted text.",
    ],
)
def test_quotes_refuse_quarto_cross_references_and_emphasis(text: str) -> None:
    """A cross-reference, citation or emphasis mark is markup, not prose a voice can read."""
    assert ce.quotable_sentences(text, 8) == ()
    assert ce.carries_markup(text)


@pytest.mark.parametrize(
    "text",
    [
        "The ZTCF model holds a_b fixed for this whole comparison run.",
        "The ZTCF model holds the usga-stimp-roll/1 constant for this run.",
    ],
)
def test_identifiers_survive_the_markup_filter(text: str) -> None:
    """An underscore inside an identifier is not emphasis, so the sentence is still quoted."""
    assert ce.quotable_sentences(text, 8) == (text,)
    assert not ce.carries_markup(text)


@pytest.mark.parametrize(
    ("limits", "match"),
    [
        ({"min_words": True}, "min_words must be an int"),
        ({"min_words": 3}, "min_words must be an int"),
        ({"min_words": 8.0}, "min_words must be an int"),
        ({"max_claims": 0}, "max_claims must be an int"),
        ({"max_claims": "3"}, "max_claims must be an int"),
    ],
)
def test_limits_refuse_values_outside_the_contract(limits: dict[str, object], match: str) -> None:
    """Bool, float, out-of-range and wrong-type limits are refused with a stated bound."""
    with pytest.raises(ce.ExtractionError, match=match):
        ce.ExtractionLimits(**limits)  # type: ignore[arg-type]


def test_refuses_a_limit_object_of_another_type(tmp_path: Path) -> None:
    """The limits argument itself must be an ``ExtractionLimits``."""
    with pytest.raises(ce.ExtractionError, match="limits must be an ExtractionLimits"):
        ce.extract_claims(page_tree(tmp_path), allowlist(PAGE), {"min_words": 8})  # type: ignore[arg-type]


def test_refuses_a_missing_root_or_allowlisted_page(tmp_path: Path) -> None:
    """A root that is not a directory, and an allowlisted page with no source, both fail loudly."""
    with pytest.raises(ce.ExtractionError, match="root must be an existing directory"):
        extract(tmp_path / "absent")
    with pytest.raises(ce.ExtractionError, match="articles/missing"):
        extract(page_tree(tmp_path), pages=("/articles/missing.html",))


def test_claims_round_trip_through_the_script_gate(tmp_path: Path) -> None:
    """The emitted mappings load through ``load_script`` unchanged, so the handoff is real."""
    claims = extract(page_tree(tmp_path))
    body = {
        "lesson_id": "ep001-demo",
        "title": "Demo",
        "learning_objective": "Explain the demo.",
        "recall_question": "What does the demo show?",
        "pronunciation_cues": [{"written": "ZTCF", "spoken": "zee tee see eff"}],
        "claims": ce.claims_mapping(claims),
        "turns": [
            {
                "speaker": "host_a",
                "text": "The ZTCF demo opens with a claim.",
                "claims": [claims[0].ref],
            },
            {
                "speaker": "host_b",
                "text": "A second claim cites a unit.",
                "claims": [claims[1].ref],
            },
            {"speaker": "host_a", "text": "And a third cites a symbol.", "claims": [claims[2].ref]},
        ],
    }
    path = tmp_path / "ep001.yaml"
    path.write_text(yaml.safe_dump(body, sort_keys=False), encoding="utf-8")

    loaded = load_script(path, allowlist(PAGE))

    assert tuple(claim.ref for claim in loaded.claims) == tuple(claim.ref for claim in claims)
    assert loaded.claims[0].passage == QUOTED[0]


@pytest.mark.integration
def test_real_allowlist_quotes_only_verbatim_article_prose() -> None:
    """Every allowlisted article can source claims, and each passage binds to its article."""
    claims = ce.extract_claims(REPO, load_allowlist(ALLOWLIST), ce.ExtractionLimits(max_claims=6))

    assert claims
    turns = tuple(
        Turn(
            ("host_a", "host_b")[index % 2], f"Claim {index} is quoted in the review.", (claim.ref,)
        )
        for index, claim in enumerate(claims)
    )
    script = EpisodeScript(
        lesson_id="ep001-demo",
        title="Demo",
        learning_objective="Explain the allowlisted articles.",
        recall_question="Which claim is quoted first?",
        cues=(("podcast", "pod cast"),),
        claims=claims,
        turns=(
            *turns,
            Turn(("host_a", "host_b")[len(claims) % 2], "This podcast cites each source."),
        ),
    )

    bindings = bind_passages(script, REPO)

    assert [binding.status for binding in bindings] == ["verified"] * len(claims)


@pytest.mark.integration
def test_no_allowlisted_article_hands_the_reviewer_markup() -> None:
    """Uncapped over the real allowlist, no candidate carries markup a voice would read."""
    claims = ce.extract_claims(
        REPO, load_allowlist(ALLOWLIST), ce.ExtractionLimits(max_claims=1000)
    )

    assert len(claims) > 50, f"expected the full article set, got {len(claims)} candidates"
    marked = [claim.ref for claim in claims if ce.carries_markup(claim.passage)]

    assert not marked
