"""Failing-first contract for the PoG constraint-operator glyph guard (Refs #5597).

Findings ``pog-a F8``, ``pog-c F2(e)`` and ``pog-d F2`` measured the constraint
Jacobian written ``A``, its Schur complement ``K = A M^{-1} A^T``, the constrained
acceleration operator ``P`` and the inverse-mass operator ``W`` -- glyphs NOTATION.md
assign to ``J_c``, ``K_c``, ``\\mathcal H_M`` and the metric ``W``/projector ``P_W``.
Ch. 9b/19/21/22/23/30/30b are harmonised; Ch. 6 and Ch. 8 still carry the superseded
spellings in both editions and sit under signed claim-audit routes, so their prose
rename is deferred to a re-review lane and pinned byte-for-byte here, while the
guard goes live for every other Physics of Golf source.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import NotationContractError, NotationFinding
from src.tools.pog_constraint_operator_notation import (
    CHAPTERS_DIR,
    DEFERRED_SOURCES,
    MIN_SOURCES,
    QUARTO_DIR,
    RULES,
    ConstraintOperatorReport,
    DeferredSource,
    audit_chapter_text,
    audit_repo_slice,
    main,
    rule_ids,
    verify_notation_md_contract,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
NAME = "ch30b_x.qmd"

#: (source, canonical spelling, superseded spelling, expected rule)
DRIFTS: tuple[tuple[str, str, str, str], ...] = (
    (
        "ch30b_induced_acceleration.qmd",
        r"M\ddot q&=Q+J_c^{\mathsf T}\lambda",
        r"M\ddot q&=Q+A^{\mathsf T}\lambda",
        "pog-constraint-reaction-a-transpose",
    ),
    (
        "ch30_kinetic_chain.qmd",
        r"B(q)u+J_c(q)^T\lambda",
        r"B(q)u+A(q)^T\lambda",
        "pog-constraint-reaction-a-transpose",
    ),
    (
        "ch30b_induced_acceleration.qmd",
        r"$K_c=J_cM^{-1}J_c^{\mathsf T}$",
        r"$K=AM^{-1}A^{\mathsf T}$",
        "pog-schur-complement-a",
    ),
    (
        "ch30b_induced_acceleration.qmd",
        r"\mathcal H_M&=M^{-1}-M^{-1}J_c^{\mathsf T}K_c^{-1}J_cM^{-1}",
        r"P&=M^{-1}-M^{-1}J_c^{\mathsf T}K_c^{-1}J_cM^{-1}",
        "pog-constrained-operator-p",
    ),
    (
        "ch30b_induced_acceleration.qmd",
        r"Write $H=M^{-1}$",
        r"Write $W=M^{-1}$",
        "pog-inverse-inertia-operator-w",
    ),
)

#: A superseded spelling on one line is caught whatever the math delimiters do.
SYNTHETIC: tuple[tuple[str, str], ...] = (
    (r"\begin{bmatrix}M&-A^T\\A&0\end{bmatrix}", "pog-kkt-saddle-a"),
    (r"its power $\lambda^T Av$ is zero", "pog-constraint-power-a-v"),
    (r"Because $Av=0$, the constraint is stationary", "pog-constraint-null-condition-a"),
    (r"The acceleration constraint is $Aa=b$", "pog-acceleration-constraint-a-a"),
    (r"With $A=(0,0,1)$, its equations are", "pog-constraint-jacobian-definition-a"),
)

CANONICAL: tuple[str, ...] = (
    r"M\ddot q&=Q+J_c^{\mathsf T}\lambda,\\",
    r"K_c=J_cM^{-1}J_c^{\mathsf T}",
    r"\mathcal H_M&=M^{-1}-M^{-1}J_c^{\mathsf T}K_c^{-1}J_cM^{-1}",
    r"J_c\ddot q&=b",
    r"J_c v=0",
    r"\lambda^T J_c v=0",
    r"W=\operatorname{diag}(w)",
    r"P_W=I-J^+J",
)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _clone(tmp_path: Path) -> Path:
    """A throwaway tree carrying only what the guard reads."""
    root = tmp_path / "clone"
    for directory in (QUARTO_DIR, CHAPTERS_DIR):
        shutil.copytree(REPO_ROOT / directory, root / directory)
    shutil.copy(REPO_ROOT / "NOTATION.md", root / "NOTATION.md")
    return root


def _rule_ids(name: str, text: str) -> set[str]:
    return {finding.rule_id for finding in audit_chapter_text(name, text)}


def _write(root: Path, relative: str, text: str) -> None:
    (root / relative).write_text(text, encoding="utf-8")


class TestRuleTable:
    def test_rule_ids_are_unique_and_each_carries_a_fix(self) -> None:
        ids = rule_ids()
        assert len(ids) == len(set(ids)) == len(RULES)
        assert len(ids) >= 8
        for rule in RULES:
            assert rule.message.strip()
            assert rule.fix.strip()

    def test_notation_md_still_reserves_the_contract_glyphs(self) -> None:
        assert verify_notation_md_contract(REPO_ROOT / "NOTATION.md") is None
        with pytest.raises(NotationContractError, match="Constraint Jacobian"):
            verify_notation_md_contract(None, raw_text="# nothing\n")


class TestCurrentSources:
    def test_repo_slice_passes_only_through_declared_deferrals(self) -> None:
        report = audit_repo_slice(REPO_ROOT)
        assert not report.findings, report.findings
        assert report.passed
        assert {hit.path for hit in report.deferred} == {pin.path for pin in DEFERRED_SOURCES}
        assert len(report.deferred) == sum(pin.occurrences for pin in DEFERRED_SOURCES)

    def test_each_pin_still_matches_the_measured_bytes(self) -> None:
        for pin in DEFERRED_SOURCES:
            path = REPO_ROOT / pin.path
            assert path.is_file(), pin.path
            assert _digest(path) == pin.sha256, f"pin expired for {pin.path}"

    def test_the_source_floor_is_within_the_judged_tree(self) -> None:
        assert audit_repo_slice(REPO_ROOT, min_sources=MIN_SOURCES).passed

    @pytest.mark.parametrize("path", [pin.path for pin in DEFERRED_SOURCES])
    def test_a_pin_that_no_longer_describes_a_live_violation_is_refused(self, path: str) -> None:
        hits = audit_chapter_text(Path(path).name, (REPO_ROOT / path).read_text("utf-8"))
        pin = next(item for item in DEFERRED_SOURCES if item.path == path)
        assert len(hits) == pin.occurrences
        assert {hit.rule_id for hit in hits} == pin.rules


class TestNonVacuity:
    @pytest.mark.parametrize(("source", "canonical", "superseded", "rule_id"), DRIFTS)
    def test_reintroduced_drift_is_a_finding(
        self, source: str, canonical: str, superseded: str, rule_id: str
    ) -> None:
        text = (REPO_ROOT / QUARTO_DIR / source).read_text(encoding="utf-8")
        assert canonical in text, canonical
        assert rule_id in _rule_ids(source, text.replace(canonical, superseded, 1))

    @pytest.mark.parametrize(("line", "rule_id"), SYNTHETIC)
    def test_synthetic_superseded_line_is_a_finding(self, line: str, rule_id: str) -> None:
        assert rule_id in _rule_ids(NAME, f"# Chapter\n\n$$\n{line}\n$$\n")

    @pytest.mark.parametrize("line", CANONICAL)
    def test_canonical_spellings_are_clean(self, line: str) -> None:
        assert not _rule_ids(NAME, f"# Chapter\n\n$$\n{line}\n$$\n")

    def test_frontmatter_and_code_fences_are_not_judged(self) -> None:
        text = "---\ntitle: x\nmath: M&-A^T\\\\A&0\n---\n\n```python\nA = M**-1\n```\n"
        assert _rule_ids(NAME, text) == set()

    def test_unbalanced_display_delimiters_cannot_hide_a_violation(self) -> None:
        """Measured: the shared span extractor skips Ch. 6's KKT line; this guard must not."""
        text = "$$\na$$\n\\begin{bmatrix}M&-A^T\\\\A&0\\end{bmatrix}\n"
        assert "pog-kkt-saddle-a" in _rule_ids(NAME, text)


