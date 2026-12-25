"""Failing-first contract for the PoG free (couple) moment (Refs #5597, pog-b F5).

The contact couple a force plate cannot reduce to a point force is written three ways with no
canonical row: Ch. 14 adds it to a moment balance as ``\\mu_k`` (the kinetic friction
coefficient in Ch. 29/32), Ch. 15 calls it ``M_{C,z}`` and Ch. 18 ``T_{\\rm free}``. The
harmonisation edits claim-audit-bound sources and cannot be signed from an implementation lane,
so this slice pins the measured aliases to exact line digests and fails closed on any further
alias, any pin that moves, and a declaration pasted without the rename
(``src.tools.pog_free_moment_notation``).
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.tools.pog_ch10_ch24_27_notation import (
    NotationContractError,
    NotationFinding,
    extract_math_spans,
)
from src.tools.pog_free_moment_notation import (
    _FRICTION_TERM,
    CANONICAL,
    CANONICAL_GLYPH,
    DEFERRED_PINS,
    FREE_MOMENT_DECLARATION_PIN_SHA256,
    QUARTO_DIR,
    SECTION_HEADING,
    AuditReport,
    _normalize_display_fences,
    audit_chapter_text,
    audit_repo_slice,
    main,
    render_free_moment_declaration_section,
    validate_sha256_digest,
    validate_source_line,
    verify_notation_md_free_moment_declaration,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CH14 = f"{QUARTO_DIR}/ch14_complete_swing.qmd"
CH15 = f"{QUARTO_DIR}/ch15_ground_reaction_forces.qmd"
CH18 = f"{QUARTO_DIR}/ch18_inverse_dynamics_parallel.qmd"
CH32 = f"{QUARTO_DIR}/ch32_putting.qmd"
#: (path, line, rule_id) measured on ``origin/main`` at 39b6d954c.
MEASURED: tuple[tuple[str, int, str], ...] = (
    (CH14, 176, "pog-free-moment-couple-as-mu"),
    (CH15, 87, "pog-free-moment-cop-residual-alias"),
    (CH15, 92, "pog-free-moment-cop-residual-alias"),
    (CH15, 100, "pog-free-moment-cop-residual-alias"),
    (CH15, 674, "pog-free-moment-cop-residual-alias"),
    (CH18, 506, "pog-free-moment-tension-slot-alias"),
    (CH18, 509, "pog-free-moment-tension-slot-alias"),
    (CH18, 514, "pog-free-moment-tension-slot-alias"),
)
ALIAS_RULES = {rule for _, _, rule in MEASURED}
RENAMED = ("M_{C,z}&=M_z", r"M_z^{\text{res}}&=M_z")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _live(rel: str) -> str:
    return _read(REPO_ROOT / rel)


def _repo(tmp_path: Path, **overrides: str) -> Path:
    root = tmp_path / "repo"
    (root / QUARTO_DIR).mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO_ROOT / "NOTATION.md", root / "NOTATION.md")
    for rel in (CH14, CH15, CH18, CH32):
        (root / rel).write_text(overrides.get(rel, _live(rel)), encoding="utf-8")
    return root


def _keys(findings) -> set[tuple[str, int, str]]:
    return {(f.path, f.line, f.rule_id) for f in findings}


def _spans(rel: str):
    return extract_math_spans("\n".join(_normalize_display_fences(_live(rel).splitlines())) + "\n")


def _edited(rel: str, line: int) -> str:
    lines = _live(rel).splitlines()
    lines[line - 1] = lines[line - 1] + " "
    return "\n".join(lines) + "\n"


def _finding(line: int = 176, rule: str = "pog-free-moment-couple-as-mu") -> NotationFinding:
    return NotationFinding(CH14, line, rule, CANONICAL_GLYPH, "message")


class TestMeasuredRepo:
    def test_live_scan_defers_exactly_the_measured_aliases(self) -> None:
        report = audit_repo_slice(REPO_ROOT)
        assert report.passed, report.findings
        assert report.declaration == "pending"
        assert _keys(report.deferred) == set(MEASURED)
        assert len(DEFERRED_PINS) == len(MEASURED)

    def test_every_pin_digests_one_live_line(self) -> None:
        for pin in DEFERRED_PINS:
            assert pin.rule_id in ALIAS_RULES and pin.reason
            line = _live(pin.path).splitlines()[pin.line - 1]
            assert hashlib.sha256(line.encode()).hexdigest() == pin.line_sha256, pin.line

    def test_attribute_closed_display_blocks_are_scanned(self) -> None:
        ch18 = _live(CH18).splitlines()
        assert ch18[514].startswith("$$ {#")
        assert _normalize_display_fences(ch18)[514] == "$$"
        deferred = _keys(audit_repo_slice(REPO_ROOT).deferred)
        assert (CH18, 514, "pog-free-moment-tension-slot-alias") in deferred
        assert (CH15, 674, "pog-free-moment-cop-residual-alias") in deferred

    def test_canonical_slot_free_and_friction_meaning_declared(self) -> None:
        used = [
            p.name for p in Path(REPO_ROOT / QUARTO_DIR).glob("*.qmd") if CANONICAL.search(_read(p))
        ]
        assert used == []
        assert sum(len(_FRICTION_TERM.findall(s.content)) for s in _spans(CH32)) >= 4


class TestExpiry:
    def test_renaming_one_alias_expires_only_that_pin(self, tmp_path: Path) -> None:
        body = _live(CH15).replace(*RENAMED, 1)
        report = audit_repo_slice(_repo(tmp_path, **{CH15: body}))
        assert not report.passed
        assert _keys(report.findings) == {(CH15, 87, "pog-deferral-expired")}
        assert {f.line for f in report.deferred if f.path == CH15} == {92, 100, 674}

    def test_editing_a_pinned_line_by_one_byte_expires_it(self, tmp_path: Path) -> None:
        report = audit_repo_slice(_repo(tmp_path, **{CH18: _edited(CH18, 509)}))
        assert _keys(report.findings) == {(CH18, 509, "pog-deferral-expired")}
        assert {f.line for f in report.deferred if f.path == CH18} == {506, 514}

    def test_an_unpinned_alias_is_a_finding_not_a_deferral(self, tmp_path: Path) -> None:
        body = _live(CH15) + "\nThe plate also reports $T_{\\rm free}$ and $M_{C,x}$.\n"
        report = audit_repo_slice(_repo(tmp_path, **{CH15: body}))
        assert {f.rule_id for f in report.findings} == {
            "pog-free-moment-tension-slot-alias",
            "pog-free-moment-cop-residual-alias",
        }
        assert len({f.line for f in report.findings}) == 1
        assert report.findings[0].line > len(_live(CH15).splitlines())
        assert _keys(report.deferred) == set(MEASURED)

    def test_friction_mu_k_is_not_a_free_moment(self) -> None:
        text = "Under Coulomb friction $\\|\\bm f_{t,k}\\|\\le\\mu_k f_{n,k}$ holds.\n"
        assert audit_chapter_text("ch16_muscle_to_joint_torques.qmd", text) == ()


class TestCanonicalSlot:
    def test_an_uncued_canonical_glyph_is_a_finding(self) -> None:
        text = f"Substituting ${CANONICAL_GLYPH}=7$ N m gives it.\n"
        found = audit_chapter_text("ch20_x.qmd", text)
        assert [f.rule_id for f in found] == ["pog-free-moment-canonical-undeclared"]

    def test_a_cued_canonical_glyph_is_clean(self) -> None:
        text = f"The free moment is ${CANONICAL_GLYPH}$, whose $z$ part is 8 N m.\n"
        assert audit_chapter_text("ch20_x.qmd", text) == ()

    def test_declaring_the_section_without_the_rename_is_a_finding(self, tmp_path: Path) -> None:
        root = _repo(tmp_path)
        notation = _read(root / "NOTATION.md")
        section = render_free_moment_declaration_section()
        (root / "NOTATION.md").write_text(f"{notation}\n{section}", encoding="utf-8")
        report = audit_repo_slice(root)
        assert report.declaration == "declared"
        assert not report.passed
        assert _keys(report.deferred) == set()
        assert {f.rule_id for f in report.findings} == ALIAS_RULES


class TestDeclarationPin:
    def test_live_notation_md_is_pending_its_signed_digest(self) -> None:
        raw = (REPO_ROOT / "NOTATION.md").read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == FREE_MOMENT_DECLARATION_PIN_SHA256
        with pytest.raises(NotationContractError, match="pending"):
            verify_notation_md_free_moment_declaration(raw.decode("utf-8"), notation_sha256=digest)

    def test_a_moved_digest_without_the_section_expires_the_pin(self) -> None:
        with pytest.raises(NotationContractError, match="pin-expired"):
            verify_notation_md_free_moment_declaration("# Notes\n", notation_sha256="f" * 64)

    def test_a_duplicated_heading_is_refused(self) -> None:
        section = render_free_moment_declaration_section()
        with pytest.raises(NotationContractError, match="at most one"):
            verify_notation_md_free_moment_declaration(section + section, notation_sha256="f" * 64)

    def test_a_section_missing_the_canonical_row_is_refused(self) -> None:
        body = "\n".join(
            line
            for line in render_free_moment_declaration_section().splitlines()
            if line != SECTION_HEADING and CANONICAL_GLYPH not in line
        )
        with pytest.raises(NotationContractError, match="canonical"):
            text = f"{SECTION_HEADING}\n{body}\n"
            verify_notation_md_free_moment_declaration(text, notation_sha256="f" * 64)

    def test_rendered_section_declares_canonical_and_retired_forms(self) -> None:
        section = render_free_moment_declaration_section()
        assert section.startswith(SECTION_HEADING)
        for expected in ("\\mu_k", "M_{C,z}", "T_{\\rm free}", CANONICAL_GLYPH, "5597"):
            assert expected in section, expected
        assert verify_notation_md_free_moment_declaration(section, notation_sha256="f" * 64)


class TestContractInputs:
    @pytest.mark.parametrize("value", (True, None, "4", 0, -2, 1.5, float("nan"), float("inf")))
    def test_bad_line_numbers_are_refused(self, value: object) -> None:
        with pytest.raises(NotationContractError):
            validate_source_line(value)

    def test_line_beyond_the_source_is_refused(self) -> None:
        assert validate_source_line(20, total=20) == 20
        with pytest.raises(NotationContractError, match="beyond"):
            validate_source_line(21, total=20)

    @pytest.mark.parametrize("value", (True, None, 5, "a" * 63, "z" * 64, " " * 64, "", "g" * 64))
    def test_bad_digests_are_refused(self, value: object) -> None:
        with pytest.raises(NotationContractError):
            validate_sha256_digest(value)

    def test_digest_is_case_insensitive_but_hex_only(self) -> None:
        assert validate_sha256_digest("A" * 63 + "f") == "a" * 63 + "f"

    @pytest.mark.parametrize(
        ("name", "text", "message"),
        (
            ("ch14_x.qmd", b"bytes", "str"),
            ("ch14_x.qmd", "   ", "non-empty"),
            (None, "body\n", "str"),
        ),
    )
    def test_bad_chapter_input_raises(self, name: object, text: object, message: str) -> None:
        with pytest.raises(NotationContractError, match=message):
            audit_chapter_text(name, text)  # type: ignore[arg-type]

    @pytest.mark.parametrize("root", ("not-a-path", Path("no/such/dir")))
    def test_bad_repo_root_is_refused(self, root: object) -> None:
        with pytest.raises(NotationContractError):
            audit_repo_slice(root)  # type: ignore[arg-type]

    def test_missing_pinned_chapter_is_refused(self, tmp_path: Path) -> None:
        root = _repo(tmp_path)
        (root / CH15).unlink()
        with pytest.raises(NotationContractError, match="vacuous"):
            audit_repo_slice(root)

    def test_held_paths_are_never_judged(self, tmp_path: Path) -> None:
        root = _repo(tmp_path)
        held = root / QUARTO_DIR / "ch15_shaft_memory.qmd"
        held.write_text("A held chapter with $M_{C,z}$ and $T_{\\rm free}$.\n", encoding="utf-8")
        assert audit_repo_slice(root).passed


class TestReportContract:
    def test_passed_is_derived_and_forgery_refused(self) -> None:
        assert AuditReport(findings=()).passed
        assert not AuditReport(findings=(_finding(),)).passed
        with pytest.raises(TypeError, match="passed"):
            AuditReport(findings=(), passed=True)  # type: ignore[call-arg]
        with pytest.raises(NotationContractError, match="tuple"):
            AuditReport(findings=[_finding()])  # type: ignore[arg-type]
        with pytest.raises(NotationContractError, match="pog-free-moment-"):
            AuditReport(findings=(_finding(rule="pog-ch29-damping-c"),))
        with pytest.raises(NotationContractError, match="sorted"):
            AuditReport(findings=(_finding(line=200), _finding(line=198)))
        with pytest.raises(NotationContractError, match="undeclared"):
            AuditReport(findings=(), deferred=(_finding(line=400),))
        with pytest.raises(NotationContractError, match="declaration"):
            AuditReport(findings=(), declaration="signed")


class TestCli:
    def test_cli_clean_zero_drift_one_contract_two(self, tmp_path: Path) -> None:
        assert main(["--repo-root", str(_repo(tmp_path))]) == 0
        assert main(["--repo-root", str(_repo(tmp_path, **{CH18: _edited(CH18, 509)}))]) == 1
        broken = _repo(tmp_path)
        (broken / "NOTATION.md").write_text("# nothing\n", encoding="utf-8")
        assert main(["--repo-root", str(broken)]) == 2

    def test_optimized_python_still_fails_closed(self, tmp_path: Path) -> None:
        body = _live(CH15).replace(*RENAMED, 1)
        root = _repo(tmp_path, **{CH15: body})
        module = "src.tools.pog_free_moment_notation"
        proc = subprocess.run(
            [sys.executable, "-O", "-m", module, "--repo-root", str(root)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 1  # explicit raises, never bare asserts
