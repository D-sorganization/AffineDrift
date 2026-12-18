"""Failing-first zero-mock TDD suite for Epic #5248 closure & #5253 Math-SSR gate."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

from scripts.audits.epic_5248_closure_audit import (
    ClosureAuditContractError,
    MathSsrThresholdMismatchError,
    QuartoOrHoldMutationError,
    audit_epic_5248_closure,
    evaluate_math_ssr_baseline,
)
from scripts.audits.epic_5248_closure_audit import main as cli_main

CLOSED_8 = {k: "closed" for k in (5249, 5250, 5251, 5252, 5254, 5255, 5256, 5093)}


def _ledger_md(idea6_disp: str = "DEFERRED", idea11_disp: str = "NO-GO", count: int = 12) -> str:
    hdr = "| idea_id | title | finding | evidence_pr | disposition | rationale |\n|---|---|---|---|---|---|\n"
    rows = []
    for i in range(1, count + 1):
        if i == 6:
            rows.append(f"| 6 | Math SSR | TBT <200ms (#5486) | #5486 | {idea6_disp} | Low cost |")
        elif i == 11:
            rows.append(
                f"| 11 | Wasm | Violates ADR 0002 OJS/Pyodide parity | ADR-0002 | {idea11_disp} | ADR 0002 OJS/Pyodide parity |"
            )
        else:
            disp = "GO" if i <= 8 else "DEFERRED"
            rows.append(
                f"| {i} | Idea {i} | Measured {i} | #{5248 + (i % 7) + 1} | {disp} | Evidence |"
            )
    return "# 5248 Disposition Ledger\n\n" + hdr + "\n".join(rows) + "\n"


def _seed(
    tmp_path: Path,
    *,
    i6: str = "DEFERRED",
    c5253: str = "open",
    tbt: float = 95.0,
    kb: float = 110.0,
    inf: float = 1.22,
) -> tuple[Path, Path, Path]:
    (tmp_path / "docs" / "audits").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "adr").mkdir(parents=True, exist_ok=True)
    (tmp_path / "_quarto.yml").write_text("project:\n  type: website\n", encoding="utf-8")
    (tmp_path / "docs" / "audits" / "5248-owner-disposition-ledger.md").write_text(
        _ledger_md(idea6_disp=i6), encoding="utf-8"
    )
    (tmp_path / "docs" / "adr" / "0002-ojs-pyodide-parity.md").write_text(
        "# ADR 0002\nOJS and Pyodide parity.\n", encoding="utf-8"
    )
    r1 = dict(
        route="/pages/notation.html",
        equation_count=48,
        mathjax_transfer_kb=kb,
        mathjax_TBT_ms=tbt,
        ssr_html_inflation_ratio=inf,
    )
    r2 = dict(
        route="/index.html",
        equation_count=4,
        mathjax_transfer_kb=42.0,
        mathjax_TBT_ms=18.0,
        ssr_html_inflation_ratio=1.03,
    )
    ssr = tmp_path / "docs" / "audits" / "5253-math-cost-baseline.json"
    ssr.write_text(
        json.dumps(
            dict(
                schema_version="affinedrift/math-cost-baseline/v1",
                issue=5253,
                baseline_pr=5486,
                routes=[r1, r2],
            )
        ),
        encoding="utf-8",
    )
    kids = tmp_path / "docs" / "audits" / "5248-children-status.json"
    kids.write_text(
        json.dumps(
            dict(epic=5248, children={str(k): v for k, v in {**CLOSED_8, 5253: c5253}.items()})
        ),
        encoding="utf-8",
    )
    return tmp_path, ssr, kids


def test_open_5253_blocks_epic_closure_while_ledger_and_defer_threshold_pass(
    tmp_path: Path,
) -> None:
    repo, ssr, kids = _seed(tmp_path, i6="DEFERRED", c5253="open", tbt=95.0, kb=110.0)
    rep = audit_epic_5248_closure(repo, math_baseline_path=ssr, children_status_path=kids)
    assert rep.ledger_complete is True
    assert rep.canonical_counts == {"implement": 7, "defer": 4, "reject": 1}
    assert abs(sum(rep.canonical_ratios.values()) - 1.0) <= 1e-12
    assert rep.math_ssr_verdict.recommended_disposition == "defer"
    assert rep.epic_closure_ready is False
    assert rep.closure_blockers == ("open_child:#5253",)


def test_closed_5253_and_high_tbt_implement_alignment_unlocks_closure(tmp_path: Path) -> None:
    repo, ssr, kids = _seed(
        tmp_path / "ready", i6="implement", c5253="closed", tbt=245.0, kb=180.0, inf=1.18
    )
    rep = audit_epic_5248_closure(repo, math_baseline_path=ssr, children_status_path=kids)
    assert rep.math_ssr_verdict.recommended_disposition == "implement"
    assert abs(rep.math_ssr_verdict.max_mathjax_tbt_ms - 245.0) <= 1e-12
    assert rep.epic_closure_ready is True
    assert rep.closure_blockers == ()


def test_idea6_disposition_contradicting_5486_threshold_fails_closed(tmp_path: Path) -> None:
    repo, ssr, kids = _seed(tmp_path, i6="GO", c5253="closed", tbt=80.0, kb=90.0)
    with pytest.raises(MathSsrThresholdMismatchError, match="Idea #6|defer"):
        audit_epic_5248_closure(repo, math_baseline_path=ssr, children_status_path=kids)


def test_missing_idea_or_unrecorded_pending_outcome_fails_closed(tmp_path: Path) -> None:
    repo, ssr, kids = _seed(tmp_path)
    (repo / "docs" / "audits" / "5248-owner-disposition-ledger.md").write_text(
        _ledger_md(idea6_disp="PENDING"), encoding="utf-8"
    )
    with pytest.raises(ClosureAuditContractError):
        audit_epic_5248_closure(repo, math_baseline_path=ssr, children_status_path=kids)


def test_quarto_yml_and_alpha_war_mutations_fail_closed(tmp_path: Path) -> None:
    repo, ssr, kids = _seed(tmp_path)
    for forbidden in ("_quarto.yml", "research/alpha-war/draft.qmd", "articles/test.qmd"):
        with pytest.raises(QuartoOrHoldMutationError):
            audit_epic_5248_closure(
                repo, math_baseline_path=ssr, children_status_path=kids, changed_paths=[forbidden]
            )


@pytest.mark.parametrize("bad_val", [True, False, -0.1, math.nan, math.inf])
def test_dbc_rejects_nonfinite_bool_and_ast_has_zero_assert_or_print(
    tmp_path: Path, bad_val: object
) -> None:
    rt = dict(
        route="/a.html",
        equation_count=1,
        mathjax_transfer_kb=bad_val,
        mathjax_TBT_ms=10.0,
        ssr_html_inflation_ratio=1.1,
    )
    with pytest.raises(ClosureAuditContractError):
        evaluate_math_ssr_baseline(
            dict(
                schema_version="affinedrift/math-cost-baseline/v1",
                issue=5253,
                baseline_pr=5486,
                routes=[rt],
            )
        )
    mod = Path(__file__).resolve().parents[2] / "scripts" / "audits" / "epic_5248_closure_audit.py"
    tree = ast.parse(mod.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )


def test_cli_require_closure_ready_gate_and_zero_writes(tmp_path: Path) -> None:
    repo, ssr, kids = _seed(tmp_path, c5253="open")
    before = sorted(p.relative_to(repo) for p in repo.rglob("*"))
    args = ["--repo-root", str(repo), "--math-baseline", str(ssr), "--children-status", str(kids)]
    assert cli_main(args) == 0
    assert cli_main([*args, "--require-closure-ready"]) == 1
    assert sorted(p.relative_to(repo) for p in repo.rglob("*")) == before
