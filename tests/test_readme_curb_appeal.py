"""Acceptance checks for the README curb-appeal pass (#6033)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"


def _readme() -> str:
    return README.read_text(encoding="utf-8")


def _section(text: str, heading: str) -> str:
    """Return the body of the first level-2 section named ``heading``."""
    match = re.search(
        rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"missing '## {heading}' section"
    return match.group(1)


def test_banner_is_a_centered_block() -> None:
    text = _readme()
    assert re.search(
        r'<p align="center">\s*<img src="assets/branding/banner\.png"',
        text,
    ), "README should open with a centered banner block"


def test_badge_row_includes_latest_release() -> None:
    text = _readme()
    assert "https://img.shields.io/github/v/release/D-sorganization/AffineDrift" in text
    assert "https://github.com/D-sorganization/AffineDrift/releases" in text


def test_code_section_links_upstreamdrift_before_the_reading_table() -> None:
    text = _readme()
    code = _section(text, "Code")
    assert "https://github.com/D-sorganization/UpstreamDrift" in code
    assert "companion engine" in code
    assert text.index("## Code") < text.index("## Read the material")


def test_reading_table_links_datasets() -> None:
    text = _readme()
    material = _section(text, "Read the material")
    assert "https://affinedrift.com/resources/resources-datasets.html" in material
