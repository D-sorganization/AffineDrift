"""Failing-first offline TDD & DbC tests for #5923 immutable evidence ledger."""

from __future__ import annotations

import ast
import dataclasses
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from src.tools.tgm_evidence_ledger_5923 import (
    EXIT_AUDIT_FAILED,
    EXIT_CONTRACT_ERROR,
    EXIT_OK,
    MAX_PAYLOAD_DEPTH,
    MAX_PAYLOAD_VISITS,
    ClaimLedgerEntry,
    DuplicateClaimIdError,
    FrontmatterContractError,
    LedgerContractError,
    LedgerTypeError,
    NumericDomainError,
    PayloadCycleOrDepthError,
    build_evidence_ledger,
    evaluate_ledger_payload,
    inspect_nested_payload,
    parse_draft_frontmatter,
    verify_evidence_ledger,
)

SRC_FILE = Path(__file__).resolve().parents[1] / "src" / "tools" / "tgm_evidence_ledger_5923.py"
VALID_FM = "---\ntitle: TGM Scientific Review\ndraft: true\nlisting: false\n---\nBody.\n"

ROBERTS_2001 = {
    "bib_key": "roberts2001contacttime",
    "bib_path": "references/affine-drift.bib",
    "line_start": 1369,
    "line_end": 1379,
    "access_tier": "full-text",
}
ABSTRACT_ONLY_BIB = {
    "bib_key": "abstract_note_1999",
    "bib_path": "references/affine-drift.bib",
    "line_start": 1400,
    "line_end": 1408,
    "access_tier": "abstract-only",
}


def _baseline_claims() -> list[dict[str, object]]:
    return [
        {
            "claim_id": "C01-06",
            "chapter_anchor": "ch01",
            "page_anchor": "6th-ed-p24",
            "verdict": "Contradicted",
            "falsification_label": "refuted",
            "citation_keys": ("roberts2001contacttime",),
            "simulation_refs": ("@sec-ch01-3d-plane",),
            "measurement_dim": 3,
        },
        {
            "claim_id": "C02-27",
            "chapter_anchor": "ch06",
            "page_anchor": "6th-ed-p58",
            "verdict": "Partly supported",
            "falsification_label": "qualified",
            "citation_keys": ("roberts2001contacttime",),
            "simulation_refs": ("@sec-ch06-same-rpm",),
            "feel_only_cue": False,
        },
        {
            "claim_id": "C02-27F",
            "chapter_anchor": "ch06",
            "page_anchor": "6th-ed-p59",
            "verdict": "Unfalsifiable",
            "falsification_label": "unfalsifiable",
            "feel_only_cue": True,
        },
        {
            "claim_id": "CG-03",
            "chapter_anchor": "ch04",
            "page_anchor": "6th-ed-p91",
            "verdict": "Misapplied physics",
            "falsification_label": "refuted",
            "citation_keys": ("roberts2001contacttime",),
            "simulation_refs": ("sim:cg03_inertial_angular_impulse",),
            "inertial_impulse_anchored": True,
        },
        {
            "claim_id": "C02-19",
            "chapter_anchor": "ch08+ch12",
            "page_anchor": "6th-ed-p142",
            "verdict": "Supported",
            "falsification_label": "confirmed",
            "citation_keys": ("roberts2001contacttime",),
            "legacy_row_id": "C12-04",
        },
    ]


def test_valid_cited_verdicts_rulings_and_deep_immutability() -> None:
    caller_meta = {"edition": "1982-6th"}
    claims = _baseline_claims()
    claims[0]["metadata"] = caller_meta
    ledger = build_evidence_ledger(
        claims, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
    )
    caller_meta["edition"] = "mutated"
    assert ledger.claims_by_id["C01-06"].metadata["edition"] == "1982-6th"
    with pytest.raises(dataclasses.FrozenInstanceError):
        ledger.manuscript_draft = False  # type: ignore[misc]
    with pytest.raises(TypeError):
        ledger.claims_by_id["C99"] = ledger.claims_by_id["C01-06"]  # type: ignore[index]

    report = verify_evidence_ledger(ledger)
    assert report.passed is True and report.findings == () and report.exit_code == EXIT_OK


