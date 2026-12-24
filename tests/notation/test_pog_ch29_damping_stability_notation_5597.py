"""Failing-first contract for the ch29 damping/stability notation note (Refs #5597).

Finding ``pog-c F3`` measured uppercase ``G`` used for the gyroscopic matrix and
``C`` for the damping matrix inside Ch. 29's linear perturbation model, while
``G(x)`` is NOTATION.md's input map and ``C(q, q-dot)`` its Coriolis matrix. The
chapter now writes ``M xi'' + (Gamma + D) xi' + K xi = 0`` and declares the four
symbols in one sentence, so this slice locks that declaration and fails closed
when the drift returns (``src.tools.pog_ch29_damping_stability_notation``).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding
from src.tools.pog_ch29_damping_stability_notation import (
    QUARTO_DIR,
    STABILITY_HEADING,
    AuditReport,
    _stability_block,
    audit_chapter_text,
    audit_repo_slice,
    main,
    verify_declaration,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CHAPTER = REPO_ROOT / QUARTO_DIR / "ch29_joint_damping_friction.qmd"
NAME = "ch29_x.qmd"
DECLARED = (
    "pog-ch29-declaration-gyroscopic-gamma",
    "pog-ch29-declaration-damping-d",
    "pog-ch29-declaration-input-map-g",
    "pog-ch29-declaration-coriolis-c",
    "pog-ch29-declaration-perturbation-xi",
)
DRIFTS = (
    (r"(\boldsymbol\Gamma+\mathbf D)", r"(\mathbf G+\mathbf D)", "pog-ch29-gyroscopic-g"),
    (r"(\boldsymbol\Gamma+\mathbf D)", r"(\boldsymbol\Gamma+\mathbf C)", "pog-ch29-damping-c"),
    (
        r"$\boldsymbol\Gamma$ is the gyroscopic matrix",
        r"$\mathbf G$ is the gyroscopic matrix",
        "pog-ch29-declaration-gyroscopic-gamma",
    ),
    (
        "for the Coriolis matrix",
        "for the velocity-product matrix",
        "pog-ch29-declaration-coriolis-c",
    ),
    (
        r"$\boldsymbol\Gamma$ is the gyroscopic matrix and $\mathbf D$",
        r"$\mathbf D$ is the gyroscopic matrix and $\boldsymbol\Gamma$",
        "pog-ch29-declaration-damping-d",
    ),
    (
        r"$G(x)$ for the control-affine input map and $C(q,\dot q)$",
        r"$C(q,\dot q)$ for the control-affine input map and $G(x)$",
        "pog-ch29-declaration-input-map-g",
    ),
    ("retains $G(x)$", "retains $g(x)$", "pog-ch29-declaration-input-map-g"),
    (
        r"and $\mathbf D$ is the frozen",
        r"and $\mathbf d$ is the frozen",
        "pog-ch29-declaration-damping-d",
    ),
)
RESERVED_FORMS = (
    ("$C(q,\\dot q)$", "$\\mathbf{C}(q,\\dot q)$"),
    ("$C(q,\\dot q)$", "$C\\left(q,\\dot q\\right)$"),
    ("$G(x)$", "$\\mathbf{G}(x)$"),
    ("$G(x)$", "$G\\left(x\\right)$"),
)


def _text() -> str:
    return CHAPTER.read_text(encoding="utf-8")


def _rule_ids(text: str) -> set[str]:
    return {finding.rule_id for finding in audit_chapter_text(NAME, text)}


class TestMeasuredChapter:
    def test_current_chapter_is_clean_and_its_block_is_non_vacuous(self) -> None:
        report = audit_repo_slice(REPO_ROOT)
        assert report.passed, report.findings
        start, lines = _stability_block(_text())
        assert start >= 1 and len(lines) >= 12
        assert verify_declaration("\n".join(lines)) == DECLARED


@pytest.mark.parametrize(("old", "new", "rule_id"), DRIFTS)
def test_reintroduced_drift_is_a_finding(old: str, new: str, rule_id: str) -> None:
    text = _text()
    assert text.count(old) >= 1, old
    assert rule_id in _rule_ids(text.replace(old, new, 1))


@pytest.mark.parametrize(("old", "new"), RESERVED_FORMS)
def test_reserved_call_forms_stay_clean(old: str, new: str) -> None:
    text = _text()
    paragraph = next(line for line in text.splitlines() if "is the gyroscopic matrix" in line)
    assert old in paragraph
    assert not _rule_ids(text.replace(paragraph, paragraph.replace(old, new)))


def test_missing_declaration_paragraph_reports_every_claim() -> None:
    lines = _text().splitlines()
    dropped = next(i for i, line in enumerate(lines) if "is the gyroscopic matrix" in line)
    text = "\n".join(lines[:dropped] + lines[dropped + 1 :]) + "\n"
    assert set(DECLARED) <= _rule_ids(text)


@pytest.mark.parametrize(
    ("text", "message"),
    (
        ("# Chapter\n", "Damping and Stability"),
        (f"{STABILITY_HEADING}\nbody\n{STABILITY_HEADING}\nbody\n", "at most one"),
        (f"{STABILITY_HEADING}\n\n$$x$$\n\n## Next\n", "vacuous"),
    ),
)
def test_broken_block_shape_raises(text: str, message: str) -> None:
    with pytest.raises(NotationContractError, match=message):
        _stability_block(text)


@pytest.mark.parametrize(
    ("chapter", "text", "message"),
    (
        (NAME, b"bytes", "text"),
        (NAME, "   ", "non-empty"),
        ("ch08_triple_pendulum.qmd", "body\n", "ch29"),
    ),
)
def test_bad_chapter_input_raises(chapter: str, text: object, message: str) -> None:
    with pytest.raises(NotationContractError, match=message):
        audit_chapter_text(chapter, text)  # type: ignore[arg-type]


def _finding(line: int = 3, path: str = "ch29_a.qmd") -> NotationFinding:
    return NotationFinding(path, line, "pog-ch29-gyroscopic-g", "G", "message")


class TestReportContract:
    def test_passed_is_derived_from_findings(self) -> None:
        assert AuditReport(findings=()).passed
        assert not AuditReport(findings=(_finding(),)).passed

    def test_non_tuple_findings_are_refused(self) -> None:
        with pytest.raises(NotationContractError, match="tuple"):
            AuditReport(findings=[_finding()])  # type: ignore[arg-type]

    def test_unordered_findings_are_refused(self) -> None:
        with pytest.raises(NotationContractError, match="sorted"):
            AuditReport(findings=(_finding(2, "ch29_b.qmd"), _finding(1, "ch29_a.qmd")))

    def test_a_supplied_verdict_is_refused(self) -> None:
        with pytest.raises(TypeError, match="passed"):
            AuditReport(findings=(), passed=True)  # type: ignore[call-arg]


class TestCli:
    def _repo(self, tmp_path: Path, drifting: bool) -> Path:
        root = tmp_path / "repo"
        (root / QUARTO_DIR).mkdir(parents=True, exist_ok=True)
        (root / "NOTATION.md").write_text(
            (REPO_ROOT / "NOTATION.md").read_text(encoding="utf-8"), encoding="utf-8"
        )
        body = _text()
        if drifting:
            body = body.replace(*DRIFTS[0][:2], 1)
        (root / QUARTO_DIR / CHAPTER.name).write_text(body, encoding="utf-8")
        return root

    def test_cli_clean_zero_drift_one_contract_two(self, tmp_path: Path) -> None:
        assert main(["--repo-root", str(self._repo(tmp_path, False))]) == 0
        assert main(["--repo-root", str(self._repo(tmp_path, True))]) == 1
        broken = self._repo(tmp_path, False)
        (broken / "NOTATION.md").write_text("# nothing\n", encoding="utf-8")
        assert main(["--repo-root", str(broken)]) == 2
        assert main(["--repo-root", str(tmp_path / "nowhere")]) == 2

    def test_two_ch29_sources_are_refused(self, tmp_path: Path) -> None:
        root = self._repo(tmp_path, False)
        (root / QUARTO_DIR / "ch29_extra_copy.qmd").write_text(_text(), encoding="utf-8")
        with pytest.raises(NotationContractError, match="exactly one"):
            audit_repo_slice(root)

    def test_optimized_python_still_fails_closed(self, tmp_path: Path) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-O",
                "-m",
                "src.tools.pog_ch29_damping_stability_notation",
                "--repo-root",
                str(self._repo(tmp_path, True)),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 1  # explicit raises, never bare asserts
