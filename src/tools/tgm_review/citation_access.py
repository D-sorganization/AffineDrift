"""Citation-access audit for the TGM review (panel th_758cb809fd28, ruling 5).

Every entry in the article's ``references.bib`` carries an ``access`` field saying how much of
the source we actually read. The ruling is that a source read only from its abstract (or a
catalogue record, or a secondary report) cannot carry an adverse verdict: every ledger claim
judged *Contradicted* or *Misapplied physics* must list at least one evidence source that we
read in full or in the relevant part, or a textbook cited for standard mechanics that the
chapter derives in full.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from ._contracts import require

ACCESS_LEVELS = (
    "full-text",
    "partial",
    "textbook",
    "secondary",
    "abstract-only",
    "catalogue-only",
)
CARRYING_LEVELS = frozenset({"full-text", "partial", "textbook"})
ADVERSE_VERDICTS = frozenset({"Contradicted", "Misapplied physics"})

_ENTRY_RE = re.compile(r"@\w+\{([^,\s]+),(.*?)\n\}", re.S)
_ACCESS_RE = re.compile(r"^\s*access\s*=\s*\{([^}]*)\}", re.M)


def access_levels(bib_path: Path) -> dict[str, Any]:
    """Map each bibliography key to its ``access`` value ('' when the field is missing)."""
    require(Path(bib_path).exists(), "bibliography not found", str(bib_path))
    text = Path(bib_path).read_text(encoding="utf-8")
    out: dict[str, Any] = {}
    for key, body in _ENTRY_RE.findall(text):
        m = _ACCESS_RE.search(body)
        out[key] = m.group(1).strip() if m else ""
    return out


def untagged_or_invalid(bib_path: Path) -> list[Any]:
    """Keys whose access field is missing or not one of ACCESS_LEVELS."""
    return sorted(k for k, v in access_levels(bib_path).items() if v not in ACCESS_LEVELS)


def _keys(refs: str) -> list[str]:
    """Split a ledger references cell into its citation keys."""
    return [k.strip() for k in refs.replace(",", ";").split(";") if k.strip()]


def adverse_without_carrying_source(csv_path: Path, bib_path: Path) -> list[Any]:
    """Adverse-verdict claims none of whose evidence sources may carry a verdict.

    Returns (claim_id, verdict, [(key, access), ...]) tuples, sorted by claim id.
    """
    require(Path(csv_path).exists(), "ledger CSV not found", str(csv_path))
    levels = access_levels(bib_path)
    bad = []
    with Path(csv_path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            verdict = row["verdict"].replace("(provisional)", "").strip()
            if verdict not in ADVERSE_VERDICTS:
                continue
            refs = _keys(row["evidence_refs"])
            if not any(levels.get(k, "") in CARRYING_LEVELS for k in refs):
                bad.append((row["claim_id"], verdict, [(k, levels.get(k, "")) for k in refs]))
    return sorted(bad)


def access_summary(bib_path: Path) -> dict[str, Any]:
    """Count of bibliography entries at each access level, in ACCESS_LEVELS order."""
    levels = access_levels(bib_path)
    return {lvl: sum(1 for v in levels.values() if v == lvl) for lvl in ACCESS_LEVELS}
