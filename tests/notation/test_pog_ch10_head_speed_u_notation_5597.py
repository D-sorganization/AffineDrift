"""Contract tests for the PoG Ch. 10 head-speed u_h guard (Refs #5597, pog-b F6)."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_ch10_head_speed_u_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED, EXPECTED_PINS, FIXTURE_MIN, OVER_MAX = 14, 2, 2, 10_001
HEAD_RULE = mod.HEAD_SPEED_U_RULE.rule_id
CH10_PARAMS = mod.ImpactInputs(0.200, 0.04593, 45.0, 0.8)
CH10_REPORTED = (29.8724, 65.8724, 202.5, 89.2360, 99.6491, 13.6148, 0.492094)


def _copy_tree(tmp_path: Path) -> Path:
    shutil.copy2(REPO_ROOT / "NOTATION.md", tmp_path / "NOTATION.md")
    for pin in mod.DEFERRED_SOURCES:
        dst = tmp_path / pin.path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / pin.path, dst)
    return tmp_path


def test_repo_passes_via_pinned_deferrals_with_web_print_parity() -> None:
    report = mod.audit_repo_slice(REPO_ROOT)
    assert report.passed and not report.findings
    assert len(mod.DEFERRED_SOURCES) == EXPECTED_PINS and len(report.deferred) == EXPECTED_DEFERRED
    assert {f.rule_id for f in report.deferred} == {mod.HEAD_SPEED_U_RULE.rule_id}
    web = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.QUARTO_DIR))
    book = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.CHAPTERS_DIR))
    assert web == book and len(web) == EXPECTED_DEFERRED // 2


def test_control_u_greek_macros_and_masked_blocks_stay_clean() -> None:
    clean_chapter = (
        "---\ntitle: $u_h=45$ m/s\n---\n"
        "````md\n```tex\nv_b=\\frac{(1+e)m_h}{m_h+m_b}u_h\n```\n$m_b u_b$\n````\n"
        "$M\\ddot q + h = B(q)u$, $u=u_0(x)+R(x)w$, $\\|u\\|_2 \\le u_{\\max}$, "
        "$u - u_{\\rm omit}$, $\\tau_h$, $\\mu_h$, $\\nu_b$, $v_h=45$ m/s.\n"
    )
    assert mod.audit_chapter_text("ch13_interdisciplinary.qmd", clean_chapter) == ()


def test_head_and_ball_speed_u_tokens_trigger_both_rules() -> None:
    colliding = (
        "Assume $u_h=45$ m/s and $m_hu_h=m_hv_h+m_bv_b$ and $m_b u_b = 0$.\n"
        "Also $u_{\\mathrm{head}}$ and $u_{\\rm ball}$.\n"
    )
    hits = mod.audit_chapter_text("ch13_interdisciplinary.qmd", colliding)
    assert {h.rule_id for h in hits} == set(mod.rule_ids()) and len(hits) == 4
    assert mod.audit_chapter_text("ch13_interdisciplinary.qmd", colliding.replace("u_", "v_")) == ()


@pytest.mark.parametrize(
    "form", ("$u_{h,0}=45$", "$u_{h,\\max}$", "$u_{\\rm h,0}$", "$u_{\\text{h},0}$")
)
def test_comma_subscript_head_forms_trigger_guard(form: str) -> None:
    hits = mod.audit_chapter_text("ch13_interdisciplinary.qmd", f"Speed {form} here.\n")
    assert [h.rule_id for h in hits] == [HEAD_RULE], form


@pytest.mark.parametrize(
    "line,expected",
    (
        ("$u_{b,0}$", [mod.BALL_SPEED_U_RULE.rule_id]),
        ("$u_{\\text{head}}$", [HEAD_RULE]),
        ("$u_{\\text{ball}}$", [mod.BALL_SPEED_U_RULE.rule_id]),
        ("$\\mathbf{u}_h$", [HEAD_RULE]),
        ("$\\mathbf{u}_{h}$", [HEAD_RULE]),
        ("$M\\mathbf{u}_{b,1}$", [mod.BALL_SPEED_U_RULE.rule_id]),
    ),
)
def test_text_wrapped_and_mathbf_head_ball_forms_trigger_guard(line: str, expected: list) -> None:
    hits = mod.audit_chapter_text("ch13_interdisciplinary.qmd", f"Term {line} here.\n")
    assert [h.rule_id for h in hits] == expected, line


def test_partial_rename_of_pinned_source_still_expires_and_flags(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8").replace("u_h", "u_{h,0}"), encoding="utf-8")
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed
    rule_ids = [f.rule_id for f in report.findings]
    assert "pog-deferral-expired" in rule_ids and HEAD_RULE in rule_ids


def test_editing_pinned_source_expires_pin_and_rename_clears_it(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8") + "\n% touched\n", encoding="utf-8")
    expired = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not expired.passed
    assert {"pog-deferral-expired", HEAD_RULE} <= {f.rule_id for f in expired.findings}
    p0.write_text(p0.read_text(encoding="utf-8").replace("u_h", "v_{h,0}"), encoding="utf-8")
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed and all(f.path != mod.DEFERRED_SOURCES[0].path for f in cleared.deferred)


def test_unpinned_chapter_u_h_is_hard_finding(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    ch13 = root / mod.QUARTO_DIR / "ch13_interdisciplinary.qmd"
    ch13.write_text("$m_h u_h = m_h v_h + m_b v_b$\n", encoding="utf-8")
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed and [f.rule_id for f in report.findings] == [HEAD_RULE]


def test_forged_report_refused_by_constructor_and_verifier() -> None:
    with pytest.raises(TypeError):
        mod.Ch10HeadSpeedReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smuggled = NotationFinding("ch13.qmd", 1, mod.HEAD_SPEED_U_RULE.rule_id, "$u_h$", "m")
    for args, pat in (
        (((), (smuggled,)), "undeclared"),
        (((smuggled, NotationFinding("a.qmd", 1, "r", "x", "m")), ()), "sorted"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.Ch10HeadSpeedReport(*args)
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.Ch10HeadSpeedReport((), ()), REPO_ROOT)
    genuine = mod.audit_repo_slice(REPO_ROOT)
    assert mod.verify_report_matches_repo(genuine, REPO_ROOT) == genuine


def test_ch10_collision_account_physics_and_dbc_guards() -> None:
    acct = mod.compute_head_ball_collision(CH10_PARAMS)
    energy_sum = acct.residual_head_energy_j + acct.ball_energy_j + acct.loss_energy_j
    assert math.isclose(energy_sum, acct.initial_energy_j, abs_tol=1e-11)
    mod.verify_head_ball_collision(CH10_PARAMS, CH10_REPORTED)
    with pytest.raises(NotationContractError, match="relative error"):
        mod.verify_head_ball_collision(CH10_PARAMS, (35.0, *CH10_REPORTED[1:]))
    with pytest.raises(NotationContractError, match="length 7"):
        mod.verify_head_ball_collision(CH10_PARAMS, CH10_REPORTED[:-1])
    for bad_args, pat in (
        ((True, 0.04593, 45.0, 0.8), "non-bool"),
        ((0.2, math.nan, 45.0, 0.8), "finite"),
        ((0.2, 0.04593, 0.0, 0.8), "range"),
        ((0.2, 0.04593, 45.0, 1.2), "cor"),
        ((0.2, 0.04593, 45.0, -0.1), "cor"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.ImpactInputs(*bad_args)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", (True, False, 0, -1, OVER_MAX, math.nan, math.inf, 1.5, "40"))
def test_bad_min_sources_refused(bad: object) -> None:
    with pytest.raises(NotationContractError, match="min_sources"):
        mod.audit_repo_slice(REPO_ROOT, min_sources=bad)


def test_bad_inputs_holds_cli_and_python_o_fail_closed(tmp_path: Path) -> None:
    for fn, args, pat in (
        (mod.audit_repo_slice, (str(REPO_ROOT),), "repo_root"),
        (mod.audit_chapter_text, (mod.HOLDS[0], "body\n"), "hold"),
        (mod.audit_chapter_text, ("ch13_interdisciplinary.qmd", b"bytes"), "str"),
        (mod.audit_chapter_text, ("ch13_interdisciplinary.qmd", "   "), "non-empty"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            fn(*args)  # type: ignore[operator]
    with pytest.raises(NotationContractError, match="NOTATION.md"):
        mod.verify_notation_md_contract(raw_text="no control or velocity rows\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / "ch13_interdisciplinary.qmd").write_text(
        "$m_hu_h = m_hv_h + m_bv_b$\n", encoding="utf-8"
    )
    cli_args = ["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]
    assert mod.main(cli_args) == mod.EXIT_DRIFT
    cmd = [sys.executable, "-O", "-m", "src.tools.pog_ch10_head_speed_u_notation", *cli_args]
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
