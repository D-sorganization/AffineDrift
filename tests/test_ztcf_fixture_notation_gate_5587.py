"""Failing-first suite for #5587 slice: ZTCF fixture parity and raw notation-link gate.

The ZTCF half pins the published v2 fixture to its schema and to the rigid
three-link model with strictly positive, finite float64 parameters. The
notation half rejects reader-surface links to the raw ``NOTATION.md`` source,
which Quarto neither renders nor copies, so every such link 404s on the site.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from src.tools.ztcf_fixture_notation_gate import (
    FIXTURE_RELPATH,
    SCHEMA_RELPATH,
    ZtcfNotationGateError,
    audit_notation_anchor_links,
    audit_rendered_notation_links,
    notation_page_anchors,
    validate_float64_payload,
    verify_ztcf_fixture_parity,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
# Ratchet ceiling for live raw NOTATION.md links on reader surfaces (2026-12-17
# count). Lower it as links are repointed; never raise it. The two survivors are
# absolute github.com permalinks to the source file, which resolve for the reader;
# every relative link to the raw source 404s on the rendered site.
LIVE_RAW_NOTATION_LINK_CEILING = 2


def _live_fixture() -> dict:
    return json.loads((REPO_ROOT / FIXTURE_RELPATH).read_text(encoding="utf-8"))


def _seed_ztcf(tmp_path: Path, fixture: dict) -> Path:
    for relpath in (SCHEMA_RELPATH, FIXTURE_RELPATH):
        (tmp_path / relpath).parent.mkdir(parents=True, exist_ok=True)
    schema_text = (REPO_ROOT / SCHEMA_RELPATH).read_text(encoding="utf-8")
    (tmp_path / SCHEMA_RELPATH).write_text(schema_text, encoding="utf-8")
    (tmp_path / FIXTURE_RELPATH).write_text(json.dumps(fixture), encoding="utf-8")
    return tmp_path


def test_live_fixture_passes_rigid_three_link_parity() -> None:
    report = verify_ztcf_fixture_parity(REPO_ROOT)
    assert report.ok is True
    assert report.model_version == "2.0"
    assert report.dof == 3
    assert report.flexible_state_count == 0
    assert report.checked_float_count > 9


def test_parity_report_is_frozen() -> None:
    report = verify_ztcf_fixture_parity(REPO_ROOT)
    with pytest.raises(AttributeError):
        report.ok = False  # type: ignore[misc]


def _mutate(fixture: dict, case: str) -> None:
    model = fixture["model"]
    if case == "version":
        model["version"] = "1.0"
    elif case == "dof":
        fixture["state"]["q"] = [0.1, 0.2, 0.3, 0.4]
    elif case == "flexible":
        fixture["retained"]["internal_states"] = ["shaft bending mode 1"]
    elif case == "two_links":
        model["parameters"]["masses"] = [10.0, 5.0]
    elif case == "zero_inertia":
        model["parameters"]["inertias"][2] = 0.0
    elif case == "negative_length":
        model["parameters"]["lengths"][0] = -0.3


@pytest.mark.parametrize(
    "case",
    ["version", "dof", "flexible", "two_links", "zero_inertia", "negative_length"],
)
def test_parity_rejects_model_drift(tmp_path: Path, case: str) -> None:
    fixture = copy.deepcopy(_live_fixture())
    _mutate(fixture, case)
    with pytest.raises(ZtcfNotationGateError):
        verify_ztcf_fixture_parity(_seed_ztcf(tmp_path, fixture))


def test_parity_names_the_nonpositive_parameter(tmp_path: Path) -> None:
    fixture = copy.deepcopy(_live_fixture())
    _mutate(fixture, "zero_inertia")
    with pytest.raises(ZtcfNotationGateError, match="inertias"):
        verify_ztcf_fixture_parity(_seed_ztcf(tmp_path, fixture))


def test_parity_rejects_schema_violation(tmp_path: Path) -> None:
    fixture = copy.deepcopy(_live_fixture())
    del fixture["parity"]
    with pytest.raises(ZtcfNotationGateError, match="schema"):
        verify_ztcf_fixture_parity(_seed_ztcf(tmp_path, fixture))


def test_parity_rejects_nonstandard_json_constants(tmp_path: Path) -> None:
    root = _seed_ztcf(tmp_path, _live_fixture())
    path = root / FIXTURE_RELPATH
    text = path.read_text(encoding="utf-8").replace('"shaft_mass": 0.3', '"shaft_mass": NaN')
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ZtcfNotationGateError, match="NaN"):
        verify_ztcf_fixture_parity(root)


def test_parity_rejects_missing_repo_root(tmp_path: Path) -> None:
    with pytest.raises(ZtcfNotationGateError):
        verify_ztcf_fixture_parity(tmp_path / "absent")


@pytest.mark.parametrize(
    "bad_value",
    [True, np.bool_(False), complex(1, 0), float("nan"), float("inf"), -float("inf")],
)
def test_float64_payload_rejects_bool_complex_and_nonfinite(bad_value: object) -> None:
    with pytest.raises(ZtcfNotationGateError, match=r"\$\.x\[1\]"):
        validate_float64_payload({"x": [1.0, bad_value]})


def test_float64_payload_counts_numeric_leaves_without_mutation() -> None:
    payload = {"a": [1, 2.5, np.float64(3.0)], "b": {"c": "text", "d": [None, 4]}}
    snapshot = copy.deepcopy(payload)
    assert validate_float64_payload(payload) == 4
    assert payload == snapshot


def _write_qmd(root: Path, relpath: str, text: str) -> None:
    path = root / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_notation_gate_flags_raw_links_and_accepts_rendered(tmp_path: Path) -> None:
    _write_qmd(
        tmp_path,
        "articles/demo/ch01.qmd",
        "See [Notation](../../NOTATION.md) and [OK](../../pages/notation.qmd).\n"
        "```markdown\n[Ignored](../../NOTATION.md)\n```\n"
        "Also [frag](../../NOTATION.md#dcr) and [site](/pages/notation.html#dcr).\n",
    )
    report = audit_rendered_notation_links(tmp_path, scan_roots=("articles",))
    assert report.ok is False
    assert report.scanned_files == 1
    assert [(f.rule_id, f.line) for f in report.findings] == [
        ("RAW_NOTATION_MD_LINK", 1),
        ("RAW_NOTATION_MD_LINK", 5),
    ]
    assert report.findings[1].target == "../../NOTATION.md#dcr"
    assert report.findings[0].source_path == "articles/demo/ch01.qmd"


def test_notation_gate_passes_clean_tree_and_skips_absent_roots(tmp_path: Path) -> None:
    _write_qmd(tmp_path, "pages/a.qmd", "[Notation](notation.qmd)\n")
    report = audit_rendered_notation_links(tmp_path)
    assert report.ok is True
    assert report.findings == ()
    assert report.scanned_files == 1


def test_notation_gate_rejects_scan_root_escape(tmp_path: Path) -> None:
    with pytest.raises(ZtcfNotationGateError, match="escapes"):
        audit_rendered_notation_links(tmp_path, scan_roots=("../outside",))


def test_live_physics_of_golf_chapters_have_no_raw_notation_links() -> None:
    report = audit_rendered_notation_links(
        REPO_ROOT, scan_roots=("articles/The_Physics_of_Golf/quarto",)
    )
    assert report.findings == ()


def test_live_reader_surfaces_do_not_grow_raw_notation_links() -> None:
    report = audit_rendered_notation_links(REPO_ROOT)
    assert len(report.findings) <= LIVE_RAW_NOTATION_LINK_CEILING, report.findings


def _seed_notation_page(root: Path) -> Path:
    """Write a notation page that includes a source with explicit and bare headings."""
    _write_qmd(
        root,
        "NOTATION.md",
        "# Contract\n\n"
        "## Drift and Control {#drift-and-control}\n\n"
        "## DCR and DgCR {#term-dcr}\n\n"
        "## Coordinate Frame Conventions\n\n"
        "### Volume II: Transverse Coordinates Along a Curve\n\n"
        "```markdown\n# Fenced Heading\n```\n",
    )
    _write_qmd(
        root,
        "pages/notation.qmd",
        "---\ntitle: Notation\n---\n\n## Authority and Limit\n\n"
        "{{< include ../NOTATION.md >}}\n",
    )
    return root


def test_anchor_ids_prefer_explicit_id_over_heading_slug(tmp_path: Path) -> None:
    anchors = notation_page_anchors(_seed_notation_page(tmp_path))
    assert {"drift-and-control", "term-dcr", "authority-and-limit"} <= anchors
    # An explicit {#id} replaces the heading slug, it does not add to it.
    assert "dcr-and-dgcr" not in anchors
    assert "coordinate-frame-conventions" in anchors
    assert "volume-ii-transverse-coordinates-along-a-curve" in anchors
    # A heading inside a fenced code block renders as code, not a heading.
    assert "fenced-heading" not in anchors


def test_anchor_ids_refuse_a_missing_page(tmp_path: Path) -> None:
    with pytest.raises(ZtcfNotationGateError, match="notation page"):
        notation_page_anchors(tmp_path)


def test_anchor_audit_flags_dead_anchor_on_rendered_page_only(tmp_path: Path) -> None:
    _seed_notation_page(tmp_path)
    _write_qmd(
        tmp_path,
        "articles/demo/ch01.qmd",
        "Live [DCR](../pages/notation.html#term-dcr) and dead "
        "[DCR](../pages/notation.html#dcr-and-dgcr) and bare "
        "[notation](../pages/notation.html) and source "
        "[NOTATION](../../NOTATION.md#dcr-and-dgcr).\n"
        "```\n[Fenced dead](../pages/notation.html#nope)\n```\n",
    )

    report = audit_notation_anchor_links(tmp_path, scan_roots=("articles",))

    assert report.ok is False
    assert [(f.rule_id, f.line) for f in report.findings] == [("DEAD_NOTATION_ANCHOR", 1)]
    assert report.findings[0].anchor == "dcr-and-dgcr"
    assert report.findings[0].source_path == "articles/demo/ch01.qmd"


def test_anchor_audit_passes_when_every_anchor_resolves(tmp_path: Path) -> None:
    _seed_notation_page(tmp_path)
    _write_qmd(
        tmp_path,
        "articles/demo/ch01.qmd",
        "[DCR](../pages/notation.html#term-dcr) and "
        "[frames](../pages/notation.html#coordinate-frame-conventions)\n",
    )
    report = audit_notation_anchor_links(tmp_path, scan_roots=("articles",))
    assert report.ok is True
    assert report.findings == ()


def test_anchor_audit_resolves_sibling_notation_links_from_pages(tmp_path: Path) -> None:
    _seed_notation_page(tmp_path)
    _write_qmd(
        tmp_path,
        "pages/demo.qmd",
        "Live [DCR](notation.html#term-dcr) and dead "
        "[DCR](notation.html#dcr-and-dgcr) and "
        "[fenced](notation.html#fenced-heading).\n",
    )

    report = audit_notation_anchor_links(tmp_path, scan_roots=("pages",))

    assert [(f.source_path, f.anchor) for f in report.findings] == [
        ("pages/demo.qmd", "dcr-and-dgcr"),
        ("pages/demo.qmd", "fenced-heading"),
    ]


def test_anchor_audit_ignores_bare_notation_html_outside_pages(tmp_path: Path) -> None:
    _seed_notation_page(tmp_path)
    _write_qmd(
        tmp_path,
        "articles/demo/ch01.qmd",
        "[Sibling](notation.html#nope) resolves beside the source, not to pages/.\n",
    )

    report = audit_notation_anchor_links(tmp_path, scan_roots=("articles",))

    assert report.ok is True
    assert report.findings == ()


def test_live_reader_surfaces_have_no_dead_notation_anchors() -> None:
    report = audit_notation_anchor_links(REPO_ROOT)
    assert report.findings == (), "\n".join(
        f"{f.source_path}:{f.line} -> #{f.anchor}" for f in report.findings
    )


def test_every_function_in_the_gate_module_has_a_docstring() -> None:
    """The CI readability check requires a docstring on every function."""
    import ast

    import src.tools.ztcf_fixture_notation_gate as gate

    tree = ast.parse(Path(gate.__file__).read_text(encoding="utf-8"))
    missing = [
        f"{node.name}:{node.lineno}"
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and ast.get_docstring(node) is None
    ]
    if missing:
        pytest.fail(f"functions without a docstring: {missing}")
