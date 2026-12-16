"""Failing-first TDD & DbC tests for the AffineDrift#5632 cross-book notation validator."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.validate_cross_book_notation import (
    CanonicalRegistry,
    NotationContractError,
    assert_no_held_paths_touched,
    audit_qmd_surface,
    load_canonical_symbols,
    verify_parameter_parity,
)

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "validate_cross_book_notation.py"
# Fixtures mirror the real NOTATION.md / PARAMETERS.md formats: bold or $-wrapped symbols,
# the ADR-0062 versioned-identifier table, a "Unit" column and Unicode scientific notation.
NOTATION_TABLE = (
    "# Notation\n\n| Symbol | Quantity | Units |\n| --- | --- | --- |\n"
    "| **$g_0$** | Standard gravitational acceleration | m/s² |\n"
    "| **p** | Linear momentum | kg⋅m/s |\n| $p$ | Model parameters p | — |\n\n"
    "| Identifier | Definition | Closed Form |\n| --- | --- | --- |\n"
    "| `ztcf/1` | pointwise drift | x |\n| `zvcf/2` | canonical control | y |\n"
    "| `zvcf/1` | Read-only legacy alias of `zvbl/1` | Never written by new code |\n"
)
PARAMETERS_TABLE = (
    "# Parameters\n\n| Parameter | Symbol | Unit | Value |\n| --- | --- | --- | --- |\n"
    "| Standard gravity | $g_0$ | m/s² | 9.80665 |\n| Air density (ISA) | $ρ$ | kg/m³ | 1.225 |\n"
    "| Air density (illustrative) | $ρ$ | kg/m³ | 1.2 |\n| Head MOI | $I_h$ | kg·m² | 4.5×10⁻⁴ |\n"
)


def _write_registries(root: Path) -> tuple[Path, Path]:
    notation, parameters = root / "NOTATION.md", root / "PARAMETERS.md"
    notation.write_text(NOTATION_TABLE, encoding="utf-8")
    parameters.write_text(PARAMETERS_TABLE, encoding="utf-8")
    return notation, parameters


def _registry(root: Path) -> CanonicalRegistry:
    return load_canonical_symbols(*_write_registries(root))


def _qmd(root: Path, text: str, name: str = "chapter.qmd") -> Path:
    (path := root / name).write_text(text, encoding="utf-8")
    return path


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_registry_loads_and_fails_closed_on_conflict_missing_or_empty(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    assert registry.identifiers == {"ztcf/1": False, "zvcf/2": False, "zvcf/1": True}
    assert registry.parameters["ρ"].values == (1.225, 1.2)
    assert registry.parameters["I_h"].values == (pytest.approx(4.5e-4, abs=1e-15, rel=0.0),)
    notation, parameters = tmp_path / "NOTATION.md", tmp_path / "PARAMETERS.md"
    with pytest.raises(NotationContractError, match="missing"):
        load_canonical_symbols(tmp_path / "absent.md", parameters)
    conflict = NOTATION_TABLE + "\n| Symbol | Units |\n| - | - |\n| **g_0** | kg |\n"
    notation.write_text(conflict, encoding="utf-8")
    with pytest.raises(NotationContractError, match="duplicate|conflict"):
        load_canonical_symbols(notation, parameters)
    notation.write_text(NOTATION_TABLE, encoding="utf-8")
    parameters.write_text(PARAMETERS_TABLE + "| Rounded g | $g_0$ | m/s² | 9.7 |\n", "utf-8")
    with pytest.raises(NotationContractError, match="duplicate|conflict"):
        load_canonical_symbols(notation, parameters)
    parameters.write_text("# Parameters\n\nNo table here.\n", encoding="utf-8")
    with pytest.raises(NotationContractError, match="no canonical"):
        load_canonical_symbols(notation, parameters)


def test_real_repo_registries_parse_with_explicit_overload_resolution() -> None:
    registry = load_canonical_symbols(REPO / "NOTATION.md", REPO / "PARAMETERS.md")
    assert not [name for name in registry.symbols if "*" in name or "$" in name]
    assert {"θ", "α", "p", "v"} <= registry.symbols.keys()
    assert registry.parameters["ρ"].values == (1.225, 1.2)
    assert registry.parameters["I_h"].values == (pytest.approx(4.5e-4, abs=1e-15, rel=0.0),)
    assert registry.parameters[r"\mu"].values == (pytest.approx(1.789e-5, abs=1e-15, rel=0.0),)
    assert registry.identifiers["zvcf/1"] is True
    assert registry.identifiers["zvcf/2"] is False


def test_audit_flags_raw_link_legacy_and_unknown_identifiers_sorted(tmp_path: Path) -> None:
    text = (
        "See [Notation](../../../NOTATION.md).\nWe persist `ztcf/3` and `zvcf/1`.\n"
        "Calls `zvcf(q)` and `zvcf(q, u)` are not identifier versions.\n"
    )
    findings = audit_qmd_surface(_qmd(tmp_path, text), _registry(tmp_path))
    assert [(f.line_no, f.code, f.symbol) for f in findings] == [
        (1, "RAW_NOTATION_MD_LINK", "NOTATION.md"),
        (2, "LEGACY_IDENTIFIER_USE", "zvcf/1"),
        (2, "UNKNOWN_IDENTIFIER_VERSION", "ztcf/3"),
    ]


def test_audit_flags_reserved_symbol_collision_for_preload_p(tmp_path: Path) -> None:
    qmd = _qmd(tmp_path, "Let $p := m v$ denote linear momentum in this chapter.\n")
    findings = audit_qmd_surface(qmd, _registry(tmp_path))
    assert [(f.code, f.symbol) for f in findings] == [("RESERVED_SYMBOL_COLLISION", "p")]


def test_parameter_parity_enforces_g0_value_and_units(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    # A value that differs from the registry's 9.80665 beyond atol (not a bare rounded g).
    drifted = _qmd(tmp_path, "Using $g_0 = 9.79\\,\\mathrm{m/s^2}$ throughout.\n")
    findings = verify_parameter_parity(drifted, registry, atol=1e-12)
    assert [(f.code, f.symbol) for f in findings] == [("PARAMETER_VALUE_DRIFT", "g_0")]
    unitless = _qmd(tmp_path, "Using $g_0 = 9.80665$ throughout.\n", "unitless.qmd")
    unitless_codes = [f.code for f in verify_parameter_parity(unitless, registry)]
    assert unitless_codes == ["PARAMETER_UNITS_MISSING"]
    rho = _qmd(tmp_path, "Take $ρ = 1.2$ kg/m³ or $ρ = 1.3$ kg/m³.\n", "rho.qmd")
    messages = [f.message for f in verify_parameter_parity(rho, registry)]
    assert messages == ["1.3 not in (1.225, 1.2)"]


def test_parameter_parity_rejects_invalid_tolerance_and_target(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    qmd = _qmd(tmp_path, "text\n")
    for bad in (0.0, -1.0, float("nan"), True):
        with pytest.raises(ValueError, match="atol"):
            verify_parameter_parity(qmd, registry, atol=bad)
    with pytest.raises(ValueError, match="qmd"):
        verify_parameter_parity(tmp_path / "NOTATION.md", registry)


def test_clean_and_legacy_tagged_qmd_pass_with_zero_findings(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    clean = _qmd(
        tmp_path,
        "See [Notation](../../pages/notation.qmd) for canonical definitions.\n"
        "Using $g_0 = 9.80665\\,\\mathrm{m/s^2}$ and `zvcf/2` with `ztcf/1` or `zvcf(q, u)`.\n"
        "Legacy alias `zvcf/1` is deprecated; use `zvcf/2`.\n",
    )
    assert audit_qmd_surface(clean, registry) == []
    assert verify_parameter_parity(clean, registry, atol=1e-12) == []


def test_standing_hold_quarantine_blocks_held_paths() -> None:
    assert_no_held_paths_touched(["scripts/validate_cross_book_notation.py"])
    for held in ("research/alpha-war-thesis/draft.qmd", "src\\affine_control\\option_a_trace.py"):
        with pytest.raises(NotationContractError, match="standing hold"):
            assert_no_held_paths_touched([held])


def test_cli_exit_codes_sorting_and_missing_scan_dir(tmp_path: Path) -> None:
    assert _run_cli("--repo-root", str(tmp_path)).returncode == 2
    assert _run_cli("--no-such-flag").returncode == 2
    _write_registries(tmp_path)
    (tmp_path / "books").mkdir()
    qmd = _qmd(tmp_path / "books", "See [Notation](../pages/notation.qmd) with `zvcf/2`.\n")
    assert _run_cli("--repo-root", str(tmp_path), "--scan-dir", "books").returncode == 0
    qmd.write_text("Broken [Notation](../NOTATION.md) link.\n", encoding="utf-8")
    result = _run_cli("--repo-root", str(tmp_path), "--scan-dir", "books")
    assert result.returncode == 1
    assert "RAW_NOTATION_MD_LINK" in result.stdout
    qmd.write_text("Let $p := m v$ here, $g_0 = 9.7$ m/s².\nLet $p := m v$.\n", "utf-8")
    lines = _run_cli("--repo-root", str(tmp_path), "--scan-dir", "books").stdout.splitlines()
    assert [line.split(" ")[1] for line in lines[:3]] == [
        "PARAMETER_VALUE_DRIFT",
        "RESERVED_SYMBOL_COLLISION",
        "RESERVED_SYMBOL_COLLISION",
    ]
    assert _run_cli("--repo-root", str(tmp_path), "--scan-dir", "no-such-dir").returncode == 2


@pytest.mark.parametrize(
    "cited",
    [
        r"$I_h = 4.5 \times 10^{-4}\,\mathrm{kg\,m^2}$",
        r"$I_h = 4.5\times10^{-4}$ kg·m²",
        r"$I_h = 4.5 \cdot 10^{-4}$ kg·m²",
        "I_h = 4.5×10⁻⁴ kg·m²",
        "I_h = 4.5e-4 kg·m²",
        "I_h = 4.5 × 10^-4 kg·m²",
        "I_h = 4.5 × 10^{−4} kg·m²",
    ],
)
def test_parity_parses_latex_and_unicode_scientific_notation(tmp_path: Path, cited: str) -> None:
    registry = _registry(tmp_path)
    assert verify_parameter_parity(_qmd(tmp_path, f"Take {cited}.\n"), registry) == []


def test_parity_still_flags_drifted_scientific_notation(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    drifted = _qmd(tmp_path, r"Take $I_h = 8.10 \times 10^{-6}$ kg·m²." + "\n")
    findings = verify_parameter_parity(drifted, registry)
    assert [(f.code, f.symbol) for f in findings] == [("PARAMETER_VALUE_DRIFT", "I_h")]
    assert "8.1e-06" in findings[0].message


def test_multi_valued_parameter_unit_conflict_fails_closed(tmp_path: Path) -> None:
    notation, parameters = _write_registries(tmp_path)
    parameters.write_text(
        PARAMETERS_TABLE + "| Air density (cgs) | $ρ$ | g/cm³ | 0.001 |\n", "utf-8"
    )
    with pytest.raises(NotationContractError, match="conflicting units for 'ρ'"):
        load_canonical_symbols(notation, parameters)


UNIT_ROWS = (
    "| Decay rate | $k_d$ | s⁻¹ | 2.5 |\n| Contact time | $t_c$ | s | 0.0005 |\n"
    "| Driver length | $L_d$ | m | 1.1684 |\n"
)


def _unit_registry(root: Path) -> CanonicalRegistry:
    notation, parameters = _write_registries(root)
    parameters.write_text(PARAMETERS_TABLE + UNIT_ROWS, encoding="utf-8")
    return load_canonical_symbols(notation, parameters)


def _codes(root: Path, registry: CanonicalRegistry, text: str) -> list[tuple[str, str]]:
    qmd = _qmd(root, text + "\n", "units.qmd")
    return [(f.code, f.symbol) for f in verify_parameter_parity(qmd, registry)]


def test_inverse_seconds_does_not_collide_with_seconds(tmp_path: Path) -> None:
    registry = _unit_registry(tmp_path)
    assert registry.parameters["k_d"].units != registry.parameters["t_c"].units
    assert _codes(tmp_path, registry, "Take $k_d = 2.5$ s here.") == [
        ("PARAMETER_UNITS_MISSING", "k_d")
    ]
    assert _codes(tmp_path, registry, "Take $t_c = 0.0005$ s⁻¹ here.") == [
        ("PARAMETER_UNITS_MISSING", "t_c")
    ]
    inverse_seconds = (
        "$k_d = 2.5$ s⁻¹",
        r"$k_d = 2.5\,\mathrm{s^{-1}}$",
        "$k_d = 2.5$ s^-1",
        "$k_d = 2.5$/s",
        "$k_d = 2.5$ 1/s",
    )
    for cited in inverse_seconds:
        assert _codes(tmp_path, registry, f"Take {cited} here.") == []
    assert _codes(tmp_path, registry, "Take $t_c = 0.0005$ s here.") == []


def test_units_match_on_token_boundaries_not_substrings(tmp_path: Path) -> None:
    registry = _unit_registry(tmp_path)
    assert _codes(tmp_path, registry, "Using $L_d = 1.1684$ in our model.") == [
        ("PARAMETER_UNITS_MISSING", "L_d")
    ]
    assert _codes(tmp_path, registry, "Using $t_c = 0.0005$ during tests.") == [
        ("PARAMETER_UNITS_MISSING", "t_c")
    ]
    assert _codes(tmp_path, registry, "Using $L_d = 1.1684$ m in our model.") == []


def test_lookahead_prose_is_not_treated_as_a_dimensionless_cell(tmp_path: Path) -> None:
    registry = _unit_registry(tmp_path)
    assert _codes(tmp_path, registry, "g_0 = 9.80665 - i.e. 9.80665 m/s^2") == []
