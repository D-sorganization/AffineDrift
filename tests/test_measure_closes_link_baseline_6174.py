"""Failing-first TDD & DbC tests for the #6174 closes-link adoption measurer.

The gate is live on ``main`` in report-only mode; #6174 still owes the
*measurement* that the owner-gated flip-to-required step depends on. These tests
pin that measurer's observable contract: the population rules must agree with the
one shared parser, hostile input must fail closed, and the reported rate must be
exact and advisory.
"""

from __future__ import annotations

import io
import json
import math
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import pytest

from scripts.measure_closes_link_baseline import (
    TARGET_ADOPTION_RATE,
    BaselineContractError,
    measure_closes_link_baseline,
    parse_records,
    render_report,
)
from scripts.measure_closes_link_baseline import (
    main as cli_main,
)


def _pr(
    number: int = 1,
    title: str = "feat: adopt the gate",
    body: object = "Context.\n\nCloses #6174\n",
    labels: object = (),
    author: object = "d-sorgcodexagent[bot]",
) -> dict[str, object]:
    return {"number": number, "title": title, "body": body, "labels": labels, "author": author}


# -- population rules: they must agree with the parser already on main --------


def test_closing_link_counts_as_adopted() -> None:
    report = measure_closes_link_baseline([_pr()])
    assert (report.enforced_total, report.closing_link_total) == (1, 1)
    assert report.adoption_rate == Decimal("1.0000") and report.meets_target is True


def test_exempt_and_na_prefixes_leave_the_denominator() -> None:
    records = [
        _pr(1, "chore(deps): bump"),
        _pr(2, "docs: typo"),
        _pr(3, "ci: workflow"),
        _pr(4, "meta: board"),
        _pr(5, "feat: adopt", author="dependabot[bot]"),
        _pr(6, "perf: faster copy", body="none"),
    ]
    report = measure_closes_link_baseline(records)
    assert (report.enforced_total, report.exempt_total) == (0, 6)
    assert report.adoption_rate is None and report.meets_target is None
    assert report.recommendation == "insufficient-sample"


def test_waiver_and_refs_only_are_enforced_but_not_adopted() -> None:
    records = [
        _pr(1, "fix(ci): drift", body="Refs #6174", labels=["closes-waiver"]),
        _pr(2, "fix(ci): drift", body="Refs #6174"),
        _pr(3, "feat: adopt", body="no link here"),
        _pr(4, "feat: adopt"),
    ]
    report = measure_closes_link_baseline(records)
    assert report.enforced_total == 4 and report.closing_link_total == 1
    assert (report.waived_total, report.refs_without_waiver_total) == (1, 1)
    assert report.missing_link_total == 1
    assert report.adoption_rate == Decimal("0.2500")
    assert report.meets_target is False and report.recommendation == "keep-report-only"


def test_rate_follows_the_shared_parser_not_a_looser_guess() -> None:
    """Org-qualified links count; zero, glued, foreign-org and coded ones do not."""
    report = measure_closes_link_baseline(
        [
            _pr(1, "feat: a", body="Closes #6174"),
            _pr(2, "feat: b", body="Closes #0"),
            _pr(3, "feat: c", body="Closes D-sorganization/OtherRepo#9"),
            _pr(4, "feat: d", body="Closes SomeOtherOrg/AffineDrift#9"),
            _pr(5, "feat: e", body="Fixes `#6174`"),
            _pr(6, "feat: f", body="Closes #6174abc"),
            _pr(7, "feat: g", body=None),
        ]
    )
    assert report.enforced_total == 7 and report.closing_link_total == 2
    assert report.missing_link_total == 5
    assert report.adoption_rate == Decimal("0.2857")


# -- Design by Contract: hostile input fails closed, never skews a rate ------


_REJECTIONS: list[tuple[str, object, str]] = [
    ("number", True, "number"),
    ("number", False, "number"),
    ("number", 1.5, "number"),
    ("number", None, "number"),
    ("number", "1", "number"),
    ("number", [], "number"),
    ("number", {}, "number"),
    ("title", None, "title"),
    ("title", True, "title"),
    ("title", 3, "title"),
    ("title", ["feat: x"], "title"),
    ("title", "   ", "title"),
    ("author", True, "author"),
    ("author", 3, "author"),
    ("author", ["x"], "author"),
    ("author", {"name": "x"}, "author"),
    ("labels", "closes-waiver", "labels"),
    ("labels", 7, "labels"),
    ("labels", {"name": "x"}, "labels"),
    ("labels", [1], "labels"),
    ("labels", [None], "labels"),
]


@pytest.mark.parametrize(("field", "value", "needle"), _REJECTIONS)
def test_hostile_field_fails_closed(field: str, value: object, needle: str) -> None:
    """bool-as-int, None, wrong type and blank all refuse; none coerce to a verdict."""
    with pytest.raises(BaselineContractError, match=needle):
        parse_records([{**_pr(), field: value}])


