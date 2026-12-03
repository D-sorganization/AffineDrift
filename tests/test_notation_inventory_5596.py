"""Every NOTATION.md symbol-table row is in a generated agent inventory (#5596 criterion 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import check_agent_registries
from src.tools import notation_inventory
from src.tools.notation_inventory import (
    INVENTORY_PATH,
    parse_notation_inventory,
    render_inventory,
)

ROOT = Path(__file__).resolve().parents[1]

SAMPLE = """\
## Group

### Kinematics {#kin}

| Symbol | Quantity | Units |
| ------ | -------- | ----- |
| **v**  | Velocity | m/s   |
| $a$    | Accel    | m/s²  |

### Spaces

| Notation  | Meaning           |
| --------- | ----------------- |
| **SO(3)** | Rotation group    |
| $\\|x\\|$  | Norm with a pipe  |

| Object   | Canonical symbol | Meaning     |
| -------- | ---------------- | ----------- |
| Rotation | $R$              | Orientation |

| Axis  | Direction | Notation  |
| ----- | --------- | --------- |
| **X** | Forward   | Roll axis |

| Context  | Meaning |
| -------- | ------- |
| Dynamics | Force   |
"""


def test_parse_collects_only_symbol_tables() -> None:
    entries = parse_notation_inventory(SAMPLE)
    assert [entry.symbol for entry in entries] == ["v", "$a$", "SO(3)", "$\\|x\\|$", "$R$"]
    first = entries[0]
    assert (first.section, first.anchor) == ("Kinematics", "kin")
    assert first.columns == {"Quantity": "Velocity", "Units": "m/s"}
    assert entries[2].anchor is None
    assert entries[4].columns == {"Object": "Rotation", "Meaning": "Orientation"}


def test_parse_strips_every_bold_span_in_the_symbol_cell() -> None:
    text = (
        "### S\n\n| Symbol | Quantity |\n| --- | --- |\n"
        "| **v** or **v̄** | Velocity |\n| **A**\\_·j | Column |\n"
    )
    assert [entry.symbol for entry in parse_notation_inventory(text)] == [
        "v or v̄",
        "A\\_·j",
    ]


@pytest.mark.parametrize(
    "table",
    [
        "Meaning | Symbol\n--- | ---\nVelocity | **v**\n",
        "| Meaning | Symbol\n| --- | ---\n| Velocity | **v**\n",
        "Meaning | Symbol |\n--- | --- |\nVelocity | **v** |\n",
    ],
    ids=["no-outer-pipes", "no-trailing-pipe", "no-leading-pipe"],
)
def test_parse_accepts_tables_without_outer_pipes(table: str) -> None:
    entries = parse_notation_inventory("### S\n\n" + table)
    assert [(entry.symbol, entry.columns) for entry in entries] == [("v", {"Meaning": "Velocity"})]


def test_committed_symbols_carry_no_bold_markers() -> None:
    entries = parse_notation_inventory((ROOT / "NOTATION.md").read_text(encoding="utf-8"))
    assert [entry.symbol for entry in entries if "**" in entry.symbol] == []


@pytest.mark.parametrize(
    "row",
    ["| **v** | Velocity |", "|        | Velocity | m/s |"],
    ids=["ragged", "empty-symbol"],
)
def test_parse_rejects_malformed_rows(row: str) -> None:
    text = "### S\n\n| Symbol | Quantity | Units |\n| --- | --- | --- |\n" + row + "\n"
    with pytest.raises(ValueError, match="line 5"):
        parse_notation_inventory(text)


def test_parse_requires_a_symbol_table() -> None:
    with pytest.raises(ValueError, match="no symbol tables"):
        parse_notation_inventory("# Empty\n")


def test_inventory_covers_every_notation_section() -> None:
    entries = parse_notation_inventory((ROOT / "NOTATION.md").read_text(encoding="utf-8"))
    by_section: dict[str, set[str]] = {}
    for entry in entries:
        by_section.setdefault(entry.section, set()).add(entry.symbol)
    assert {"$d$", "$T_a$"} <= by_section["Motor Control Delay and Activation (Ch. 24–27)"]
    assert "$K_c$" in by_section["Constrained Acceleration and Projectors (Chapters 3, 3b, 7, 9)"]
    assert {"α", "ω"} <= by_section["Lowercase Greek"]
    assert "$x$" in by_section["Equation Symbol Definitions"]
    assert "SO(3)" in by_section["SO(3) vs so(3)"]
    assert any(section.startswith("Volume 0: Rotations") for section in by_section)
    # 189 rows at #5596; NOTATION.md may grow, but shrinking signals a parser miss.
    assert len(entries) >= 185


def test_committed_inventory_is_fresh() -> None:
    expected = render_inventory(
        parse_notation_inventory((ROOT / "NOTATION.md").read_text(encoding="utf-8"))
    )
    assert INVENTORY_PATH.read_text(encoding="utf-8") == expected
    payload = json.loads(expected)
    assert payload["schema"] == "affinedrift/notation-inventory/v1"
    assert payload["count"] == len(payload["symbols"])


def test_registry_check_fails_on_stale_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stale = tmp_path / "notation_inventory.json"
    stale.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(notation_inventory, "INVENTORY_PATH", stale)
    assert check_agent_registries.main(["--check"]) == 1


def test_registry_check_fails_on_missing_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(notation_inventory, "INVENTORY_PATH", tmp_path / "absent.json")
    assert check_agent_registries.main(["--check"]) == 1


def test_llms_full_lists_the_inventory() -> None:
    assert "data/agent/notation_inventory.json" in (ROOT / "llms-full.txt").read_text(
        encoding="utf-8"
    )
