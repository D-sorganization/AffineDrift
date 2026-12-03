"""Generated inventory of every NOTATION.md symbol-table row (#5596).

The exhaustive layer beneath the curated ``data/symbol_references.json`` and
``data/agent/symbol_registry.json``: every row of every table whose header has a
``Symbol`` or ``Canonical symbol`` column, or starts with ``Notation``.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTATION_PATH = ROOT / "NOTATION.md"
INVENTORY_PATH = ROOT / "data" / "agent" / "notation_inventory.json"
SCHEMA_ID = "affinedrift/notation-inventory/v1"
_SYMBOL_COLUMNS = ("Symbol", "Canonical symbol")
_FIRST_COLUMN_SYMBOL = "Notation"
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*?)\s*(?:\{#([^}\s]+)\})?\s*$")
# Non-greedy so a cell such as ``**v** or **v̄**`` loses each pair of markers.
_BOLD_SPAN_RE = re.compile(r"\*\*(.+?)\*\*")
_DELIMITER_CELL_RE = re.compile(r"^:?-+:?$")
# GFM block starts that end a table: heading, quote, list, fence, HTML, thematic break.
_BLOCK_START_RE = re.compile(
    r"^ {0,3}(?:#{1,6}(?:\s|$)|>|[-*+]\s|\d{1,9}[.)]\s|```|~~~|<[!/?A-Za-z]|([-*_])(?:\s*\1){2,}\s*$)"
)
# GFM: a backtick fence's info string may not contain backticks (``` a ``` is inline code).
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}(?=[^`]*$)|~{3,})(.*)$")
_Heading = tuple[str, str | None]


def _fence_after(line: str, fence: str | None) -> str | None:
    """Return the fence open after ``line``; a GFM closer matches char, length >= opener."""
    match = _FENCE_RE.match(line)
    if fence is None:
        return match.group(1) if match else None
    marker, rest = (match.group(1), match.group(2)) if match else ("", "x")
    closes = marker[:1] == fence[:1] and len(marker) >= len(fence) and not rest.strip()
    return None if closes else fence


@dataclass(frozen=True)
class InventoryEntry:
    """One symbol-table row. ``anchor`` is the explicit ``{#id}`` or None."""

    symbol: str
    section: str
    anchor: str | None
    columns: dict[str, str]


def _is_row(line: str) -> bool:
    """Return True when ``line`` can be a GFM table row (an unescaped pipe)."""
    return bool(line.strip()) and _CELL_SPLIT_RE.search(line) is not None


def _cells(line: str) -> list[str]:
    """Split one GFM table row into stripped cells; outer pipes are optional."""
    row = line.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    return [cell.strip() for cell in _CELL_SPLIT_RE.split(row)]


def _is_separator(line: str) -> bool:
    """True when any cell is delimiter-shaped; ``_check_delimiter`` validates them all."""
    return _is_row(line) and any(_DELIMITER_CELL_RE.match(cell) for cell in _cells(line))


def _check_delimiter(lines: list[str], start: int, header: list[str]) -> None:
    """Raise ``ValueError`` unless the delimiter row fits the header at ``start``."""
    cells = _cells(lines[start + 1])
    if len(cells) != len(header) or not all(_DELIMITER_CELL_RE.match(cell) for cell in cells):
        raise ValueError(f"line {start + 2}: delimiter row does not match the header")


def _symbol_column(header: list[str]) -> str | None:
    """Return the header naming the symbol column, or None for a non-symbol table."""
    named = [name for name in header if name in _SYMBOL_COLUMNS] or header[:1]
    return named[0] if named and named[0] in (*_SYMBOL_COLUMNS, _FIRST_COLUMN_SYMBOL) else None


def _entry(cells: list[str], header: list[str], column: str, heading: _Heading) -> InventoryEntry:
    """Build one entry; the caller has checked the cell count."""
    symbol = _BOLD_SPAN_RE.sub(r"\1", cells[header.index(column)])
    others = {name: cell for name, cell in zip(header, cells, strict=True) if name != column}
    return InventoryEntry(symbol, heading[0], heading[1], others)


def _table_rows(lines: list[str], start: int) -> int:
    """Index past the table at ``start``: GFM ends it at a blank line or block start."""
    end = start + 2
    while end < len(lines) and lines[end].strip() and not _BLOCK_START_RE.match(lines[end]):
        end += 1
    return end


def _parse_table(lines: list[str], start: int, heading: _Heading) -> list[InventoryEntry]:
    """Parse one table; raise ``ValueError`` naming the 1-based line on a bad row."""
    header = _cells(lines[start])
    _check_delimiter(lines, start, header)
    column = _symbol_column(header)
    entries: list[InventoryEntry] = []
    for index in range(start + 2, _table_rows(lines, start)):
        cells = _cells(lines[index])
        if len(cells) != len(header):
            raise ValueError(f"line {index + 1}: {len(cells)} cells, header has {len(header)}")
        if column is None:
            continue
        if not cells[header.index(column)]:
            raise ValueError(f"line {index + 1}: empty symbol cell")
        entries.append(_entry(cells, header, column, heading))
    return entries


def parse_notation_inventory(text: str) -> tuple[InventoryEntry, ...]:
    """Return every symbol-table row in document order.

    Raises:
        ValueError: a table row is ragged or has an empty symbol cell, or the
            text has no symbol tables.
    """
    lines = text.splitlines()
    heading: _Heading = ("", None)
    entries: list[InventoryEntry] = []
    fence: str | None = None
    index = 0
    while index < len(lines):
        inside, fence = fence, _fence_after(lines[index], fence)
        if inside is not None or fence is not None:
            index += 1
            continue
        match = _HEADING_RE.match(lines[index])
        if match:
            heading = (match.group(1), match.group(2))
        if _is_row(lines[index]) and index + 1 < len(lines) and _is_separator(lines[index + 1]):
            entries.extend(_parse_table(lines, index, heading))
            index = _table_rows(lines, index)
            continue
        index += 1
    if not entries:
        raise ValueError("NOTATION.md has no symbol tables")
    return tuple(entries)


def render_inventory(entries: tuple[InventoryEntry, ...]) -> str:
    """Deterministic JSON text, one symbol per line, with a trailing newline."""
    rows = ",\n".join(f"    {json.dumps(asdict(entry), ensure_ascii=False)}" for entry in entries)
    head = json.dumps({"schema": SCHEMA_ID, "source": "NOTATION.md", "count": len(entries)})
    return f'{head[:-1]},\n  "symbols": [\n{rows}\n  ]\n}}\n'


def expected_inventory() -> str:
    """Render the inventory from the committed NOTATION.md."""
    return render_inventory(parse_notation_inventory(NOTATION_PATH.read_text(encoding="utf-8")))


if __name__ == "__main__":  # python3 -m src.tools.notation_inventory regenerates the file
    INVENTORY_PATH.write_text(expected_inventory(), encoding="utf-8", newline="\n")
