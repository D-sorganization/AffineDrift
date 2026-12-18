"""Finding ``pog-a`` (#5601): ch07's companion-calculation claims must stay checkable.

Chapter 7 says its companion calculation is checked against independent recursive
Newton-Euler dynamics and links three pinned UpstreamDrift files (``rnea.py``,
``aba.py`` and the MATLAB ``SCRIPT_ZVCF_GENERATOR.m``). These tests require that
(a) every pinned UpstreamDrift link in that paragraph is a governed remote path, so
``scripts/check_upstream_article_ud_links.py`` verifies it exists at its pin, and
(b) the test file and function the paragraph names exist, in both editions.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles/The_Physics_of_Golf"
CH07_QMD = POG / "quarto/ch07_constraint_forces.qmd"
CH07_TEX = POG / "chapters/ch07_constraint_forces.tex"
CONTRACT = ROOT / "data/companion/upstream_article_link_pins.json"
CH07_REL = CH07_QMD.relative_to(ROOT).as_posix()

PARAGRAPH_START = "The companion calculation reuses that chapter's operator implementation"
UD_BLOB = re.compile(r"github\.com/D-sorganization/UpstreamDrift/blob/([0-9a-f]{40})/([^)#\s]+)")
CROSS_CHECK_FILE = "tests/test_affine_structure_rigor.py"
CROSS_CHECK_TEST = "test_complete_dynamics_against_independent_newton_euler"
GUIDE_TEST_FILE = "tests/test_constraint_forces_rigor.py"


def _paragraph(text: str) -> str:
    start = text.index(PARAGRAPH_START)
    end = text.find("\n\n", start)
    return text[start : end if end != -1 else len(text)]


def _governed_remote_paths(source: str) -> set[tuple[str, str]]:
    document: dict[str, Any] = json.loads(CONTRACT.read_text(encoding="utf-8"))
    return {
        (str(item["commit"]), str(item["path"]))
        for entry in document["governed_sources"]
        if entry["path"] == source
        for item in entry.get("remote_paths") or []
    }


@pytest.mark.unit
def test_companion_paragraph_links_the_three_pinned_upstream_files() -> None:
    links = UD_BLOB.findall(_paragraph(CH07_QMD.read_text(encoding="utf-8")))
    names = {path.rsplit("/", 1)[-1] for _, path in links}
    assert {"rnea.py", "aba.py", "SCRIPT_ZVCF_GENERATOR.m"} <= names


@pytest.mark.unit
def test_every_companion_paragraph_link_is_a_governed_remote_path() -> None:
    """Without governance nothing checks that these files exist at their pin."""
    links = set(UD_BLOB.findall(_paragraph(CH07_QMD.read_text(encoding="utf-8"))))
    governed = _governed_remote_paths(CH07_REL)
    missing = sorted(links - governed)
    assert not missing, f"ungoverned UpstreamDrift links in ch07: {missing}"


@pytest.mark.unit
@pytest.mark.parametrize("edition", [CH07_QMD, CH07_TEX], ids=["qmd", "tex"])
def test_named_cross_check_test_exists(edition: Path) -> None:
    paragraph = _paragraph(edition.read_text(encoding="utf-8")).replace("\\_", "_")
    assert CROSS_CHECK_FILE in paragraph and CROSS_CHECK_TEST in paragraph
    assert GUIDE_TEST_FILE in paragraph
    tree = ast.parse((ROOT / CROSS_CHECK_FILE).read_text(encoding="utf-8"))
    functions = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert CROSS_CHECK_TEST in functions
    assert (ROOT / GUIDE_TEST_FILE).is_file()