class TestReportContract:
    def _finding(self, line: int = 3, path: str = "ch08_x.qmd") -> NotationFinding:
        return NotationFinding(path, line, "pog-kkt-saddle-a", "M&-A^T", "message")

    def test_passed_is_derived_and_never_supplied(self) -> None:
        assert ConstraintOperatorReport(findings=(), deferred=()).passed
        assert not ConstraintOperatorReport(findings=(self._finding(),), deferred=()).passed
        with pytest.raises(TypeError, match="passed"):
            ConstraintOperatorReport(findings=(), passed=True)  # type: ignore[call-arg]

    def test_unordered_findings_are_refused(self) -> None:
        with pytest.raises(NotationContractError, match="sorted"):
            ConstraintOperatorReport(
                findings=(self._finding(2, "ch09_b.qmd"), self._finding(1, "ch08_x.qmd")),
                deferred=(),
            )

    def test_an_undeclared_deferral_is_refused(self) -> None:
        with pytest.raises(NotationContractError, match="undeclared"):
            ConstraintOperatorReport(findings=(), deferred=(self._finding(3, "ch99_other.qmd"),))


class TestDbcInputs:
    @pytest.mark.parametrize(
        "bad", [True, False, 0, -1, 2.5, float("nan"), float("inf"), "60", None]
    )
    def test_min_sources_rejects_bool_nan_range_and_type(self, bad: object) -> None:
        with pytest.raises(NotationContractError):
            audit_repo_slice(REPO_ROOT, min_sources=bad)

    def test_repo_root_must_be_a_directory(self, tmp_path: Path) -> None:
        with pytest.raises(NotationContractError, match="directory"):
            audit_repo_slice(tmp_path / "nowhere")

    @pytest.mark.parametrize(
        ("name", "text", "message"),
        (
            (NAME, b"bytes", "str"),
            (NAME, "", "non-empty"),
            ("glossary.md", "$Aa=b$\n", "chapter"),
        ),
    )
    def test_bad_chapter_input_raises(self, name: str, text: object, message: str) -> None:
        with pytest.raises(NotationContractError, match=message):
            audit_chapter_text(name, text)  # type: ignore[arg-type]

    def test_a_tree_missing_a_pinned_source_is_refused(self, tmp_path: Path) -> None:
        root = _clone(tmp_path)
        (root / DEFERRED_SOURCES[0].path).unlink()
        with pytest.raises(NotationContractError, match="pinned"):
            audit_repo_slice(root)


