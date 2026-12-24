"""Failing-first chapter-local H contract for Physics of Golf (Refs #5597).

NOTATION.md must declare every chapter-local uppercase-$H$ meaning the PoG
sources actually use, and ``src.tools.pog_chapter_local_h_notation`` must fail
closed when a standalone $H$ appears with no declared rule for its chapter
(pog-d F2). NOTATION.md itself is pinned under signed claim-audit routes, so
this slice ships the declaration as a digest-pinned, self-expiring deferral:
chapter-side enforcement is live now, and the pin raises once NOTATION.md moves
without carrying ``render_h_declaration_section()``.
"""

from __future__ import annotations

import copy
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding
from src.tools.pog_chapter_local_h_notation import (
    _LOCAL_H_RULES,
    _MEANING_ROWS,
    H_DECLARATION_PIN_SHA256,
    H_SECTION_HEADING,
    QUARTO_DIR,
    HContractReport,
    HDeclarationPending,
    audit_h_spans,
    audit_repo_slice,
    main,
    render_h_declaration_section,
    verify_notation_md_h_declaration,
)
from src.tools.pog_chapter_local_h_notation import (
    __name__ as guard_module_name,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
NOTATION = REPO_ROOT / "NOTATION.md"

ALL_MEANINGS = {m for rules in _LOCAL_H_RULES.values() for m, _ in rules}
RULE_PAIRS = sorted({(c, m) for c, rules in _LOCAL_H_RULES.items() for m, _ in rules})


def _drop_rule(monkeypatch: pytest.MonkeyPatch, chapter: str, meaning: str) -> None:
    rules = copy.deepcopy(_LOCAL_H_RULES)
    rules[chapter] = tuple(r for r in rules[chapter] if r[0] != meaning)
    monkeypatch.setattr(sys.modules[guard_module_name], "_LOCAL_H_RULES", dict(rules))


def _real_source(chapter: str) -> Path:
    if chapter == "glossary":
        return REPO_ROOT / QUARTO_DIR / "glossary.qmd"
    matches = sorted((REPO_ROOT / QUARTO_DIR).glob(f"{chapter}_*.qmd"))
    assert len(matches) == 1, matches
    return matches[0]


class TestDeclarationContract:
    def test_rendered_section_satisfies_the_verifier(self) -> None:
        section = render_h_declaration_section()
        assert set(verify_notation_md_h_declaration(section)) == ALL_MEANINGS

    def test_dropping_any_row_from_the_declaration_raises(self) -> None:
        lines = render_h_declaration_section().splitlines()
        kept = [line for line in lines if "Heaviside step" not in line]
        with pytest.raises(NotationContractError, match="heaviside-step"):
            verify_notation_md_h_declaration("\n".join(kept) + "\n")

    def test_missing_section_on_the_pinned_digest_is_pending(self) -> None:
        raw = NOTATION.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == H_DECLARATION_PIN_SHA256
        with pytest.raises(HDeclarationPending):
            verify_notation_md_h_declaration(
                raw.decode("utf-8"), notation_sha256=H_DECLARATION_PIN_SHA256
            )

    def test_moved_digest_without_a_section_is_a_hard_finding(self) -> None:
        with pytest.raises(NotationContractError, match="pin-expired"):
            verify_notation_md_h_declaration("# Book\n", notation_sha256="0" * 64)

    def test_duplicate_heading_raises(self) -> None:
        text = f"{H_SECTION_HEADING}\nrow\n{H_SECTION_HEADING}\nrow\n"
        with pytest.raises(NotationContractError, match="at most one"):
            verify_notation_md_h_declaration(text)

    def test_empty_section_raises(self) -> None:
        text = f"{H_SECTION_HEADING}\n\n## Next\n"
        with pytest.raises(NotationContractError, match="empty"):
            verify_notation_md_h_declaration(text)

    def test_rules_with_unknown_meaning_id_raise(self, monkeypatch: pytest.MonkeyPatch) -> None:
        rules = copy.deepcopy(_LOCAL_H_RULES)
        rules["ch02"] = tuple(rules["ch02"]) + (("no-such-meaning", (r"zzz",)),)
        monkeypatch.setattr(sys.modules[guard_module_name], "_LOCAL_H_RULES", dict(rules))
        with pytest.raises(NotationContractError, match="no-such-meaning"):
            verify_notation_md_h_declaration(render_h_declaration_section())


class TestScanRules:
    def test_repo_scan_is_live_and_defers_only_the_documentation(self) -> None:
        report = audit_repo_slice(REPO_ROOT)
        assert not report.findings, report.findings
        assert report.passed
        assert report.declaration == "pending"

    def test_undeclared_chapter_rejects_new_inverse_mass_h(self) -> None:
        findings = audit_h_spans("ch29_joint_damping_friction.qmd", "$$\nH=M^{-1}\n$$\n")
        assert [f.rule_id for f in findings] == ["pog-chapter-local-h-undeclared"]
        assert findings[0].line == 2

    def test_declared_cue_keeps_the_scan_clean(self) -> None:
        assert audit_h_spans("ch30b_induced_acceleration.qmd", "Write $H=M^{-1}$ here.\n") == ()

    def test_bare_h_without_a_declared_cue_is_a_finding(self) -> None:
        assert audit_h_spans("ch30b_induced_acceleration.qmd", "The knob $H$ turns.\n") != ()

    def test_calligraphic_and_subscript_forms_never_count(self) -> None:
        text = (
            "$\\mathcal H_M=M^{-1}$, $\\bm f_H$ and $\\tau_H$ at the hinge,\n"
            "H2O, HTML, Hubble and $\\mathrm{H_2O}$.\n"
        )
        assert audit_h_spans("ch29_joint_damping_friction.qmd", text) == ()

    @pytest.mark.parametrize(
        "math",
        [
            r"\frac{H}{2}=x",
            r"\left\{H\right\}",
            r"\mathbf{H}_c",
            r"\mathbf H_c",
            r"\hat{H}",
            r"x_{i}^{H}",
        ],
    )
    def test_braced_forms_are_judged(self, math: str) -> None:
        findings = audit_h_spans("ch29_joint_damping_friction.qmd", f"$${math}$$\n")
        assert [f.rule_id for f in findings] == ["pog-chapter-local-h-undeclared"]

    @pytest.mark.parametrize(
        "math", [r"\tau_{H}", r"f_{\text{H}}", r"\mathcal{H}_M", r"\mathrm{H_{2}O}"]
    )
    def test_braced_exclusions_stay_exempt(self, math: str) -> None:
        assert audit_h_spans("ch29_joint_damping_friction.qmd", f"$${math}$$\n") == ()

    def test_cue_window_does_not_discriminate_meanings(self) -> None:
        """Documented limit: a declared cue nearby legitimizes any H in the chapter."""
        text = "The launch window is an ellipse.\nHere $H_{new} = 7$.\n"
        assert audit_h_spans("ch31_swing_plane_launch.qmd", text) == ()

    def test_unexpected_file_name_raises(self) -> None:
        with pytest.raises(NotationContractError, match="unexpected source file"):
            audit_h_spans("README.qmd", "$H$\n")


class TestRuleNonVacuity:
    @pytest.mark.parametrize("chapter,meaning", RULE_PAIRS)
    def test_every_meaning_carries_a_real_occurrence(
        self, chapter: str, meaning: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Removing any single rule must turn the real chapter source red."""
        source = _real_source(chapter)
        _drop_rule(monkeypatch, chapter, meaning)
        findings = audit_h_spans(source.name, source.read_text(encoding="utf-8"))
        assert findings, f"rule {chapter}/{meaning} legitimizes nothing in the real source"


class TestReportForgery:
    def test_verdict_is_derived_from_findings(self) -> None:
        assert HContractReport(findings=(), declaration="pending").passed is True
        assert HContractReport(findings=(_one_finding(),), declaration="declared").passed is False

    def test_list_instead_of_tuple_is_refused(self) -> None:
        with pytest.raises(NotationContractError, match="must be a tuple"):
            HContractReport(
                findings=[_one_finding()], declaration="declared"  # type: ignore[list-item]
            )

    def test_unordered_findings_are_refused(self) -> None:
        first = _one_finding(path="a.qmd", line=1)
        second = _one_finding(path="b.qmd", line=2)
        with pytest.raises(NotationContractError, match="sorted"):
            HContractReport(findings=(second, first), declaration="declared")

    def test_forged_declaration_state_is_refused(self) -> None:
        with pytest.raises(NotationContractError, match="declared or pending"):
            HContractReport(findings=(), declaration="declared-everywhere")


def _one_finding(path: str = "a.qmd", line: int = 1) -> NotationFinding:
    return NotationFinding(path, line, "pog-chapter-local-h-undeclared", "H=", "x")


class TestCli:
    def _repo(self, tmp_path: Path, violating: bool) -> Path:
        root = tmp_path / "repo"
        (root / QUARTO_DIR).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / "NOTATION.md", root / "NOTATION.md")
        for n in range(1, 31):
            (root / QUARTO_DIR / f"ch{n:02d}_x.qmd").write_text("clean\n", encoding="utf-8")
        if violating:
            (root / QUARTO_DIR / "ch27_x.qmd").write_text("$$\nH=X\n$$\n", encoding="utf-8")
        return root

    def test_cli_clean_zero_drift_one_broken_contract_two(self, tmp_path: Path) -> None:
        assert main(["--repo-root", str(self._repo(tmp_path, False))]) == 0
        assert main(["--repo-root", str(self._repo(tmp_path, True))]) == 1
        broken = self._repo(tmp_path, False)
        (broken / "NOTATION.md").write_text("# nothing\n", encoding="utf-8")
        assert main(["--repo-root", str(broken)]) == 2

    def test_declared_section_flips_the_report_state(self, tmp_path: Path) -> None:
        root = self._repo(tmp_path, False)
        (root / "NOTATION.md").write_text(render_h_declaration_section(), encoding="utf-8")
        report = audit_repo_slice(root)
        assert report.declaration == "declared"
        assert report.passed

    def test_held_paths_are_never_judged(self, tmp_path: Path) -> None:
        root = self._repo(tmp_path, False)
        held = root / QUARTO_DIR / "ch15_shaft_memory.qmd"
        held.write_text("$$\nH=X\n$$\n", encoding="utf-8")
        assert audit_repo_slice(root).passed  # a hold is skipped, not scanned

    def test_cli_reports_two_on_a_missing_directory(self, tmp_path: Path) -> None:
        assert main(["--repo-root", str(tmp_path / "nowhere")]) == 2

    def test_optimized_python_still_fails_closed(self, tmp_path: Path) -> None:
        root = self._repo(tmp_path, True)
        proc = subprocess.run(
            [
                sys.executable,
                "-O",
                "-m",
                "src.tools.pog_chapter_local_h_notation",
                "--repo-root",
                str(root),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 1  # guards are explicit raises, not asserts


def test_meaning_row_regexes_compile_and_are_specific() -> None:
    assert len(RULE_PAIRS) >= 25
    for _meaning_id, row in _MEANING_ROWS.items():
        assert re.compile(row, re.IGNORECASE)
    unused_rows = set(_MEANING_ROWS) - ALL_MEANINGS
    assert not unused_rows, f"declared rows without any rule: {unused_rows}"
