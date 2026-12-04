"""Chapter 16: verdict heatmaps generated from the claims ledger (data/claims.csv).

The ledger is read at build time, so the figures always reflect its current state. The
'(provisional)' suffix, if present, is stripped and counted separately.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

VERDICTS = ("Supported", "Partly supported", "Misapplied physics", "Unfalsifiable", "Contradicted")
GROUPS = (
    ("Method and taxonomy", ("taxonomy", "epistemology", "modelling", "coaching model")),
    ("Body, feel and learning", ("motor", "feel", "perception", "psychology", "biomechanics")),
    ("Ball flight", ("aerodynamics", "ball flight")),
    ("Impact", ("impact", "materials", "shaft")),
    ("Dynamics", ("dynamics", "energy", "frames", "mechanics")),
    ("Kinematics and geometry", ("kinematics", "geometry")),
)


def domain_group(label: str) -> str:
    """Map a ledger physics_domain label to one of six broad groups."""
    require(isinstance(label, str), "label must be a string", label)
    text = label.lower()
    for group, keys in GROUPS:
        if any(k in text for k in keys):
            return group
    return "Other"


def tgm_chapter(claim_id: str) -> str:
    """'C02-14' -> 'Ch. 2'; glossary entries -> 'Glossary'."""
    require(bool(re.match(r"C(G|\d+)-\d+$", claim_id)), "bad claim id", claim_id)
    head = claim_id.split("-")[0]
    return "Glossary" if head == "CG" else f"Ch. {int(head[1:])}"


def _rows(csv_path: Path) -> list[Any]:
    """All ledger rows as dictionaries."""
    with open(csv_path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def claim_count(csv_path: Path) -> int:
    """Number of claims in the ledger. Precondition: the CSV exists."""
    require(Path(csv_path).exists(), "ledger CSV not found", str(csv_path))
    return len(_rows(csv_path))


def provisional_count(csv_path: Path) -> int:
    """Number of verdicts still marked provisional. Precondition: the CSV exists."""
    require(Path(csv_path).exists(), "ledger CSV not found", str(csv_path))
    return sum("(provisional)" in r["verdict"] for r in _rows(csv_path))


def verdict_matrix(csv_path: Path, by: str) -> tuple[Any, ...]:
    """Counts with rows = domain groups or TGM chapters and columns = VERDICTS."""
    require(by in ("domain", "chapter"), "by must be domain or chapter", by)
    rows = _rows(csv_path)
    field = "physics_domain" if by == "domain" else "claim_id"
    group: Callable[[str], str] = domain_group if by == "domain" else tgm_chapter

    def key(r: dict[str, str]) -> str:
        """Row group label."""
        return group(r[field])

    labels = sorted({key(r) for r in rows}, key=_sort_key)
    mat = np.zeros((len(labels), len(VERDICTS)), dtype=int)
    for r in rows:
        verdict = r["verdict"].replace("(provisional)", "").strip()
        mat[labels.index(key(r)), VERDICTS.index(verdict)] += 1
    return mat, labels, VERDICTS


def _sort_key(label: str) -> tuple[int, int | str]:
    """Order TGM chapters numerically, then other labels alphabetically."""
    if label.startswith("Ch. "):
        return (0, int(label[4:]))
    return (1, label)


def plot_heatmap(csv_path: Path, by: str, path: Path) -> Path:
    """Heatmap of verdict counts by domain group or by TGM chapter."""
    path = png_path(path)
    mat, labels, cols = verdict_matrix(csv_path, by)
    fig, ax = new_axes(width=8.0, height=0.45 * len(labels) + 1.8)
    ax.imshow(mat, cmap="Blues", aspect="auto")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            if mat[i, j]:
                col = "white" if mat[i, j] > mat.max() / 2 else PALETTE["ink"]
                ax.text(j, i, str(mat[i, j]), ha="center", va="center", color=col, fontsize=9)
    ax.set_xticks(range(len(cols)), cols, rotation=20, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels)), labels, fontsize=8)
    ax.grid(False)
    what = "Physics Domain" if by == "domain" else "TGM Chapter"
    ax.set_title(f"Verdicts By {what} (N = {mat.sum()})")
    return save(fig, path)


def review_chapter(notes: str) -> str:
    """Chapter of this review named at the start of a ledger note ('Ch.15: ...' -> '15')."""
    require(isinstance(notes, str), "notes must be a string", notes)
    match = re.match(r"\s*Ch\.?\s*(\d+)", notes)
    return match.group(1) if match else ""


def _keys(refs: str) -> list[Any]:
    """Citation keys from a ';'- or ','-separated evidence field."""
    return [k.strip() for k in refs.replace(",", ";").split(";") if k.strip()]


def _cell(text: str) -> str:
    """Text made safe for one Markdown table cell."""
    return " ".join(text.replace("|", "/").split())


def ledger_table(csv_path: Path) -> str:
    """Markdown pipe table of the whole ledger, one line per claim."""
    require(Path(csv_path).exists(), "ledger CSV not found", str(csv_path))
    lines = [
        "| ID | TGM Section | Claim (Paraphrase) | Verdict | Evidence | Ch. |",
        "|---|---|------------|---|-----|---|",
    ]
    for r in _rows(csv_path):
        cites = "; ".join(f"@{k}" for k in _keys(r["evidence_refs"]))
        cells = (
            r["claim_id"],
            _cell(r["tgm_ref"]),
            _cell(r["plain_statement"]),
            r["verdict"].replace("(provisional)", "").strip(),
            f"[{cites}]" if cites else "",
            review_chapter(r["notes"]),
        )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def missing_keys(csv_path: Path, bib_paths: list[Path]) -> list[Any]:
    """Evidence keys in the ledger that no bibliography file defines."""
    require(len(list(bib_paths)) > 0, "need at least one bib file")
    text = "".join(Path(p).read_text(encoding="utf-8") for p in bib_paths)
    defined = set(re.findall(r"@\w+\{([^,\s]+),", text))
    keys = {k for r in _rows(csv_path) for k in _keys(r["evidence_refs"])}
    return sorted(keys - defined)


ABSTRACT_ORDER = (
    "Supported",
    "Partly supported",
    "Misapplied physics",
    "Contradicted",
    "Unfalsifiable",
)
_TALLY_RE = re.compile(
    r"(\d+)\s+supported,\s+(\d+)\s+partly\s+supported,\s+(\d+)\s+misapplied\s+physics,"
    r"\s+(\d+)\s+contradicted\s+and\s+(\d+)\s+unfalsifiable"
)


def tally(csv_path: Path) -> dict[str, Any]:
    """Verdict counts from the ledger CSV, '(provisional)' stripped."""
    require(Path(csv_path).exists(), "ledger CSV not found", str(csv_path))
    counts = dict.fromkeys(VERDICTS, 0)
    for r in _rows(csv_path):
        counts[r["verdict"].replace("(provisional)", "").strip()] += 1
    return counts


def tally_from_ledger_table(text: str) -> dict[str, Any]:
    """Verdict counts from the Appendix B pipe table (the Verdict column, fourth cell)."""
    require(isinstance(text, str), "text must be a string")
    counts = dict.fromkeys(VERDICTS, 0)
    for line in text.splitlines():
        if line.startswith("| C"):
            counts[line.split("|")[4].strip()] += 1
    return counts


def tally_phrase(counts: dict[str, Any]) -> str:
    """The abstract's wording, e.g. '4 supported, 28 partly supported, ... and 11 unfalsifiable'."""
    require(set(counts) == set(VERDICTS), "counts must cover the five verdicts", counts)
    n = [counts[v] for v in ABSTRACT_ORDER]
    return (
        f"{n[0]} supported, {n[1]} partly supported, {n[2]} misapplied physics, "
        f"{n[3]} contradicted and {n[4]} unfalsifiable"
    )


def parse_tally_phrase(text: str) -> dict[str, int] | None:
    """Counts from the first tally phrase in text (line breaks allowed), or None if absent."""
    match = _TALLY_RE.search(" ".join(text.split()))
    if match is None:
        return None
    return dict(zip(ABSTRACT_ORDER, (int(g) for g in match.groups()), strict=True))