class TestPinContract:
    def _pin(self, **overrides: object) -> DeferredSource:
        args: dict[str, object] = {
            "path": f"{QUARTO_DIR}/ch06_zero_torque_counterfactual.qmd",
            "sha256": "a" * 64,
            "occurrences": 2,
            "rules": frozenset({"pog-kkt-saddle-a"}),
        }
        args.update(overrides)
        return DeferredSource(**args)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("overrides", "message"),
        (
            ({"path": "  "}, "path"),
            ({"reason": ""}, "reason"),
            ({"sha256": "z" * 64}, "hex"),
            ({"sha256": "abc"}, "64 lowercase hex"),
            ({"occurrences": True}, "occurrences"),
            ({"occurrences": 0}, "positive"),
            ({"occurrences": 1.5}, "occurrences"),
            ({"rules": frozenset()}, "rules"),
            ({"rules": frozenset({"nope"})}, "rules"),
            ({"rules": ("pog-kkt-saddle-a",)}, "rules"),
        ),
    )
    def test_a_pin_that_cannot_be_verified_is_refused(
        self, overrides: dict[str, object], message: str
    ) -> None:
        with pytest.raises(NotationContractError, match=message):
            self._pin(**overrides)

    def test_the_committed_pins_are_constructible_and_distinct(self) -> None:
        assert len(DEFERRED_SOURCES) == 4
        assert len({pin.path for pin in DEFERRED_SOURCES}) == len(DEFERRED_SOURCES)

    def test_a_list_instead_of_a_tuple_is_refused(self) -> None:
        with pytest.raises(NotationContractError, match="tuple"):
            ConstraintOperatorReport(findings=[], deferred=())  # type: ignore[arg-type]
        with pytest.raises(NotationContractError, match="NotationFinding"):
            ConstraintOperatorReport(findings=("nope",), deferred=())  # type: ignore[arg-type]

    def test_notation_contract_needs_a_readable_source(self) -> None:
        with pytest.raises(NotationContractError, match="path or raw_text"):
            verify_notation_md_contract()
        with pytest.raises(NotationContractError, match="missing reservation source"):
            verify_notation_md_contract(REPO_ROOT / "absent-notation.md")


