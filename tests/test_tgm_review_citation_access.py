"""Citation-access rule for the TGM review ledger (panel th_758cb809fd28, ruling 5)."""

import pytest

from src.tools.tgm_review import citation_access as m
from src.tools.tgm_review._contracts import PreconditionError
from src.tools.tgm_review._style import CLAIMS_CSV

BIB = CLAIMS_CSV.parents[1] / "references.bib"


def test_every_entry_has_a_valid_access_tag():
    assert m.untagged_or_invalid(BIB) == []


def test_no_adverse_verdict_rests_only_on_abstracts():
    assert m.adverse_without_carrying_source(CLAIMS_CSV, BIB) == []


def test_summary_counts_every_entry():
    summary = m.access_summary(BIB)
    assert sum(summary.values()) == len(m.access_levels(BIB))
    assert summary["abstract-only"] > 0 and summary["full-text"] > 0


def test_rule_flags_abstract_only_support(tmp_path):
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@article{a,\n  access = {abstract-only},\n  title = {A}\n}\n"
        "@article{b,\n  access = {full-text},\n  title = {B}\n}\n"
        "@book{c,\n  title = {C}\n}\n",
        encoding="utf-8",
    )
    ledger = tmp_path / "c.csv"
    ledger.write_text(
        "claim_id,tgm_ref,plain_statement,physics_domain,verdict,evidence_refs,notes\n"
        "X-1,1,s,d,Contradicted,a,n\n"
        "X-2,1,s,d,Misapplied physics,a; b,n\n"
        "X-3,1,s,d,Partly supported,a,n\n"
        "X-4,1,s,d,Contradicted (provisional),c,n\n",
        encoding="utf-8",
    )
    bad = m.adverse_without_carrying_source(ledger, bib)
    assert [b[0] for b in bad] == ["X-1", "X-4"]
    assert m.untagged_or_invalid(bib) == ["c"]


def test_missing_files_raise(tmp_path):
    with pytest.raises(PreconditionError):
        m.access_levels(tmp_path / "none.bib")
    with pytest.raises(PreconditionError):
        m.adverse_without_carrying_source(tmp_path / "none.csv", BIB)
