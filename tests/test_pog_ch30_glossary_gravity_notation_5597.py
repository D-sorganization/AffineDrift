r"""Regression checks for Ch. 30 and Glossary gravity-vector notation (Refs #5597).

``NOTATION.md`` reserves bare ``g`` for the gravity generalized-force vector
``g(q)`` and requires ``g_0`` (or ``\bm g_0`` / ``\mathbf g_0``) for
gravitational acceleration in force, power, and weight expressions. Both the
kinetic-chain chapter (Newton-Euler force/power balance and release model) and
the Weight glossary entry still wrote ``\mathbf g`` / ``\mathbf{g}``, so
``config/notation-baseline.json`` carried all four sources (web and print).
This module pins the harmonised ``g_0`` form and the tightened baseline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
BASELINE = ROOT / "config" / "notation-baseline.json"

CH30 = (
    POG / "quarto" / "ch30_kinetic_chain.qmd",
    POG / "chapters" / "ch30_kinetic_chain.tex",
)
GLOSSARY = (
    POG / "quarto" / "glossary.qmd",
    POG / "chapters" / "glossary.tex",
)

BARE_BOLD_GRAVITY = re.compile(r"\\(?:mathbf|bm)\s*\{?g\}?(?![0-9A-Za-z_])")
WEIGHT_BARE_G = re.compile(r"m\s*(?:\\bm|\\mathbf)\s*\{?g(?!\}?_0)(?![0-9A-Za-z_])")
CH30_G0_VECTOR = r"\mathbf g_0"
CH30_G0_VECTOR_COUNT = 6


def _text(path: Path) -> str:
    """Return a chapter source, failing loudly when it is missing.

    Precondition: ``path`` names a chapter or glossary source in this repo.
    """
    if not path.is_file():
        raise FileNotFoundError(f"source missing: {path}")
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", CH30, ids=lambda p: p.name)
def test_ch30_gravity_vector_uses_g0_not_bare_g(path: Path) -> None:
    """Ch. 30 writes gravitational acceleration as \\mathbf g_0, not bare g."""
    text = _text(path)
    assert BARE_BOLD_GRAVITY.search(text) is None
    assert text.count(CH30_G0_VECTOR) == CH30_G0_VECTOR_COUNT


@pytest.mark.parametrize("path", GLOSSARY, ids=lambda p: p.name)
def test_glossary_weight_uses_g0_not_bare_g(path: Path) -> None:
    """The glossary Weight entry uses m\\mathbf{g}_0, not bare g."""
    text = _text(path)
    assert WEIGHT_BARE_G.search(text) is None
    assert r"$m\mathbf{g}_0$" in text


def test_notation_baseline_no_longer_permits_ch30_or_glossary() -> None:
    """Fixing Ch. 30 and Glossary removes their stale baseline permits."""
    entries = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        entry
        for entry in entries
        for path in CH30 + GLOSSARY
        if entry.startswith(f"{path.relative_to(ROOT).as_posix()}::")
    ]
    assert stale == []
    pog_remaining = [
        entry for entry in entries if entry.startswith("articles/The_Physics_of_Golf/")
    ]
    assert pog_remaining == []
