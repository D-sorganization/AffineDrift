"""Contract tests for the PoG gravity-moment h_i guard (Refs #5597, pog-a F8)."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_gravity_moment_h_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED, EXPECTED_PINS, FIXTURE_MIN, OVER_MAX = 12, 4, 4, 10_001
CH08_MASSES_KG, CH08_COM_M = (2.0, 0.5, 0.2), (0.2, 0.15, 0.25)
CH08_LENGTHS_M, CH08_MOMENTS_KG_M = (0.4, 0.3, 0.5), (0.68, 0.135, 0.05)
RULE_SAMPLES: tuple[tuple[str, str, str], ...] = (
    (
        "pog-gravity-moment-h-definition",
        r"$h_1=m_1r_1+m_2l_1$, $\bm{h}_{2}=m_2\ell_{c,2}+m_3L_2$",
        r"$\mu_{g,1}=m_1r_1+m_2l_1$",
    ),
    (
        "pog-gravity-moment-h-potential-cos",
        r"$V=-g_0[h_1\cos q_1+h_{2}\cos(q_1+q_2)]$",
        r"$V=-g_0[\mu_{g,1}\cos q_1]$",
    ),
    (
        "pog-gravity-moment-h-torque-sin",
        r"$h_1\sin\theta_1+\mathbf{h}_{2}\sin\theta_2$",
        r"$\mu_{g,1}\sin\theta_1$",
    ),
)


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


@pytest.mark.parametrize(("rule_id", "bad", "clean"), RULE_SAMPLES)
def test_every_rule_fires_and_clears_when_renamed(rule_id: str, bad: str, clean: str) -> None:
    assert rule_id in {h.rule_id for h in mod.audit_chapter_text("ch12_fascia.qmd", bad + "\n")}
    assert mod.audit_chapter_text("ch12_fascia.qmd", clean + "\n") == ()


def test_canonical_bias_heights_and_masked_blocks_stay_clean() -> None:
    text = (
        "---\ntitle: $h_1=m_1r_1+m_2l_1$\n---\n"
        "````md\n```tex\nh_1\\sin\\theta_1\n```\nh_1\\cos q_1\n````\n"
        "$f(x)=[-K_{11}h_1-K_{12}h_2]$\n$h_1=-r_1\\cos\\theta_1$, $V=m_1 g_0 h_1+m_2 g_0 h_2$\n"
        "$M a + h_v + h_g = u$\n"
    )
    assert mod.audit_chapter_text("ch12_fascia.qmd", text) == ()


def test_editing_pinned_source_expires_pin_and_rename_clears_it(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8") + "\n% touched\n", encoding="utf-8")
    expired = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not expired.passed
    assert {"pog-deferral-expired", "pog-gravity-moment-h-definition"} <= {
        f.rule_id for f in expired.findings
    }
    txt = p0.read_text(encoding="utf-8").replace(
        "$h_1=m_1r_1+m_2l_1$, and $h_2=m_2r_2$", r"$\mu_{g,1}=m_1r_1+m_2l_1$"
    )
    txt = txt.replace(r"h_1\cos q_1+h_2\cos(q_1+q_2)", r"\mu_{g,1}\cos q_1+\mu_{g,2}\cos(q_1+q_2)")
    p0.write_text(txt, encoding="utf-8")
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed and all(f.path != mod.DEFERRED_SOURCES[0].path for f in cleared.deferred)


def test_unpinned_chapter_drift_is_hard_finding(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    ch12 = root / mod.QUARTO_DIR / "ch12_fascia.qmd"
    ch12.write_text("$h_1=m_1r_1+m_2L_1$ and $h_1\\sin\\theta_1$\n", encoding="utf-8")
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed
    want = {"pog-gravity-moment-h-definition", "pog-gravity-moment-h-torque-sin"}
    assert {f.rule_id for f in report.findings} == want


def test_forged_report_refused_by_constructor_and_verifier() -> None:
    with pytest.raises(TypeError):
        mod.GravityMomentHReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smuggled = NotationFinding("ch12.qmd", 1, "pog-gravity-moment-h-definition", "$h_1$", "msg")
    for args, pat in (
        (((), (smuggled,)), "undeclared"),
        (((smuggled, NotationFinding("a.qmd", 1, "r", "x", "m")), ()), "sorted"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.GravityMomentHReport(*args)
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.GravityMomentHReport((), ()), REPO_ROOT)
    genuine = mod.audit_repo_slice(REPO_ROOT)
    assert mod.verify_report_matches_repo(genuine, REPO_ROOT) == genuine


def test_gravity_moment_physics_and_relative_tolerance() -> None:
    got = mod.compute_chain_gravity_moments(CH08_MASSES_KG, CH08_COM_M, CH08_LENGTHS_M)
    assert all(
        math.isclose(a, b, rel_tol=1e-12) for a, b in zip(got, CH08_MOMENTS_KG_M, strict=True)
    )
    mod.verify_gravity_moments(CH08_MASSES_KG, CH08_COM_M, CH08_LENGTHS_M, CH08_MOMENTS_KG_M)
    with pytest.raises(NotationContractError, match="relative error"):
        mod.verify_gravity_moments(CH08_MASSES_KG, CH08_COM_M, CH08_LENGTHS_M, (0.69, 0.135, 0.05))
    for bad_args, pat in (
        (((True,), (0.2,), (0.4,)), "non-bool real"),
        (((math.nan,), (0.2,), (0.4,)), "finite"),
        (((1.0,), (0.5,), (0.4,)), "exceeds"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.compute_chain_gravity_moments(*bad_args)  # type: ignore[arg-type]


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
        mod.verify_notation_md_contract(raw_text="no bias load row\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / "ch12_fascia.qmd").write_text(
        "$h_1\\sin\\theta_1$\n", encoding="utf-8"
    )
    cli_args = ["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]
    assert mod.main(cli_args) == mod.EXIT_DRIFT
    cmd = [sys.executable, "-O", "-m", "src.tools.pog_gravity_moment_h_notation", *cli_args]
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
