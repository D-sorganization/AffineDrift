"""Failing-first python -O-safe DbC suite for AffineDrift#5587 citation parity checker."""

from __future__ import annotations

import ast
import copy
from pathlib import Path
from typing import Any

import pytest

from src.core.citation_parity_checker import (
    CitationParityContractError,
    ParityExitCode,
    check_corpus_parity,
    load_yaml_strict,
    main,
)

SHA40 = "a" * 40
GRAVITY_M_S2 = 9.81  # m/s^2
APPROX_G0 = GRAVITY_M_S2 - 0.01
CANONICAL: dict[str, Any] = {
    "upstream_repo": "D-sorganization/UpstreamDrift",
    "upstream_sha": SHA40,
    "symbols": {
        "g_0": {"equation_id": "EQ-GRAV-01", "value": 9.80665, "unit": "m/s^2", "tol": 1e-9},
        "zvcf_closure_max": {
            "equation_id": "EQ-ZVCF-02",
            "value": 1.3e-13,
            "unit": "m/s^2",
            "tol": 1e-15,
        },
    },
}


def _check(cond: bool, msg: str = "") -> None:
    if not cond:
        raise AssertionError(msg or "contract assertion failed")


def _write_doc(root: Path, name: str, body: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def test_clean_pass_and_cli_exit_zero(tmp_path: Path) -> None:
    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        "symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n    unit: m/s^2\n    tol: 1.0e-9\n",
    )
    ref = _write_doc(tmp_path, "docs/NOTATION.md", "# Canonical Notation\n")
    doc = _write_doc(
        tmp_path,
        "articles/sample.md",
        f"---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        f"    unit: m/s^2\n    local_ref: {ref.relative_to(tmp_path).as_posix()}\n"
        f"    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/physics/constants.py#L10-L18\n---\nBody.\n",
    )
    report = check_corpus_parity(load_yaml_strict(reg.read_text(encoding="utf-8")), [doc], tmp_path)
    _check(report.exit_code == ParityExitCode.CLEAN and report.violations == ())
    _check(main(["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)]) == 0)


def test_detects_drifted_constant_value_and_dead_citation_links(tmp_path: Path) -> None:
    drifted = _write_doc(
        tmp_path,
        "articles/drifted.md",
        f"---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: {GRAVITY_M_S2}\n"
        f"    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n---\n",
    )
    rep_drift = check_corpus_parity(CANONICAL, [drifted], tmp_path)
    _check(rep_drift.exit_code == ParityExitCode.VALUE_OR_SYMBOL_DRIFT)
    _check(any(v.rule_code == "CONSTANT_VALUE_DRIFT" for v in rep_drift.violations))

    dead_link = _write_doc(
        tmp_path,
        "articles/dead.md",
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    local_ref: docs/MISSING_MODEL_MAP.md\n"
        "    upstream_anchor: D-sorganization/UpstreamDrift@main/src/c.py#L20-L10\n---\n",
    )
    rep_dead = check_corpus_parity(CANONICAL, [dead_link], tmp_path)
    _check(rep_dead.exit_code == ParityExitCode.DEAD_CITATION_LINK)


def test_rejects_empty_corpus_missing_target_and_malformed_frontmatter(tmp_path: Path) -> None:
    with pytest.raises(CitationParityContractError) as exc_empty:
        check_corpus_parity(CANONICAL, [], tmp_path)
    _check(exc_empty.value.exit_code == ParityExitCode.MISSING_OR_EMPTY_CORPUS)

    with pytest.raises(CitationParityContractError) as exc_missing:
        check_corpus_parity(CANONICAL, [tmp_path / "nope.md"], tmp_path)
    _check(exc_missing.value.exit_code == ParityExitCode.MISSING_OR_EMPTY_CORPUS)

    for bad_md in ("---\ncitations: [unclosed\n---\n", "---\ncitations: []\nno_closing_fence\n"):
        bad_doc = _write_doc(tmp_path, "bad.md", bad_md)
        with pytest.raises(CitationParityContractError) as exc_fm:
            check_corpus_parity(CANONICAL, [bad_doc], tmp_path)
        _check(exc_fm.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)


@pytest.mark.parametrize("bad_num", [True, False, float("nan"), float("inf"), float("-inf")])
def test_dbc_rejects_bool_nan_inf_duplicate_keys_and_cycles(tmp_path: Path, bad_num: Any) -> None:
    doc = _write_doc(tmp_path, "ok.md", "---\ncitations: []\n---\n")
    bad_reg = {
        "upstream_repo": "D-sorganization/UpstreamDrift",
        "upstream_sha": SHA40,
        "symbols": {"g_0": {"equation_id": "EQ-1", "value": bad_num, "unit": "m/s^2", "tol": 1e-9}},
    }
    with pytest.raises(CitationParityContractError) as exc_num:
        check_corpus_parity(bad_reg, [doc], tmp_path)
    _check(exc_num.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)

    with pytest.raises(CitationParityContractError) as exc_dup:
        load_yaml_strict(
            f"symbols:\n  g_0: {{value: {APPROX_G0}}}\n  g_0: {{value: {GRAVITY_M_S2}}}\n"
        )
    _check(exc_dup.value.code == "DUPLICATE_SYMBOL_KEY")

    cyclic: dict[str, Any] = {"upstream_sha": SHA40, "symbols": {}}
    cyclic["self"] = cyclic
    with pytest.raises(CitationParityContractError) as exc_cyc:
        check_corpus_parity(cyclic, [doc], tmp_path)
    _check(exc_cyc.value.code == "CYCLIC_OR_DEEP_CONTAINER")


def test_verifier_recomputes_forged_citation_drift(tmp_path: Path) -> None:
    forged = copy.deepcopy(CANONICAL)
    forged["symbols"]["g_0"]["value"] = GRAVITY_M_S2
    doc = _write_doc(
        tmp_path,
        "articles/forged.md",
        f"---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        f"    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n---\n",
    )
    report = check_corpus_parity(forged, [doc], tmp_path)
    _check(report.exit_code == ParityExitCode.VALUE_OR_SYMBOL_DRIFT)
    _check(any(v.rule_code == "CONSTANT_VALUE_DRIFT" for v in report.violations))
    with pytest.raises(AttributeError):
        report.checked_files = 999  # type: ignore[misc]


def test_module_contains_zero_assert_and_zero_print() -> None:
    mod_path = Path(__file__).resolve().parents[2] / "src" / "core" / "citation_parity_checker.py"
    tree = ast.parse(mod_path.read_text(encoding="utf-8"))
    _check(not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)])
    _check(
        not [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print"
        ]
    )
