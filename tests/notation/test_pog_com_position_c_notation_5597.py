"""Failing-first contract for the PoG COM-position c_i guard (Refs #5597, pog-a F8).

NOTATION.md's Physics of Golf table fixes ``$c$``/``$c_i$`` as the velocity-bias
(Christoffel) vector or component ("Not a COM distance") and reserves ``r, x`` for
position. Chapter 6 still defines the COM *position* as ``c_i``
(``c_1&=r_1(\\cos q_1,\\sin q_1)^T`` and ``\\|\\dot c_i\\|^2``) in both editions; the two
sources sit under signed claim-audit routes in ``data/trust/claim_audit_inventory.json``,
so the rename is deferred to a re-review lane and byte-pinned here, while every other
Physics of Golf source is judged live.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools import pog_com_position_c_notation as mod
from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DEFERRED, EXPECTED_PINS, FIXTURE_MIN, OVER_MAX = 6, 2, 2, 10_001

#: (rule id, superseded spelling, canonical spelling)
RULE_SAMPLES: tuple[tuple[str, str, str], ...] = (
    (
        "pog-com-position-vector-c-definition",
        r"$c_1&=r_1(\cos q_1,\sin q_1)^T$",
        r"$x_1&=r_1(\cos q_1,\sin q_1)^T$",
    ),
    (
        "pog-com-position-velocity-norm-c-dot",
        r"$T=\tfrac12\sum_i m_i\|\dot c_i\|^2$",
        r"$T=\tfrac12\sum_i m_i\|\dot x_i\|^2$",
    ),
)

#: Bias spellings the reserved glyph keeps legal — none may fire.
LEGITIMATE_BIAS_LINES: tuple[str, ...] = (
    r"$c_1&=-2v_1v_2(\alpha\sin q_2+\beta\sin(q_2+q_3))$",
    r"$c_2=b\sin(q_2)v_1^2=-1.51554$ N m",
    r"Then $c_1=0.64059471$ and $c_2=-0.39045773$ N m.",
    r"$-M^{-1}c\simeq(-13.6289,28.9563)^T$",
    r"$c_i=\sum_{j,k}\frac12\partial_i M_{jk}\dot q_j\dot q_k$",
    r"$P_i=c_i\dot q_i^2$",
)


def _copy_tree(tmp_path: Path) -> Path:
    """Build a minimal repo holding NOTATION.md and every pinned source verbatim."""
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
    web = sorted(f.rule_id for f in report.deferred if f.path.endswith(".qmd"))
    book = sorted(f.rule_id for f in report.deferred if f.path.endswith(".tex"))
    assert web == book


def test_pins_match_the_signed_claim_audit_bytes() -> None:
    """A pin that rotted away from the audited bytes must fail this lane, not CI silently."""
    for pin in mod.DEFERRED_SOURCES:
        digest = hashlib.sha256((REPO_ROOT / pin.path).read_bytes()).hexdigest()
        assert digest == pin.sha256, pin.path


@pytest.mark.parametrize(("rule_id", "bad", "clean"), RULE_SAMPLES)
def test_every_rule_fires_and_clears_when_renamed(rule_id: str, bad: str, clean: str) -> None:
    fired = {h.rule_id for h in mod.audit_chapter_text("ch12_fascia.qmd", bad + "\n")}
    assert rule_id in fired
    assert mod.audit_chapter_text("ch12_fascia.qmd", clean + "\n") == ()


@pytest.mark.parametrize("line", LEGITIMATE_BIAS_LINES)
def test_reserved_bias_usages_stay_clean(line: str) -> None:
    assert mod.audit_chapter_text("ch08_triple_pendulum.qmd", line + "\n") == ()


def test_frontmatter_and_fenced_code_are_masked() -> None:
    text = (
        "---\ntitle: $c_1=r_1(\\cos q_1,\\sin q_1)^T$\n---\n"
        "````md\n```tex\nc_2=L_1(\\cos q_1,\\sin q_1)^T\n```\n"
        r"T=\tfrac12\sum_i m_i\|\dot c_i\|^2"
        "\n````\n"
    )
    assert mod.audit_chapter_text("ch06_zero_torque_counterfactual.qmd", text) == ()


def test_editing_pinned_source_expires_pin_and_rename_clears_it(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    p0 = root / mod.DEFERRED_SOURCES[0].path
    p0.write_text(p0.read_text(encoding="utf-8") + "\n% touched\n", encoding="utf-8")
    expired = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not expired.passed
    assert {"pog-deferral-expired", "pog-com-position-vector-c-definition"} <= {
        f.rule_id for f in expired.findings
    }
    txt = p0.read_text(encoding="utf-8")
    txt = txt.replace(r"c_1&=", r"x_1&=").replace(r"c_2&=", r"x_2&=")
    txt = txt.replace(r"\|\dot c_i\|", r"\|\dot x_i\|")
    p0.write_text(txt, encoding="utf-8")
    cleared = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert cleared.passed
    assert all(f.path != mod.DEFERRED_SOURCES[0].path for f in cleared.deferred)


def test_unpinned_chapter_drift_is_hard_finding(tmp_path: Path) -> None:
    root = _copy_tree(tmp_path)
    ch12 = root / mod.QUARTO_DIR / "ch12_fascia.qmd"
    ch12.parent.mkdir(parents=True, exist_ok=True)
    ch12.write_text("$c_1=r_1(\\cos q_1,\\sin q_1)^T$\n", encoding="utf-8")
    report = mod.audit_repo_slice(root, min_sources=FIXTURE_MIN)
    assert not report.passed
    assert {f.rule_id for f in report.findings} == {"pog-com-position-vector-c-definition"}


def test_forged_report_refused_by_constructor_and_verifier() -> None:
    with pytest.raises(TypeError):
        mod.ComPositionReport(findings=(), deferred=(), passed=True)  # type: ignore[call-arg]
    smuggled = NotationFinding("ch12.qmd", 1, "pog-com-position-vector-c-definition", "$c_1$", "m")
    for args, pat in (
        (((), (smuggled,)), "undeclared"),
        (((smuggled, NotationFinding("a.qmd", 1, "r", "x", "m")), ()), "sorted"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            mod.ComPositionReport(*args)
    with pytest.raises(NotationContractError, match="does not match"):
        mod.verify_report_matches_repo(mod.ComPositionReport((), ()), REPO_ROOT)
    genuine = mod.audit_repo_slice(REPO_ROOT)
    assert mod.verify_report_matches_repo(genuine, REPO_ROOT) == genuine


_BAD_MIN_SOURCES: tuple[object, ...] = (
    True,
    False,
    0,
    -1,
    OVER_MAX,
    float("nan"),
    float("inf"),
    1.5,
    "40",
)


@pytest.mark.parametrize("bad", _BAD_MIN_SOURCES)
def test_bad_min_sources_refused(bad: object) -> None:
    with pytest.raises(NotationContractError, match="min_sources"):
        mod.audit_repo_slice(REPO_ROOT, min_sources=bad)


def test_bad_inputs_holds_cli_and_python_o_fail_closed(tmp_path: Path) -> None:
    for fn, args, pat in (
        (mod.audit_repo_slice, (str(REPO_ROOT),), "repo_root"),
        (mod.audit_chapter_text, (mod.HOLDS[0], "body\n"), "hold"),
        (mod.audit_chapter_text, ("ch12_fascia.qmd", b"bytes"), "str"),
        (mod.audit_chapter_text, ("ch12_fascia.qmd", "   "), "non-empty"),
        (mod.audit_chapter_text, ("appendix.qmd", "$c_1$\n"), "chapter"),
    ):
        with pytest.raises(NotationContractError, match=pat):
            fn(*args)  # type: ignore[operator]
    with pytest.raises(NotationContractError, match="NOTATION.md"):
        mod.verify_notation_md_contract(raw_text="no bias row\n")
    assert mod.main(["--repo-root", str(tmp_path / "missing")]) == mod.EXIT_CONTRACT_ERROR
    assert mod.main(["--repo-root", str(REPO_ROOT)]) == mod.EXIT_OK
    root = _copy_tree(tmp_path)
    ch12 = root / mod.QUARTO_DIR / "ch12_fascia.qmd"
    ch12.parent.mkdir(parents=True, exist_ok=True)
    ch12.write_text("$c_2=L_1(\\cos q_1,\\sin q_1)^T$\n", encoding="utf-8")
    cli_args = ["--repo-root", str(root), "--min-sources", str(FIXTURE_MIN)]
    assert mod.main(cli_args) == mod.EXIT_DRIFT
    cmd = [sys.executable, "-O", "-m", "src.tools.pog_com_position_c_notation", *cli_args]
    assert subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, check=False).returncode == 1
