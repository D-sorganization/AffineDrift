"""Contract tests for the PoG Ch. 14 eta collision guard (Refs #5597, pog-b F6)."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_ch14_eta_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED, EXPECTED_PINS, FIXTURE_MIN, OVER_MAX = 26, 2, 2, 10_001
CH14_CLUB_KG, CH14_BALL_KG, CH14_COR = 0.200, 0.04593, 0.83
CH14_REPORTED_FRACTIONS = (0.50863, 0.43326, 0.05810)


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
    assert {f.rule_id for f in report.deferred} == set(mod.rule_ids())
    web = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.QUARTO_DIR))
    book = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.CHAPTERS_DIR))
    assert web == book


def test_single_role_chapters_and_masked_blocks_stay_clean() -> None:
    modal_only = (
        "---\ntitle: $\\eta_b + \\eta_c + \\eta_D = 1$\n---\n"
        "````md\n```tex\n\\eta_b=\\frac{mM(1+e)^2}{(M+m)^2}\n```\n\\eta_D=0.05\n````\n"
        "$p_h=p_g+R_g r_h(\\eta)$, $P_e=-k_s\\eta\\dot\\eta$\n"
    )
    fraction_only = "$\\eta_b=\\frac{mM(1+e)^2}{(M+m)^2}$, $\\eta_b+\\eta_c+\\eta_D=1$\n"
    assert mod.audit_chapter_text("ch11_flexible_shaft.qmd", modal_only) == ()
    assert mod.audit_chapter_text("ch13_interdisciplinary.qmd", fraction_only) == ()


def test_combined_modal_and_energy_fraction_eta_triggers_both_rules() -> None:
    colliding = "$p_h=p_g+R_g r_h(\\eta)$\n$P_e=-k_s\\eta\\dot\\eta$\n$\\eta_b+\\eta_c+\\eta_D=1$\n"
    hits = mod.audit_chapter_text("ch12_fascia.qmd", colliding)
    assert {h.rule_id for h in hits} == set(mod.rule_ids()) and len(hits) == 3
    clean = colliding.replace(r"\eta_b", "f_b").replace(r"\eta_c", "f_c").replace(r"\eta_D", "f_D")
    assert mod.audit_chapter_text("ch12_fascia.qmd", clean) == ()


def test_editing_pinned_source_expires_pin_and_rename_clears_it(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8") + "\n% touched\n", encoding="utf-8")
    expired = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not expired.passed
    assert {"pog-deferral-expired", *mod.rule_ids()} <= {f.rule_id for f in expired.findings}
    txt = p0.read_text(encoding="utf-8")
    for old, new in ((r"\eta_b", "f_b"), (r"\eta_c", "f_c"), (r"\eta_D", "f_D")):
        txt = txt.replace(old, new)
    p0.write_text(txt, encoding="utf-8")
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed and all(f.path != mod.DEFERRED_SOURCES[0].path for f in cleared.deferred)


def test_unpinned_chapter_collision_is_hard_finding(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    ch12 = root / mod.QUARTO_DIR / "ch12_fascia.qmd"
    ch12.write_text("$\\eta=A\\cos(\\omega_s t)$\n$\\eta_b+\\eta_c+\\eta_D=1$\n", encoding="utf-8")
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed and {f.rule_id for f in report.findings} == set(mod.rule_ids())


def test_forged_report_refused_by_constructor_and_verifier() -> None:
    with pytest.raises(TypeError):
        mod.Ch14EtaReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smuggled = NotationFinding("ch12.qmd", 1, "pog-eta-energy-fraction-collision", "$\\eta_b$", "m")
    for args, pat in (
        (((), (smuggled,)), "undeclared"),
        (((smuggled, NotationFinding("a.qmd", 1, "r", "x", "m")), ()), "sorted"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.Ch14EtaReport(*args)
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.Ch14EtaReport((), ()), REPO_ROOT)
    genuine = mod.audit_repo_slice(REPO_ROOT)
    assert mod.verify_report_matches_repo(genuine, REPO_ROOT) == genuine


def test_collision_energy_fractions_and_modal_power_physics() -> None:
    eta_b, eta_c, eta_d = mod.compute_collision_energy_fractions(
        CH14_CLUB_KG, CH14_BALL_KG, CH14_COR
    )
    assert math.isclose(eta_b + eta_c + eta_d, 1.0, abs_tol=1e-12)
    mod.verify_collision_energy_fractions(
        CH14_CLUB_KG, CH14_BALL_KG, CH14_COR, CH14_REPORTED_FRACTIONS
    )
    with pytest.raises(NotationContractError, match="relative error"):
        mod.verify_collision_energy_fractions(
            CH14_CLUB_KG, CH14_BALL_KG, CH14_COR, (0.55, 0.40, 0.05)
        )
    assert math.isclose(mod.compute_modal_elastic_power(400.0, 0.05, -2.0), 40.0, rel_tol=1e-12)
    for bad_args, pat in (
        ((True, 0.04593, 0.83), "non-bool real"),
        ((0.2, math.nan, 0.83), "finite"),
        ((0.2, 0.04593, 1.2), "cor"),
        ((0.2, 0.04593, -0.1), "cor"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.compute_collision_energy_fractions(*bad_args)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", (True, False, 0, -1, OVER_MAX, math.nan, math.inf, 1.5, "40"))
def test_bad_min_sources_refused(bad: object) -> None:
    with pytest.raises(NotationContractError, match="min_sources"):
        mod.audit_repo_slice(REPO_ROOT, min_sources=bad)


def test_bad_inputs_holds_cli_and_python_o_fail_closed(tmp_path: Path) -> None:
    for fn, args, pat in (
        (mod.audit_repo_slice, (str(REPO_ROOT),), "repo_root"),
        (mod.audit_chapter_text, (mod.HOLDS[0], "body\n"), "hold"),
        (mod.audit_chapter_text, ("ch12_fascia.qmd", b"bytes"), "str"),
        (mod.audit_chapter_text, ("ch12_fascia.qmd", "   "), "non-empty"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            fn(*args)  # type: ignore[operator]
    with pytest.raises(NotationContractError, match="NOTATION.md"):
        mod.verify_notation_md_contract(raw_text="no eta row\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / "ch12_fascia.qmd").write_text(
        "$P_e=-k_s\\eta\\dot\\eta$\n$\\eta_b+\\eta_c+\\eta_D=1$\n", encoding="utf-8"
    )
    cli_args = ["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]
    assert mod.main(cli_args) == mod.EXIT_DRIFT
    cmd = [sys.executable, "-O", "-m", "src.tools.pog_ch14_eta_notation", *cli_args]
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
