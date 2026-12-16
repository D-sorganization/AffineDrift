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

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_cross_book_notation.py"
NOTATION_TABLE = (
    "# Notation\n\n| Symbol | Meaning | Units | Arity |\n| --- | --- | --- | --- |\n"
    "| `g_0` | Standard gravitational acceleration | m/s^2 | 0 |\n"
    "| `p` | Architectural preload vector | N | 0 |\n"
    "| `ztcf` | Zero-torque counterfactual | m/s^2 | 1 |\n"
    "| `zvcf` | Zero-velocity counterfactual | m/s^2 | 2 |\n"
)
PARAMETERS_TABLE = (
    "# Parameters\n\n| Parameter | Symbol | Value | Units |\n| --- | --- | --- | --- |\n"
    "| Standard gravity | `g_0` | 9.80665 | m/s^2 |\n"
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
    assert registry.symbols["zvcf"].arity == 2
    assert registry.parameters["g_0"].value == pytest.approx(9.80665, abs=1e-12, rel=0.0)
    notation, parameters = tmp_path / "NOTATION.md", tmp_path / "PARAMETERS.md"
    with pytest.raises(NotationContractError, match="missing"):
        load_canonical_symbols(tmp_path / "absent.md", parameters)
    notation.write_text(
        NOTATION_TABLE + "| `g_0` | Conflicting mass | kg | 0 |\n", encoding="utf-8"
    )
    with pytest.raises(NotationContractError, match="duplicate|conflict"):
        load_canonical_symbols(notation, parameters)
    notation.write_text(NOTATION_TABLE, encoding="utf-8")
    parameters.write_text("# Parameters\n\nNo table here.\n", encoding="utf-8")
    with pytest.raises(NotationContractError, match="no canonical"):
        load_canonical_symbols(notation, parameters)


def test_audit_flags_raw_registry_link_and_legacy_zvcf1_sorted(tmp_path: Path) -> None:
    text = "See [Notation](../../../NOTATION.md).\nWe evaluate `zvcf(q)` and `ztcf(x, u)`.\n"
    findings = audit_qmd_surface(_qmd(tmp_path, text), _registry(tmp_path))
    codes = [f.code for f in findings]
    assert codes == ["RAW_NOTATION_MD_LINK", "LEGACY_ZVCF1_CALL", "OPERATOR_ARITY_MISMATCH"]
    assert findings == sorted(findings, key=lambda f: (f.path, f.line_no, f.code, f.symbol))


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
        "Using $g_0 = 9.80665\\,\\mathrm{m/s^2}$ and `zvcf(q, u)` with `ztcf(x)`.\n"
        "Legacy alias `zvcf/1` is deprecated; use `zvcf/2`.\n",
    )
    assert audit_qmd_surface(clean, registry) == []
    assert verify_parameter_parity(clean, registry, atol=1e-12) == []


def test_standing_hold_quarantine_blocks_held_paths() -> None:
    assert_no_held_paths_touched(["scripts/validate_cross_book_notation.py"])
    for held in ("research/alpha-war-thesis/draft.qmd", "src\\affine_control\\option_a_trace.py"):
        with pytest.raises(NotationContractError, match="standing hold"):
            assert_no_held_paths_touched([held])


def test_cli_exit_codes(tmp_path: Path) -> None:
    assert _run_cli("--repo-root", str(tmp_path)).returncode == 2
    assert _run_cli("--no-such-flag").returncode == 2
    _write_registries(tmp_path)
    (tmp_path / "books").mkdir()
    qmd = _qmd(tmp_path / "books", "See [Notation](../pages/notation.qmd) with `zvcf(q, u)`.\n")
    assert _run_cli("--repo-root", str(tmp_path), "--scan-dir", "books").returncode == 0
    qmd.write_text("Broken [Notation](../NOTATION.md) link.\n", encoding="utf-8")
    result = _run_cli("--repo-root", str(tmp_path), "--scan-dir", "books")
    assert result.returncode == 1
    assert "RAW_NOTATION_MD_LINK" in result.stdout
