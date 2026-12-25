"""Contract tests for the PoG grasp-map G guard (Refs #5597, pog-b F4)."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_grasp_map_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED = 18
EXPECTED_PINS = 4
FIXTURE_MIN = 4
OVER_MAX = 10_001
RULE_SAMPLES: tuple[tuple[str, str, str], ...] = (
    ("pog-grasp-map-prose-bare-g", "grasp map $G$ maps", r"grasp map $G_{\mathrm{grasp}}$"),
    ("pog-grasp-map-kernel-bare-g", r"$\ker G$ here", r"$\ker G_{\mathrm{grasp}}$"),
    ("pog-grasp-map-pseudoinverse-g", r"w=G^+w_{\mathrm{req}}", r"w=G_{\mathrm{grasp}}^+w_0"),
    ("pog-grasp-map-null-basis-ng", r"+N_G\eta", r"+N_{G_{\mathrm{grasp}}}\eta"),
    (
        "pog-grasp-map-wrench-product-g",
        r"=G\begin{bmatrix}w_L\\w_R\end{bmatrix}",
        r"=G_{\mathrm{grasp}}\begin{bmatrix}w_L\\w_R\end{bmatrix}",
    ),
    (
        "pog-grasp-map-transport-block-g",
        r"G=\begin{bmatrix}X_L^*&X_R^*\end{bmatrix}",
        r"G_{\mathrm{grasp}}=\begin{bmatrix}X_L^*&X_R^*\end{bmatrix}",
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
    assert len(mod.DEFERRED_SOURCES) == EXPECTED_PINS
    assert len(report.deferred) == EXPECTED_DEFERRED
    assert {f.rule_id for f in report.deferred} == set(mod.rule_ids())
    web = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.QUARTO_DIR))
    book = sorted(f.rule_id for f in report.deferred if f.path.startswith(mod.CHAPTERS_DIR))
    assert web == book


@pytest.mark.parametrize(("rule_id", "bad", "clean"), RULE_SAMPLES)
def test_every_rule_fires_and_clears_when_renamed(rule_id: str, bad: str, clean: str) -> None:
    assert rule_id in {h.rule_id for h in mod.audit_chapter_text("ch12_fascia.qmd", bad + "\n")}
    assert mod.audit_chapter_text("ch12_fascia.qmd", clean + "\n") == ()


def test_control_affine_g_and_masked_blocks_stay_clean() -> None:
    text = "---\ntitle: grasp map $G$\n---\n```tex\n\\ker G\n```\n$\\dot x=f(x)+G(x)u$\n"
    assert mod.audit_chapter_text("ch12_fascia.qmd", text) == ()


def test_editing_pinned_source_expires_pin_and_rename_clears_it(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8") + "\n% touched\n", encoding="utf-8")
    expired = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not expired.passed
    assert {"pog-deferral-expired", "pog-grasp-map-prose-bare-g"} <= {
        f.rule_id for f in expired.findings
    }
    p2 = root / mod.DEFERRED_SOURCES[2].path
    txt = p2.read_text(encoding="utf-8")
    txt = txt.replace(r"=G\begin{bmatrix}w_L", r"=G_{\mathrm{grasp}}\begin{bmatrix}w_L")
    txt = txt.replace(r"G=\begin{bmatrix}X_L^*", r"G_{\mathrm{grasp}}=\begin{bmatrix}X_L^*")
    p2.write_text(txt, encoding="utf-8")
    shutil.copy2(REPO_ROOT / mod.DEFERRED_SOURCES[0].path, p0)
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed and all(f.path != mod.DEFERRED_SOURCES[2].path for f in cleared.deferred)


def test_unpinned_chapter_drift_is_hard_finding(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / "ch12_fascia.qmd").write_text(
        "grasp map $G$, $\\ker G$\n", encoding="utf-8"
    )
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed
    assert {f.rule_id for f in report.findings} == {
        "pog-grasp-map-prose-bare-g",
        "pog-grasp-map-kernel-bare-g",
    }


def test_forged_report_refused_by_constructor_and_verifier() -> None:
    with pytest.raises(TypeError):
        mod.GraspMapReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smuggled = NotationFinding("ch12.qmd", 1, "pog-grasp-map-prose-bare-g", "$G$", "msg")
    with pytest.raises(NotationContractError, match="undeclared"):
        mod.GraspMapReport(findings=(), deferred=(smuggled,))
    with pytest.raises(NotationContractError, match="sorted"):
        mod.GraspMapReport(
            findings=(smuggled, NotationFinding("a.qmd", 1, "r", "x", "m")), deferred=()
        )
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.GraspMapReport(findings=(), deferred=()), REPO_ROOT)
    genuine = mod.audit_repo_slice(REPO_ROOT)
    assert mod.verify_report_matches_repo(genuine, REPO_ROOT) == genuine


@pytest.mark.parametrize("bad", (True, False, 0, -1, OVER_MAX, math.nan, math.inf, 1.5, "40"))
def test_bad_min_sources_refused(bad: object) -> None:
    with pytest.raises(NotationContractError, match="min_sources"):
        mod.audit_repo_slice(REPO_ROOT, min_sources=bad)


def test_bad_inputs_holds_cli_and_python_o_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(NotationContractError, match="Path"):
        mod.audit_repo_slice(str(REPO_ROOT))  # type: ignore[arg-type]
    with pytest.raises(NotationContractError, match="hold"):
        mod.audit_chapter_text(mod.HOLDS[0], "body\n")
    with pytest.raises(NotationContractError, match="str"):
        mod.audit_chapter_text("ch12_fascia.qmd", b"bytes")
    with pytest.raises(NotationContractError, match="non-empty"):
        mod.audit_chapter_text("ch12_fascia.qmd", "   ")
    with pytest.raises(NotationContractError, match="NOTATION.md"):
        mod.verify_notation_md_contract(raw_text="no input map row\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    (root / mod.QUARTO_DIR / "ch12_fascia.qmd").write_text(r"$\ker G$" + "\n", encoding="utf-8")
    assert mod.main(["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]) == mod.EXIT_DRIFT
    cmd = [
        sys.executable,
        "-O",
        "-m",
        "src.tools.pog_grasp_map_notation",
        "--repo-root",
        str(root),
        "--min-sources",
        str(FIXTURE_MIN),
    ]
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
