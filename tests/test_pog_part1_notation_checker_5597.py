"""Failing-first offline TDD & DbC suite for #5597 Part I notation checker."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

from src.tools.pog_part1_notation_checker import (
    CANONICAL_G0_MPS2,
    PART1_CHAPTER_IDS,
    ForbiddenPathError,
    Part1ContractError,
    Part1Finding,
    assert_no_forbidden_paths,
    check_chapter_text,
    check_part1_chapters,
    load_notation_contract,
    main,
    validate_g0_scalar,
    verify_part1_report,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECKER_SRC = REPO_ROOT / "src" / "tools" / "pog_part1_notation_checker.py"
GRAVITY_M_S2 = 9.81
RESERVED_22 = (
    "x",
    "f",
    "G",
    "u",
    "M",
    "q",
    "qdot",
    "h",
    "z",
    "p",
    "tau",
    "C",
    "g",
    "B",
    "ad",
    "Ba",
    "W",
    "Uset",
    "eps",
    "J",
    "v",
    "lam",
)


def _seed_repo(root: Path, chapters: dict[str, str]) -> Path:
    (root / "NOTATION.md").write_text(
        "# Notation\ng(q) potential gradient; G(x) input map; g_0 = 9.80665 m/s^2.\n",
        encoding="utf-8",
    )
    reg = root / "data" / "agent" / "symbol_registry.json"
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(
        json.dumps(
            {
                "schema_version": "affinedrift/notation-symbol-registry/v1",
                "symbols": {k: {} for k in RESERVED_22},
            }
        ),
        encoding="utf-8",
    )
    qdir = root / "articles" / "The_Physics_of_Golf" / "quarto"
    qdir.mkdir(parents=True, exist_ok=True)
    for fname, body in chapters.items():
        (qdir / fname).write_text(body, encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("chapter_id", "text", "expected_rule", "expected_line"),
    [
        (
            "ch08",
            "---\ntitle: Ch8\n---\n$$c_3 = L_3/2$$\n$$c_3 = \\beta\\sin(q_2+q_3)v_1^2$$\n",
            "P1_CH08_C3_COLLISION",
            4,
        ),
        ("ch03", "Line 1\n$$M\\ddot{q} + h + G = \\tau$$\n", "P1_GRAVITY_UPPER_G", 2),
        (
            "ch04",
            f"```python\ng = {GRAVITY_M_S2}\n```\n"
            f"Scalar gravity $g = {GRAVITY_M_S2}\\,\\mathrm{{m/s^2}}$.\n",
            "P1_GRAVITY_BARE_G_SCALAR",
            4,
        ),
        (
            "ch03",
            "Link params $M_1 = 2.0$, $M_2 = 1.5$, $L_{1,cm} = 0.25$.\n",
            "P1_LEGACY_MASS_COM",
            1,
        ),
        (
            "ch09b",
            "Holonomic constraint $$A(q)\\dot{q} = 0$$\n",
            "P1_OVERLOADED_A_JACOBIAN_SCHUR",
            1,
        ),
        (
            "ch09",
            "Schur complement $$A = J_c M^{-1} J_c^\\top$$\n",
            "P1_OVERLOADED_A_JACOBIAN_SCHUR",
            1,
        ),
    ],
)
def test_part1_rules_catch_exact_collisions_and_lines(
    chapter_id: str, text: str, expected_rule: str, expected_line: int
) -> None:
    findings = check_chapter_text(chapter_id, f"{chapter_id}_test.qmd", text)
    assert any(f.rule_id == expected_rule and f.line == expected_line for f in findings)


def test_clean_part1_chapters_pass_and_exclude_ch05_and_part4(tmp_path: Path) -> None:
    clean = (
        "---\ntitle: Clean\n---\n"
        "$$M(q)\\dot{v} + c(q,v) + g(q) = B(q)u + J_c(q)^\\top\\lambda$$\n"
        "Parameters $m_1, m_2, r_1, r_3 = L_3/2$, $g_0 = 9.80665$, $W = J_c M^{-1} J_c^\\top$.\n"
    )
    files = {f"{cid}_sample.qmd": clean for cid in PART1_CHAPTER_IDS}
    files["ch05_double_pendulum.qmd"] = f"$$g = {GRAVITY_M_S2}, A = K_{{11}}^{{-1}}$$\n"
    files["ch25_rl.qmd"] = "$$G(x) = g$$\n"
    _seed_repo(tmp_path, files)
    report = check_part1_chapters(tmp_path)
    assert report.passed is True
    assert report.checked_chapters == PART1_CHAPTER_IDS
    assert report.passed_count == 6
    assert report.pass_rate == 1.0
    assert report.findings == ()
    assert main(["--repo-root", str(tmp_path)]) == 0


@pytest.mark.parametrize(
    "bad_val",
    [
        True,
        False,
        float("nan"),
        float("inf"),
        float("-inf"),
        -GRAVITY_M_S2,
        0.0,
        25.0,
        "9.80665",
        None,
        GRAVITY_M_S2 + 0j,
    ],
)
def test_validate_g0_scalar_rejects_invalid_numeric_inputs(bad_val: object) -> None:
    with pytest.raises(Part1ContractError):
        validate_g0_scalar(bad_val)  # type: ignore[arg-type]


def test_validate_g0_scalar_accepts_canonical_and_rejects_bad_rtol() -> None:
    """Validate relative tolerance handling for canonical gravitational acceleration."""
    assert validate_g0_scalar(9.80665) == CANONICAL_G0_MPS2
    assert math.isclose(validate_g0_scalar(GRAVITY_M_S2, rtol=1e-3), GRAVITY_M_S2, rel_tol=1e-12)
    with pytest.raises(Part1ContractError):
        validate_g0_scalar(GRAVITY_M_S2)
    for bad_rtol in (True, False, 0.0, -1e-3, 1.0, 2.0, float("nan"), float("inf"), "1e-3", None):
        with pytest.raises(Part1ContractError):
            validate_g0_scalar(9.80665, rtol=bad_rtol)  # type: ignore[arg-type]


def test_mass_matrix_entries_and_multi_digit_subscripts_are_not_flagged() -> None:
    """Ensure balanced subscript matching avoids false positives on M_{11}..M_{22} and c_{31}."""
    assert (
        check_chapter_text("ch03", "ch03.qmd", "$M_{11}(\\theta_2)$, $M_{12}$, $M_{21}$, $M_{22}$")
        == ()
    )
    assert (
        check_chapter_text("ch04", "ch04.qmd", "$1/M_{11}$ and $M_{12}\\ddot q_2$ and $M_12$") == ()
    )
    assert check_chapter_text("ch08", "ch08.qmd", "$c_{31}^2 = 1$, $c_30 = 2$") == ()
    findings = check_chapter_text("ch03", "ch03.qmd", "Legacy $L_{i,\\text{cm}}$ and $M_{1}$.\n")
    assert any(f.rule_id == "P1_LEGACY_MASS_COM" and f.line == 1 for f in findings)


def test_real_repo_part1_chapters_avoid_mass_matrix_false_positives() -> None:
    """Verify real AffineDrift Part I scan validates contract and has no M_{ij} false positives."""
    report = check_part1_chapters(REPO_ROOT)
    assert verify_part1_report(report) == report
    assert all("M_{1" not in f.snippet and "M_{2" not in f.snippet for f in report.findings)
    clean_chapters = {"ch04", "ch07", "ch08", "ch09", "ch09b"}
    assert not any(f.chapter_id in clean_chapters for f in report.findings)


def test_verify_part1_report_accepts_valid_serialized_record() -> None:
    """Accept a valid serialized mapping whose verdict matches recomputed inputs."""
    finding_dict = {
        "chapter_id": "ch03",
        "rel_path": "ch03.qmd",
        "line": 12,
        "rule_id": "P1_LEGACY_MASS_COM",
        "snippet": "$M_1 = 2.0$",
    }
    record: dict[str, object] = {
        "checked_chapters": list(PART1_CHAPTER_IDS),
        "passed_count": 5,
        "pass_rate": 5.0 / 6.0,
        "findings": [finding_dict],
        "passed": False,
    }
    verified = verify_part1_report(record)
    assert verified.passed is False
    assert verified.passed_count == 5
    assert len(verified.findings) == 1


@pytest.mark.parametrize(
    "forged",
    [
        {
            "checked_chapters": PART1_CHAPTER_IDS,
            "passed_count": 6,
            "pass_rate": 1.0,
            "findings": (Part1Finding("ch03", "ch03.qmd", 1, "P1_LEGACY_MASS_COM", "$M_1$"),),
            "passed": True,
        },
        {
            "checked_chapters": PART1_CHAPTER_IDS,
            "passed_count": 6,
            "pass_rate": 1.0,
            "findings": (),
            "passed": False,
        },
        {
            "checked_chapters": PART1_CHAPTER_IDS,
            "passed_count": 5,
            "pass_rate": 1.0,
            "findings": (Part1Finding("ch03", "ch03.qmd", 1, "P1_LEGACY_MASS_COM", "$M_1$"),),
            "passed": False,
        },
        {
            "checked_chapters": PART1_CHAPTER_IDS,
            "passed_count": True,
            "pass_rate": 1.0,
            "findings": (),
            "passed": True,
        },
        {
            "checked_chapters": PART1_CHAPTER_IDS,
            "passed_count": 6,
            "pass_rate": float("nan"),
            "findings": (),
            "passed": True,
        },
        {
            "checked_chapters": ("ch03",),
            "passed_count": 1,
            "pass_rate": 1.0,
            "findings": (),
            "passed": True,
        },
    ],
)
def test_verify_part1_report_rejects_forged_records(forged: dict[str, object]) -> None:
    """Reject any forged report whose verdict disagrees with recomputed inputs."""
    with pytest.raises(Part1ContractError):
        verify_part1_report(forged)


def test_load_notation_contract_validates_list_registry(tmp_path: Path) -> None:
    """Reject malformed or incomplete list-format symbol_registry.json files."""
    _seed_repo(tmp_path, {})
    reg = tmp_path / "data" / "agent" / "symbol_registry.json"
    reg.write_text(
        json.dumps(
            {"schema": "affinedrift/notation-symbol-registry/v1", "symbols": [{"symbol": "g"}]}
        ),
        encoding="utf-8",
    )
    with pytest.raises(Part1ContractError):
        load_notation_contract(tmp_path)
    reg.write_text(
        json.dumps(
            {
                "schema": "affinedrift/notation-symbol-registry/v1",
                "symbols": [{"symbol": s} for s in ("g", "G", "M", "J", "c", "h", "g")],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(Part1ContractError):
        load_notation_contract(tmp_path)


@pytest.mark.parametrize(
    "held_path",
    [
        "articles/The_Physics_of_Golf/quarto/ch08_triple_pendulum.qmd",
        "NOTATION.md",
        "research/alpha-war/notes.qmd",
        "articles/The_Physics_of_Golf/_ch06bbb_forward_modal_shaft.qmd",
        "articles/The_Physics_of_Golf/ch15_shaft_memory.qmd",
        "_quarto.yml",
    ],
)
def test_forbidden_paths_and_zero_bare_assert_in_source(held_path: str) -> None:
    with pytest.raises(ForbiddenPathError):
        assert_no_forbidden_paths((held_path,))
    tree = ast.parse(CHECKER_SRC.read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]


def test_cli_exit_codes_for_violations_and_contract_error(tmp_path: Path) -> None:
    _seed_repo(
        tmp_path, {f"{cid}_sample.qmd": f"$$g = {GRAVITY_M_S2}$$\n" for cid in PART1_CHAPTER_IDS}
    )
    assert main(["--repo-root", str(tmp_path)]) == 1
    assert main(["--repo-root", str(tmp_path / "missing")]) == 2
