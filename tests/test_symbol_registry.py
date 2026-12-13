"""Tests that data/agent/symbol_registry.json covers all NOTATION.md symbol keys."""

from __future__ import annotations

import json
from pathlib import Path

from src.tools.symbol_references import parse_symbol_table

REPO_ROOT = Path(__file__).parent.parent
NOTATION_PATH = REPO_ROOT / "NOTATION.md"


def _notation_keys() -> set[str]:
    """Reserved keys as NOTATION.md declares them, not a hardcoded copy."""
    return {ref.key for ref in parse_symbol_table(NOTATION_PATH.read_text(encoding="utf-8"))}


def test_registry_covers_all_notation_keys() -> None:
    registry_path = REPO_ROOT / "data" / "agent" / "symbol_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    covered = {entry["symbol"] for entry in registry["symbols"]}
    missing = _notation_keys() - covered
    assert not missing, f"symbol_registry.json is missing NOTATION.md keys: {sorted(missing)}"


def test_registry_has_no_duplicate_symbols() -> None:
    registry_path = REPO_ROOT / "data" / "agent" / "symbol_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    symbols = [entry["symbol"] for entry in registry["symbols"]]
    assert len(symbols) == len(
        set(symbols)
    ), f"Duplicate symbols: {[s for s in symbols if symbols.count(s) > 1]}"


def test_registry_entries_have_required_fields() -> None:
    required = {"id", "symbol", "tex", "meaning", "shape", "source_anchor", "notation_witness"}
    registry_path = REPO_ROOT / "data" / "agent" / "symbol_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    for entry in registry["symbols"]:
        missing_fields = required - entry.keys()
        assert (
            not missing_fields
        ), f"Entry {entry.get('id', '?')} missing required fields: {missing_fields}"
