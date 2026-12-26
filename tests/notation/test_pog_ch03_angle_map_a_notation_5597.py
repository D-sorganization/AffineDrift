"""Contract tests for the PoG Ch. 3 angle-map A guard (Refs #5597, pog-a F8)."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_ch03_angle_map_a_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED, EXPECTED_PINS, FIXTURE_MIN, OVER_MAX = 6, 2, 2, 10_001
DEF_RULE, FORCE_RULE, MASS_RULE = mod.rule_ids()
CH03_M = (0.420029758, 0.199733629, 0.13)
CH03_STATE = mod.TwoLinkTransformInputs(CH03_M, (10.0, 9.0), (5.0, 0.0))
CH03_REPORTED = (44.242514485, 50.0, 0.113156508)
SAMPLE_CH = "ch05_affine_structure.qmd"


def _copy_tree(tmp_path: Path) -> Path:
    shutil.copy2(REPO_ROOT / "NOTATION.md", tmp_path / "NOTATION.md")
    for pin in mod.DEFERRED_SOURCES:
        dst = tmp_path / pin.path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / pin.path, dst)
    return tmp_path


def test_repo_passes_via_pinned_deferrals_with_web_print_parity() -> None:
    rep = mod.audit_repo_slice(REPO_ROOT)
    assert rep.passed and not rep.findings and len(mod.DEFERRED_SOURCES) == EXPECTED_PINS
    assert len(rep.deferred) == EXPECTED_DEFERRED
    assert {f.rule_id for f in rep.deferred} == set(mod.rule_ids())
    web = sorted(f.rule_id for f in rep.deferred if f.path.startswith(mod.QUARTO_DIR))
    book = sorted(f.rule_id for f in rep.deferred if f.path.startswith(mod.CHAPTERS_DIR))
    assert web == book and len(web) == EXPECTED_DEFERRED // 2


def test_clean_state_jacobian_renamed_map_and_three_rules() -> None:
    clean = (
        "---\ntitle: $\\bm\\alpha=\\bm A\\bm q$\n---\n"
        "````md\n```tex\n\\bm M_\\alpha=\\bm A^{-T}\\bm M_q\\bm A^{-1}\n```\n````\n"
        "$\\delta\\dot x=A(t)\\delta x+B(t)\\delta u$. Here $A=f_x$, $B=f_u$.\n"
        "$\\bm\\alpha=\\bm T_q\\bm q$, $\\bm Q_\\alpha=\\bm T_q^{-T}\\bm\\tau$, "
        "$\\bm M_\\alpha=\\bm T_q^{-T}\\bm M_q\\bm T_q^{-1}$.\n"
    )
    assert mod.audit_chapter_text(SAMPLE_CH, clean) == ()
    colliding = (
        "Writing $\\bm\\alpha=\\bm A\\bm q$ with $\\bm A=\\begin{bmatrix}1&0\\\\1&1\\end{bmatrix}$\n"
        "\\bm Q_\\alpha=\\bm A^{-T}\\bm\\tau\n\\bm M_\\alpha=\\bm A^{-T}\\bm M_q\\bm A^{-1}.\n"
    )
    assert [h.rule_id for h in mod.audit_chapter_text(SAMPLE_CH, colliding)] == list(mod.rule_ids())
    assert mod.audit_chapter_text(SAMPLE_CH, colliding.replace(r"\bm A", r"\bm T_q")) == ()


@pytest.mark.parametrize(
    "line,expected",
    (
        (r"$\boldsymbol{\alpha}=\mathbf{A}_{q,0}\boldsymbol{q}$", [DEF_RULE]),
        (r"$A_{\mathrm{map}}=\begin{pmatrix}1&0\\1&1\end{pmatrix}$", [DEF_RULE]),
        (r"$Q_\alpha = A_{\rm map}^{-\mathsf{T}} \bm\tau$", [FORCE_RULE]),
        (r"$\mathbf{A}_q^{-\top}\boldsymbol{\tau}$", [FORCE_RULE]),
        (r"$M_\alpha = A_{\text{map}}^{-\mathsf{T}} M_q A_{\text{map}}^{-1}$", [MASS_RULE]),
        (r"$A_{q,0}^{-T} M A_{q,0}^{-1}$", [MASS_RULE]),
    ),
)
def test_subscript_bold_and_transpose_variants(line: str, expected: list[str]) -> None:
    assert [h.rule_id for h in mod.audit_chapter_text(SAMPLE_CH, f"{line}\n")] == expected


def test_pinned_and_unpinned_deferral_lifecycle(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    orig, need = p0.read_text(encoding="utf-8"), {"pog-deferral-expired", *mod.rule_ids()}
    for mutated in (orig.replace(r"\bm A", r"\bm A_q"), orig + "\n% touched\n"):
        p0.write_text(mutated, encoding="utf-8")
        res = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
        assert not res.passed and need <= {f.rule_id for f in res.findings}
    p0.write_text(orig.replace(r"\bm A", r"\bm T_q"), encoding="utf-8")
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed and all(f.path != mod.DEFERRED_SOURCES[0].path for f in cleared.deferred)
    (root / mod.QUARTO_DIR / SAMPLE_CH).write_text("$\\bm\\alpha=\\bm A\\bm q$\n", encoding="utf-8")
    unpinned = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not unpinned.passed and [f.rule_id for f in unpinned.findings] == [DEF_RULE]


def test_forged_report_and_physics_dbc_guards() -> None:
    with pytest.raises(TypeError):
        mod.Ch03AngleMapReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smug = NotationFinding("ch05.qmd", 1, DEF_RULE, r"$\bm\alpha=\bm A\bm q$", "m")
    for args, pat in (
        (((), (smug,)), "undeclared"),
        (((smug, NotationFinding("a.qmd", 1, "r", "x", "m")), ()), "sorted"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.Ch03AngleMapReport(*args)
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.Ch03AngleMapReport((), ()), REPO_ROOT)
    assert mod.verify_report_matches_repo(mod.audit_repo_slice(REPO_ROOT), REPO_ROOT).passed
    acct = mod.verify_coordinate_transform(CH03_STATE, CH03_REPORTED)
    assert math.isclose(acct.alpha_dot[1], 19.0, abs_tol=1e-12)
    dual = mod.compute_coordinate_transform(
        mod.TwoLinkTransformInputs(CH03_M, (10.0, 9.0), (5.0, 2.0))
    )
    assert dual.q_alpha == (3.0, 2.0) and math.isclose(dual.power_w, 68.0, abs_tol=1e-12)
    for rep_bad, pat in (
        ((40.0, 50.0, 0.113156508), "relative error"),
        (CH03_REPORTED[:-1], "length 3"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.verify_coordinate_transform(CH03_STATE, rep_bad)
    for bad_m, pat in (
        ((True, 0.1, 0.2), "non-bool"),
        ((0.4, math.nan, 0.2), "finite"),
        ((0.0, 0.0, 0.2), "range"),
        ((0.2, 0.3, 0.2), "SPD"),
        ((0.4, 0.1), "3-tuple"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.TwoLinkTransformInputs(bad_m, (1.0, 1.0), (1.0, 0.0))  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", (True, False, 0, -1, OVER_MAX, math.nan, math.inf, 1.5, "40"))
def test_bad_min_sources_refused(bad: object) -> None:
    with pytest.raises(NotationContractError, match="min_sources"):
        mod.audit_repo_slice(REPO_ROOT, min_sources=bad)


def test_bad_inputs_holds_cli_and_python_o_fail_closed(tmp_path: Path) -> None:
    for fn, args, pat in (
        (mod.audit_repo_slice, (str(REPO_ROOT),), "repo_root"),
        (mod.audit_chapter_text, (mod.HOLDS[0], "body\n"), "hold"),
        (mod.audit_chapter_text, (SAMPLE_CH, b"bytes"), "str"),
        (mod.audit_chapter_text, (SAMPLE_CH, "   "), "non-empty"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            fn(*args)  # type: ignore[operator]
    with pytest.raises(NotationContractError, match="NOTATION.md"):
        mod.verify_notation_md_contract(raw_text="no multibody rows\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / SAMPLE_CH).write_text("$\\bm\\alpha=\\bm A\\bm q$\n", encoding="utf-8")
    cli_args = ["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]
    cmd = [sys.executable, "-O", "-m", "src.tools.pog_ch03_angle_map_a_notation", *cli_args]
    assert mod.main(cli_args) == mod.EXIT_DRIFT
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
