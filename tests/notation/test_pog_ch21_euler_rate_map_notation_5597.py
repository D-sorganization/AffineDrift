"""Failing-first contract for the ch21 Euler-angle rate map (Refs #5597, pog-c F2(c)).

Ch. 21 writes its Euler-angle rate map as a bare ``E``, which is also its
mechanical-energy symbol, while Ch. 22 names the same kind of map ``J_omega``
(#6237). The rename cannot ship from this lane -- every Physics of Golf source is
bound to a signed claim-audit review, and rewriting one marks the route stale until
a reviewer re-signs -- so this slice pins the measured drift to exact lines and
digests and fails closed on any other occurrence or any pin that moves
(``src.tools.pog_ch21_euler_rate_map_notation``).
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding
from src.tools.pog_ch21_euler_rate_map_notation import (
    DEFERRED_PINS,
    MOMENTS_HEADING,
    QUARTO_DIR,
    RATE_MAP_HEADING,
    SOURCE,
    AuditReport,
    _rate_map_blocks,
    audit_chapter_text,
    audit_repo_slice,
    main,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CHAPTER = REPO_ROOT / SOURCE
NAME = "ch21_x.qmd"
PINNED_LINES = (198, 200, 209, 210, 214)
ENERGY_LINES = (421, 425)


def _text() -> str:
    return CHAPTER.read_text(encoding="utf-8")


def _rule_ids(text: str) -> set[str]:
    return {finding.rule_id for finding in audit_chapter_text(NAME, text)}


def _digest(line: str) -> str:
    return hashlib.sha256(line.encode()).hexdigest()


class TestMeasuredChapter:
    def test_live_chapter_defers_exactly_the_measured_lines(self) -> None:
        report = audit_repo_slice(REPO_ROOT)
        assert report.passed, report.findings
        assert tuple(finding.line for finding in report.deferred) == PINNED_LINES
        assert {finding.rule_id for finding in report.deferred} == {"pog-ch21-rate-map-bare-e"}
        assert len(DEFERRED_PINS) == len(PINNED_LINES)

    def test_every_pin_matches_one_live_line_with_the_guard_rule(self) -> None:
        lines = _text().splitlines()
        assert len(DEFERRED_PINS) == len(PINNED_LINES)
        for pin in DEFERRED_PINS:
            assert pin.path == SOURCE and pin.rule_id == "pog-ch21-rate-map-bare-e"
            assert _digest(lines[pin.line - 1]) == pin.line_sha256, pin.line

    def test_energy_keeps_the_bare_e_the_rename_must_not_touch(self) -> None:
        lines = _text().splitlines()
        assert r"$E=\tfrac12I\dot\theta^2+U$" in lines[ENERGY_LINES[0] - 1]
        assert r"\dot E=\tau_u\dot\theta" in lines[ENERGY_LINES[1] - 1]
        assert "pog-ch21-energy-naming-missing" not in _rule_ids(_text())
        headings, block = _rate_map_blocks(_text())
        assert headings == (RATE_MAP_HEADING, MOMENTS_HEADING)
        assert len(block) >= 48


class TestExpiry:
    def test_renaming_one_pinned_map_expires_only_that_pin(self, tmp_path: Path) -> None:
        root = _repo(tmp_path, _text().replace(r"=E\dot{\bm q}_e", r"=J_\omega\dot{\bm q}_e", 1))
        report = audit_repo_slice(root)
        assert not report.passed
        assert [finding.line for finding in report.findings] == [198]
        assert {finding.rule_id for finding in report.findings} == {"pog-deferral-expired"}
        assert tuple(finding.line for finding in report.deferred) == (200, 209, 210, 214)

    def test_moving_a_pinned_line_by_one_character_expires_it(self, tmp_path: Path) -> None:
        lines = _text().splitlines()
        lines[208] = lines[208] + " "
        root = _repo(tmp_path, "\n".join(lines) + "\n")
        expired = [
            f for f in audit_repo_slice(root).findings if f.rule_id == "pog-deferral-expired"
        ]
        assert [finding.line for finding in expired] == [209]

    def test_an_unpinned_drift_is_a_finding_not_a_deferral(self, tmp_path: Path) -> None:
        lines = _text().splitlines()
        lines[211] = r"Thus $\bm\omega_b=E\dot{\bm q}_e$ in the moment balance."
        report = audit_repo_slice(_repo(tmp_path, "\n".join(lines) + "\n"))
        assert not report.passed
        assert {finding.rule_id for finding in report.findings} == {"pog-ch21-rate-map-bare-e"}
        assert [finding.line for finding in report.findings] == [212]

    def test_a_renamed_energy_symbol_is_a_finding(self, tmp_path: Path) -> None:
        text = _text().replace(
            r"$E=\tfrac12I\dot\theta^2+U$", r"$\mathcal E=\tfrac12I\dot\theta^2+U$", 1
        )
        report = audit_repo_slice(_repo(tmp_path, text))
        assert {finding.rule_id for finding in report.findings} == {
            "pog-ch21-energy-naming-missing"
        }


def _repo(tmp_path: Path, body: str) -> Path:
    root = tmp_path / "repo"
    (root / QUARTO_DIR).mkdir(parents=True, exist_ok=True)
    (root / "NOTATION.md").write_text(
        (REPO_ROOT / "NOTATION.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (root / QUARTO_DIR / CHAPTER.name).write_text(body, encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("text", "message"),
    (
        ("# Chapter\n", "Euler Products"),
        (f"{RATE_MAP_HEADING}\nbody\n{RATE_MAP_HEADING}\nbody\n", "at most one"),
        (f"{RATE_MAP_HEADING}\n\n$$x$$\n\n{MOMENTS_HEADING}\n\n$$y$$\n\n## After\n", "vacuous"),
        (f"{RATE_MAP_HEADING}\n" + "body\n" * 14 + "## After\n", "moments"),
    ),
)
def test_broken_block_shape_raises(text: str, message: str) -> None:
    with pytest.raises(NotationContractError, match=message):
        _rate_map_blocks(text)


@pytest.mark.parametrize(
    ("chapter", "text", "message"),
    (
        (NAME, b"bytes", "text"),
        (NAME, "   ", "non-empty"),
        ("ch08_triple_pendulum.qmd", "body\n", "ch21"),
    ),
)
def test_bad_chapter_input_raises(chapter: str, text: object, message: str) -> None:
    with pytest.raises(NotationContractError, match=message):
        audit_chapter_text(chapter, text)  # type: ignore[arg-type]


def _finding(line: int = 198, path: str = SOURCE) -> NotationFinding:
    return NotationFinding(path, line, "pog-ch21-rate-map-bare-e", "E", "message")


class TestReportContract:
    def test_passed_is_derived_from_findings(self) -> None:
        assert AuditReport(findings=()).passed
        assert not AuditReport(findings=(_finding(),)).passed

    def test_non_tuple_findings_are_refused(self) -> None:
        with pytest.raises(NotationContractError, match="tuple"):
            AuditReport(findings=[_finding()])  # type: ignore[arg-type]

    def test_foreign_rule_ids_are_refused(self) -> None:
        forged = NotationFinding(SOURCE, 198, "pog-ch29-damping-c", "C", "message")
        with pytest.raises(NotationContractError, match="pog-ch21-"):
            AuditReport(findings=(forged,))

    def test_undeclared_deferral_is_refused(self) -> None:
        with pytest.raises(NotationContractError, match="undeclared"):
            AuditReport(findings=(), deferred=(_finding(400),))

    def test_unordered_findings_are_refused(self) -> None:
        with pytest.raises(NotationContractError, match="sorted"):
            AuditReport(findings=(_finding(200), _finding(198)))

    def test_a_supplied_verdict_is_refused(self) -> None:
        with pytest.raises(TypeError, match="passed"):
            AuditReport(findings=(), passed=True)  # type: ignore[call-arg]


class TestCli:
    def test_cli_clean_zero_drift_one_contract_two(self, tmp_path: Path) -> None:
        assert main(["--repo-root", str(_repo(tmp_path, _text()))]) == 0
        drifting = _repo(
            tmp_path,
            _text().replace(r"=E\dot{\bm q}_e", r"=J_\omega\dot{\bm q}_e", 1),
        )
        assert main(["--repo-root", str(drifting)]) == 1
        broken = _repo(tmp_path, _text())
        (broken / "NOTATION.md").write_text("# nothing\n", encoding="utf-8")
        assert main(["--repo-root", str(broken)]) == 2
        assert main(["--repo-root", str(tmp_path / "nowhere")]) == 2

    def test_two_ch21_sources_are_refused(self, tmp_path: Path) -> None:
        root = _repo(tmp_path, _text())
        (root / QUARTO_DIR / "ch21_extra_copy.qmd").write_text(_text(), encoding="utf-8")
        with pytest.raises(NotationContractError, match="exactly one"):
            audit_repo_slice(root)

    def test_optimized_python_still_fails_closed(self, tmp_path: Path) -> None:
        root = _repo(tmp_path, _text().replace(r"=E\dot{\bm q}_e", r"=J_\omega\dot{\bm q}_e", 1))
        proc = subprocess.run(
            [
                sys.executable,
                "-O",
                "-m",
                "src.tools.pog_ch21_euler_rate_map_notation",
                "--repo-root",
                str(root),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 1  # explicit raises, never bare asserts
