"""Failing-first python -O-safe DbC suite for AffineDrift#5587 citation parity checker."""

from __future__ import annotations

import ast
import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from src.core.citation_parity_checker import (
    MAX_NODES,
    CitationParityContractError,
    ParityExitCode,
    _guard_acyclic,
    check_corpus_parity,
    load_canonical_registry,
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
        "symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n    unit: m/s^2\n"
        "    tol: 1.0e-9\n"
        f"    source_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n",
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


def _forged_body(opening: str, key: str = "citations") -> str:
    return (
        f"{opening}\n{key}:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n"
        f"    value: {GRAVITY_M_S2}\n    unit: m/s^2\n"
        f"    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n---\nBody.\n"
    )


@pytest.mark.parametrize("opening", ["\ufeff---", "--- "], ids=["bom", "trailing-space"])
def test_bom_or_trailing_space_fence_forged_citation_is_checked(
    tmp_path: Path, opening: str
) -> None:
    path = _write_doc(tmp_path, "articles/forged.md", _forged_body(opening))
    report = check_corpus_parity(CANONICAL, [path], tmp_path)
    _check(report.exit_code == ParityExitCode.VALUE_OR_SYMBOL_DRIFT)
    _check(report.checked_citations == 1)
    _check(any(v.rule_code == "CONSTANT_VALUE_DRIFT" for v in report.violations))


@pytest.mark.parametrize(
    "body",
    [
        _forged_body("---", key="citation"),
        _forged_body("---", key="title"),
        "# No frontmatter\nBody.\n",
        "---\ncitations: []\n---\nBody.\n",
        "---\ntitle: No citations key\n---\nBody.\n",
    ],
)
def test_no_readable_citations_fails_closed_exit_12(tmp_path: Path, body: str) -> None:
    path = _write_doc(tmp_path, "articles/empty.md", body)
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(CANONICAL, [path], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.MISSING_OR_EMPTY_CORPUS)


def test_mixed_corpus_with_unreadable_file_fails_closed(tmp_path: Path) -> None:
    good = _write_doc(
        tmp_path,
        "articles/good.md",
        _forged_body("---").replace(str(GRAVITY_M_S2), "9.80665"),
    )
    bad = _write_doc(tmp_path, "articles/no-frontmatter.md", "# Body only\n")
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(CANONICAL, [good, bad], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.MISSING_OR_EMPTY_CORPUS)


def test_invalid_utf8_corpus_is_typed_exit_13(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        "symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    tol: 1.0e-9\n",
    )
    bad = tmp_path / "articles" / "bad.md"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"\xff\xfe---\ncitations: []\n---\n")
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(CANONICAL, [bad], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(bad)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)


def test_invalid_utf8_registry_is_typed_exit_13(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reg = tmp_path / "reg.yaml"
    reg.write_bytes(b"\xff\xfe symbols: {}\n")
    doc = _write_doc(tmp_path, "ok.md", _forged_body("---"))
    with pytest.raises(CitationParityContractError) as exc_info:
        load_canonical_registry(reg)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)


