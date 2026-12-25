"""The executable contract of the CF/CP explorer payload document (#5917, WP-6).

The payload is the only data surface shared by the WP-6 article and the
self-hosted OJS/JS explorer, and the JS consumer already refuses a malformed
document (``assertExplorerPayload`` in ``js/cf-cp-explorer.js``). The article
gate needs the same refusal in Python: a document that contradicts itself must
block the render instead of displaying a number no evidence supports.
"""

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from src.tools.build_cf_cp_explorer_payload import (
    EXPLORER_SCHEMA,
    ExplorerPayloadError,
    assert_explorer_payload,
    build_comparisons,
    serialize_payload,
    write_payload_text,
)
from src.tools.morad_cf_cp_bundle import DeclaredResult

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]


def _result(
    name: str, value: float, *, unit: str = "deg", tolerance: float = 0.0
) -> dict[str, Any]:
    return {"name": name, "value": value, "absolute_tolerance": tolerance, "unit": unit}


def _summary(name: str, value: float, tolerance: float = 0.0) -> dict[str, Any]:
    return {"name": name, "value": value, "absolute_tolerance": tolerance}


def _row(**over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "metric": "release_angle",
        "cf": _summary("cf_release_angle", 12.5),
        "cp": _summary("cp_release_angle", 11.0),
        "unit": "deg",
        "difference": 1.5,
        "relative_difference": 1.5 / 11.0,
    }
    row.update(over)
    return row


def _payload(**over: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": EXPLORER_SCHEMA,
        "bundle_id": "cf-cp-test",
        "protocol_id": "morad-release-regime",
        "source": {"repository": "D-sorganization/UpstreamDrift", "commit": "a" * 40},
        "results": [_result("cf_release_angle", 12.5), _result("cp_release_angle", 11.0)],
        "comparisons": [_row()],
    }
    payload.update(over)
    return payload


def test_accepts_the_canonical_document() -> None:
    assert_explorer_payload(_payload())


@pytest.mark.parametrize(
    "payload,message",
    [
        pytest.param(_payload(schema="affinedrift/other/v1"), "schema", id="schema"),
        pytest.param(_payload(results={}), "results", id="results-not-array"),
        pytest.param(_payload(bundle_id=""), "bundle_id", id="empty-bundle-id"),
        pytest.param(_payload(source={}), "repository", id="source-without-repository"),
        pytest.param(
            _payload(
                results=[_result("cf_release_angle", 12.5), _result("cf_release_angle", 12.5)],
                comparisons=[],
            ),
            "duplicate",
            id="duplicate-result-name",
        ),
        pytest.param(
            _payload(
                results=[_result("cf_release_angle", math.nan), _result("cp_release_angle", 11.0)]
            ),
            "finite",
            id="non-finite-result",
        ),
        pytest.param(
            _payload(
                results=[_result("cf_release_angle", True), _result("cp_release_angle", 11.0)]
            ),
            "number",
            id="boolean-is-not-a-number",
        ),
        pytest.param(
            _payload(results=[_result("cf_release_angle", 12.5, tolerance=-1.0)]),
            "tolerance",
            id="negative-tolerance",
        ),
        pytest.param(
            _payload(comparisons=[{"metric": "x", "unit": "deg"}]),
            "comparison",
            id="incomplete-row",
        ),
        pytest.param(
            _payload(comparisons=[_row(cf=_summary("ghost", 12.5))]),
            "ghost",
            id="undeclared-cf-name",
        ),
        pytest.param(
            _payload(comparisons=[_row(cf=_summary("cf_release_angle", 12.6))]),
            "summary",
            id="summary-diverges-from-result",
        ),
        pytest.param(
            _payload(comparisons=[_row(cp=_summary("cp_release_angle", 11.0), unit="m")]),
            "unit",
            id="row-unit-diverges",
        ),
        pytest.param(
            _payload(comparisons=[_row(difference=2.0)]),
            "difference",
            id="difference-contradicts-values",
        ),
        pytest.param(
            _payload(comparisons=[_row(relative_difference=0.5)]),
            "relative",
            id="relative-contradicts-difference",
        ),
        pytest.param(
            _payload(
                results=[_result("cf_gap", 1.0, unit="m"), _result("cp_gap", 0.0, unit="m")],
                comparisons=[
                    _row(
                        metric="gap",
                        cf=_summary("cf_gap", 1.0),
                        cp=_summary("cp_gap", 0.0),
                        unit="m",
                        difference=1.0,
                        relative_difference=1.0,
                    )
                ],
            ),
            "relative",
            id="relative-when-cp-is-zero",
        ),
        pytest.param(_payload(comparisons=[_row(), _row()]), "duplicate", id="duplicate-metric"),
    ],
)
def test_rejects_a_document_that_contradicts_itself(payload: dict[str, Any], message: str) -> None:
    with pytest.raises(ExplorerPayloadError, match=message):
        assert_explorer_payload(payload)


