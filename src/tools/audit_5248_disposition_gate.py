"""Machine-checked gate for the #5248 12-idea owner disposition ledger (slice 2).

The ledger ``docs/audits/5248-owner-disposition-ledger.md`` records, for each of
the 12 ideas triaged by epic #5248, a one-line finding, the evidence PR(s) and
a disposition of GO, NO-GO or DEFERRED. This module parses that table and fails
closed when it drifts from the contract:

- ideas 1 to 12 appear exactly once, each with a non-empty finding;
- ``evidence_pr`` is a ``#number`` list, ``ADR-0002`` or ``N/A``, and every GO
  row cites at least one ``#number``;
- idea 11 (Wasm kernel) stays a NO-GO that cites ADR 0002 and OJS/Pyodide
  parity, checked against the single ``docs/adr/0002-*.md`` file;
- the GO / NO-GO / DEFERRED ratios close to 1.0.

The gate only reads files. A diff that touches ``_quarto.yml`` (owner-controlled
navigation) or a caller-supplied held path is rejected.
"""

from __future__ import annotations

import argparse
import logging
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = ROOT / "docs" / "audits" / "5248-owner-disposition-ledger.md"
DEFAULT_ADR_DIR = ROOT / "docs" / "adr"
IDEA_IDS = tuple(range(1, 13))
WASM_IDEA = 11
DISPOSITIONS = ("GO", "NO-GO", "DEFERRED")
RATIO_KEYS = ("go_ratio", "nogo_ratio", "deferred_ratio")
RATIO_TOLERANCE = 1e-12
QUARTO_NAV = "_quarto.yml"
COLUMNS = ("idea", "title", "disposition", "evidence_pr", "finding")
_PR_LIST = re.compile(r"#\d+(?:\s*,\s*#\d+)*")
_ADR_CITATION = re.compile(r"ADR[ -]0002")


class DispositionGateError(ValueError):
    """Raised when the disposition ledger or its ADR 0002 gate is violated."""


@dataclass(frozen=True)
class DispositionRow:
    """One validated ledger row."""

    idea: int
    title: str
    disposition: str
    evidence_pr: str
    finding: str


def _table_cells(text: str) -> list[list[str]]:
    """Return the cell lists of the ledger table rows that follow its header."""
    rows: list[list[str]] = []
    in_table = False
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if tuple(cells) == COLUMNS:
            in_table = True
        elif in_table and line.lstrip().startswith("|"):
            if not set("".join(cells)) <= set("-: "):
                rows.append(cells)
        elif in_table:
            break
    if not in_table:
        raise DispositionGateError(f"ledger has no table with columns {COLUMNS}")
    return rows


def _validate_row(cells: Sequence[str]) -> DispositionRow:
    """Build one row, failing closed on any field that breaks the contract."""
    if len(cells) != len(COLUMNS):
        raise DispositionGateError(f"ledger row {list(cells)} needs {len(COLUMNS)} cells")
    idea_text, title, disposition, evidence, finding = cells
    if not idea_text.isdigit() or int(idea_text) not in IDEA_IDS:
        raise DispositionGateError(f"idea id {idea_text!r} is not in 1..12")
    idea = int(idea_text)
    if not finding:
        raise DispositionGateError(f"idea {idea} has an empty finding")
    if disposition not in DISPOSITIONS:
        raise DispositionGateError(f"idea {idea} disposition {disposition!r} not in {DISPOSITIONS}")
    if evidence not in ("ADR-0002", "N/A") and not _PR_LIST.fullmatch(evidence):
        raise DispositionGateError(
            f"idea {idea} evidence_pr {evidence!r} must be a #number list, ADR-0002 or N/A"
        )
    if disposition == "GO" and "#" not in evidence:
        raise DispositionGateError(f"idea {idea} is GO but cites no #number evidence PR")
    return DispositionRow(idea, title, disposition, evidence, finding)


