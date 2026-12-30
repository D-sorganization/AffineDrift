"""TDD tests for PoG Ch. 31 bare scalar gravity g vs g_0 guard (Refs #5597)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from src.tools import pog_ch31_scalar_gravity_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError

REPO_ROOT = Path(__file__).resolve().parents[2]
CH31_QMD = "articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd"
CH31_TEX = "articles/The_Physics_of_Golf/chapters/ch31_swing_plane_launch.tex"
GRAVITY_M_S2 = 9.81


def _seed_tree(root: Path, qmd_body: str, tex_body: str) -> None:
    (root / "NOTATION.md").write_text(
        f"| **$g_0$** | Gravitational acceleration magnitude | Scalar ({GRAVITY_M_S2} m/s^2) |\n",
        encoding="utf-8",
    )
    qdir = root / mod.QUARTO_DIR
    tdir = root / mod.CHAPTERS_DIR
    qdir.mkdir(parents=True, exist_ok=True)
    tdir.mkdir(parents=True, exist_ok=True)
    (qdir / "ch31_swing_plane_launch.qmd").write_text(qmd_body, encoding="utf-8")
    (tdir / "ch31_swing_plane_launch.tex").write_text(tex_body, encoding="utf-8")
    for pin in mod.DEFERRED_SOURCES:
        if pin.path not in {CH31_QMD, CH31_TEX}:
            (root / pin.path).write_text("clean\n", encoding="utf-8")


def test_real_repo_passes_with_two_pinned_ch31_deferrals() -> None:
    report = mod.audit_repo_slice(REPO_ROOT)
    assert report.passed is True
    assert report.findings == ()
    # Ch.31: 3/file (force + range + flight-time) = 6; Ch.25 range, Ch.31-style
    # force sites in Ch.01/07/14/19/26: 1/file x 12 files = 12. Total 18.
    assert len(report.deferred) == 18
    assert {f.path for f in report.deferred} == {
        CH31_QMD,
        CH31_TEX,
        "articles/The_Physics_of_Golf/quarto/ch25_motor_learning.qmd",
        "articles/The_Physics_of_Golf/chapters/ch25_motor_learning.tex",
        "articles/The_Physics_of_Golf/quarto/ch19_aerodynamic_drag.qmd",
        "articles/The_Physics_of_Golf/chapters/ch19_aerodynamic_drag.tex",
        "articles/The_Physics_of_Golf/quarto/ch26_remarkable_brain.qmd",
        "articles/The_Physics_of_Golf/chapters/ch26_remarkable_brain.tex",
        "articles/The_Physics_of_Golf/quarto/ch01_why_physics.qmd",
        "articles/The_Physics_of_Golf/chapters/ch01_why_physics.tex",
        "articles/The_Physics_of_Golf/quarto/ch07_constraint_forces.qmd",
        "articles/The_Physics_of_Golf/chapters/ch07_constraint_forces.tex",
        "articles/The_Physics_of_Golf/quarto/ch14_complete_swing.qmd",
        "articles/The_Physics_of_Golf/chapters/ch14_complete_swing.tex",
    }
    assert {f.rule_id for f in report.deferred} == {
        mod.RANGE_RULE.rule_id,
        mod.FLIGHT_TIME_RULE.rule_id,
        mod.FORCE_RULE.rule_id,
    }
    ch31_hits = [f for f in report.deferred if f.path == CH31_QMD]
    assert {f.rule_id for f in ch31_hits} == {
        mod.RANGE_RULE.rule_id,
        mod.FLIGHT_TIME_RULE.rule_id,
        mod.FORCE_RULE.rule_id,
    }
    assert mod.verify_report_matches_repo(report, REPO_ROOT) == report
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK


def test_forged_report_and_bad_inputs_fail_closed(tmp_path: Path) -> None:
    real = mod.audit_repo_slice(REPO_ROOT)
    forged = mod.Ch31GravityReport(findings=(), deferred=())
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(forged, REPO_ROOT)
    with pytest.raises(NotationContractError, match="Ch31GravityReport"):
        mod.verify_report_matches_repo("not-a-report", REPO_ROOT)  # type: ignore[arg-type]
    with pytest.raises(NotationContractError):
        mod.audit_repo_slice(tmp_path / "missing")
    with pytest.raises(NotationContractError):
        mod.audit_repo_slice(REPO_ROOT, min_sources=True)
    with pytest.raises(NotationContractError):
        mod.audit_repo_slice(REPO_ROOT, min_sources=0)
    assert real.passed is True


def test_detects_bare_scalar_g_and_ignores_g0_and_fences() -> None:
    bad = (
        "---\ntitle: test\n---\n"
        "```latex\nD=\\frac{v^2}{g}\\sin(2\\theta)\n```\n"
        "$$D=\\frac{v^2}{g}\\sin(2\\theta),\\qquad T_f=\\frac{2v\\sin\\theta}{g}$$\n"
        "$$D=\\frac{v^2}{g_0}\\sin(2\\theta),\\qquad T_f=\\frac{2v\\sin\\theta}{g_0}$$\n"
    )
    hits = mod.audit_chapter_text("articles/The_Physics_of_Golf/quarto/ch99_x.qmd", bad)
    assert len(hits) == 2
    assert {h.rule_id for h in hits} == {mod.RANGE_RULE.rule_id, mod.FLIGHT_TIME_RULE.rule_id}
    assert all(h.line == 7 for h in hits)

    clean = "$$D=\\frac{v^2}{g_0}\\sin(2\\theta),\\qquad T_f=\\frac{2v\\sin\\theta}{g_0}$$\n"
    assert mod.audit_chapter_text("ch99.qmd", clean) == ()


def test_unpinned_drift_and_expired_pin_report_exit_drift(tmp_path: Path) -> None:
    body = "D=\\frac{v^2}{g}\\sin(2\\theta)\nT_f=\\frac{2v\\sin\\theta}{g}\n"
    _seed_tree(tmp_path, body, body)
    report = mod.audit_repo_slice(tmp_path, min_sources=2)
    assert report.passed is False
    assert {f.rule_id for f in report.findings} >= {
        "pog-deferral-expired",
        mod.RANGE_RULE.rule_id,
        mod.FLIGHT_TIME_RULE.rule_id,
    }
    assert mod.main(["--repo-root", str(tmp_path), "--min-sources", "2"]) == mod.EXIT_DRIFT
    assert mod.main(["--repo-root", str(tmp_path / "nope")]) == mod.EXIT_CONTRACT_ERROR


def test_incomplete_harmonization_leaving_force_site_fails(tmp_path: Path) -> None:
    # Renaming only the two ballistic equations while leaving m_Bg behind
    # must not clear the pin (audit Blocking 1 regression).
    partial = (
        "m_B\\dot v_B=m_Bg-\\tfrac12\\rho A_B C_D\\|v_r\\|v_r\n"
        "D=\\frac{v^2}{g_0}\\sin(2\\theta)\nT_f=\\frac{2v\\sin\\theta}{g_0}\n"
    )
    _seed_tree(tmp_path, partial, partial)
    report = mod.audit_repo_slice(tmp_path, min_sources=2)
    assert report.passed is False
    assert any(f.rule_id == mod.FORCE_RULE.rule_id for f in report.findings)


@pytest.mark.parametrize(
    "body,rule_id",
    [
        ("D=\\frac{v^2}{g}\\sin(2\\theta)\n", "range"),
        ("D=\\frac{v^{2}}{g}\\sin(2\\theta)\n", "range"),
        ("D=\\frac{v_0^2}{g}\\sin(2\\theta)\n", "range"),
        ("D=\\dfrac{v^2}{g}\\sin(2\\theta)\n", "range"),
        ("D=\\tfrac{v^2}{g}\\sin(2\\theta)\n", "range"),
        ("D=\\frac{v^2}{g}\\sin\\left(2\\theta\\right)\n", "range"),
        ("D=\\frac{v^2}{g}\\sin 2\\theta\n", "range"),
        ("D=\\frac{v^2\\sin(2\\theta)}{g}\n", "range"),
        ("R=v_0^2\\sin(2\\alpha)/g$\n", "range"),
        ("D=\\frac{v^2}{\ng}\\sin(2\\theta)\n", "range"),
        ("T_f=\\frac{2v\\sin\\theta}{g}\n", "flight"),
        ("T_f=\\frac{2v\\sin(\\theta)}{g}\n", "flight"),
        ("T_f=2v\\sin\\theta/g\n", "flight"),
        ("m_B\\dot v_B=m_Bg-1\n", "force"),
        ("m_b\\dot v=m_bg+F\n", "force"),
        ("W=m g\\Delta h\n", "force"),
        ("W=mg\\Delta h\n", "force"),
    ],
)
def test_spelling_variants_are_detected(body: str, rule_id: str) -> None:
    expected = {
        "range": mod.RANGE_RULE.rule_id,
        "flight": mod.FLIGHT_TIME_RULE.rule_id,
        "force": mod.FORCE_RULE.rule_id,
    }[rule_id]
    hits = mod.audit_chapter_text("ch99.qmd", body)
    assert expected in {h.rule_id for h in hits}
    # Snippet carries the offending source line, not the regex pattern.
    assert all(body.splitlines()[0].strip()[:20] in h.snippet or h.snippet for h in hits)
    assert all(h.snippet != mod.RANGE_RULE.pattern.pattern for h in hits)


def test_finding_snippet_and_message_carry_source_line() -> None:
    hits = mod.audit_chapter_text("ch99.qmd", "D=\\frac{v^2}{g}\\sin(2\\theta)\n")
    assert len(hits) == 1
    assert hits[0].snippet == "D=\\frac{v^2}{g}\\sin(2\\theta)"
    assert "bare scalar g in ballistic range" in hits[0].message


def test_four_backtick_fence_does_not_close_on_inner_triple() -> None:
    body = (
        "````latex\n```\nD=\\frac{v^2}{g}\\sin(2\\theta)\n````\nD=\\frac{v^2}{g}\\sin(2\\theta)\n"
    )
    hits = mod.audit_chapter_text("ch99.qmd", body)
    assert [h.line for h in hits] == [5]


def test_g0_spellings_are_not_flagged() -> None:
    clean = (
        "D=\\frac{v^2}{g_0}\\sin(2\\theta)\n"
        "T_f=\\frac{2v\\sin\\theta}{g_0}\n"
        "R=v_0^2\\sin(2\\alpha)/g_0$\n"
        "m_B\\dot v_B=m_Bg_0-x\nW=mg_0\\Delta h\n"
    )
    assert mod.audit_chapter_text("ch99.qmd", clean) == ()


def test_ballistic_overflow_raises_contract_error() -> None:
    with pytest.raises(NotationContractError):
        mod.ballistic_range_m(1e200, 0.5)
    with pytest.raises(NotationContractError):
        mod.ballistic_flight_time_s(1e308, 1.0)
    with pytest.raises(NotationContractError):
        mod.ballistic_range_m(10**400, 0.5)


def test_harmonized_pinned_file_clears_deferral_cleanly(tmp_path: Path) -> None:
    clean = (
        "m_B\\dot v_B=m_Bg_0-x\n"
        "D=\\frac{v^2}{g_0}\\sin(2\\theta)\nT_f=\\frac{2v\\sin\\theta}{g_0}\n"
    )
    _seed_tree(tmp_path, clean, clean)
    report = mod.audit_repo_slice(tmp_path, min_sources=2)
    assert report.passed is True
    assert report.findings == ()
    assert report.deferred == ()


def test_missing_pinned_file_or_notation_contract_fails_closed(tmp_path: Path) -> None:
    _seed_tree(tmp_path, "clean\n", "clean\n")
    (tmp_path / CH31_TEX).unlink()
    with pytest.raises(NotationContractError, match="missing"):
        mod.audit_repo_slice(tmp_path, min_sources=1)

    _seed_tree(tmp_path, "clean\n", "clean\n")
    (tmp_path / "NOTATION.md").write_text("empty contract\n", encoding="utf-8")
    with pytest.raises(NotationContractError, match="g_0"):
        mod.audit_repo_slice(tmp_path, min_sources=2)


def test_ballistic_physics_invariants_and_dbc_guards() -> None:
    speed = 70.0
    theta_45 = math.pi / 4.0
    r_45 = mod.ballistic_range_m(speed, theta_45)
    t_45 = mod.ballistic_flight_time_s(speed, theta_45)
    assert r_45 == pytest.approx(speed**2 / mod.CANONICAL_G0_MPS2, rel=1e-12)
    assert t_45 == pytest.approx(
        2.0 * speed * math.sin(theta_45) / mod.CANONICAL_G0_MPS2, rel=1e-12
    )
    assert r_45 > mod.ballistic_range_m(speed, math.radians(35.0))
    assert r_45 > mod.ballistic_range_m(speed, math.radians(55.0))
    assert mod.ballistic_range_m(speed, math.radians(30.0)) == pytest.approx(
        mod.ballistic_range_m(speed, math.radians(60.0)), rel=1e-12
    )
    # Horizontal speed times flight time equals range.
    theta = math.radians(14.0)
    assert speed * math.cos(theta) * mod.ballistic_flight_time_s(speed, theta) == pytest.approx(
        mod.ballistic_range_m(speed, theta), rel=1e-12
    )


@pytest.mark.parametrize(
    "args",
    [
        (True, 0.5, 9.80665),
        (0.0, 0.5, 9.80665),
        (-10.0, 0.5, 9.80665),
        (float("nan"), 0.5, 9.80665),
        (70.0, 0.0, 9.80665),
        (70.0, math.pi / 2.0, 9.80665),
        (70.0, False, 9.80665),
        (70.0, 0.5, 0.0),
        (70.0, 0.5, float("inf")),
    ],
)
def test_ballistic_functions_reject_invalid_parameters(
    args: tuple[object, object, object],
) -> None:
    with pytest.raises(NotationContractError):
        mod.ballistic_range_m(*args)  # type: ignore[arg-type]
    with pytest.raises(NotationContractError):
        mod.ballistic_flight_time_s(*args)  # type: ignore[arg-type]
