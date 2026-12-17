"""Doc-drift guard for the CF/CP explorer pipeline reference (#5917, WP-6).

The stage table in ``docs/development/cf-cp-explorer-pipeline.md`` must name real
modules, entry points, typed failures, CLI wrappers and exit codes, and every CF/CP
module on disk must appear in it, so the reference cannot drift from the code.
"""

from __future__ import annotations

import ast
import importlib
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from src.tools.build_cf_cp_explorer_payload import EXPLORER_SCHEMA

REPO_ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = REPO_ROOT / "docs" / "development" / "cf-cp-explorer-pipeline.md"
TABLE_BEGIN = "<!-- cf-cp-stages:begin -->"
TABLE_END = "<!-- cf-cp-stages:end -->"
NONE_CELL = "—"
TABLE_COLUMNS = ("Stage", "Module", "Entry point", "Fails closed with", "CLI", "Exit codes")
CF_CP_MODULE_GLOBS = (
    "scripts/cf_cp/[!_]*.py",
    "scripts/*cf_cp*.py",
    "src/tools/*cf_cp*.py",
    "js/cf-cp-*.js",
)
_CODE_SPAN = re.compile(r"`([^`]+)`")
_REPO_PATH = re.compile(r"^(?:docs|scripts|src|js|config|tests|data)/[\w./-]+\.(?:py|js|json|md)$")


@dataclass(frozen=True)
class StageRow:
    """One parsed row of the stage table; cells keep their literal text."""

    stage: str
    module: str
    entry: str
    failure: str
    cli: str
    exit_codes: str


def _cell_code(cell: str) -> str:
    """Return the single code span in *cell*, or the em dash placeholder."""
    if cell == NONE_CELL:
        return NONE_CELL
    spans = _CODE_SPAN.findall(cell)
    if len(spans) != 1:
        raise ValueError(f"cell must hold exactly one code span or {NONE_CELL}: {cell!r}")
    return str(spans[0])


def _split_row(line: str) -> list[str]:
    """Split one Markdown table row into stripped cells."""
    if not (line.startswith("|") and line.endswith("|")):
        raise ValueError(f"not a table row: {line!r}")
    return [cell.strip() for cell in line[1:-1].split("|")]


def parse_stage_table(text: str) -> list[StageRow]:
    """Parse the marked stage table; raise ValueError on any malformed part."""
    if text.count(TABLE_BEGIN) != 1 or text.count(TABLE_END) != 1:
        raise ValueError("doc must hold exactly one marked stage table")
    body = text.split(TABLE_BEGIN, 1)[1].split(TABLE_END, 1)[0]
    lines = [line.strip() for line in body.strip().splitlines() if line.strip()]
    if len(lines) < 3:
        raise ValueError("stage table needs a header, a separator and at least one row")
    if tuple(_split_row(lines[0])) != TABLE_COLUMNS:
        raise ValueError(f"stage table header must be {TABLE_COLUMNS}")
    rows: list[StageRow] = []
    for line in lines[2:]:
        cells = _split_row(line)
        if len(cells) != len(TABLE_COLUMNS):
            raise ValueError(f"row must have {len(TABLE_COLUMNS)} cells: {line!r}")
        stage, *coded, exits = cells
        module, entry, failure, cli = (_cell_code(cell) for cell in coded)
        rows.append(StageRow(stage, module, entry, failure, cli, exits))
    return rows


def _exit_codes(cell: str) -> set[int]:
    """Parse an exit-code cell such as ``0, 1, 2`` (or the em dash for none)."""
    if cell == NONE_CELL:
        return set()
    return {int(token) for token in cell.split(",")}


