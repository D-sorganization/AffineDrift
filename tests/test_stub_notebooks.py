"""Tests for Jupyter notebook completeness and Colab button governance.

Enforces acceptance criteria for WEB-06.7:
1. No Colab button links to a notebook with fewer than 5 code cells.
2. Filled priority notebooks execute top to bottom without error via nbclient.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import nbformat
import pytest
from nbclient import NotebookClient

REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS_DIR = REPO_ROOT / "notebooks/geometry_of_motion"
BOOKS_DIR = REPO_ROOT / "books"

PRIORITY_NOTEBOOKS = [
    NOTEBOOKS_DIR / "vol1_ch3_superposition_in_control_affine_systems.ipynb",
    NOTEBOOKS_DIR / "vol1_ch7_counterfactual_analysis.ipynb",
    NOTEBOOKS_DIR / "vol2_ch5_underactuation_and_passive_dynamics.ipynb",
]

COLAB_PATTERN = re.compile(
    r"\[Open Notebook in Colab\]\(https://colab\.research\.google\.com/github/[^/]+/[^/]+/blob/[^/]+/(.+?)\)"
)


def _get_code_cell_count(notebook_path: Path) -> int:
    """Return the number of code cells in a notebook."""
    data = json.loads(notebook_path.read_text(encoding="utf-8"))
    return sum(1 for cell in data.get("cells", []) if cell.get("cell_type") == "code")


def test_no_colab_button_links_to_stub_notebook() -> None:
    """No Colab button across books/*.qmd may link to a notebook with < 5 code cells."""
    colab_links: list[tuple[Path, str, Path]] = []

    for qmd_path in sorted(BOOKS_DIR.glob("*.qmd")):
        text = qmd_path.read_text(encoding="utf-8")
        for match in COLAB_PATTERN.finditer(text):
            rel_notebook_path = match.group(1)
            target_notebook = REPO_ROOT / rel_notebook_path
            colab_links.append((qmd_path, rel_notebook_path, target_notebook))

    assert colab_links, "Expected at least one Colab link for the priority notebooks."

    for qmd_path, rel_nb, target_nb in colab_links:
        assert (
            target_nb.is_file()
        ), f"Colab button in {qmd_path.name} links to missing notebook: {rel_nb}"
        code_count = _get_code_cell_count(target_nb)
        assert (
            code_count >= 5
        ), f"Colab button in {qmd_path.name} links to stub notebook {rel_nb} with only {code_count} code cells (< 5)."


@pytest.mark.parametrize("notebook_path", PRIORITY_NOTEBOOKS)
def test_priority_notebooks_have_at_least_five_code_cells(notebook_path: Path) -> None:
    """Each filled priority notebook must have >= 5 code cells."""
    assert notebook_path.is_file(), f"Missing priority notebook: {notebook_path}"
    code_count = _get_code_cell_count(notebook_path)
    assert (
        code_count >= 5
    ), f"Priority notebook {notebook_path.name} has only {code_count} code cells; expected >= 5."


@pytest.mark.parametrize("notebook_path", PRIORITY_NOTEBOOKS)
def test_priority_notebooks_execute_top_to_bottom(notebook_path: Path) -> None:
    """Each filled priority notebook must execute top-to-bottom without error via nbclient."""
    assert notebook_path.is_file(), f"Missing priority notebook: {notebook_path}"
    nb = nbformat.read(str(notebook_path), as_version=4)  # type: ignore[no-untyped-call]
    client = NotebookClient(nb, timeout=60, kernel_name="python3")
    # Execute should run all code cells without raising CellExecutionError
    client.execute()


def _code_cell_sources(notebook_path: Path) -> list[str]:
    """Return the joined source of every code cell in a notebook."""
    data = json.loads(notebook_path.read_text(encoding="utf-8"))
    return [
        "".join(cell.get("source", []))
        for cell in data.get("cells", [])
        if cell.get("cell_type") == "code"
    ]


_COERCION_WRAPPERS = {"float", "int", "abs"}
_ARITHMETIC_NODES = (
    ast.BinOp,
    ast.UnaryOp,
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.operator,
    ast.unaryop,
)


def _unwrap_coercion(node: ast.AST) -> ast.AST:
    """Strip ``float(...)``/``int(...)``/``abs(...)`` wrappers around one argument.

    The check below is about an expression built from literals and names only. A
    numeric coercion of exactly that expression does not make it a computation,
    so ``float(18.5 * dt**3)`` is judged as ``18.5 * dt**3``.
    """
    while (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _COERCION_WRAPPERS
        and len(node.args) == 1
        and not node.keywords
    ):
        node = node.args[0]
    return node


def _is_literal_arithmetic(node: ast.AST) -> bool:
    """True when an expression is arithmetic over literals and names, with no call."""
    node = _unwrap_coercion(node)
    if any(isinstance(sub, ast.Call) for sub in ast.walk(node)):
        return False
    return any(isinstance(sub, ast.BinOp) for sub in ast.walk(node)) and all(
        isinstance(sub, _ARITHMETIC_NODES) for sub in ast.walk(node)
    )


def _error_targets(node: ast.AST) -> list[str]:
    """Names of assignment targets that denote an error quantity."""
    if isinstance(node, ast.Assign):
        names = [target.id for target in node.targets if isinstance(target, ast.Name)]
    elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
        names = [node.target.id]
    else:
        return []
    return [name for name in names if "error" in name.lower() or name.lower() in {"err", "errs"}]


@pytest.mark.parametrize("notebook_path", PRIORITY_NOTEBOOKS)
def test_priority_notebooks_never_assign_errors_from_literal_arithmetic(
    notebook_path: Path,
) -> None:
    """An error quantity must come from a computation, never from a polynomial in dt.

    A right-hand side assembled only from numeric literals and the loop variable
    (no call) is a fabricated curve, not a measurement -- the AD-B-01 defect.
    """
    assert notebook_path.is_file(), f"Missing priority notebook: {notebook_path}"
    offenders: list[str] = []
    for source in _code_cell_sources(notebook_path):
        for node in ast.walk(ast.parse(source)):
            targets = _error_targets(node)
            value = getattr(node, "value", None)
            if targets and value is not None and _is_literal_arithmetic(value):
                offenders.append(f"{targets} = {ast.unparse(value)}")
    assert not offenders, (
        f"{notebook_path.name} assigns an error quantity from literal arithmetic "
        f"(no call node): {offenders}"
    )


_MEASUREMENTS_PREFIX = "MEASUREMENTS "
_SLOPE_BOUNDS = {"position": (3.7, 4.4), "velocity": (2.7, 3.4)}


def _executed_notebook_output(notebook_path: Path) -> str:
    """Execute a notebook and return all stream output joined."""
    nb = nbformat.read(str(notebook_path), as_version=4)  # type: ignore[no-untyped-call]
    executed = NotebookClient(nb, timeout=60, kernel_name="python3").execute()
    chunks: list[str] = []
    for cell in executed.cells:
        if cell.cell_type != "code":
            continue
        for output in cell.get("outputs", []):
            text = output.get("text")
            if text:
                chunks.append(text if isinstance(text, str) else "".join(text))
    return "\n".join(chunks)


def test_superposition_notebook_measures_the_real_breakdown() -> None:
    """The vol1_ch3 notebook must integrate and print the true residual slopes.

    The polynomial it used to print gave a position slope of about 3.0; the
    double pendulum's position residual is O(dt^4) and its velocity residual
    O(dt^3), so the measured shortest-interval slopes are bounded above as well
    as below.
    """
    notebook_path = PRIORITY_NOTEBOOKS[0]
    output = _executed_notebook_output(notebook_path)
    lines = [line for line in output.splitlines() if line.startswith(_MEASUREMENTS_PREFIX)]
    assert lines, f"{notebook_path.name} printed no {_MEASUREMENTS_PREFIX!r} record"
    measurements = ast.literal_eval(lines[-1][len(_MEASUREMENTS_PREFIX) :])
    assert isinstance(measurements, dict)
    slopes = measurements["slopes_shortest_interval"]
    for name, (low, high) in _SLOPE_BOUNDS.items():
        assert low < slopes[name] < high, (
            f"{name} residual slope {slopes[name]:.3f} outside ({low}, {high}); "
            "the notebook must measure the integrated residual, not a polynomial"
        )
