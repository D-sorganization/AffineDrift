from src.tools.tgm_review import ch02_ledger as m
from src.tools.tgm_review._style import CLAIMS_CSV

CSV = CLAIMS_CSV


def test_counts_match_rows(tmp_path):
    counts = m.verdict_counts(CSV)
    assert sum(counts.values()) == m.row_count(CSV)
    assert set(counts) <= set(m.VERDICTS)
    assert m.plot_verdicts(CSV, tmp_path / "v.png").exists()