def test_gh_shapes_are_accepted() -> None:
    assert parse_records([_pr(author=None)])[0].author == ""
    assert parse_records([_pr(author={"login": "renovate[bot]"})])[0].author == "renovate[bot]"
    report = measure_closes_link_baseline(
        [_pr(1, "fix: a", body="Refs #6174", labels=[{"name": "closes-waiver"}])]
    )
    assert (report.enforced_total, report.waived_total) == (1, 1)


@pytest.mark.parametrize("payload", [None, "[]", 3, {"number": 1}, [3], [[{"number": 1}]]])
def test_payload_must_be_a_list_of_record_mappings(payload: object) -> None:
    with pytest.raises(BaselineContractError, match="list|mapping"):
        parse_records(payload)


def test_keys_duplicates_and_bounds_are_refused() -> None:
    with pytest.raises(BaselineContractError, match="keys"):
        parse_records([{1: "one"}])
    with pytest.raises(BaselineContractError, match="duplicate"):
        parse_records([_pr(7), _pr(7)])
    with pytest.raises(BaselineContractError, match="NUL"):
        parse_records([_pr(body="Closes #6174\x00")])
    with pytest.raises(BaselineContractError, match="at most"):
        parse_records([_pr(title="feat: " + "x" * 2000)])
    with pytest.raises(BaselineContractError, match="at most"):
        parse_records([_pr(body="feat: " + "y" * 300_000)])


def test_an_empty_sample_is_refused_rather_than_reporting_zero() -> None:
    with pytest.raises(BaselineContractError, match="non-empty"):
        measure_closes_link_baseline([])


