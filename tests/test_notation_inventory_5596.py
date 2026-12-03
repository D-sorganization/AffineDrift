"""Every NOTATION.md symbol-table row is in a generated agent inventory (#5596 criterion 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import check_agent_registries
from src.tools import notation_inventory
from src.tools.notation_inventory import INVENTORY_PATH, expected_inventory
from src.tools.notation_inventory import parse_notation_inventory as parse

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = """\
### Kinematics {#kin}

| Symbol           | Quantity | Units |
| ---------------- | -------- | ----- |
| **v** or **v̄**   | Velocity | m/s   |
| $\\|x\\|$          | Norm     | —     |
### Spaces
| Notation  | Meaning        |
| :-------- | -------------- |
| **A**\\_·j | Column         |

Object | Canonical symbol | Meaning
--- | --- | ---
Rotation | $R$ | Orientation

| Axis  | Direction | Notation  |
| ----- | --------- | --------- |
| **X** | Forward   | Roll axis |

| Context  | Meaning |
| -------- | ------- |
| Dynamics | Force   |
"""
SYMBOL_TABLE = "### S\n\n| Symbol | Meaning |\n| --- | --- |\n"


def test_parse_collects_only_symbol_tables() -> None:
    entries = parse(SAMPLE)
    assert [entry.symbol for entry in entries] == ["v or v̄", "$\\|x\\|$", "A\\_·j", "$R$"]
    assert (entries[0].section, entries[0].anchor) == ("Kinematics", "kin")
    assert entries[0].columns == {"Quantity": "Velocity", "Units": "m/s"}
    assert (entries[2].section, entries[2].anchor) == ("Spaces", None)
    assert entries[3].columns == {"Object": "Rotation", "Meaning": "Orientation"}


@pytest.mark.parametrize(
    ("text", "line"),
    [
        (SYMBOL_TABLE + "| **v** |\n", 5),
        (SYMBOL_TABLE + "|  | Velocity |\n", 5),
        (SYMBOL_TABLE + "v\n", 5),
        ("### S\n\n| Symbol | Meaning |\n| --- | --- | --- |\n", 4),
        ("### S\n\n| Symbol | Meaning |\n| --- | x-- |\n", 4),
        ("### S\n\n| Symbol | Meaning |\n| x-- | --- |\n", 4),
        ("### S\n\nSymbol | Meaning\nx-- | ---\n", 4),
    ],
    ids=[
        "ragged",
        "empty-symbol",
        "truncated-no-pipe",
        "delimiter-count",
        "delimiter-cell",
        "delimiter-first-cell",
        "delimiter-pipe-less",
    ],
)
def test_parse_rejects_malformed_tables(text: str, line: int) -> None:
    with pytest.raises(ValueError, match=f"line {line}"):
        parse(text)


@pytest.mark.parametrize("block", ["### T", "> note | x", "- item | x", "1. item | x", "```"])
def test_table_ends_at_another_block_and_needs_a_symbol_table(block: str) -> None:
    assert [entry.symbol for entry in parse(SYMBOL_TABLE + f"| v | V |\n{block}\n")] == ["v"]
    with pytest.raises(ValueError, match="no symbol tables"):
        parse("# Empty\n")


@pytest.mark.parametrize("fence", ["```", "~~~~"])
def test_fenced_tables_and_headings_are_skipped(fence: str) -> None:
    fenced = f"{fence}markdown\n### Fake\n| Symbol | M |\n| --- | --- |\n| ex | doc |\n{fence}\n"
    text = SYMBOL_TABLE + f"| v | V |\n\n{fenced}| w | W |\n" + SYMBOL_TABLE + "| u | U |\n"
    assert [(entry.symbol, entry.section) for entry in parse(text)] == [("v", "S"), ("u", "S")]
    inline_code = SYMBOL_TABLE + "| v | V |\n``` aa ```\n" + SYMBOL_TABLE + "| u | U |\n"
    assert [entry.symbol for entry in parse(inline_code)] == ["v", "u"]  # not a GFM fence


def test_inventory_covers_every_notation_section() -> None:
    by_section: dict[str, set[str]] = {}
    for entry in parse((ROOT / "NOTATION.md").read_text(encoding="utf-8")):
        assert "**" not in entry.symbol
        by_section.setdefault(entry.section, set()).add(entry.symbol)
    assert {"$d$", "$T_a$"} <= by_section["Motor Control Delay and Activation (Ch. 24–27)"]
    assert "$K_c$" in by_section["Constrained Acceleration and Projectors (Chapters 3, 3b, 7, 9)"]
    assert {"α", "ω"} <= by_section["Lowercase Greek"]
    assert {"$x$"} <= by_section["Equation Symbol Definitions"]
    assert any(section.startswith("Volume 0: Rotations") for section in by_section)
    # 189 rows at #5596; NOTATION.md may grow, but shrinking signals a parser miss.
    assert sum(len(symbols) for symbols in by_section.values()) >= 180


def test_committed_inventory_is_fresh_and_listed() -> None:
    expected = expected_inventory()
    assert INVENTORY_PATH.read_text(encoding="utf-8") == expected
    payload = json.loads(expected)
    assert payload["schema"] == "affinedrift/notation-inventory/v1"
    assert payload["count"] == len(payload["symbols"])
    llms_full = (ROOT / "llms-full.txt").read_text(encoding="utf-8")
    assert "data/agent/notation_inventory.json" in llms_full


@pytest.mark.parametrize("content", ["{}\n", None], ids=["stale", "missing"])
def test_registry_check_fails_on_stale_or_missing_inventory(
    content: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "notation_inventory.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(notation_inventory, "INVENTORY_PATH", path)
    assert check_agent_registries.main(["--check"]) == 1
