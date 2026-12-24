"""Doc-drift guard for the #5911 counterfactual bundle v2 reference.

``docs/development/counterfactual-bundle-v2.md`` documents every top-level field of
``data/ztcf/counterfactual_bundle_v2.schema.json`` and every #5911 pipeline stage.
The field table must match the schema's required fields and its enum/const values
exactly, and the stage table must name real files, entry points and typed failures,
covering every #5911 module on disk, so the reference cannot drift from the code.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = REPO_ROOT / "docs" / "development" / "counterfactual-bundle-v2.md"
SCHEMA_PATH = REPO_ROOT / "data" / "ztcf" / "counterfactual_bundle_v2.schema.json"
FIELDS_MARK = "cfb-v2-fields"
STAGES_MARK = "cfb-v2-stages"
FIELD_COLUMNS = ("Field", "Type or value", "Meaning")
STAGE_COLUMNS = ("Stage", "File", "Entry point", "Fails closed with")
NONE_CELL = "—"
MODULE_GLOBS = ("src/affine_control/*.py", "scripts/*.py", "js/*.js")
MODULE_MARKERS = ("#5911", "counterfactual-bundle/v2")
_CODE = re.compile(r"`([^`]+)`")
_REPO_PATH = re.compile(r"^(?:config|data|docs|js|schemas|scripts|src|tests)/[\w./-]+\.\w+$")


def _rows(text: str, mark: str, columns: tuple[str, ...]) -> list[list[str]]:
    """Return the cells of the table between ``<!-- mark:begin -->`` and ``:end``."""
    begin, end = f"<!-- {mark}:begin -->", f"<!-- {mark}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError(f"doc must hold exactly one {mark} table")
    body = text.split(begin, 1)[1].split(end, 1)[0]
    lines = [ln.strip() for ln in body.strip().splitlines() if ln.strip()]
    if len(lines) < 3 or not all(ln.startswith("|") and ln.endswith("|") for ln in lines):
        raise ValueError(f"{mark} table needs a header, a separator and rows")
    split = [[c.strip() for c in ln[1:-1].split("|")] for ln in lines]
    if tuple(split[0]) != columns:
        raise ValueError(f"{mark} header must be {columns}")
    rows = split[2:]
    for row in rows:
        if len(row) != len(columns):
            raise ValueError(f"{mark} row must have {len(columns)} cells: {row}")
    return rows


def _one_code(cell: str) -> str:
    """The single code span in *cell*, or the em-dash placeholder."""
    if cell == NONE_CELL:
        return NONE_CELL
    spans = _CODE.findall(cell)
    if len(spans) != 1:
        raise ValueError(f"cell must hold one code span or {NONE_CELL}: {cell!r}")
    return str(spans[0])


def _doc() -> str:
    return DOC_PATH.read_text(encoding="utf-8")


def _schema() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return loaded


def _schema_values(spec: dict[str, Any]) -> set[str]:
    """Literal values a field may take, as rendered in the doc (JSON spelling)."""
    if "const" in spec:
        return {json.dumps(spec["const"]).strip('"')}
    if "enum" in spec:
        return {str(v) for v in spec["enum"]}
    return set()


def _python_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
    }


def _js_exports(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"const \w+ = \{([^}]*)\};\s*if \(typeof module", text)
    if match is None:
        raise ValueError(f"{path} has no exports object")
    return {name.strip() for name in match.group(1).split(",") if name.strip()}


def _pipeline_modules() -> set[str]:
    found = set()
    for pattern in MODULE_GLOBS:
        for path in REPO_ROOT.glob(pattern):
            head = path.read_text(encoding="utf-8")[:600]
            if any(marker in head for marker in MODULE_MARKERS):
                found.add(path.relative_to(REPO_ROOT).as_posix())
    return found


def test_field_table_matches_schema_required_fields_exactly() -> None:
    schema = _schema()
    rows = _rows(_doc(), FIELDS_MARK, FIELD_COLUMNS)
    names = [_one_code(row[0]) for row in rows]
    if len(names) != len(set(names)):
        raise AssertionError(f"duplicate field rows: {names}")
    required = set(schema["required"])
    if set(names) != required or required != set(schema["properties"]):
        raise AssertionError(
            f"missing {sorted(required - set(names))}, extra {sorted(set(names) - required)}"
        )


def test_field_values_match_schema_enums_and_consts() -> None:
    props = _schema()["properties"]
    for row in _rows(_doc(), FIELDS_MARK, FIELD_COLUMNS):
        name = _one_code(row[0])
        expected = _schema_values(props[name])
        if not expected:
            continue
        documented = set(_CODE.findall(row[1]))
        if documented != expected:
            raise AssertionError(f"{name}: doc {sorted(documented)} != schema {sorted(expected)}")


def test_preload_and_switch_rows_describe_the_kernel() -> None:
    rows = _rows(_doc(), FIELDS_MARK, FIELD_COLUMNS)
    meanings = {_one_code(row[0]): row[2].lower() for row in rows}
    preload, switch = meanings["initial_preload_J"], meanings["switch_time_s"]
    for phrase in ("first sample", "theta_p = sqrt(2e/k)", "refuses"):
        if phrase not in preload:
            raise AssertionError(f"initial_preload_J row must state {phrase!r}: {preload}")
    if "away from the reference" in switch or "branch switches" in switch:
        raise AssertionError(f"switch_time_s row claims a branch switch: {switch}")
    for phrase in ("wall", "first sample at or after", "resolved_contact", "frozen_reaction"):
        if phrase not in switch:
            raise AssertionError(f"switch_time_s row must state {phrase!r}: {switch}")


def test_operator_signatures_and_provenance_keys_are_documented() -> None:
    defs = _schema()["$defs"]
    text = _doc()
    sigs = {p["const"] for p in defs["operator_signatures"]["properties"].values()}
    keys = set(defs["provenance"]["properties"])
    missing = sorted(v for v in sigs | keys if f"`{v}`" not in text)
    if missing:
        raise AssertionError(f"undocumented signatures or provenance keys: {missing}")


def test_stage_table_names_real_files_entry_points_and_failures() -> None:
    for stage, file_cell, entry_cell, fail_cell in _rows(_doc(), STAGES_MARK, STAGE_COLUMNS):
        rel = _one_code(file_cell)
        path = REPO_ROOT / rel
        if not path.is_file():
            raise AssertionError(f"{stage}: {rel} does not exist")
        names = _js_exports(path) if rel.endswith(".js") else _python_names(path)
        for cell in (entry_cell, fail_cell):
            name = _one_code(cell)
            if name != NONE_CELL and name not in names:
                raise AssertionError(f"{stage}: {name} is not defined in {rel}")


def test_stage_table_covers_every_5911_module_on_disk() -> None:
    listed = {_one_code(r[1]) for r in _rows(_doc(), STAGES_MARK, STAGE_COLUMNS)}
    missing = sorted(_pipeline_modules() - listed)
    if missing:
        raise AssertionError(f"#5911 modules missing from the stage table: {missing}")


def test_every_cited_repo_path_exists() -> None:
    cited = {span for span in _CODE.findall(_doc()) if _REPO_PATH.match(span)}
    missing = sorted(p for p in cited if not (REPO_ROOT / p).exists())
    if not cited or missing:
        raise AssertionError(f"cited paths missing: {missing} (cited {len(cited)})")


@pytest.mark.parametrize(
    "text",
    [
        "no table",
        "<!-- m:begin -->\n| A | B |\n|---|---|\n<!-- m:end -->",
        "<!-- m:begin -->\n| X | Y |\n|---|---|\n| a | b |\n<!-- m:end -->",
        "<!-- m:begin -->\n| A | B |\n|---|---|\n| a |\n<!-- m:end -->",
        "<!-- m:begin -->\n<!-- m:begin -->\n| A | B |\n|---|---|\n| a | b |\n<!-- m:end -->",
    ],
)
def test_table_parser_fails_closed(text: str) -> None:
    with pytest.raises(ValueError):
        _rows(text, "m", ("A", "B"))


@pytest.mark.parametrize("cell", ["plain", "`a` and `b`", ""])
def test_code_cell_parser_fails_closed(cell: str) -> None:
    with pytest.raises(ValueError):
        _one_code(cell)
