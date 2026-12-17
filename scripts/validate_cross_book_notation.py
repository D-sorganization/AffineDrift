"""Read-only cross-book check of Quarto sources against NOTATION.md and PARAMETERS.md.

Refs #5632. Loads both registries and audits ``.qmd`` sources for reserved-symbol
redefinitions, legacy or unknown ADR-0062 versioned identifiers (``zvcf/1`` is a read-only
legacy alias; ``/N`` is a version, not an arity), raw relative links to the Markdown
registries, and cited constants that drift from PARAMETERS.md or omit units.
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
# Glyphs NOTATION.md/PARAMETERS.md deliberately overload by context: θ/α are radians in
# kinematics but degrees in the launch table, p is momentum and the parameter set, L is
# angular momentum and driver length. Any other conflicting redefinition fails closed.
OVERLOADED_SYMBOLS = frozenset({"α", "θ", "p", "L"})
# PARAMETERS.md lists both the ISA (1.225) and illustrative still-air (1.2) densities.
MULTI_VALUED_PARAMETERS = frozenset({"ρ"})
DIMENSIONLESS_UNITS = ("—", "-", "(none)", "dimensionless")
SYMBOL_MARKUP = "`$* "
UNIT_START_BOUNDARIES = frozenset(" \t$({[~,;:=")
UNIT_END_BOUNDARIES = frozenset(" \t$)]},;:.!?")
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
UNICODE_SCI = re.compile(r"(-?\d+(?:\.\d+)?)\s*×\s*10([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)")
IDENTIFIER = re.compile(r"\b([a-z]+)/(\d+)\b")
DEFINITION_OPERATORS = r"(?::=|\\coloneqq|\\triangleq|\\equiv)"
NUMBER = r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
# A cited value: plain, ``e``-notation, or scientific with LaTeX (``\times 10^{-6}``,
# ``\cdot``) or Unicode (``×10⁻⁶``, ``10^−6``) multiplication and exponent forms.
_MINUS = "-−"
CITED_VALUE = re.compile(
    rf"(?P<mant>[{_MINUS}]?\d+(?:\.\d+)?)"
    rf"(?:(?P<e>[eE][-+]?\d+)"
    rf"|\s*(?:×|\\times|\\cdot|·|⋅)\s*10\s*(?:"
    rf"\^\s*\{{\s*(?P<braced>[{_MINUS}+]?\d+)\s*\}}"
    rf"|\^\s*(?P<caret>[{_MINUS}+]?\d+)"
    rf"|(?P<sup>[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)))?"
)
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


@dataclass(frozen=True)
class ParameterSpec:
    """A canonical PARAMETERS.md constant."""

    name: str
    values: tuple[float, ...]
    units: str


@dataclass(frozen=True)
class CanonicalRegistry:
    """Symbols and ADR-0062 identifiers (``name/N`` -> is_legacy) plus PARAMETERS.md constants."""

    symbols: dict[str, SymbolSpec]
    identifiers: dict[str, bool]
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


def _invert(match: re.Match[str]) -> str:
    exponent = match.group(2) or "1"
    return match.group(1) + (exponent[1:] if exponent.startswith("-") else f"-{exponent}")


def _unit_key(text: str) -> str:
    """Comparable unit key keeping signed exponents: ``s⁻¹``, ``s^{-1}``, ``1/s`` -> ``s-1``.

    Division becomes a negative exponent, so ``m/s²`` and ``m·s⁻²`` share one key.
    """
    lowered = re.sub(r"\\[a-z]+", "", text.lower().translate(SUPERSCRIPTS)).replace("−", "-")
    lowered = re.sub(r"[\s{}^]", "", lowered)
    lowered = re.sub(r"(?<![0-9a-z.])1/", "/", lowered)
    lowered = re.sub(r"/([a-z]+)(-?\d+)?", _invert, lowered)
    return re.sub(r"-(?!\d)", "", re.sub(r"[^0-9a-z-]", "", lowered))


def _norm_units(units: str) -> str:
    """Normalize a registry Units cell; dimensionless markers become ``""``."""
    lowered = units.strip().lower()
    if not lowered or lowered.startswith(DIMENSIONLESS_UNITS):
        return ""
    return _unit_key(lowered)


def _cites_units(tail: str, units: str) -> bool:
    """True when a whole unit expression in ``tail`` normalizes exactly to ``units``.

    Candidates start and end on token boundaries, so ``m`` never matches inside
    ``model`` and ``s`` never matches ``s⁻¹`` or the end of ``tests``.
    """
    starts = [0] + [i for i in range(1, len(tail)) if tail[i - 1] in UNIT_START_BOUNDARIES]
    ends = [k for k in range(1, len(tail)) if tail[k] in UNIT_END_BOUNDARIES] + [len(tail)]
    return any(_unit_key(tail[s:k]) == units for s in starts for k in ends if k > s)


def _row_units(row: dict[str, str]) -> str:
    return _norm_units(row.get("units", row.get("unit", "")))


def _register(table: dict[str, Any], key: str, spec: object, source: Path) -> None:
    if key in table and table[key] != spec:
        raise NotationContractError(f"duplicate/conflicting symbol definition {key!r} in {source}")
    table[key] = spec


def _read_registry_rows(path: Path, key: str = "symbol") -> list[dict[str, str]]:
    if not path.is_file():
        raise NotationContractError(f"canonical registry missing: {path}")
    rows = _parse_markdown_tables(path.read_text(encoding="utf-8"))
    return [row for row in rows if key in row]


def _load_symbols(notation_path: Path) -> dict[str, SymbolSpec]:
    symbols: dict[str, SymbolSpec] = {}
    for row in _read_registry_rows(notation_path):
        name = row["symbol"].strip(SYMBOL_MARKUP)
        if name and ("units" in row or "unit" in row):
            units = "" if name in OVERLOADED_SYMBOLS else _row_units(row)
            _register(symbols, name, SymbolSpec(name, units), notation_path)
    return symbols


def _load_identifiers(notation_path: Path) -> dict[str, bool]:
    identifiers: dict[str, bool] = {}
    for row in _read_registry_rows(notation_path, "identifier"):
        ident = row["identifier"].strip(SYMBOL_MARKUP)
        if IDENTIFIER.fullmatch(ident):
            legacy = "legacy" in row.get("definition", "").lower()
            _register(identifiers, ident, legacy, notation_path)
    return identifiers


def _parse_value(text: str) -> float | None:
    """Parse a plain or Unicode scientific (``4.5×10⁻⁴``) number; ``None`` for formulas."""
    text = text.strip()
    if sci := UNICODE_SCI.fullmatch(text):
        return float(sci.group(1)) * 10.0 ** int(sci.group(2).translate(SUPERSCRIPTS))
    return float(text) if re.fullmatch(NUMBER, text) else None


def _load_parameters(parameters_path: Path) -> dict[str, ParameterSpec]:
    parameters: dict[str, ParameterSpec] = {}
    for row in _read_registry_rows(parameters_path):
        name, value = row["symbol"].strip(SYMBOL_MARKUP), _parse_value(row.get("value", ""))
        if not name or value is None:
            continue
        values: tuple[float, ...] = (value,)
        if name in MULTI_VALUED_PARAMETERS and name in parameters:
            prior = parameters.pop(name)
            if prior.units != _row_units(row):
                raise NotationContractError(
                    f"conflicting units for {name!r} across multi-valued rows in {parameters_path}"
                )
            values = prior.values + values
        _register(parameters, name, ParameterSpec(name, values, _row_units(row)), parameters_path)
    return parameters


def load_canonical_symbols(notation_path: Path, parameters_path: Path) -> CanonicalRegistry:
    """Load both registries; fail closed on missing, empty or conflicting definitions."""
    symbols, identifiers = _load_symbols(notation_path), _load_identifiers(notation_path)
    parameters = _load_parameters(parameters_path)
    tables = ((notation_path, symbols), (notation_path, identifiers), (parameters_path, parameters))
    for path, table in tables:
        if not table:
            raise NotationContractError(f"no canonical symbol rows parsed from {path}")
    for name, param in parameters.items():
        sym = symbols.get(name)
        if sym is not None and sym.units and sym.units != param.units:
            raise NotationContractError(f"conflicting units for {name!r} across registries")
    return CanonicalRegistry(symbols=symbols, identifiers=identifiers, parameters=parameters)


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


def _identifier_findings(line: str, identifiers: dict[str, bool]) -> Iterable[RawFinding]:
    families = {ident.split("/")[0] for ident in identifiers}
    tagged_legacy = any(marker in line.lower() for marker in LEGACY_MARKERS)
    for match in IDENTIFIER.finditer(line):
        ident = match.group(0)
        if match.group(1) not in families:
            continue
        if ident not in identifiers:
            yield "UNKNOWN_IDENTIFIER_VERSION", ident, f"{ident} is not an ADR-0062 identifier"
        elif identifiers[ident] and not tagged_legacy:
            yield "LEGACY_IDENTIFIER_USE", ident, f"{ident} is a read-only legacy alias"


def _line_findings(line: str, registry: CanonicalRegistry) -> Iterable[RawFinding]:
    for match in RAW_REGISTRY_LINK.finditer(line):
        target = Path(match.group(1)).name
        yield "RAW_NOTATION_MD_LINK", target, "link the rendered pages/notation route"
    yield from _identifier_findings(line, registry.identifiers)
    for spec in registry.symbols.values():
        yield from _collisions(line, spec)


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


def _cited_value(match: re.Match[str]) -> float:
    """Numeric value of a ``CITED_VALUE`` match, including scientific exponents."""
    mantissa = float(match.group("mant").replace("−", "-"))
    if match.group("e"):
        return float(match.group("mant").replace("−", "-") + match.group("e"))
    exponent = match.group("braced") or match.group("caret")
    if exponent is not None:
        return mantissa * 10.0 ** int(exponent.replace("−", "-"))
    if match.group("sup"):
        return mantissa * 10.0 ** int(match.group("sup").translate(SUPERSCRIPTS))
    return mantissa


def _parity_findings(line: str, registry: CanonicalRegistry, atol: float) -> Iterable[RawFinding]:
    for spec in registry.parameters.values():
        pattern = re.compile(rf"{_symbol_pattern(spec.name)}\s*=\s*{CITED_VALUE.pattern}")
        for match in pattern.finditer(line):
            tail = line[match.end() : match.end() + UNITS_LOOKAHEAD_CHARS]
            cited = _cited_value(match)
            if all(abs(cited - value) > atol for value in spec.values):
                yield "PARAMETER_VALUE_DRIFT", spec.name, f"{cited:g} not in {spec.values}"
            elif spec.units and not _cites_units(tail, spec.units):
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
    missing = [scan for scan in args.scan_dirs or () if not (root / scan).is_dir()]
    if missing:
        print(f"error: --scan-dir not found: {', '.join(missing)}", file=sys.stderr)
        return 2
    scans = args.scan_dirs or DEFAULT_SCAN_DIRS
    qmd_files = sorted(qmd for scan in scans for qmd in (root / scan).rglob("*.qmd"))
    audits = (
        audit_qmd_surface(q, registry) + verify_parameter_parity(q, registry) for q in qmd_files
    )
    findings = sorted(finding for audit in audits for finding in audit)
    for f in findings:
        rel = Path(f.path).relative_to(root).as_posix()
        print(f"{rel}:{f.line_no}: {f.code} [{f.symbol}] {f.message}")
    print(f"{len(findings)} finding(s) across {len(qmd_files)} .qmd file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
