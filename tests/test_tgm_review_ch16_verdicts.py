from src.tools.tgm_review import ch16_verdicts as m
from src.tools.tgm_review._style import CLAIMS_CSV

CSV = CLAIMS_CSV


def test_domain_groups_cover_known_labels():
    assert m.domain_group("impact physics") == "Impact"
    assert m.domain_group("aerodynamics") == "Ball flight"
    assert m.domain_group("motor learning/psychology") == "Body, feel and learning"
    assert m.domain_group("taxonomy") == "Method and taxonomy"


def test_matrix_totals_match_rows():
    mat, _rows, cols = m.verdict_matrix(CSV, "domain")
    assert mat.sum() == m.claim_count(CSV)
    assert list(cols) == list(m.VERDICTS)


def test_tgm_chapter_key():
    assert m.tgm_chapter("C02-14") == "Ch. 2"
    assert m.tgm_chapter("CG-02") == "Glossary"


def test_figures_written(tmp_path):
    assert m.plot_heatmap(CSV, "domain", tmp_path / "a.png").exists()
    assert m.plot_heatmap(CSV, "chapter", tmp_path / "b.png").exists()


def test_review_chapter_parsed_from_notes():
    assert m.review_chapter("Ch.15: something") == "15"
    assert m.review_chapter("Ch2 (sec-ch02-geometry): x") == "2"
    assert m.review_chapter("no chapter") == ""


def test_ledger_table_has_one_line_per_claim():
    table = m.ledger_table(CSV)
    body = [ln for ln in table.splitlines() if ln.startswith("| C")]
    assert len(body) == m.claim_count(CSV)
    assert "[@" in table


def test_every_evidence_key_is_in_a_bib():
    bibs = [CSV.parents[1] / "references.bib"]
    assert m.missing_keys(CSV, bibs) == []


def test_figures_b_builds_every_chapter_9_to_16_figure(tmp_path):
    from src.tools.tgm_review import figures_b

    paths = figures_b.build_all(tmp_path)
    assert len(paths) == 19 and all(p.exists() for p in paths)