def parse_disposition_ledger(text: str) -> tuple[DispositionRow, ...]:
    """Parse and validate the ledger table; ideas 1 to 12 exactly once, in order."""
    rows = tuple(_validate_row(cells) for cells in _table_cells(text))
    ideas = [row.idea for row in rows]
    if sorted(ideas) != list(IDEA_IDS):
        raise DispositionGateError(f"ledger must list idea ids 1..12 exactly once, got {ideas}")
    return tuple(sorted(rows, key=lambda row: row.idea))


def verify_adr0002_idea11_rejection(rows: Iterable[DispositionRow], adr_dir: Path) -> Path:
    """Fail closed unless idea 11 is an ADR 0002 OJS/Pyodide-parity NO-GO."""
    adrs = sorted(adr_dir.glob("0002-*.md"))
    if len(adrs) != 1:
        raise DispositionGateError(f"expected exactly one ADR 0002 file in {adr_dir}, got {adrs}")
    adr_text = adrs[0].read_text(encoding="utf-8")
    if "OJS" not in adr_text or "Pyodide" not in adr_text:
        raise DispositionGateError(f"ADR 0002 {adrs[0].name} does not name OJS and Pyodide")
    idea11 = next((row for row in rows if row.idea == WASM_IDEA), None)
    if idea11 is None or idea11.disposition != "NO-GO":
        raise DispositionGateError("idea 11 (Wasm kernel) must be NO-GO under ADR 0002")
    cited = f"{idea11.evidence_pr} {idea11.finding}"
    if not _ADR_CITATION.search(cited) or "OJS/Pyodide" not in cited or "parity" not in cited:
        raise DispositionGateError("idea 11 must cite ADR 0002 and OJS/Pyodide parity")
    return adrs[0]


def disposition_ratios(rows: Sequence[DispositionRow]) -> dict[str, float]:
    """Return the GO, NO-GO and DEFERRED shares of the ledger."""
    if not rows:
        raise DispositionGateError("cannot compute ratios of an empty ledger")
    total = len(rows)
    counts = [sum(row.disposition == kind for row in rows) for kind in DISPOSITIONS]
    return {key: count / total for key, count in zip(RATIO_KEYS, counts, strict=True)}


def verify_ratio_closure(ratios: Mapping[str, object]) -> None:
    """Require three finite ratios in [0, 1] that sum to 1.0 within 1e-12."""
    values: list[float] = []
    for key in RATIO_KEYS:
        value = ratios.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise DispositionGateError(f"{key} ratio must be a real number, got {value!r}")
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise DispositionGateError(f"{key} ratio must be finite and in [0, 1], got {value}")
        values.append(float(value))
    if abs(math.fsum(values) - 1.0) > RATIO_TOLERANCE:
        raise DispositionGateError(f"disposition ratios sum to {math.fsum(values)!r}, not 1.0")


def verify_disposition_gate(
    ledger_path: Path,
    adr_dir: Path = DEFAULT_ADR_DIR,
    changed_paths: Iterable[str] = (),
    held_paths: Iterable[str] = (),
) -> dict[str, object]:
    """Run every ledger check without writing files; return a summary."""
    blocked = {QUARTO_NAV, *held_paths}
    if touched := sorted(set(changed_paths) & blocked):
        raise DispositionGateError(f"diff must not touch {touched} (owner-controlled or held)")
    rows = parse_disposition_ledger(ledger_path.read_text(encoding="utf-8"))
    adr = verify_adr0002_idea11_rejection(rows, adr_dir)
    ratios = disposition_ratios(rows)
    verify_ratio_closure(ratios)
    return {"ideas": len(rows), "adr": adr.name, "ratios": ratios}


def main(argv: Sequence[str] | None = None) -> int:
    """CLI: exit 0 when the ledger passes the gate and 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--adr-dir", type=Path, default=DEFAULT_ADR_DIR)
    parser.add_argument("--changed-path", action="append", default=[])
    parser.add_argument("--held-path", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        report = verify_disposition_gate(
            args.ledger, args.adr_dir, args.changed_path, args.held_path
        )
    except (DispositionGateError, OSError) as exc:
        logger.error("#5248 disposition gate failed: %s", exc)
        return 1
    logger.info("#5248 disposition gate passed: %s", report)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(main())
