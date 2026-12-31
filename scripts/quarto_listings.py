"""Decode the Quarto listing index for deployment and shadow render verification."""

from __future__ import annotations

import json


def _object_without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def listing_records(data: bytes) -> list[tuple[str, list[str]]] | None:
    """Accept the whole index only if every record matches Quarto's exact schema."""
    try:
        records = json.loads(data.decode("utf-8"), object_pairs_hook=_object_without_duplicate_keys)
    except (ValueError, RecursionError):
        return None
    if not isinstance(records, list):
        return None
    parsed: list[tuple[str, list[str]]] = []
    for record in records:
        if not isinstance(record, dict) or record.keys() != {"listing", "items"}:
            return None
        listing, items = record["listing"], record["items"]
        if not isinstance(listing, str) or not isinstance(items, list):
            return None
        if not all(isinstance(item, str) for item in items):
            return None
        parsed.append((listing, items))
    return parsed