def test_accepts_a_difference_within_the_combined_declared_tolerance() -> None:
    payload = _payload(
        results=[
            _result("cf_release_angle", 12.5, tolerance=0.25),
            _result("cp_release_angle", 11.0, tolerance=0.25),
        ],
        comparisons=[
            _row(
                cf=_summary("cf_release_angle", 12.5, 0.25),
                cp=_summary("cp_release_angle", 11.0, 0.25),
                difference=1.8,
                relative_difference=1.8 / 11.0,
            )
        ],
    )

    assert_explorer_payload(payload)


def test_a_zero_cp_value_accepts_a_null_relative_difference() -> None:
    payload = _payload(
        results=[_result("cf_gap", 1.0, unit="m"), _result("cp_gap", 0.0, unit="m")],
        comparisons=[
            _row(
                metric="gap",
                cf=_summary("cf_gap", 1.0),
                cp=_summary("cp_gap", 0.0),
                unit="m",
                difference=1.0,
                relative_difference=None,
            )
        ],
    )

    assert_explorer_payload(payload)


def test_serialization_round_trips_the_contract_document() -> None:
    text = serialize_payload(_payload())

    assert json.loads(text) == _payload()
    assert "NaN" not in text


def test_serialization_refuses_a_non_finite_document() -> None:
    payload = _payload(comparisons=[_row(difference=math.nan)])

    with pytest.raises(ExplorerPayloadError, match="finite"):
        serialize_payload(payload)


def test_rejects_a_row_whose_cf_and_cp_citations_are_swapped() -> None:
    """A swapped row is internally consistent yet inverts the CF-CP sign."""
    swapped = _row(
        cf=_summary("cp_release_angle", 11.0),
        cp=_summary("cf_release_angle", 12.5),
        difference=-1.5,
        relative_difference=-1.5 / 12.5,
    )
    with pytest.raises(ExplorerPayloadError, match="must cite 'cf_release_angle'"):
        assert_explorer_payload(_payload(comparisons=[swapped]))


def test_rejects_a_row_citing_another_metrics_results() -> None:
    """A row may cite only its own metric's declared cf/cp results."""
    results = [
        _result("cf_release_angle", 12.5),
        _result("cp_release_angle", 11.0),
        _result("cf_shaft_lean", 12.5),
        _result("cp_shaft_lean", 11.0),
    ]
    foreign = _row(cf=_summary("cf_shaft_lean", 12.5), cp=_summary("cp_shaft_lean", 11.0))
    with pytest.raises(ExplorerPayloadError, match="must cite 'cf_release_angle'"):
        assert_explorer_payload(_payload(results=results, comparisons=[foreign]))


def test_rejects_a_document_missing_a_paired_comparison_row() -> None:
    """Dropping a fully paired metric's row must not silently hide it."""
    results = [
        _result("cf_release_angle", 12.5),
        _result("cp_release_angle", 11.0),
        _result("cf_shaft_lean", 12.5),
        _result("cp_shaft_lean", 11.0),
    ]
    with pytest.raises(ExplorerPayloadError, match="missing.*shaft_lean"):
        assert_explorer_payload(_payload(results=results))