@pytest.mark.parametrize(
    "target",
    [
        0,
        -1,
        1.5,
        TARGET_ADOPTION_RATE * 2,
        True,
        "0.75",
        Decimal("0.00001"),
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_target_rate_must_be_a_finite_number_in_the_unit_interval(target: object) -> None:
    with pytest.raises(BaselineContractError, match="target_rate"):
        measure_closes_link_baseline([_pr()], target_rate=target)  # type: ignore[arg-type]


# -- review regressions (#6400): fail-open coercion, rounding, unreadable input --


@pytest.mark.parametrize("payload", [None, 123, 0, True, False, {}, {"number": 1}, "[]", "feat"])
def test_non_list_payload_raises_the_contract_error_not_a_typeerror(payload: object) -> None:
    """Valid JSON that is not a list must fail closed, never coerce or traceback."""
    with pytest.raises(BaselineContractError, match="list"):
        measure_closes_link_baseline(payload)  # type: ignore[arg-type]


@pytest.mark.parametrize("literal", ["null", "123", "true", "{}", '"[]"'])
def test_cli_exits_two_on_non_list_json(tmp_path: Path, literal: str) -> None:
    broken = tmp_path / "nl.json"
    broken.write_text(literal, encoding="utf-8")
    out = io.StringIO()
    with redirect_stdout(out):
        assert cli_main(["--json-path", str(broken)]) == 2
    assert "list" in json.loads(out.getvalue())["error"]


def test_a_missing_or_directory_json_path_exits_two(tmp_path: Path) -> None:
    for path in (str(tmp_path / "absent.json"), str(tmp_path)):
        out = io.StringIO()
        with redirect_stdout(out):
            assert cli_main(["--json-path", path]) == 2
        assert "unreadable" in json.loads(out.getvalue())["error"]


def test_rounding_never_turns_a_miss_into_a_pass() -> None:
    """2 of 3 is 0.6666.., which quantises to 0.6667: it must not satisfy a 0.6667 target."""
    records = [_pr(1, "feat: a"), _pr(2, "feat: b"), _pr(3, "feat: c", body="none")]
    report = measure_closes_link_baseline(records, target_rate=Decimal("0.6667"))
    assert report.adoption_rate == Decimal("0.6667")
    assert report.meets_target is False
    assert report.recommendation == "keep-report-only"


def test_an_exact_target_still_passes_despite_truncation() -> None:
    """2 of 3 genuinely equals a 2/3 target; truncation must not manufacture a miss."""
    records = [_pr(1, "feat: a"), _pr(2, "feat: b"), _pr(3, "feat: c", body="none")]
    report = measure_closes_link_baseline(records, target_rate=Decimal(2) / Decimal(3))
    assert report.meets_target is True
    assert report.recommendation == "owner-review-flip"


def test_forged_pass_and_reason_fields_are_ignored_and_recomputed() -> None:
    """Verdicts always come from the shared parser, never from the dump's own claims."""
    forged = {
        **_pr(1, "feat: a", body="no link at all"),
        "passed": True,
        "reason": "closing_link_present",
        "adoption_rate": "1.0000",
    }
    report = measure_closes_link_baseline([forged])
    assert report.enforced_total == 1 and report.closing_link_total == 0
    assert report.missing_link_total == 1
    assert report.adoption_rate == Decimal("0.0000")


# -- bot login shapes: gh's ``app/<name>`` must mean what the gate's ``<name>[bot]`` means


def test_app_slash_bot_login_is_exempt_like_the_same_bot_in_bracket_form() -> None:
    """``gh pr list --json author`` emits ``app/dependabot``; the gate judges ``dependabot[bot]``."""
    records = [
        _pr(
            1,
            "fix(deps): bump x",
            body="none",
            author={"login": "app/dependabot", "is_bot": True},
        ),
        _pr(2, "fix(deps): bump y", body="none", author="dependabot[bot]"),
    ]
    report = measure_closes_link_baseline(records)
    assert (report.enforced_total, report.exempt_total) == (0, 2)
    assert report.adoption_rate is None and report.meets_target is None


def test_app_login_normalisation_covers_every_listed_bot_and_no_other_app() -> None:
    """Only the gate's own bot list is exempt; an unlisted App PR stays enforced."""
    records = [
        _pr(1, "fix(deps): bump", body="none", author={"login": "app/renovate"}),
        _pr(
            2,
            "feat: adopt",
            body="no link here",
            author={"login": "app/d-sorgcodexagent", "is_bot": True},
        ),
    ]
    report = measure_closes_link_baseline(records)
    assert (report.enforced_total, report.exempt_total) == (1, 1)
    assert report.missing_link_total == 1
    assert report.adoption_rate == Decimal("0.0000")


def test_parse_records_normalises_the_app_login_to_the_bracket_form() -> None:
    (record,) = parse_records([_pr(1, author={"login": "app/dependabot"})])
    assert record.author == "dependabot[bot]"


@pytest.mark.parametrize("author", ["app/", "app/ ", "app/dependabot[bot]", "app/a/b"])
def test_an_unexpected_app_login_is_refused_rather_than_guessed(author: object) -> None:
    with pytest.raises(BaselineContractError, match="author"):
        parse_records([_pr(1, author=author)])


# -- numeric contract: exact, finite, never a binary float -------------------


def test_rate_is_a_decimal_and_never_a_binary_float() -> None:
    records = [_pr(n, "feat: t") for n in (1, 2, 3)]
    records += [_pr(n, "feat: t", body="x") for n in (4, 5)]
    report = measure_closes_link_baseline(records)
    assert isinstance(report.adoption_rate, Decimal)
    assert not isinstance(report.adoption_rate, float)
    assert report.adoption_rate == Decimal("0.6000")
    assert math.isfinite(float(report.adoption_rate))


def test_a_denominator_of_sixty_stays_exact_and_hits_the_target() -> None:
    records = [_pr(n, "feat: t", body="Closes #6174" if n % 4 else "none") for n in range(1, 61)]
    report = measure_closes_link_baseline(records)
    assert report.enforced_total == 60 and report.closing_link_total == 45
    assert report.adoption_rate == Decimal("0.7500")
    assert report.meets_target is True and report.recommendation == "owner-review-flip"


# -- output contract --------------------------------------------------------


def test_render_report_is_canonical_json_with_decimal_as_string() -> None:
    payload = json.loads(render_report(measure_closes_link_baseline([_pr()])))
    assert payload["adoption_rate"] == "1.0000"
    assert payload["target_rate"] == "0.7500"
    assert payload["enforced_total"] == 1
    assert payload["recommendation"] == "owner-review-flip"
    assert payload["decision_owner_gated"] is True
    # The recommendation is advice only: nothing here flips the gate.
    assert "flip-to-required is an owner decision" in payload["note"]


# -- CLI contract -----------------------------------------------------------


def _dump(tmp_path: Path, records: list[dict[str, object]]) -> str:
    target = tmp_path / "prs.json"
    target.write_text(json.dumps(records), encoding="utf-8")
    return str(target)


def _run_cli(tmp_path: Path, records: list[dict[str, object]]) -> tuple[int, object]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = cli_main(["--json-path", _dump(tmp_path, records)])
    return code, json.loads(out.getvalue())


def test_cli_emits_canonical_json_and_exits_zero(tmp_path: Path) -> None:
    code, payload = _run_cli(tmp_path, [_pr(1, "feat: a"), _pr(2, "fix: b", body="none")])
    assert code == 0
    assert payload["adoption_rate"] == "0.5000"
    assert payload["recommendation"] == "keep-report-only"


def test_cli_accepts_gh_shaped_author_and_label_objects(tmp_path: Path) -> None:
    records = [
        {
            "number": 1,
            "title": "feat: a",
            "body": "Closes #6174",
            "labels": [{"name": "enhancement"}],
            "author": {"login": "d-sorgcodexagent[bot]"},
        },
        {"number": 2, "title": "fix: b", "body": "none", "labels": [], "author": None},
    ]
    code, payload = _run_cli(tmp_path, records)
    assert code == 0 and payload["closing_link_total"] == 1
    assert payload["missing_link_total"] == 1


def test_cli_contract_violation_exits_two(tmp_path: Path) -> None:
    code, payload = _run_cli(tmp_path, [{"number": "1", "title": "feat: a"}])
    assert code == 2 and "number" in payload["error"]


def test_cli_rejects_malformed_json_without_a_traceback(tmp_path: Path) -> None:
    broken = tmp_path / "bad.json"
    broken.write_text("{not json", encoding="utf-8")
    out = io.StringIO()
    with redirect_stdout(out):
        assert cli_main(["--json-path", str(broken)]) == 2
    assert "valid UTF-8 JSON" in json.loads(out.getvalue())["error"]