def _main_return_codes(path: Path) -> set[int]:
    """Return every integer literal that ``main`` in *path* returns."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mains = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    if len(mains) != 1:
        raise ValueError(f"{path} must define exactly one top-level main")
    return {
        node.value.value
        for node in ast.walk(mains[0])
        if isinstance(node, ast.Return)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, int)
    }


def _dotted(path: str) -> str:
    """Return the importable dotted name of a repo-relative ``.py`` path."""
    return path.removesuffix(".py").replace("/", ".")


def _cli_exposes_main(cli: str, module: str) -> bool:
    """True when *cli* defines ``main`` itself or imports it from *module*."""
    tree = ast.parse((REPO_ROOT / cli).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "main" and cli == module:
            return True
        if isinstance(node, ast.ImportFrom) and node.module == _dotted(module):
            if any(alias.name == "main" for alias in node.names):
                return True
    return False


@pytest.fixture(scope="module")
def doc_text() -> str:
    return DOC_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def rows(doc_text: str) -> list[StageRow]:
    return parse_stage_table(doc_text)


def test_every_stage_module_and_cli_exists(rows: list[StageRow]) -> None:
    """Each module and CLI wrapper the table names is a real file."""
    for row in rows:
        assert (REPO_ROOT / row.module).is_file(), row.module
        if row.cli != NONE_CELL:
            assert (REPO_ROOT / row.cli).is_file(), row.cli


def test_python_entry_points_and_failures_are_real(rows: list[StageRow]) -> None:
    """Python entry points are callable and each typed failure is an Exception."""
    python_rows = [row for row in rows if row.module.endswith(".py")]
    assert python_rows
    for row in python_rows:
        module = importlib.import_module(_dotted(row.module))
        assert callable(getattr(module, row.entry)), row.entry
        failure = getattr(module, row.failure)
        assert isinstance(failure, type) and issubclass(failure, Exception), row.failure


def test_js_entry_points_are_defined_and_failures_thrown(rows: list[StageRow]) -> None:
    """JS entry points are top-level functions; a named failure is actually thrown."""
    js_rows = [row for row in rows if row.module.endswith(".js")]
    assert js_rows
    for row in js_rows:
        source = (REPO_ROOT / row.module).read_text(encoding="utf-8")
        assert re.search(rf"^function {re.escape(row.entry)}\(", source, re.M), row.entry
        if row.failure != NONE_CELL:
            assert f"throw new {row.failure}(" in source, row.failure


def test_cli_wrappers_expose_the_stage_main(rows: list[StageRow]) -> None:
    """Every listed CLI defines main or imports it from the stage module."""
    for row in rows:
        if row.cli != NONE_CELL:
            assert _cli_exposes_main(row.cli, row.module), row.cli


def test_documented_exit_codes_match_main(rows: list[StageRow]) -> None:
    """The exit codes in the table are exactly the integers ``main`` returns."""
    for row in rows:
        documented = _exit_codes(row.exit_codes)
        if row.cli == NONE_CELL:
            assert documented == set(), row.stage
            continue
        assert documented == _main_return_codes(REPO_ROOT / row.module), row.stage


def test_every_cf_cp_module_is_documented(rows: list[StageRow]) -> None:
    """A new CF/CP module fails this test until the reference lists it."""
    listed = {row.module for row in rows} | {row.cli for row in rows}
    on_disk = {
        path.relative_to(REPO_ROOT).as_posix()
        for pattern in CF_CP_MODULE_GLOBS
        for path in REPO_ROOT.glob(pattern)
    }
    assert on_disk
    assert on_disk - listed == set()


def test_every_cited_repo_path_exists(doc_text: str) -> None:
    """Each backticked repository path anywhere in the doc resolves to a file."""
    cited = {span for span in _CODE_SPAN.findall(doc_text) if _REPO_PATH.match(span)}
    assert cited
    assert {path for path in cited if not (REPO_ROOT / path).is_file()} == set()


def test_doc_names_the_payload_schema(doc_text: str) -> None:
    """The documented payload schema id is the one the builder emits."""
    assert f"`{EXPLORER_SCHEMA}`" in doc_text


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("no markers here", id="no-markers"),
        pytest.param(f"{TABLE_BEGIN}\n{TABLE_END}\n{TABLE_BEGIN}{TABLE_END}", id="two-tables"),
        pytest.param(f"{TABLE_BEGIN}\n| a |\n{TABLE_END}", id="too-short"),
        pytest.param(
            f"{TABLE_BEGIN}\n| a | b |\n|---|---|\n| x | y |\n{TABLE_END}", id="bad-header"
        ),
        pytest.param(
            f"{TABLE_BEGIN}\n| {' | '.join(TABLE_COLUMNS)} |\n|-|-|-|-|-|-|\n| 1 | x |\n{TABLE_END}",
            id="short-row",
        ),
        pytest.param(
            f"{TABLE_BEGIN}\n| {' | '.join(TABLE_COLUMNS)} |\n|-|-|-|-|-|-|\n"
            f"| 1 | `a` `b` | `e` | `F` | {NONE_CELL} | {NONE_CELL} |\n{TABLE_END}",
            id="two-code-spans",
        ),
        pytest.param(
            f"{TABLE_BEGIN}\n| {' | '.join(TABLE_COLUMNS)} |\n|-|-|-|-|-|-|\n"
            f"| 1 | plain | `e` | `F` | {NONE_CELL} | {NONE_CELL} |\n{TABLE_END}",
            id="no-code-span",
        ),
    ],
)
def test_parser_rejects_malformed_tables(text: str) -> None:
    """The parser fails closed instead of reading a partial or ambiguous table."""
    with pytest.raises(ValueError):
        parse_stage_table(text)
