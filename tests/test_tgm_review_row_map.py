"""Every ledger claim is judged exactly once, and Appendix B publishes the row-ID map."""

from pathlib import Path

from src.tools.tgm_review import row_map as m

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles" / "golfing-machine-review"
CSV = ARTICLE / "data" / "claims.csv"
CHAPTERS = ARTICLE / "chapters"


def test_each_claim_has_one_matching_verdict():
    assert m.problems(CSV, CHAPTERS) == []


def test_row_map_covers_every_ledger_row():
    rows = [ln for ln in m.row_map_table(CSV, CHAPTERS).splitlines()[2:] if ln.startswith("| C")]
    assert len(rows) == len(CSV.read_text(encoding="utf-8").strip().splitlines()) - 1


def test_published_row_map_is_current():
    published = (CHAPTERS / "_appB2_row-map.qmd").read_text(encoding="utf-8")
    assert published == m.row_map_section(CSV, CHAPTERS)


def test_duplicate_verdict_is_detected(tmp_path):
    for p in CHAPTERS.glob("_*.qmd"):
        (tmp_path / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    extra = tmp_path / "_ch08_inclined-plane.qmd"
    extra.write_text(extra.read_text(encoding="utf-8") + "\n## Verdict: Supported (C01-01)\n")
    assert any(p.startswith("C01-01") for p in m.problems(CSV, tmp_path))
