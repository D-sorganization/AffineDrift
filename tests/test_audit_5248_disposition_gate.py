"""Tests for the #5248 owner disposition ledger and ADR 0002 parity gate (slice 2)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from src.tools.audit_5248_disposition_gate import (
    DispositionGateError,
    disposition_ratios,
    main,
    parse_disposition_ledger,
    verify_adr0002_idea11_rejection,
    verify_disposition_gate,
    verify_ratio_closure,
)

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs" / "audits" / "5248-owner-disposition-ledger.md"
ADR_DIR = ROOT / "docs" / "adr"
HEADER = "| idea | title | disposition | evidence_pr | finding |\n| --- | --- | --- | --- | --- |\n"
IDEA11 = "Rejected: ADR 0002 keeps OJS/Pyodide parity as the authority."


def _rows(**overrides: tuple[str, str, str]) -> list[tuple[int, str, str, str]]:
    rows = [(i, "DEFERRED", "N/A", f"finding {i}") for i in range(1, 13)]
    rows[10] = (11, "NO-GO", "ADR-0002", IDEA11)
    for key, (disposition, evidence, finding) in overrides.items():
        idea = int(key.removeprefix("idea"))
        rows[idea - 1] = (idea, disposition, evidence, finding)
    return rows


def _ledger(rows: list[tuple[int, str, str, str]]) -> str:
    body = "".join(f"| {i} | Idea {i} | {d} | {e} | {f} |\n" for i, d, e, f in rows)
    return "# Ledger\n\n" + HEADER + body


def _adr_dir(tmp_path: Path, *names: str, text: str = "OJS and Pyodide parity") -> Path:
    for name in names:
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_committed_ledger_passes_the_gate() -> None:
    report = verify_disposition_gate(LEDGER, ADR_DIR)
    assert report["ideas"] == 12
    assert math.isclose(sum(report["ratios"].values()), 1.0, abs_tol=1e-12)


def test_committed_ledger_cites_a_pr_for_every_go_row() -> None:
    rows = parse_disposition_ledger(LEDGER.read_text(encoding="utf-8"))
    assert [row.idea for row in rows] == list(range(1, 13))
    assert all("#" in row.evidence_pr for row in rows if row.disposition == "GO")


@pytest.mark.parametrize(
    "rows",
    [
        _rows()[:11],
        _rows() + [(5, "DEFERRED", "N/A", "duplicate")],
        [(13 if i == 12 else i, d, e, f) for i, d, e, f in _rows()],
    ],
    ids=["missing-12", "duplicate-5", "out-of-range"],
)
def test_ledger_requires_ideas_1_to_12_exactly_once(rows: list[tuple[int, str, str, str]]) -> None:
    with pytest.raises(DispositionGateError, match="idea"):
        parse_disposition_ledger(_ledger(rows))


@pytest.mark.parametrize(
    ("override", "match"),
    [
        (("DEFERRED", "N/A", " "), "finding"),
        (("MAYBE", "N/A", "x"), "disposition"),
        (("DEFERRED", "5100", "x"), "evidence_pr"),
        (("DEFERRED", "#51a", "x"), "evidence_pr"),
        (("GO", "N/A", "x"), "GO"),
        (("GO", "ADR-0002", "x"), "GO"),
    ],
)
def test_row_contract_fails_closed(override: tuple[str, str, str], match: str) -> None:
    with pytest.raises(DispositionGateError, match=match):
        parse_disposition_ledger(_ledger(_rows(idea3=override)))


def test_go_row_with_pr_list_is_accepted() -> None:
    rows = parse_disposition_ledger(_ledger(_rows(idea7=("GO", "#5283, #5261", "x"))))
    assert rows[6].evidence_pr == "#5283, #5261"


@pytest.mark.parametrize(
    "idea11",
    [("DEFERRED", "ADR-0002", IDEA11), ("NO-GO", "N/A", "Rejected without citation.")],
    ids=["not-no-go", "no-citation"],
)
def test_idea11_must_be_an_adr0002_parity_rejection(
    tmp_path: Path, idea11: tuple[str, str, str]
) -> None:
    rows = parse_disposition_ledger(_ledger(_rows(idea11=idea11)))
    with pytest.raises(DispositionGateError, match="idea 11"):
        verify_adr0002_idea11_rejection(rows, _adr_dir(tmp_path, "0002-stack.md"))


@pytest.mark.parametrize(
    ("names", "text"),
    [((), "x"), (("0002-a.md", "0002-b.md"), "OJS Pyodide"), (("0002-a.md",), "no stack")],
    ids=["no-adr", "two-adrs", "adr-without-parity"],
)
def test_adr0002_must_be_one_file_naming_ojs_and_pyodide(
    tmp_path: Path, names: tuple[str, ...], text: str
) -> None:
    rows = parse_disposition_ledger(_ledger(_rows()))
    with pytest.raises(DispositionGateError, match="ADR 0002"):
        verify_adr0002_idea11_rejection(rows, _adr_dir(tmp_path, *names, text=text))


def test_ratios_close_to_one() -> None:
    rows = parse_disposition_ledger(_ledger(_rows(idea7=("GO", "#5283", "x"))))
    ratios = disposition_ratios(rows)
    assert ratios == {"go_ratio": 1 / 12, "nogo_ratio": 1 / 12, "deferred_ratio": 10 / 12}
    verify_ratio_closure(ratios)


@pytest.mark.parametrize(
    "bad",
    [True, float("nan"), float("inf"), "0.5", -0.1],
    ids=["bool", "nan", "inf", "str", "negative"],
)
def test_ratio_closure_rejects_non_finite_and_non_real(bad: object) -> None:
    with pytest.raises(DispositionGateError, match="ratio"):
        verify_ratio_closure({"go_ratio": bad, "nogo_ratio": 0.5, "deferred_ratio": 0.5})


def test_ratio_closure_rejects_sum_off_one() -> None:
    with pytest.raises(DispositionGateError, match="sum"):
        verify_ratio_closure({"go_ratio": 0.5, "nogo_ratio": 0.5, "deferred_ratio": 1e-9})


@pytest.mark.parametrize(
    ("changed", "held"),
    [(("_quarto.yml",), ()), (("articles/x.qmd",), ("articles/x.qmd",))],
    ids=["quarto-nav", "held-path"],
)
def test_gate_rejects_quarto_and_held_paths(
    changed: tuple[str, ...], held: tuple[str, ...]
) -> None:
    with pytest.raises(DispositionGateError, match="must not touch"):
        verify_disposition_gate(LEDGER, ADR_DIR, changed_paths=changed, held_paths=held)


def test_gate_writes_no_files(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.md"
    ledger.write_text(_ledger(_rows()), encoding="utf-8")
    (tmp_path / "adr").mkdir()
    adr = _adr_dir(tmp_path / "adr", "0002-stack.md")
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    verify_disposition_gate(ledger, adr)
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before


def test_cli_exits_zero_on_pass_and_one_on_failure(tmp_path: Path) -> None:
    assert main(["--ledger", str(LEDGER), "--adr-dir", str(ADR_DIR)]) == 0
    bad = tmp_path / "bad.md"
    bad.write_text(_ledger(_rows()[:11]), encoding="utf-8")
    assert main(["--ledger", str(bad), "--adr-dir", str(ADR_DIR)]) == 1
    assert main(["--ledger", str(LEDGER), "--changed-path", "_quarto.yml"]) == 1
