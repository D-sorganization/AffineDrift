"""GoM vol0 ch07-ch12 UpstreamDrift boxes must state each chapter's 6-D ordering.

Finding ``gom-b`` F5 of #5601: each of the six algorithm chapters needs a short
"Where this lives in UpstreamDrift" box naming the implementing module and the
six-vector ordering the chapter uses, so a reader can map printed values onto
the production code without guessing the component order.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
CHAPTERS = ROOT / "articles/The_Geometry_of_Motion/quarto"
INCLUDES = ROOT / "articles/_includes/upstream-implementation"
HEADING = "## Where This Lives in UpstreamDrift"
ORDERING_PREFIX = "**6-D ordering:**"
NO_OWN_ORDERING = "defines no six-vector ordering of its own"

# chapter number -> (ledger id, module file the ordering line must name,
#                    phrases the ordering line must contain)
CASES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "07": ("gom-vol0-ch07-rnea", "spatial_vectors.py", ("angular-first", "moment-first")),
    "08": ("gom-vol0-ch08-spatial", "spatial_vectors.py", ("angular-first", "moment-first")),
    "09": (
        "gom-vol0-ch09-poe",
        "transforms.py",
        ("angular-first", "moment-first", "roll, pitch, yaw"),
    ),
    "10": ("gom-vol0-ch10-aba", "spatial_vectors.py", ("angular-first", "moment-first")),
    "11": ("gom-vol0-ch11-lagrangian", "inertia.py", (NO_OWN_ORDERING, "angular-first")),
    "12": ("gom-vol0-ch12-learning", "casadi_backend.py", (NO_OWN_ORDERING, "3-vectors")),
}


def _ledger() -> dict[str, dict[str, Any]]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    return {str(entry["id"]): entry for entry in document["bridges"]}


def _box(number: str) -> str:
    return (INCLUDES / f"gom-vol0-ch{number}.qmd").read_text(encoding="utf-8")


def _ordering_lines(number: str) -> list[str]:
    return [line for line in _box(number).splitlines() if line.startswith(ORDERING_PREFIX)]


def _callout_body(number: str) -> str:
    match = re.search(r"^::: \{\.callout-note[^\n]*\n(.*?)^:::$", _box(number), re.S | re.M)
    assert match is not None, f"ch{number} box has no callout"
    return match.group(1)


@pytest.mark.unit
@pytest.mark.parametrize("number", sorted(CASES))
def test_chapter_includes_its_upstream_box(number: str) -> None:
    entry = _ledger()[CASES[number][0]]
    chapter = (ROOT / entry["chapter"]).read_text(encoding="utf-8")
    assert f"gom-vol0-ch{number}.qmd" in chapter
    assert _box(number).startswith(HEADING)


@pytest.mark.unit
@pytest.mark.parametrize("number", sorted(CASES))
def test_box_states_one_6d_ordering_inside_the_callout(number: str) -> None:
    lines = _ordering_lines(number)
    assert len(lines) == 1, f"ch{number} box needs exactly one 6-D ordering line"
    assert lines[0] in _callout_body(number)


@pytest.mark.unit
@pytest.mark.parametrize("number", sorted(CASES))
def test_ordering_line_names_a_pinned_module_and_the_convention(number: str) -> None:
    ledger_id, module, phrases = CASES[number]
    (line,) = _ordering_lines(number)
    assert f"`{module}`" in line
    assert any(path.endswith(module) for path in _ledger()[ledger_id]["paths"])
    for phrase in phrases:
        assert phrase in line, f"ch{number} ordering line lacks {phrase!r}"


@pytest.mark.unit
@pytest.mark.parametrize("number", ["07", "08", "09", "10"])
def test_stated_ordering_matches_the_chapter_text(number: str) -> None:
    """The box may not claim an ordering the chapter itself does not use."""
    entry = _ledger()[CASES[number][0]]
    chapter = (ROOT / entry["chapter"]).read_text(encoding="utf-8")
    assert "angular-first" in chapter
    assert "moment-first" in chapter
    assert "linear-first" not in _ordering_lines(number)[0]
