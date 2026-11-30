"""The verdict tally stated in the abstract and in chapter 16 must match the claims ledger."""

import re
from pathlib import Path

from src.tools.tgm_review import ch16_verdicts as m

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles" / "golfing-machine-review"
LEDGER = ARTICLE / "chapters" / "_appB_claims-ledger.qmd"
CH16 = ARTICLE / "chapters" / "_ch16_verdict.qmd"
CSV = ARTICLE / "data" / "claims.csv"


def _ledger_counts() -> dict:
    return m.tally_from_ledger_table(LEDGER.read_text(encoding="utf-8"))


def test_abstract_tally_matches_ledger():
    front = ARTICLE.joinpath("index.qmd").read_text(encoding="utf-8").split("\n---", 1)[0]
    assert m.parse_tally_phrase(front) == _ledger_counts()


def test_chapter16_takeaway_and_table_match_ledger():
    text = CH16.read_text(encoding="utf-8")
    assert m.parse_tally_phrase(text) == _ledger_counts()
    rows = dict(
        re.findall(
            r"^\| (Supported|Partly supported|Misapplied physics|Unfalsifiable"
            r"|Contradicted) \| (\d+) \|",
            text,
            flags=re.M,
        )
    )
    assert {k: int(v) for k, v in rows.items()} == _ledger_counts()


def test_ledger_table_matches_csv():
    assert _ledger_counts() == m.tally(CSV)


def test_tally_phrase_round_trip():
    counts = dict(zip(m.VERDICTS, (4, 28, 9, 11, 8), strict=True))
    assert m.parse_tally_phrase(m.tally_phrase(counts)) == counts
    assert m.parse_tally_phrase("no tally here") is None
