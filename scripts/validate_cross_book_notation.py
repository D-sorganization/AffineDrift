"""Read-only cross-book check of Quarto sources against NOTATION.md and PARAMETERS.md.

Refs #5632. Loads both registries and audits ``.qmd`` sources for reserved-symbol
redefinitions, operator-arity drift (legacy ``zvcf/1``), raw relative links to the
Markdown registries, and cited constants that drift from PARAMETERS.md or omit units.
Exit codes: 0 = clean, 1 = findings, 2 = invalid arguments or registry contract.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_SCAN_DIRS = ("books", "articles", "pages")
DEFAULT_ATOL = 1e-12
UNITS_LOOKAHEAD_CHARS = 40
LEGACY_MARKERS = ("legacy", "deprecat")
LEGACY_ZVCF1 = ("zvcf", 1)
DEFINITION_OPERATORS = r"(?::=|\\coloneqq|\\triangleq|\\equiv)"
NUMBER = r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
RAW_REGISTRY_LINK = re.compile(r"\]\(([^)\s]*(?:NOTATION|PARAMETERS)\.md)[^)]*\)")
HELD_PATH_PREFIXES = tuple(
    """research/alpha-war pages/upstreamdrift-engine-protocol.qmd docs/preregistration/
    docs/development/wave-b/findings-index.csv src/affine_control/closed_chain_hand_load
    articles/cf-cp-release-mechanics/ js/cf-cp-explorer.js src/affine_control/option_a_trace.py
    articles/tangent-hyperplanes-series/""".split()
)
HELD_PATH_TOKENS = ("alpha-war-thesis",)
RawFinding = tuple[str, str, str]
LineCheck = Callable[[str, "CanonicalRegistry"], Iterable[RawFinding]]


class NotationContractError(ValueError):
    """A canonical registry or standing-hold contract was violated."""


@dataclass(frozen=True)
class SymbolSpec:
    """A canonical NOTATION.md symbol."""

    name: str
    units: str
    arity: int


@dataclass(frozen=True)
class ParameterSpec:
    """A canonical PARAMETERS.md constant."""

    name: str
    value: float
    units: str


@dataclass(frozen=True)
class CanonicalRegistry:
    """Symbols from NOTATION.md and numeric constants from PARAMETERS.md."""

    symbols: dict[str, SymbolSpec]
    parameters: dict[str, ParameterSpec]


@dataclass(frozen=True, order=True)
class AuditFinding:
    """One violation; field order gives deterministic (path, line, code, symbol) sorting."""

    path: str
    line_no: int
    code: str
    symbol: str
    message: str


def _parse_markdown_tables(md_text: str) -> list[dict[str, str]]:
    """Return every Markdown table body row as a ``{lower-case header: cell}`` mapping."""
    rows: list[dict[str, str]] = []
    header: list[str] | None = None
    for raw in md_text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            header = None
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if header is None:
            header = [cell.lower() for cell in cells]
        elif not all(set(cell) <= set(":- ") for cell in cells):
            rows.append(dict(zip(header, cells, strict=False)))
    return rows


def _norm_units(units: str) -> str:
    return re.sub(r"[^0-9a-z]", "", units.lower().replace("²", "2").replace("³", "3"))


def _register(table: dict[str, Any], key: str, spec: object, source: Path) -> None:
    if key in table and table[key] != spec:
        raise NotationContractError(f"duplicate/conflicting symbol definition {key!r} in {source}")
    table[key] = spec


def _read_registry_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise NotationContractError(f"canonical registry missing: {path}")
    rows = _parse_markdown_tables(path.read_text(encoding="utf-8"))
    return [row for row in rows if "symbol" in row]


def _load_symbols(notation_path: Path) -> dict[str, SymbolSpec]:
    symbols: dict[str, SymbolSpec] = {}
    for row in _read_registry_rows(notation_path):
        name = row["symbol"].strip("`$ ")
        if name and ("units" in row or "unit" in row):
            arity = int(row["arity"]) if row.get("arity", "").isdigit() else 0
            spec = SymbolSpec(name, _norm_units(row.get("units", row.get("unit", ""))), arity)
            _register(symbols, name, spec, notation_path)
    return symbols


def _load_parameters(parameters_path: Path) -> dict[str, ParameterSpec]:
    parameters: dict[str, ParameterSpec] = {}
    for row in _read_registry_rows(parameters_path):
        name, value = row["symbol"].strip("`$ "), row.get("value", "")
        if name and re.fullmatch(NUMBER, value):
            spec = ParameterSpec(
                name, float(value), _norm_units(row.get("units", row.get("unit", "")))
            )
            _register(parameters, name, spec, parameters_path)
    return parameters


def load_canonical_symbols(notation_path: Path, parameters_path: Path) -> CanonicalRegistry:
    """Load both registries; fail closed on missing, empty or conflicting definitions."""
    symbols = _load_symbols(notation_path)
    parameters = _load_parameters(parameters_path)
    for path, table in ((notation_path, symbols), (parameters_path, parameters)):
        if not table:
            raise NotationContractError(f"no canonical symbol rows parsed from {path}")
    for name, param in parameters.items():
        sym = symbols.get(name)
        if sym is not None and sym.units != param.units:
            raise NotationContractError(f"conflicting units for {name!r} across registries")
    return CanonicalRegistry(symbols=symbols, parameters=parameters)


def _require_qmd(qmd_path: Path) -> None:
    if not qmd_path.is_file() or qmd_path.suffix != ".qmd":
        raise ValueError(f"scan target must be an existing .qmd file: {qmd_path}")


def _symbol_pattern(name: str) -> str:
    return rf"(?<![\w\\]){re.escape(name)}(?!\w)"


def _collisions(line: str, spec: SymbolSpec) -> Iterable[RawFinding]:
    sym = _symbol_pattern(spec.name)
    let_form = rf"\bLet\s+\$\s*{sym}\s*(?:\$|{DEFINITION_OPERATORS})"
    if re.search(rf"{sym}\s*{DEFINITION_OPERATORS}", line) or re.search(let_form, line):
        yield "RESERVED_SYMBOL_COLLISION", spec.name, f"reserved symbol {spec.name} redefined"


def _arity_violations(line: str, spec: SymbolSpec) -> Iterable[RawFinding]:
    if any(marker in line.lower() for marker in LEGACY_MARKERS):
        return
    sym = _symbol_pattern(spec.name)
    calls = [
        len(args.split(",")) if args.strip() else 0
        for args in re.findall(rf"{sym}\(([^()]*)\)", line)
    ]
    calls += [int(n) for n in re.findall(rf"{sym}/(\d+)", line)]
    for argc in (n for n in calls if n != spec.arity):
        legacy = (spec.name, argc) == LEGACY_ZVCF1
        code = "LEGACY_ZVCF1_CALL" if legacy else "OPERATOR_ARITY_MISMATCH"
        yield code, spec.name, f"{spec.name} used with arity {argc}; canonical is {spec.arity}"


def _line_findings(line: str, registry: CanonicalRegistry) -> Iterable[RawFinding]:
    for match in RAW_REGISTRY_LINK.finditer(line):
        target = Path(match.group(1)).name
        yield "RAW_NOTATION_MD_LINK", target, "link the rendered pages/notation route"
    for spec in registry.symbols.values():
        yield from (_collisions(line, spec) if spec.arity == 0 else _arity_violations(line, spec))


def _collect(qmd_path: Path, registry: CanonicalRegistry, check: LineCheck) -> list[AuditFinding]:
    findings = [
        AuditFinding(str(qmd_path), line_no, code, symbol, message)
        for line_no, line in enumerate(qmd_path.read_text(encoding="utf-8").splitlines(), start=1)
        for code, symbol, message in check(line, registry)
    ]
    return sorted(findings)


def audit_qmd_surface(qmd_path: Path, registry: CanonicalRegistry) -> list[AuditFinding]:
    """Audit one ``.qmd`` file for collisions, operator-arity drift and raw registry links."""
    _require_qmd(qmd_path)
    return _collect(qmd_path, registry, _line_findings)


def _parity_findings(line: str, registry: CanonicalRegistry, atol: float) -> Iterable[RawFinding]:
    for spec in registry.parameters.values():
        for match in re.finditer(rf"{_symbol_pattern(spec.name)}\s*=\s*{NUMBER}", line):
            tail = _norm_units(line[match.end() : match.end() + UNITS_LOOKAHEAD_CHARS])
            if abs(float(match.group(1)) - spec.value) > atol:
                yield "PARAMETER_VALUE_DRIFT", spec.name, f"{match.group(1)} != {spec.value}"
            elif spec.units and spec.units not in tail:
                yield "PARAMETER_UNITS_MISSING", spec.name, f"cite units of {spec.name}"


def verify_parameter_parity(
    qmd_path: Path, registry: CanonicalRegistry, *, atol: float = DEFAULT_ATOL
) -> list[AuditFinding]:
    """Check cited canonical constants match PARAMETERS.md within ``atol`` and carry units."""
    if type(atol) is not float or not math.isfinite(atol) or atol <= 0:
        raise ValueError(f"atol must be a finite positive float, got {atol!r}")
    _require_qmd(qmd_path)
    return _collect(qmd_path, registry, lambda line, reg: _parity_findings(line, reg, atol))


def assert_no_held_paths_touched(changed_paths: Iterable[str]) -> None:
    """Fail closed when any changed path intersects a standing hold."""
    for raw in changed_paths:
        path = raw.replace("\\", "/").removeprefix("./")
        if path.startswith(HELD_PATH_PREFIXES) or any(t in path for t in HELD_PATH_TOKENS):
            raise NotationContractError(f"standing hold path touched: {raw}")


def main(argv: list[str] | None = None) -> int:
    """Run the audit over every ``.qmd`` under the scan directories."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--scan-dir", action="append", dest="scan_dirs")
    parser.add_argument("--notation", default="NOTATION.md")
    parser.add_argument("--parameters", default="PARAMETERS.md")
    args = parser.parse_args(argv)
    root: Path = args.repo_root
    try:
        registry = load_canonical_symbols(root / args.notation, root / args.parameters)
    except NotationContractError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    qmd_files = sorted(
        qmd for scan in args.scan_dirs or DEFAULT_SCAN_DIRS for qmd in (root / scan).rglob("*.qmd")
    )
    audits = (
        audit_qmd_surface(q, registry) + verify_parameter_parity(q, registry) for q in qmd_files
    )
    findings = [finding for audit in audits for finding in audit]
    for f in findings:
        print(f"{Path(f.path).relative_to(root)}:{f.line_no}: {f.code} [{f.symbol}] {f.message}")
    print(f"{len(findings)} finding(s) across {len(qmd_files)} .qmd file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
