"""Public bibliography records must describe a real, locatable publication.

Audit findings ``AD-L-01`` and ``AD-L-04`` (issue #6253) found entries on the
public "Interactive Bibliography" that joined a real surname to a title
belonging to someone else's paper, and hand-entered co-author lists that no
source produced.  A bibliography entry is a factual claim that a named group
published a named work, so the claim needs a locator and the people named need
to be the ones who actually wrote it.

These checks are deliberately offline and cheap: they gate the *shape* of the
record (a DOI or non-Scholar URL must exist, the exemption budget may only
shrink, one title may not sit under two unrelated author sets).  Whether a
record matches the real publication needs CrossRef, which is what
``scripts/check_bibliography_metadata.py`` is for.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from scripts.check_bibliography_cross_file import (
    ENTRY,
    REPO,
    bib_files_in_repo,
    braced_field,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
BIB_JSON = REPO_ROOT / "data" / "bibliography.json"
BIB_YAML = REPO_ROOT / "data" / "bibliography.yaml"
AFFINE_BIB = REPO_ROOT / "references" / "affine-drift.bib"
BUDGET = REPO_ROOT / "config" / "bibliography_quality_budget.json"

# Removed by AD-L-01 after a CrossRef title/DOI query returned no such work (the
# query table is in PR #6253's description).  Kept here so a re-added copy under
# the same fabricated record cannot slip back in unnoticed.  ``block2007control``
# is the book-shaped equivalent: no Crossref, OpenLibrary or OpenAlex hit while
# the same catalogues do hold the ISA programmable-controller titles it imitates,
# and no page cites it.
RETIRED_IDS: frozenset[str] = frozenset(
    {
        "block2007control",
        "butler1998effect",
        "coburn2017kinematics",
        "gluck1999biomechanics",
        "hellstrom2009kinematic",
        "kwon2012kinematic",
        "macpherson2019effects",
        "meister2011kinematic",
        "sandhu2020systematic",
        "sharp2009influence",
        "vaughan1982biomechanics",
        "williams2013correlation",
    }
)

# Reading lists cite by author and year rather than id, so ids alone miss them.
# ``Vaughan (1982)`` is the retired ``vaughan1982biomechanics``.
RETIRED_CITATIONS: tuple[str, ...] = ("Vaughan (1982)", "Biomechanics of the golf swing_")

# Names AD-L-01 proved invented (``meister2011kinematic``'s co-authors) or wrong
# for the cited DOI (``sprigings2000insight's, ``kwon2012kinematic's,
# ``manchester2017variational's).
RETIRED_AUTHOR_NAMES: frozenset[str] = frozenset(
    {"Amanda Ladd", "David G. Neal", "Byung-Moon Kwon", "Fumitoshi Iida"}
)

# Transliteration duplicates, not chimeras: the same single author spelled with
# and without a diacritic, so folding the umlaut makes two surnames of one
# person.  Mirrors ``BASELINE_CASE_COLLISIONS`` in check_bibliography_cross_file:
# may only shrink deliberately, never gain an entry to silence a new hit.
BASELINE_TRANSLITERATED_DUPES: frozenset[frozenset[str]] = frozenset(
    {
        frozenset({"schollhorn2016", "schollhorn2016commentary"}),
    }
)

_TITLE_SIMILARITY_FLOOR = 0.8
_DOI_SHAPE = re.compile(r"^10\.\d{4,9}/\S+$")
_STOPWORDS = frozenset(
    "a an the of in on for and to with its it at by from as is are via using".split()
)


def _paper_entries() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = json.loads(BIB_JSON.read_text(encoding="utf-8"))
    return entries


def _budget() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(BUDGET.read_text(encoding="utf-8"))
    return loaded


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _title_tokens(title: str) -> set[str]:
    """Content words, de-pluralised, so 'analysis' and 'analyses' agree."""
    tokens: set[str] = set()
    for word in re.sub(r"[{}]", "", title).split():
        folded = _fold(word)
        if len(folded) > 2 and folded not in _STOPWORDS:
            tokens.add(folded[:-1] if len(folded) > 4 and folded.endswith("s") else folded)
    return tokens


def _surnames(author_field: str) -> set[str]:
    """Last name of each author in a BibTeX ``author`` field."""
    surnames: set[str] = set()
    for part in re.split(r"\s+and\s+|,", re.sub(r"[{}]", "", author_field)):
        words = [w for w in part.split() if w]
        if words:
            folded = _fold(words[-1])
            if len(folded) > 1:
                surnames.add(folded)
    return surnames


def _bib_entries_with_bodies() -> list[tuple[str, str, str]]:
    """``(relative path, key, body)`` for every entry in every ``.bib`` file."""
    collected: list[tuple[str, str, str]] = []
    for path in bib_files_in_repo():
        text = path.read_text(encoding="utf-8", errors="replace")
        matches = list(ENTRY.finditer(text))
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            relative = str(path.relative_to(REPO))
            collected.append((relative, match.group(2), text[match.start() : end]))
    return collected


# ─── AD-L-01: a paper needs a locator, and the exemption budget only shrinks ──


def test_every_non_exempt_paper_has_a_doi_or_non_scholar_url() -> None:
    """Papers must be findable: a DOI-shaped identifier or a real URL."""
    exempt = set(_budget().get("exempt_ids", []))
    violations: list[str] = []
    for entry in _paper_entries():
        if entry.get("type") != "paper" or entry["id"] in exempt:
            continue
        doi = str(entry.get("doi") or "").strip()
        url = str(entry.get("url") or "").strip()
        has_doi = bool(_DOI_SHAPE.match(doi))
        has_real_url = bool(url) and "scholar.google" not in url
        if not (has_doi or has_real_url):
            violations.append(f"{entry['id']}: doi={doi!r} url={url!r}")
    assert not violations, "paper entries without a verifiable locator:\n" + "\n".join(violations)


def test_doi_exemption_budget_is_shrinking() -> None:
    """AD-L-01 removed 14 ids from the DOI/URL budget; the floor may not rise."""
    assert len(_budget().get("exempt_ids", [])) <= 45


def test_et_al_exemption_budget_is_empty() -> None:
    """AD-L-04: every unresolved 'et al.' was either resolved or deleted."""
    assert _budget().get("et_al_exempt_ids", []) == []


# ─── AD-L-01: the retired records must stay gone ────────────────────────────


@pytest.mark.parametrize("source", [BIB_JSON, BIB_YAML, AFFINE_BIB], ids=["json", "yaml", "bib"])
def test_retired_ids_are_absent_from_published_records(source: Path) -> None:
    text = source.read_text(encoding="utf-8")
    present = sorted(
        retired for retired in RETIRED_IDS if re.search(rf"\b{re.escape(retired)}\b", text)
    )
    assert not present, f"{source.relative_to(REPO_ROOT)} still carries {present}"


def test_retired_ids_are_absent_from_article_bibliographies() -> None:
    """``articles/*-bibliography.md`` YAML blocks feed the same JSON build."""
    offenders: list[str] = []
    for markdown in sorted((REPO_ROOT / "articles").glob("*-bibliography.md")):
        text = markdown.read_text(encoding="utf-8")
        offenders += [
            f"{markdown.name}: {retired}"
            for retired in RETIRED_IDS
            if re.search(rf"\b{re.escape(retired)}\b", text)
        ]
    assert not offenders, f"article bibliographies still reference retired ids: {offenders}"


def test_retired_citations_are_absent_from_article_bibliographies() -> None:
    """A retired work must not survive as a prose recommendation."""
    offenders = [
        f"{markdown.name}: {citation}"
        for markdown in sorted((REPO_ROOT / "articles").glob("*-bibliography.md"))
        for citation in RETIRED_CITATIONS
        if citation in markdown.read_text(encoding="utf-8")
    ]
    assert not offenders, f"article bibliographies still recommend retired works: {offenders}"


def test_retired_author_names_are_absent() -> None:
    """Acceptance criterion: no invented co-author survives anywhere in the data."""
    offenders: list[str] = []
    for source in (BIB_JSON, BIB_YAML, AFFINE_BIB):
        text = source.read_text(encoding="utf-8")
        offenders += [
            f"{source.name}: {name}" for name in sorted(RETIRED_AUTHOR_NAMES) if name in text
        ]
    assert not offenders, f"invented author names still published: {offenders}"


# ─── AD-L-01: one title may not sit under two unrelated author sets ─────────


def test_no_chimeric_title_across_bib_files() -> None:
    """A real title + real journal + unrelated authors is the generated-reference signature.

    ``meister2011kinematic`` paired Nesbit & McGinnis's hub-path title with
    Meister's surname; blocking on venue keeps the comparison linear enough to
    run on every push.
    """
    by_venue: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for relative, key, body in _bib_entries_with_bodies():
        venue = _fold(braced_field(body, "journal") or braced_field(body, "booktitle"))
        if venue:
            by_venue[venue].append((relative, key, body))

    chimeras: list[str] = []
    for entries in by_venue.values():
        for (file_a, key_a, body_a), (file_b, key_b, body_b) in combinations(entries, 2):
            if key_a == key_b or frozenset({key_a, key_b}) in BASELINE_TRANSLITERATED_DUPES:
                continue
            tokens_a = _title_tokens(braced_field(body_a, "title"))
            tokens_b = _title_tokens(braced_field(body_b, "title"))
            if not tokens_a or not tokens_b:
                continue
            similarity = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
            if similarity < _TITLE_SIMILARITY_FLOOR:
                continue
            authors_a = _surnames(braced_field(body_a, "author"))
            authors_b = _surnames(braced_field(body_b, "author"))
            if authors_a and authors_b and not (authors_a & authors_b):
                chimeras.append(
                    f"{file_a}:{key_a} and {file_b}:{key_b} share a title "
                    f"(similarity {similarity:.2f}) but no author surname"
                )
    assert not chimeras, "chimeric bibliography entries:\n" + "\n".join(sorted(chimeras))


# ─── AD-L-04: names typed into the JSON must match the rest of the repo ─────


def test_hand_expanded_author_lists_match_the_repositorys_other_records() -> None:
    """AD-L-04 found two of the 19 JSON-only expansions to be wrong."""
    authors = {entry["id"]: entry.get("authors", []) for entry in _paper_entries()}
    assert "Aaron L. Wong" in authors["krakauer2019motor"], authors["krakauer2019motor"]
    assert "Andrew L. Wong" not in authors["krakauer2019motor"]
    assert "Thomas K. Uchida" in authors["seth2018opensim"], authors["seth2018opensim"]
    assert "Thomas S. Uchida" not in authors["seth2018opensim"]
    assert "Matthew Millard" in authors["seth2018opensim"], authors["seth2018opensim"]


def test_corrected_records_carry_their_verified_locator() -> None:
    """The five correctable AD-L-01 keys must now cite the verified work."""
    entries = {entry["id"]: entry for entry in _paper_entries()}
    expected = {
        "sprigings2000insight": "10.1123/jab.16.4.356",
        "pinocchio_lib": "10.1109/sii.2019.8700380",
        "hatton2011geometric": "10.1177/0278364910394392",
        "manchester2017variational": "10.1177/0278364910395339",
    }
    for key, doi in expected.items():
        assert key in entries, f"{key} was dropped instead of corrected"
        assert entries[key].get("doi") == doi, (key, entries[key].get("doi"))
    cheetham = entries["cheetham2008importance"]
    assert str(cheetham.get("year")) == "2001", cheetham.get("year")
    assert "scholar.google" not in str(cheetham.get("url", "")), "a Scholar search is not a locator"