def test_unpinned_registry_fails_closed_instead_of_trusting_any_sha(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A registry without upstream_sha cannot certify an anchor commit, so it must reject."""
    unpinned = {
        "upstream_repo": "D-sorganization/UpstreamDrift",
        "symbols": {
            "g_0": {"equation_id": "EQ-GRAV-01", "value": 9.80665, "unit": "m/s^2", "tol": 1e-9}
        },
    }
    rogue = _write_doc(
        tmp_path,
        "articles/rogue.md",
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@"
        + "b" * 40
        + "/src/c.py#L1-L5\n---\nBody.\n",
    )
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(unpinned, [rogue], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_info.value.code == "MISSING_UPSTREAM_PIN")

    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        "upstream_repo: D-sorganization/UpstreamDrift\nsymbols:\n  g_0:\n"
        "    equation_id: EQ-GRAV-01\n    value: 9.80665\n    unit: m/s^2\n    tol: 1.0e-9\n",
    )
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(rogue)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)


def test_value_claim_without_canonical_value_fails_closed(tmp_path: Path) -> None:
    """A cited value that the registry never defines is unverifiable, not clean."""
    unvalued = {
        "upstream_repo": "D-sorganization/UpstreamDrift",
        "upstream_sha": SHA40,
        "symbols": {"g_0": {"equation_id": "EQ-GRAV-01", "unit": "m/s^2", "tol": 1e-9}},
    }
    anchor = f"D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5"
    asserted = _write_doc(
        tmp_path,
        "articles/asserted.md",
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 999.0\n"
        f"    unit: m/s^2\n    upstream_anchor: {anchor}\n---\nBody.\n",
    )
    report = check_corpus_parity(unvalued, [asserted], tmp_path)
    _check(report.exit_code == ParityExitCode.VALUE_OR_SYMBOL_DRIFT)
    _check(any(v.rule_code == "MISSING_CANONICAL_VALUE" for v in report.violations))

    silent = _write_doc(
        tmp_path,
        "articles/silent.md",
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n"
        f"    upstream_anchor: {anchor}\n---\nBody.\n",
    )
    clean = check_corpus_parity(unvalued, [silent], tmp_path)
    _check(clean.exit_code == ParityExitCode.CLEAN and clean.violations == ())


def test_shipped_registry_satisfies_the_canonical_contract() -> None:
    """The checked-in registry must itself survive the gate it feeds."""
    root = Path(__file__).resolve().parents[2]
    registry = load_canonical_registry(root / "data" / "upstreamdrift_citation_registry.yaml")
    pinned = str(registry["upstream_sha"])
    _check(len(pinned) == 40 and all(c in "0123456789abcdef" for c in pinned.lower()))
    for name, definition in registry["symbols"].items():
        _check(definition.get("value") is not None, f"{name} lacks a canonical value")
        _check(definition.get("unit"), f"{name} lacks a canonical unit")
        _check(definition.get("equation_id"), f"{name} lacks a canonical equation id")
        # A canonical value nobody can trace back to a definition is an unverifiable fact.
        _check(
            bool(definition.get("source_anchor") or definition.get("provenance")),
            f"{name} records no source_anchor or provenance",
        )


def _registry_text(*, symbol_body: str) -> str:
    return (
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        f"symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        f"    unit: m/s^2\n    tol: 1.0e-9\n{symbol_body}"
    )


def test_file_registry_symbols_must_record_provenance(tmp_path: Path) -> None:
    """A registry file accepts a symbol only with a pinned anchor or an explicit note."""
    bare = _write_doc(tmp_path, "bare.yaml", _registry_text(symbol_body=""))
    with pytest.raises(CitationParityContractError) as exc_bare:
        load_canonical_registry(bare)
    _check(exc_bare.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_bare.value.code == "MISSING_SYMBOL_PROVENANCE")

    bad_anchors = [
        '    source_anchor: ""\n',
        "    source_anchor: D-sorganization/UpstreamDrift@main/src/c.py\n",
        f"    source_anchor: D-sorganization/Other@{SHA40}/src/c.py\n",
        "    source_anchor: 42\n",
    ]
    for bad_anchor in bad_anchors:
        reg = _write_doc(tmp_path, "bad_anchor.yaml", _registry_text(symbol_body=bad_anchor))
        with pytest.raises(CitationParityContractError) as exc_anchor:
            load_canonical_registry(reg)
        _check(exc_anchor.value.code == "INVALID_SOURCE_ANCHOR")

    blank_note = _write_doc(
        tmp_path, "blank_note.yaml", _registry_text(symbol_body="    provenance: '  '\n")
    )
    with pytest.raises(CitationParityContractError) as exc_note:
        load_canonical_registry(blank_note)
    _check(exc_note.value.code == "INVALID_PROVENANCE")


def test_file_registry_accepts_a_pinned_anchor_or_a_provenance_note(tmp_path: Path) -> None:
    """Both documented forms must load: a verifiable anchor, or where the bound came from."""
    anchor_text = (
        "D-sorganization/UpstreamDrift@" f"{SHA40}/src/shared/python/core/physics_constants.py#L52"
    )
    anchored = _write_doc(
        tmp_path, "anchored.yaml", _registry_text(symbol_body=f"    source_anchor: {anchor_text}\n")
    )
    loaded = load_canonical_registry(anchored)["symbols"]["g_0"]
    _check(loaded["source_anchor"] == anchor_text)

    note = "    provenance: carried from the #6204 seed; no definition at the pinned commit\n"
    noted = _write_doc(tmp_path, "noted.yaml", _registry_text(symbol_body=note))
    _check(load_canonical_registry(noted)["symbols"]["g_0"]["provenance"].startswith("carried"))


@pytest.mark.parametrize(
    ("anchor_sha", "fragment", "expected_code"),
    [
        ("b" * 40, "#L1-L9", "UPSTREAM_SHA_MISMATCH"),
        ("b" * 40, "", "UPSTREAM_SHA_MISMATCH"),
        (SHA40, "#L9-L1", "INVALID_LINE_RANGE"),
        (SHA40, "#L10-L9", "INVALID_LINE_RANGE"),
        (SHA40, "#L1-L9", None),
        (SHA40, "#L9-L10", None),
        (SHA40, "#L9-L9", None),
        (SHA40.upper(), "#L1-L9", None),
    ],
)
def test_symbol_source_anchor_is_bound_to_registry_pin_and_forward_range(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    anchor_sha: str,
    fragment: str,
    expected_code: str | None,
) -> None:
    """A symbol anchor proves provenance only at the registry pin, over a forward range (#6234)."""
    anchor = f"D-sorganization/UpstreamDrift@{anchor_sha}/src/c.py{fragment}"
    body = f"    source_anchor: {anchor}\n"
    reg = _write_doc(tmp_path, "reg.yaml", _registry_text(symbol_body=body))
    doc = _write_doc(tmp_path, "articles/clean.md", _citation_doc())
    argv = ["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)]
    if expected_code is None:
        _check(load_canonical_registry(reg)["symbols"]["g_0"]["source_anchor"] == anchor)
        _check(main(argv) == int(ParityExitCode.CLEAN))
        return
    with pytest.raises(CitationParityContractError) as exc_info:
        load_canonical_registry(reg)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_info.value.code == expected_code, exc_info.value.code)
    _check("g_0.source_anchor" in exc_info.value.message)
    _check(main(argv) == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check(expected_code in capsys.readouterr().out)


def test_width_unbounded_container_walk_stops_at_the_node_budget() -> None:
    """Depth alone cannot bound an alias fan-out, so the walk needs a node budget."""
    _check(isinstance(MAX_NODES, int) and 0 < MAX_NODES <= 1_000_000)
    wide: list[list[int]] = [[index, index + 1, index + 2] for index in range(4)]
    _guard_acyclic(wide, max_nodes=64)
    with pytest.raises(CitationParityContractError) as exc_budget:
        _guard_acyclic(wide, max_nodes=5)
    _check(exc_budget.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_budget.value.code == "CONTAINER_NODE_BUDGET_EXCEEDED")
    _guard_acyclic(wide)


def test_impossible_date_is_typed_exit_13(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(CitationParityContractError) as exc_info:
        load_yaml_strict("when: 2026-13-45\n")
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    doc = _write_doc(
        tmp_path,
        "articles/dated.md",
        "---\ncitations:\n  - symbol: g_0\n    when: 2026-13-45\n---\n",
    )
    with pytest.raises(CitationParityContractError) as exc_doc:
        check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(exc_doc.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    reg = _write_doc(
        tmp_path, "reg.yaml", "upstream_sha: " + SHA40 + "\nwhen: 2026-13-45\nsymbols: {}\n"
    )
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)


_HUGE_INT = "1" + "0" * 400


@pytest.mark.parametrize("field", ["value", "tol"])
def test_integer_beyond_float_range_is_typed_exit_13(
    tmp_path: Path, field: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """YAML keeps arbitrary-precision ints, so float() can overflow: it must stay typed."""
    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        f"symbols:\n  g_0: {{equation_id: EQ-1, value: 9.80665, unit: m/s^2, tol: 1.0e-9,"
        f" source_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py}}\n",
    )
    doc = _write_doc(
        tmp_path,
        "articles/huge.md",
        "---\ncitations:\n  - symbol: g_0\n" + f"    {field}: {_HUGE_INT}\n---\n",
    )
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(load_canonical_registry(reg), [doc], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_info.value.code == "NON_FINITE_OR_BOOL_NUMERIC")
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)

    huge_reg = _write_doc(
        tmp_path,
        "huge_reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        f"symbols:\n  g_0: {{equation_id: EQ-1, unit: m/s^2, {field}: {_HUGE_INT}}}\n",
    )
    with pytest.raises(CitationParityContractError) as exc_reg:
        load_canonical_registry(huge_reg)
    _check(exc_reg.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)


@pytest.mark.parametrize("pin", [SHA40, SHA40.upper(), "a" * 39, "a" * 41, "g" * 40])
def test_upstream_sha_pin_must_be_exactly_forty_hex(tmp_path: Path, pin: str) -> None:
    """A `$`-anchored pattern lets a trailing newline slip past, so the pin must fullmatch."""
    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: '{pin}'\n"
        f"symbols:\n  g_0: {{equation_id: EQ-1, value: 9.80665, unit: m/s^2, tol: 1.0e-9,"
        f" source_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py}}\n",
    )
    if pin.lower() == SHA40:
        _check(load_canonical_registry(reg)["upstream_sha"] == pin)
        return
    with pytest.raises(CitationParityContractError) as exc_info:
        load_canonical_registry(reg)
    _check(exc_info.value.code == "INVALID_UPSTREAM_SHA")


def test_upstream_sha_pin_rejects_trailing_newline(tmp_path: Path) -> None:
    reg = _write_doc(
        tmp_path,
        "reg.yaml",
        f'upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: "{SHA40}\\n"\n'
        "symbols:\n  g_0: {equation_id: EQ-1, value: 9.80665, unit: m/s^2, tol: 1.0e-9}\n",
    )
    with pytest.raises(CitationParityContractError) as exc_info:
        load_canonical_registry(reg)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    _check(exc_info.value.code == "INVALID_UPSTREAM_SHA")


@pytest.mark.parametrize(
    "pin",
    ["a" * 39, "a" * 41, "g" * 40, "main"],
    ids=["short", "long", "non-hex", "branch-name"],
)
def test_anchor_sha_pin_length_is_exact(tmp_path: Path, pin: str) -> None:
    """A malformed anchor pin must read as floating, never as a certified 40-hex pin."""
    body = (
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        f"    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@{pin}/src/c.py#L1-L5\n"
        "---\nBody.\n"
    )
    doc = _write_doc(tmp_path, "articles/anchor.md", body)
    report = check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(report.exit_code == ParityExitCode.DEAD_CITATION_LINK)
    _check(any(v.rule_code == "FLOATING_UPSTREAM_REF" for v in report.violations))


def test_deeply_nested_yaml_is_typed_exit_13(tmp_path: Path) -> None:
    """The YAML parser recurses before the depth guard, so it must stay typed."""
    doc = _write_doc(
        tmp_path, "articles/deep.md", "---\ncitations: " + "[" * 2000 + "]" * 2000 + "\n---\n"
    )
    with pytest.raises(CitationParityContractError) as exc_info:
        check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(exc_info.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)


def test_huge_anchor_line_numbers_do_not_escape_typed_exit(
    tmp_path: Path,
) -> None:
    """int() rejects >4300 digits; line-range comparison must not raise bare ValueError."""
    huge = "9" * 5000
    body = (
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        f"    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L{huge}-L{huge}\n"
        "---\nBody.\n"
    )
    doc = _write_doc(tmp_path, "articles/huge-lines.md", body)
    report = check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(report.exit_code == ParityExitCode.CLEAN)


@pytest.mark.parametrize(
    "bad_char",
    ["\x00", "\x0b", "\x1b", "\ufffe"],
    ids=["nul", "vertical-tab", "escape", "non-character"],
)
def test_nonprintable_yaml_characters_stay_on_typed_exit_13(
    tmp_path: Path, bad_char: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """PyYAML scans for non-printable characters in its Reader constructor, which runs
    before ``get_single_data()``, so building the loader must be inside the guarded block."""
    reg_text = (
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        "symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    tol: 1.0e-9\n"
    )
    reg = _write_doc(tmp_path, "reg.yaml", reg_text)
    doc = _write_doc(
        tmp_path,
        "articles/control.md",
        _forged_body("---").replace("citations:", f"note: x{bad_char}y\ncitations:"),
    )
    with pytest.raises(CitationParityContractError) as exc_doc:
        check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(exc_doc.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    code = main(["--registry", str(reg), "--repo-root", str(tmp_path), str(doc)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)

    dirty_reg = _write_doc(tmp_path, "dirty_reg.yaml", reg_text + f"# audit{bad_char}\n")
    with pytest.raises(CitationParityContractError) as exc_reg:
        load_canonical_registry(dirty_reg)
    _check(exc_reg.value.exit_code == ParityExitCode.PARSE_OR_CONTRACT_ERROR)
    code = main(["--registry", str(dirty_reg), "--repo-root", str(tmp_path), str(reg)])
    _check(code == int(ParityExitCode.PARSE_OR_CONTRACT_ERROR))
    _check("Traceback" not in capsys.readouterr().out)


def test_anchor_matching_pattern_but_differing_pin_is_sha_mismatch(tmp_path: Path) -> None:
    body = (
        "---\ncitations:\n  - symbol: g_0\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    upstream_anchor: D-sorganization/UpstreamDrift@"
        + "b" * 40
        + "/src/c.py#L1-L5\n---\nBody.\n"
    )
    doc = _write_doc(tmp_path, "articles/mismatch.md", body)
    report = check_corpus_parity(CANONICAL, [doc], tmp_path)
    _check(report.exit_code == ParityExitCode.DEAD_CITATION_LINK)
    _check(any(v.rule_code == "UPSTREAM_SHA_MISMATCH" for v in report.violations))


def _citation_doc(
    *,
    symbol: str = "g_0",
    equation_id: str = "EQ-GRAV-01",
    unit: str = "m/s^2",
    value: float = 9.80665,
) -> str:
    return (
        "---\ncitations:\n"
        f"  - symbol: {symbol}\n"
        f"    equation_id: {equation_id}\n"
        f"    value: {value}\n"
        f"    unit: {unit}\n"
        f"    upstream_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n"
        "---\nBody.\n"
    )


def _write_canonical_registry(root: Path) -> Path:
    return _write_doc(
        root,
        "reg.yaml",
        f"upstream_repo: D-sorganization/UpstreamDrift\nupstream_sha: {SHA40}\n"
        "symbols:\n  g_0:\n    equation_id: EQ-GRAV-01\n    value: 9.80665\n"
        "    unit: m/s^2\n    tol: 1.0e-9\n"
        f"    source_anchor: D-sorganization/UpstreamDrift@{SHA40}/src/c.py#L1-L5\n",
    )


@dataclass(frozen=True)
class _RuleCodeCase:
    bad_rel: str
    control_rel: str
    bad_kwargs: dict[str, Any]
    expected_rule: str
    expected_symbol: str


@pytest.mark.parametrize(
    "case",
    [
        _RuleCodeCase(
            "articles/undefined_symbol.md",
            "articles/defined_symbol_control.md",
            {"symbol": "unknown_sym"},
            "UNDEFINED_SYMBOL",
            "unknown_sym",
        ),
        _RuleCodeCase(
            "articles/equation_id_drift.md",
            "articles/equation_id_control.md",
            {"equation_id": "EQ-GRAV-99"},
            "EQUATION_ID_DRIFT",
            "g_0",
        ),
        _RuleCodeCase(
            "articles/unit_drift.md",
            "articles/unit_control.md",
            {"unit": "cm/s^2"},
            "UNIT_DRIFT",
            "g_0",
        ),
    ],
    ids=["undefined-symbol", "equation-id-drift", "unit-drift"],
)
def test_drift_rule_codes_emit_exact_violation_and_valid_control_passes(
    tmp_path: Path, case: _RuleCodeCase
) -> None:
    bad_doc = _write_doc(tmp_path, case.bad_rel, _citation_doc(**case.bad_kwargs))
    control_doc = _write_doc(tmp_path, case.control_rel, _citation_doc())

    rep_bad = check_corpus_parity(CANONICAL, [bad_doc], tmp_path)
    _check(rep_bad.exit_code == ParityExitCode.VALUE_OR_SYMBOL_DRIFT)
    _check(len(rep_bad.violations) == 1)
    violation = rep_bad.violations[0]
    _check(violation.rule_code == case.expected_rule)
    _check(violation.symbol == case.expected_symbol)
    _check(violation.file_path == case.bad_rel)

    rep_ctrl = check_corpus_parity(CANONICAL, [control_doc], tmp_path)
    _check(rep_ctrl.exit_code == ParityExitCode.CLEAN)
    _check(rep_ctrl.checked_files == 1 and rep_ctrl.checked_citations == 1)
    _check(rep_ctrl.violations == ())


def test_path_escapes_repo_root_and_inside_control(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    reg = _write_canonical_registry(repo_root)
    # Prefix-sharing sibling catches naive string startswith checks.
    outside = _write_doc(tmp_path / "repo-evil", "escape.md", _citation_doc())
    traversal = repo_root / "articles" / ".." / ".." / "repo-evil" / "escape.md"
    inside = _write_doc(repo_root, "articles/inside_root_control.md", _citation_doc())

    for bad_path in (outside, traversal):
        with pytest.raises(CitationParityContractError) as exc_info:
            check_corpus_parity(CANONICAL, [bad_path], repo_root)
        _check(exc_info.value.exit_code == ParityExitCode.MISSING_OR_EMPTY_CORPUS)
        _check(exc_info.value.code == "PATH_ESCAPES_REPO_ROOT")

        code = main(["--registry", str(reg), "--repo-root", str(repo_root), str(bad_path)])
        out = capsys.readouterr().out
        payload = json.loads(out)
        _check(code == int(ParityExitCode.MISSING_OR_EMPTY_CORPUS))
        _check(payload["code"] == "PATH_ESCAPES_REPO_ROOT")
        _check(payload["exit_code"] == int(ParityExitCode.MISSING_OR_EMPTY_CORPUS))
        _check("Traceback" not in out)

    rep_ctrl = check_corpus_parity(CANONICAL, [inside], repo_root)
    _check(rep_ctrl.exit_code == ParityExitCode.CLEAN)
    _check(rep_ctrl.checked_files == 1 and rep_ctrl.checked_citations == 1)
    _check(rep_ctrl.violations == ())
    _check(main(["--registry", str(reg), "--repo-root", str(repo_root), str(inside)]) == 0)
    ctrl_payload = json.loads(capsys.readouterr().out)
    _check(ctrl_payload["exit_code"] == 0 and ctrl_payload["violations"] == [])