def test_accepts_unpaired_declared_results_without_a_row() -> None:
    results = [
        _result("cf_release_angle", 12.5),
        _result("cp_release_angle", 11.0),
        _result("cf_only_metric", 1.0),
    ]

    assert_explorer_payload(_payload(results=results))


def test_a_failed_write_leaves_the_existing_payload_untouched(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "payload.json"
    target.write_text("previous", encoding="utf-8")

    def fail_replace(source: Any, destination: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("src.tools.build_cf_cp_explorer_payload.os.replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        write_payload_text(_payload(), target)

    assert target.read_text(encoding="utf-8") == "previous"
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize(
    "over",
    [
        {"results": [_result("cf_release_angle", 10**400)]},
        {"results": [_result("cf_release_angle", 1.0, tolerance=10**400)]},
        {"comparisons": [_row(difference=-(10**400))]},
        {"comparisons": [_row(relative_difference=10**400)]},
    ],
    ids=["value", "tolerance", "difference", "relative-difference"],
)
def test_integer_too_large_for_a_float_is_refused_not_crashed(over: dict[str, Any]) -> None:
    with pytest.raises(ExplorerPayloadError, match="must be finite"):
        assert_explorer_payload(_payload(**over))


@pytest.mark.parametrize(
    ("cf_val", "cp_val", "cf_tol", "cp_tol", "diff", "rel", "message"),
    [
        pytest.param(
            12.5,
            11.0,
            1e308,
            1e308,
            999999.0,
            999999.0 / 11.0,
            "tolerance",
            id="combined-tolerance-overflow",
        ),
        pytest.param(
            1e308,
            -1e308,
            1e308,
            1e308,
            0.0,
            0.0,
            "finite",
            id="difference-and-tolerance-overflow",
        ),
        pytest.param(1e308, -1e308, 0.0, 0.0, 1e308, 1.0, "finite", id="difference-overflow"),
        pytest.param(
            1e308,
            1e-10,
            0.0,
            0.0,
            1e308,
            0.0,
            "relative",
            id="relative-overflow-forged-zero",
        ),
    ],
)
def test_overflowing_intermediate_arithmetic_is_refused(
    cf_val: float,
    cp_val: float,
    cf_tol: float,
    cp_tol: float,
    diff: float,
    rel: float,
    message: str,
) -> None:
    """Overflow in cf-cp, tol_cf+tol_cp, or diff/|cp| must never pass as inf <= inf."""
    payload = _payload(
        results=[
            _result("cf_release_angle", cf_val, tolerance=cf_tol),
            _result("cp_release_angle", cp_val, tolerance=cp_tol),
        ],
        comparisons=[
            _row(
                cf=_summary("cf_release_angle", cf_val, cf_tol),
                cp=_summary("cp_release_angle", cp_val, cp_tol),
                difference=diff,
                relative_difference=rel,
            )
        ],
    )
    with pytest.raises(ExplorerPayloadError, match=message):
        assert_explorer_payload(payload)


@pytest.mark.parametrize(
    ("cf_val", "cp_val", "cf_tol", "cp_tol", "message"),
    [
        pytest.param(1e308, -1e308, 0.0, 0.0, "difference", id="diff-overflow"),
        pytest.param(1e308, 1e-10, 0.0, 0.0, "relative", id="relative-overflow"),
        pytest.param(12.5, 11.0, 1e308, 1e308, "tolerance", id="tolerance-overflow"),
    ],
)
def test_build_comparisons_refuses_overflowing_pairs(
    cf_val: float, cp_val: float, cf_tol: float, cp_tol: float, message: str
) -> None:
    """Direct callers of build_comparisons never receive non-finite derived numbers."""
    results = [
        DeclaredResult("cf_m", cf_val, "deg", cf_tol, "e.json", "cf_m"),
        DeclaredResult("cp_m", cp_val, "deg", cp_tol, "e.json", "cp_m"),
    ]
    with pytest.raises(ExplorerPayloadError, match=message):
        build_comparisons(results)