def test_uncited_refuted_and_confirmed_verdicts_rejected() -> None:
    claims = [
        {
            "claim_id": "C05-01",
            "chapter_anchor": "ch05",
            "page_anchor": "6th-ed-p70",
            "verdict": "Contradicted",
            "falsification_label": "refuted",
        },
        {
            "claim_id": "C05-02",
            "chapter_anchor": "ch05",
            "page_anchor": "6th-ed-p71",
            "verdict": "Supported",
            "falsification_label": "confirmed",
        },
    ]
    ledger = build_evidence_ledger(claims, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    report = verify_evidence_ledger(ledger)
    assert report.passed is False and report.exit_code == EXIT_AUDIT_FAILED
    by_id = {f.claim_id: f.rule_id for f in report.findings}
    assert by_id["C05-01"] == "UNSUPPORTED_FALSIFICATION_LABEL"
    assert by_id["C05-02"] == "UNSUPPORTED_FALSIFICATION_LABEL"


def test_wp1_abstract_only_adverse_verdict_and_ruling_violations_rejected() -> None:
    claims = _baseline_claims()
    claims[0]["citation_keys"] = ("abstract_note_1999",)
    claims[0]["measurement_dim"] = 2
    claims[2]["verdict"] = "Supported"
    claims[2]["falsification_label"] = "confirmed"
    claims[2]["citation_keys"] = ("roberts2001contacttime",)
    claims[3]["citation_keys"] = ("abstract_note_1999",)
    claims[3]["inertial_impulse_anchored"] = False
    ledger = build_evidence_ledger(
        claims,
        [ROBERTS_2001, ABSTRACT_ONLY_BIB],
        row_id_map={"C12-04": "WRONG-ID"},
        frontmatter_text=VALID_FM,
    )
    report = verify_evidence_ledger(ledger)
    rules = {(f.claim_id, f.rule_id) for f in report.findings}
    assert ("C01-06", "WP1_ABSTRACT_ONLY_ADVERSE") in rules
    assert ("C01-06", "C01_06_3D_MEASUREMENT_REQUIRED") in rules
    assert ("C02-27F", "FEEL_ONLY_MUST_BE_UNFALSIFIABLE") in rules
    assert ("CG-03", "WP1_ABSTRACT_ONLY_ADVERSE") in rules
    assert ("CG-03", "CG03_INERTIAL_IMPULSE_REQUIRED") in rules
    assert ("C02-19", "CH08_CH12_ROW_MAP_MISMATCH") in rules


def test_duplicate_claim_ids_fail_closed() -> None:
    dup = [_baseline_claims()[0], _baseline_claims()[0]]
    with pytest.raises(DuplicateClaimIdError) as exc_info:
        build_evidence_ledger(dup, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    assert isinstance(exc_info.value, ValueError)


@pytest.mark.parametrize("bad_int", [True, False, 3.0, "3"])
def test_bool_vs_int_and_type_errors_subclass_type_error(bad_int: object) -> None:
    claims = _baseline_claims()
    claims[0]["measurement_dim"] = bad_int
    with pytest.raises(LedgerTypeError) as exc_info:
        build_evidence_ledger(
            claims, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
        )
    assert isinstance(exc_info.value, TypeError)


@pytest.mark.parametrize("bad_tol", [float("nan"), float("inf"), float("-inf"), -1e-9, 10**400])
def test_nan_inf_negative_and_huge_int_overflow_rejected(bad_tol: object) -> None:
    claims = _baseline_claims()
    claims[0]["confidence_tol"] = bad_tol
    with pytest.raises(NumericDomainError) as exc_info:
        build_evidence_ledger(
            claims, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
        )
    assert isinstance(exc_info.value, ValueError)


@pytest.mark.parametrize(
    "bad_fm",
    [
        "no delimiters",
        "---\ndraft: true\n",
        "---\ndraft: false\n---\n",
        "---\ndraft: 1\n---\n",
        "bad\x00fm",
    ],
)
def test_malformed_or_unlocked_frontmatter_and_exit_code_2(bad_fm: str) -> None:
    with pytest.raises(FrontmatterContractError):
        parse_draft_frontmatter(bad_fm)
    code = evaluate_ledger_payload(
        _baseline_claims(),
        [ROBERTS_2001],
        row_id_map={"C12-04": "C02-19"},
        frontmatter_text=bad_fm,
    )
    assert code == EXIT_CONTRACT_ERROR


def test_iterative_cycle_and_depth_guard_prevents_recursion_error() -> None:
    cyclic: dict[str, object] = {"claim_id": "C99-01"}
    cyclic["self"] = cyclic
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(cyclic, max_depth=16)

    deep: dict[str, object] = {"leaf": "ok"}
    for _ in range(25):
        deep = {"nest": deep}
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(deep, max_depth=16)


def _diamond(levels: int) -> list[object]:
    """Return a shared-structure diamond whose every level reuses the level below twice."""
    node: list[object] = ["leaf"]
    for _ in range(levels - 1):
        node = [node, node]
    return node


def test_shared_diamond_inside_depth_bounds_fails_closed_on_visits() -> None:
    payload = _diamond(MAX_PAYLOAD_DEPTH)
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload(payload, max_depth=MAX_PAYLOAD_DEPTH)
    message = str(exc_info.value)
    assert "visit" in message.lower()
    assert "cyclic" not in message.lower()
    assert "max_depth" not in message
    with pytest.raises(PayloadCycleOrDepthError) as raised:
        inspect_nested_payload(payload, max_depth=4 * MAX_PAYLOAD_DEPTH)
    assert "visit" in str(raised.value).lower()


def test_deep_non_shared_payload_still_reports_depth_not_visits() -> None:
    deep: dict[str, object] = {"leaf": "ok"}
    for _ in range(25):
        deep = {"nest": deep}
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload(deep, max_depth=MAX_PAYLOAD_DEPTH)
    message = str(exc_info.value)
    assert "max_depth" in message
    assert "visit" not in message.lower()


@pytest.mark.parametrize("visits", [MAX_PAYLOAD_VISITS - 1, MAX_PAYLOAD_VISITS])
def test_flat_payload_at_or_below_the_visit_cap_still_passes(visits: int) -> None:
    inspect_nested_payload([{} for _ in range(visits - 1)])


def test_flat_payload_one_visit_over_the_cap_fails_closed() -> None:
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload([{} for _ in range(MAX_PAYLOAD_VISITS)])
    assert "visit" in str(exc_info.value).lower()


@pytest.mark.parametrize(
    "bad_visits", [True, False, 3.0, "3", float("nan"), float("inf"), -1, None]
)
def test_max_visits_override_is_validated_like_max_depth(bad_visits: object) -> None:
    """Refuse an out-of-domain budget from the validator alone, on a leaf-free payload.

    ``PayloadCycleOrDepthError`` derives from ``LedgerContractError``, so walking a container
    lets the walk's own refusal satisfy ``pytest.raises`` and the row passes even when
    ``_require_bound`` never runs. A scalar enters no container, so the only reachable raise is
    the precondition, and the exact type separates it from the walk subclass.
    """
    with pytest.raises(LedgerContractError) as exc_info:
        inspect_nested_payload("flat_scalar", max_visits=bad_visits)  # type: ignore[arg-type]
    assert type(exc_info.value) is LedgerContractError
    assert "max_visits must be a non-negative int" in str(exc_info.value)


def test_max_visits_override_tightens_the_bound_without_a_cycle_or_depth_breach() -> None:
    payload: list[object] = [{"left": "a"}, {"right": "b"}]
    inspect_nested_payload(payload, max_visits=7)
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload(payload, max_visits=6)
    assert "visit" in str(exc_info.value).lower()
    inspect_nested_payload("flat_scalar", max_visits=0)


def test_visit_cap_is_enforced_through_the_public_builder_with_exit_code_2() -> None:
    wide: list[dict[str, object]] = [_baseline_claims()[0]] * (MAX_PAYLOAD_VISITS + 1)
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        build_evidence_ledger(wide, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    assert "visit" in str(exc_info.value).lower()
    code = evaluate_ledger_payload(
        wide, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR


class _CountingWideMapping(Mapping[str, int]):
    """A mapping that records every member the walk pulls out of it."""

    def __init__(self, width: int) -> None:
        self.width = width
        self.key_pulls = 0
        self.value_lookups = 0

    def __len__(self) -> int:
        return self.width

    def __iter__(self) -> Iterator[str]:
        for index in range(self.width):
            self.key_pulls += 1
            yield f"k{index}"

    def __getitem__(self, key: str) -> int:
        self.value_lookups += 1
        return 0


def test_single_node_fan_out_fails_closed_without_materialising_the_node() -> None:
    """One node's fan-out is charged per pulled occurrence, streamed one child at a time.

    Failing-first against the eager walk this raised nothing while pulling every key
    (``2 * width`` pulls) and every value, because children were materialised before any
    descendant was charged and leaves were never charged.
    """
    wide = _CountingWideMapping(MAX_PAYLOAD_VISITS * 2)
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload(wide)
    assert "visit" in str(exc_info.value).lower()
    assert wide.key_pulls < wide.width
    assert wide.value_lookups < wide.width
    assert wide.key_pulls + wide.value_lookups <= MAX_PAYLOAD_VISITS + 2


def test_wide_scalar_children_are_charged_as_occurrences() -> None:
    payload = {f"k{index}": index for index in range(MAX_PAYLOAD_VISITS)}
    with pytest.raises(PayloadCycleOrDepthError) as exc_info:
        inspect_nested_payload(payload)
    assert "visit" in str(exc_info.value).lower()


@pytest.mark.parametrize("bad_container", [123, None, "draft", b"raw", {"claim_id": "C01-06"}])
def test_non_sequence_claim_or_citation_container_fails_closed_with_exit_2(
    bad_container: object,
) -> None:
    with pytest.raises(LedgerTypeError):
        build_evidence_ledger(
            bad_container,  # type: ignore[arg-type]
            [ROBERTS_2001],
            row_id_map={},
            frontmatter_text=VALID_FM,
        )
    with pytest.raises(LedgerTypeError):
        build_evidence_ledger(
            _baseline_claims(),
            bad_container,  # type: ignore[arg-type]
            row_id_map={},
            frontmatter_text=VALID_FM,
        )
    code = evaluate_ledger_payload(
        bad_container,  # type: ignore[arg-type]
        [ROBERTS_2001],
        row_id_map={},
        frontmatter_text=VALID_FM,
    )
    assert code == EXIT_CONTRACT_ERROR


def test_metadata_key_and_value_coercion_bypass_is_closed() -> None:
    claims = _baseline_claims()
    claims[0]["metadata"] = {"bad\x00k": "bad\x00v", "num": 42}
    with pytest.raises(LedgerTypeError):
        build_evidence_ledger(claims, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    code = evaluate_ledger_payload(
        claims, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR
    poisoned: dict[str, object] = {"num": 42}
    with pytest.raises(LedgerTypeError):
        ClaimLedgerEntry(
            claim_id="C09-01",
            chapter_anchor="ch09",
            page_anchor="6th-ed-p1",
            verdict="Unfalsifiable",
            falsification_label="unfalsifiable",
            metadata=poisoned,  # type: ignore[arg-type]
        )


def test_c02_27f_feel_only_ruling_holds_when_flag_is_cleared() -> None:
    claims = [
        {
            "claim_id": "C02-27F",
            "chapter_anchor": "ch06",
            "page_anchor": "6th-ed-p59",
            "verdict": "Supported",
            "falsification_label": "confirmed",
            "citation_keys": ("roberts2001contacttime",),
            "feel_only_cue": False,
        }
    ]
    ledger = build_evidence_ledger(claims, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    report = verify_evidence_ledger(ledger)
    rules = {(finding.claim_id, finding.rule_id) for finding in report.findings}
    assert ("C02-27F", "FEEL_ONLY_MUST_BE_UNFALSIFIABLE") in rules
    assert report.passed is False and report.exit_code == EXIT_AUDIT_FAILED


@pytest.mark.parametrize(
    "bypass_fm",
    [
        "---\nformat:\n  draft: true\n---\n",
        "---\ndraft: false\ndraft: true\n---\n",
        "---\ndraft: true\ndraft: false\n---\n",
        "---\n\tdraft: true\n---\n",
    ],
)
def test_nested_or_duplicate_draft_keys_cannot_unlock_frontmatter(bypass_fm: str) -> None:
    with pytest.raises(FrontmatterContractError):
        parse_draft_frontmatter(bypass_fm)
    code = evaluate_ledger_payload(
        _baseline_claims(), [ROBERTS_2001], row_id_map={}, frontmatter_text=bypass_fm
    )
    assert code == EXIT_CONTRACT_ERROR


def test_ast_hygiene_zero_bare_assert_and_zero_print() -> None:
    tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )


def test_dangling_citation_key_fails_closed_even_with_simulation_refs() -> None:
    claims = [
        {
            "claim_id": "C05-09",
            "chapter_anchor": "ch05",
            "page_anchor": "6th-ed-p72",
            "verdict": "Contradicted",
            "falsification_label": "refuted",
            "citation_keys": ("does_not_exist",),
            "simulation_refs": ("sim:fake",),
        },
        {
            "claim_id": "C05-10",
            "chapter_anchor": "ch05",
            "page_anchor": "6th-ed-p73",
            "verdict": "Supported",
            "falsification_label": "confirmed",
            "citation_keys": ("roberts2001contacttime", "also_missing"),
        },
    ]
    ledger = build_evidence_ledger(claims, [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    report = verify_evidence_ledger(ledger)
    rules = {(finding.claim_id, finding.rule_id) for finding in report.findings}
    assert ("C05-09", "UNRESOLVED_CITATION_KEY") in rules
    assert ("C05-10", "UNRESOLVED_CITATION_KEY") in rules
    assert report.passed is False and report.exit_code == EXIT_AUDIT_FAILED


def test_hygiene_scan_covers_metadata_keys_not_only_values() -> None:
    claims = _baseline_claims()
    claims[0]["metadata"] = {"th_12d4322306a1": "panel", "OCR dump": "scan"}
    ledger = build_evidence_ledger(
        claims, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
    )
    report = verify_evidence_ledger(ledger)
    assert [(f.claim_id, f.rule_id) for f in report.findings] == [("C01-06", "CLEAN_ROOM_HYGIENE")]
    assert report.passed is False and report.exit_code == EXIT_AUDIT_FAILED


def test_depth_guard_traverses_mapping_keys() -> None:
    nested_key: object = "leaf"
    for _ in range(20):
        nested_key = (nested_key,)
    payload = {nested_key: "value"}
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(payload, max_depth=16)
    inspect_nested_payload(payload, max_depth=32)