class TestDeferralCannotRot:
    def test_editing_a_pinned_source_without_the_rename_expires_it(self, tmp_path: Path) -> None:
        root = _clone(tmp_path)
        relative = f"{QUARTO_DIR}/ch08_triple_pendulum.qmd"
        body = (root / relative).read_text(encoding="utf-8")
        edited = body.replace("the coupled solve", "the coupled solver", 1)
        assert edited != body
        _write(root, relative, edited)
        report = audit_repo_slice(root)
        assert not report.passed
        assert "pog-deferral-expired" in {finding.rule_id for finding in report.findings}

    def test_the_completed_rename_clears_the_deferral(self, tmp_path: Path) -> None:
        root = _clone(tmp_path)
        relative = f"{QUARTO_DIR}/ch08_triple_pendulum.qmd"
        body = (root / relative).read_text(encoding="utf-8")
        for old, new in (
            (r"With $A=(0,0,1)$", r"With $J_c=(0,0,1)$"),
            (r"M&-A^T\\A&0", r"M&-J_c^T\\J_c&0"),
            (
                r"Because $Av=0$, its power $\lambda^T Av$",
                r"Because $J_c v=0$, its power $\lambda^T J_c v$",
            ),
            (r"=A^T\lambda$", r"=J_c^T\lambda$"),
        ):
            assert old in body, old
            body = body.replace(old, new, 1)
        _write(root, relative, body)
        report = audit_repo_slice(root)
        assert report.passed, report.findings
        assert not any(
            finding.path.endswith("ch08_triple_pendulum.qmd") for finding in report.findings
        )
        assert not any(hit.path.endswith("ch08_triple_pendulum.qmd") for hit in report.deferred)


class TestCli:
    def test_exit_codes(self, tmp_path: Path) -> None:
        root = _clone(tmp_path)
        assert main(["--repo-root", str(root)]) == 0
        relative = f"{QUARTO_DIR}/ch09_parallel_mechanisms.qmd"
        _write(
            root,
            relative,
            (root / relative).read_text(encoding="utf-8")
            + "\n$$\nM\\ddot q=Q+A^{\\mathsf T}\\lambda\n$$\n",
        )
        assert main(["--repo-root", str(root)]) == 1
        assert main(["--repo-root", str(tmp_path / "nowhere")]) == 2
        broken = _clone(tmp_path / "broken")
        _write(broken, "NOTATION.md", "# nothing\n")
        assert main(["--repo-root", str(broken)]) == 2

    def test_optimized_python_still_fails_closed(self, tmp_path: Path) -> None:
        root = _clone(tmp_path)
        relative = f"{QUARTO_DIR}/ch09_parallel_mechanisms.qmd"
        _write(root, relative, (root / relative).read_text(encoding="utf-8") + "\n$Av=0$\n")
        proc = subprocess.run(
            [
                sys.executable,
                "-O",
                "-m",
                "src.tools.pog_constraint_operator_notation",
                "--repo-root",
                str(root),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert proc.returncode == 1  # explicit raises, never bare asserts
