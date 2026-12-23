"""Failing-first offline TDD & DbC tests for #5923 immutable evidence ledger."""

from __future__ import annotations

import array
import ast
import dataclasses
import itertools
import time
from collections import Counter, deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from pathlib import Path

import pytest

from src.tools.tgm_evidence_ledger_5923 import (
    EXIT_AUDIT_FAILED,
    EXIT_CONTRACT_ERROR,
    EXIT_OK,
    MAX_PAYLOAD_DEPTH,
    MAX_PAYLOAD_MATERIALIZED_BYTES,
    MAX_PAYLOAD_NODES,
    ClaimLedgerEntry,
    DuplicateClaimIdError,
    FrontmatterContractError,
    LedgerContractError,
    LedgerTypeError,
    NumericDomainError,
    PayloadCycleOrDepthError,
    PayloadWidthBudgetError,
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
    "line_start": 1286,
    "line_end": 1296,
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


class _SpanMapping(Mapping[str, object]):
    """Custom Mapping that is not a dict subclass."""

    def __init__(self, items: dict[str, object]) -> None:
        self._items = items

    def __getitem__(self, key: str) -> object:
        return self._items[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)


class _SpanSequence(Sequence[object]):
    """Custom Sequence that is not a list or tuple subclass."""

    def __init__(self, items: list[object]) -> None:
        self._items = items

    def __getitem__(self, index: int) -> object:
        return self._items[index]

    def __len__(self) -> int:
        return len(self._items)


class _SpanSet(AbstractSet[object]):
    """Custom Set that is not a set or frozenset subclass."""

    def __init__(self, items: list[object]) -> None:
        self._items = items

    def __contains__(self, other: object) -> bool:
        return any(other is item for item in self._items)

    def __iter__(self) -> Iterator[object]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)


def _wrap(kind: str, child: object) -> object:
    if kind == "mapping":
        return _SpanMapping({"nest": child})
    if kind == "sequence":
        return _SpanSequence([child])
    return _SpanSet([child])


def _self_cyclic(kind: str) -> object:
    if kind == "mapping":
        holder: dict[str, object] = {}
        cyclic = _SpanMapping(holder)
        holder["self"] = cyclic
        return cyclic
    if kind == "sequence":
        rows: list[object] = []
        cyclic_seq = _SpanSequence(rows)
        rows.append(cyclic_seq)
        return cyclic_seq
    members: list[object] = []
    cyclic_set = _SpanSet(members)
    members.append(cyclic_set)
    return cyclic_set


def _chain(kind: str, levels: int) -> object:
    node: object = "leaf"
    for _ in range(levels):
        node = _wrap(kind, node)
    return node


def _builtin_chain(kind: str, levels: int) -> object:
    node: object = "leaf"
    for _ in range(levels):
        if kind == "mapping":
            node = {"nest": node}
        elif kind == "sequence":
            node = [node]
        else:
            node = frozenset((node,))
    return node


CONTAINER_KINDS = ("mapping", "sequence", "set")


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


def _diamond(levels: int) -> list[object]:
    """Return a shared-structure diamond whose every level reuses the level below twice."""
    node: list[object] = ["leaf"]
    for _ in range(levels - 1):
        node = [node, node]
    return node


def test_shared_diamond_is_charged_linearly_not_per_path() -> None:
    """A revisited node is walked once, so total visits grow with levels, not with paths."""
    payload = _diamond(MAX_PAYLOAD_DEPTH)
    occurrences = 2 * MAX_PAYLOAD_DEPTH  # root, two edges per shared level, one leaf
    inspect_nested_payload(payload, max_nodes=occurrences)
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload(payload, max_nodes=occurrences - 1)


@pytest.mark.parametrize("kind", CONTAINER_KINDS)
def test_cycle_through_a_custom_container_is_caught_at_entry_and_as_descendant(
    kind: str,
) -> None:
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(_self_cyclic(kind), max_depth=MAX_PAYLOAD_DEPTH)
    nested = {"row": {"cells": [_self_cyclic(kind)]}}
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(nested, max_depth=MAX_PAYLOAD_DEPTH)
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(_wrap(kind, _self_cyclic(kind)), max_depth=MAX_PAYLOAD_DEPTH)


@pytest.mark.parametrize("kind", CONTAINER_KINDS)
def test_custom_container_depth_parity_with_the_builtin_equivalent(kind: str) -> None:
    inside = MAX_PAYLOAD_DEPTH + 1
    beyond = MAX_PAYLOAD_DEPTH + 2
    inspect_nested_payload(_builtin_chain(kind, inside), max_depth=MAX_PAYLOAD_DEPTH)
    inspect_nested_payload(_chain(kind, inside), max_depth=MAX_PAYLOAD_DEPTH)
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(_builtin_chain(kind, beyond), max_depth=MAX_PAYLOAD_DEPTH)
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(_chain(kind, beyond), max_depth=MAX_PAYLOAD_DEPTH)


def _shared_dag() -> dict[str, object]:
    """A DAG whose frozen twin holds one container below its root."""
    return {"inner": {"leaf": "x"}}


@pytest.mark.parametrize("order", ["shallow-then-deep", "deep-then-shallow"])
def test_shared_dag_depth_is_validated_at_every_reuse_not_only_the_first_visit(
    order: str,
) -> None:
    shared = _shared_dag()
    payload = [shared, [shared]] if order == "shallow-then-deep" else [[shared], shared]
    # The reused twin sits at depth 2 with one container below it, so its deepest container
    # would be at 3: the second visit must be refused even though the twin is already frozen.
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(payload, max_depth=2)


def test_shared_dag_exactly_at_the_depth_boundary_is_accepted_in_both_orders() -> None:
    shared = _shared_dag()
    inspect_nested_payload([shared], max_depth=2)
    inspect_nested_payload([shared, shared], max_depth=2)
    flat = {"leaf": "x"}
    inspect_nested_payload([flat, [flat]], max_depth=2)
    inspect_nested_payload([[flat], flat], max_depth=2)


def test_cycle_is_refused_as_a_cycle_not_as_depth_exhaustion() -> None:
    cyclic: dict[str, object] = {}
    cyclic["self"] = cyclic
    # max_depth=0 would also be exceeded one level down; the cycle must be the reported cause.
    with pytest.raises(PayloadCycleOrDepthError, match="cyclic"):
        inspect_nested_payload(cyclic, max_depth=0)
    with pytest.raises(PayloadCycleOrDepthError, match="cyclic"):
        inspect_nested_payload(cyclic, max_depth=10**6)


def test_cycle_is_refused_as_a_cycle_not_as_width_exhaustion() -> None:
    root: list[object] = []
    node = root
    for _ in range(3):
        child: list[object] = []
        node.append(child)
        node = child
    node.append(root)
    # Re-entry happens after exactly max_nodes container occurrences; a maintainer reading
    # the refusal must be pointed at the cycle, not at a visit budget to tune.
    with pytest.raises(PayloadCycleOrDepthError, match="cyclic"):
        inspect_nested_payload(root, max_depth=MAX_PAYLOAD_DEPTH, max_nodes=4)


def test_text_and_binary_views_stay_scalar_instead_of_being_walked() -> None:
    payload = {"text": "leaf" * 40, "raw": b"leaf" * 40, "view": memoryview(b"leaf")}
    inspect_nested_payload(payload, max_depth=0)
    inspect_nested_payload(bytearray(b"leaf" * 40), max_depth=0)
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload({"cells": ["leaf"]}, max_depth=0)


def test_mutable_leaves_are_copied_so_caller_mutation_cannot_change_the_snapshot() -> None:
    raw = bytearray(b"abc")
    view = memoryview(raw)
    samples = array.array("i", [1, 2, 3])
    snapshot = inspect_nested_payload({"raw": raw, "view": view, "samples": samples}, max_depth=0)
    raw[0] = ord("z")
    view[1] = ord("z")
    samples[0] = 99
    assert snapshot["raw"] == b"abc"
    assert snapshot["view"] == b"abc"
    assert isinstance(snapshot["view"], bytes)
    assert snapshot["samples"] == (1, 2, 3)
    with pytest.raises(TypeError):
        snapshot["samples"][0] = 99  # type: ignore[index]


def test_array_leaf_is_frozen_to_an_immutable_tuple() -> None:
    samples = array.array("i", [1, 2, 3])
    snapshot = inspect_nested_payload({"samples": samples}, max_depth=1)
    assert snapshot["samples"] == (1, 2, 3)
    assert isinstance(snapshot["samples"], tuple)
    samples[0] = 99
    assert snapshot["samples"] == (1, 2, 3)
    with pytest.raises(TypeError):
        snapshot["samples"][0] = 99  # type: ignore[index]


class _CountingArray(array.array):
    """array.array subclass whose __iter__ records any attempt to materialise its members."""

    def __new__(cls, typecode: str, initializer: object = b"") -> _CountingArray:
        return super().__new__(cls, typecode, initializer)  # type: ignore[call-arg]

    def __init__(self, typecode: str, initializer: object = b"") -> None:
        self.materialisations = 0

    def __iter__(self) -> Iterator[object]:
        self.materialisations += 1
        return super().__iter__()


def test_generous_array_leaf_is_refused_before_its_tuple_is_materialised() -> None:
    # Exact-head review (Claude, 410a7892): a wide array charged one node was tuple()d before
    # any budget check, so a payload safe on base raised MemoryError instead of exiting 2.
    wide = _CountingArray("B", bytes(MAX_PAYLOAD_NODES + 1))
    # Every 0.5 s guard in this module charges CPU time: a suspended merge-queue runner stalls
    # the wall clock without stalling the walk, which evicted an unrelated PR (#6264).
    started = time.process_time()
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload({"samples": wide}, max_depth=1)
    assert wide.materialisations == 0
    assert time.process_time() - started < 0.5
    room = MAX_PAYLOAD_NODES - 3  # the mapping, its key and the array node are already charged
    fits = inspect_nested_payload({"samples": array.array("B", bytes(room))}, max_depth=1)
    assert len(fits["samples"]) == room
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload({"samples": array.array("B", bytes(room + 1))}, max_depth=1)


def test_generous_array_simulation_ref_exits_two_without_materialising_the_tuple() -> None:
    refs = _CountingArray("B", bytes(MAX_PAYLOAD_NODES + 1))
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Supported",
        "falsification_label": "confirmed",
        "simulation_refs": refs,
    }
    code = evaluate_ledger_payload(
        [claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR
    assert refs.materialisations == 0


def test_repeated_reference_to_one_array_is_materialised_once_and_shared() -> None:
    # Aggregate amplification (batch 99): every legal occurrence of a leaf charged one node,
    # but every occurrence re-ran tuple(array), so N references copied the same payload N
    # times while the counted node allowance barely moved.
    shared = _CountingArray("i", range(1024))
    snapshot = inspect_nested_payload([shared] * 64, max_depth=1)
    assert shared.materialisations == 1
    assert snapshot[0] is snapshot[-1]


def test_copied_bytes_are_charged_once_per_identity_against_a_separate_budget() -> None:
    # Asserted on the accounted budget, not on wall-clock time: one identity referenced twice
    # is one copy and fits a 1024-byte budget; two distinct identities are two copies.
    chunk = array.array("i", range(256))  # 1024 bytes
    snapshot = inspect_nested_payload([chunk, chunk], max_depth=1, max_bytes=1024)
    assert snapshot[0] is snapshot[1]
    with pytest.raises(PayloadWidthBudgetError, match="byte budget"):
        inspect_nested_payload(
            [array.array("i", range(256)), array.array("i", range(256))],
            max_depth=1,
            max_bytes=1024,
        )


def test_binary_leaf_payload_dwarfs_its_single_counted_node() -> None:
    # A memoryview is one node however many bytes it holds: the node budget alone cannot
    # bound the copy, so the byte budget must refuse it before tobytes() runs.
    view = memoryview(b"x" * 2048)
    with pytest.raises(PayloadWidthBudgetError, match="byte budget"):
        inspect_nested_payload({"blob": view}, max_depth=1, max_bytes=1024)


def test_materialisation_budget_boundary_is_exact() -> None:
    at_budget = inspect_nested_payload(
        {"blob": bytearray(MAX_PAYLOAD_MATERIALIZED_BYTES)}, max_depth=1
    )
    assert len(at_budget["blob"]) == MAX_PAYLOAD_MATERIALIZED_BYTES
    with pytest.raises(PayloadWidthBudgetError, match="byte budget"):
        inspect_nested_payload({"blob": bytearray(MAX_PAYLOAD_MATERIALIZED_BYTES + 1)}, max_depth=1)


def test_genuinely_large_honest_document_still_loads_under_both_budgets() -> None:
    # 200 rows x 1024 ints = 800 KiB of copied leaves across ~1,000 nodes: large but honest,
    # inside both budgets, so the byte budget is not a blanket refusal of legitimate input.
    rows = [
        {"values": array.array("i", range(1024)), "label": f"row-{index}"} for index in range(200)
    ]
    snapshot = inspect_nested_payload({"rows": rows}, max_depth=MAX_PAYLOAD_DEPTH)
    assert len(snapshot["rows"]) == 200
    assert len(snapshot["rows"][-1]["values"]) == 1024
    assert snapshot["rows"][-1]["label"] == "row-199"


class _MutableLeaf:
    """Arbitrary caller object the freezer neither walks nor copies."""

    def __init__(self) -> None:
        self.value = 1


def test_unknown_leaf_is_retained_by_identity_as_documented() -> None:
    leaf = _MutableLeaf()
    snapshot = inspect_nested_payload({"leaf": leaf}, max_depth=1)
    assert snapshot["leaf"] is leaf


def test_binary_leaf_bytes_are_copied_in_full_but_charge_a_single_node() -> None:
    blob = bytearray(b"x" * MAX_PAYLOAD_MATERIALIZED_BYTES)
    # Three nodes: the mapping, its key and the leaf. The node count charges the leaf once;
    # its byte volume is charged separately, sitting exactly on the materialisation budget.
    snapshot = inspect_nested_payload({"blob": blob}, max_depth=1, max_nodes=3)
    assert snapshot["blob"] == bytes(blob)


def test_freeze_preserves_container_kind_instead_of_collapsing_everything_to_tuple() -> None:
    snapshot = inspect_nested_payload(
        {"names": {"b", "a"}, "rows": ["a"]}, max_depth=MAX_PAYLOAD_DEPTH
    )
    assert snapshot["names"] == frozenset({"a", "b"})
    assert snapshot["rows"] == ("a",)


@pytest.mark.parametrize("kind", CONTAINER_KINDS)
def test_custom_container_reached_twice_is_not_reported_as_a_cycle(kind: str) -> None:
    shared = _wrap(kind, "leaf")
    inspect_nested_payload([shared, shared], max_depth=MAX_PAYLOAD_DEPTH)
    inspect_nested_payload({"a": shared, "b": shared}, max_depth=MAX_PAYLOAD_DEPTH)


def test_cycle_through_a_custom_sequence_in_key_position_is_caught() -> None:
    holder: dict[object, object] = {}
    holder[_SpanSequence([holder])] = "value"
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(holder, max_depth=MAX_PAYLOAD_DEPTH)

    tuple_holder: dict[object, object] = {}
    tuple_holder[(_SpanSequence([tuple_holder]),)] = "value"
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(tuple_holder, max_depth=MAX_PAYLOAD_DEPTH)


def test_hashable_scalar_keys_are_still_accepted_by_the_guard() -> None:
    inspect_nested_payload({(1, 2): "x", 3: "y", None: "z"}, max_depth=MAX_PAYLOAD_DEPTH)


class _HashableMapping(_SpanMapping):
    """Mapping that is legal as a mapping key because it defines __hash__."""

    def __hash__(self) -> int:
        return 0


def test_mapping_key_conversion_preserves_kind_or_raises_a_typed_error() -> None:
    snapshot = inspect_nested_payload(
        {(1, 2): "tuple", frozenset({1, 2}): "set"}, max_depth=MAX_PAYLOAD_DEPTH
    )
    assert dict(snapshot) == {(1, 2): "tuple", frozenset({1, 2}): "set"}
    with pytest.raises(LedgerTypeError, match="mapping key"):
        inspect_nested_payload({_HashableMapping({"k": "v"}): "value"}, max_depth=MAX_PAYLOAD_DEPTH)


def test_mapping_keys_that_freeze_to_the_same_twin_are_refused_not_silently_lost() -> None:
    payload = {_SpanSequence([1]): "custom", (1,): "tuple"}
    with pytest.raises(LedgerTypeError, match="collide"):
        inspect_nested_payload(payload, max_depth=MAX_PAYLOAD_DEPTH)


class _HashableSequence(_SpanSequence):
    """Sequence that is legal as a set member because it defines __hash__."""

    def __hash__(self) -> int:
        return 0


def test_set_members_that_freeze_to_the_same_twin_are_refused_not_silently_collapsed() -> None:
    payload = {_HashableSequence([1]), (1,)}
    with pytest.raises(LedgerTypeError, match="collide"):
        inspect_nested_payload(payload, max_depth=MAX_PAYLOAD_DEPTH)


@pytest.mark.parametrize("kind", CONTAINER_KINDS)
def test_cycle_hidden_in_a_custom_container_fails_closed_in_the_ledger_builder(
    kind: str,
) -> None:
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Unfalsifiable",
        "falsification_label": "unfalsifiable",
    }
    hidden = _self_cyclic(kind)
    claim["metadata" if kind == "mapping" else "citation_keys"] = hidden
    with pytest.raises(PayloadCycleOrDepthError):
        build_evidence_ledger([claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    # Both the cycle guard and the later field guard exit 2, so only the class proves the walk.
    code = evaluate_ledger_payload(
        [claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR


def test_leaf_sequences_range_and_array_stay_scalar_without_materialising() -> None:
    started = time.process_time()
    inspect_nested_payload(
        {"metadata": range(10**9), "samples": array.array("i", [1, 2, 3])},
        max_depth=0,
    )
    assert time.process_time() - started < 0.5

    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Unfalsifiable",
        "falsification_label": "unfalsifiable",
        "metadata": range(10**9),
    }
    started = time.process_time()
    code = evaluate_ledger_payload(
        [claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR
    assert time.process_time() - started < 0.5


def test_deque_and_counter_remain_walked_as_containers() -> None:
    cyclic_deque: deque[object] = deque()
    cyclic_deque.append(cyclic_deque)
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(cyclic_deque, max_depth=MAX_PAYLOAD_DEPTH)

    counts: Counter[object] = Counter({("a",): 1})
    with pytest.raises(PayloadCycleOrDepthError):
        inspect_nested_payload(counts, max_depth=0)


class _EndlessSequence(Sequence[object]):
    """Sequence reporting a huge width and yielding leaves lazily, storing none of them."""

    def __init__(self, width: int = 10**9, pull_limit: int = 200_000) -> None:
        self._width = width
        self._pull_limit = pull_limit
        self.pulls = 0

    def __len__(self) -> int:
        return self._width

    def __getitem__(self, index: int) -> object:
        self.pulls += 1
        return index

    def __iter__(self) -> Iterator[object]:
        for index in range(min(self._width, self._pull_limit)):
            self.pulls += 1
            yield index


class _EndlessMapping(Mapping[int, object]):
    """Mapping reporting a huge width and iterating its keys lazily."""

    def __init__(self, width: int = 10**9, pull_limit: int = 200_000) -> None:
        self._width = width
        self._pull_limit = pull_limit
        self.pulls = 0

    def __len__(self) -> int:
        return self._width

    def __iter__(self) -> Iterator[int]:
        for index in range(min(self._width, self._pull_limit)):
            self.pulls += 1
            yield index

    def __getitem__(self, key: int) -> object:
        return key


def _self_cycle() -> dict[str, object]:
    node: dict[str, object] = {}
    node["self"] = node
    return node


class _DescheduledSequence(_EndlessSequence):
    """An over-wide sequence whose walk is stalled once, as on a contended runner."""

    def __iter__(self) -> Iterator[object]:
        time.sleep(0.6)
        yield from super().__iter__()


def test_width_budget_timing_ignores_runner_stalls() -> None:
    _assert_refused_within_budget(_DescheduledSequence())


def _assert_refused_within_budget(rows: _EndlessSequence | _EndlessMapping) -> None:
    # CPU time, so a descheduled runner cannot spend the budget on the walk's behalf.
    started = time.process_time()
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload(rows, max_depth=MAX_PAYLOAD_DEPTH)
    assert time.process_time() - started < 0.5
    # Incremental: the walk stops at the budget instead of materialising the reported width.
    assert rows.pulls <= MAX_PAYLOAD_NODES + 1


def test_over_wide_caller_sequence_is_refused_within_the_documented_node_budget() -> None:
    _assert_refused_within_budget(_EndlessSequence())


def test_over_wide_caller_mapping_is_refused_within_the_documented_node_budget() -> None:
    _assert_refused_within_budget(_EndlessMapping())


def test_node_budget_boundary_is_exact_and_legitimate_wide_payloads_still_pass() -> None:
    leaves = [f"row-{index}" for index in range(MAX_PAYLOAD_NODES - 1)]
    inspect_nested_payload(leaves, max_depth=0)
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload([*leaves, "one-more"], max_depth=0)
    inspect_nested_payload(leaves, max_depth=0, max_nodes=MAX_PAYLOAD_NODES)
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        inspect_nested_payload(leaves, max_depth=0, max_nodes=MAX_PAYLOAD_NODES - 1)


BAD_BOUND_VALUES: list[object] = [True, -1, 3.5, float("nan"), float("inf"), "10", None]


@pytest.mark.parametrize("bound", ["max_depth", "max_nodes", "max_bytes"])
@pytest.mark.parametrize("bad_bound", BAD_BOUND_VALUES)
def test_bad_budget_is_a_contract_error(bound: str, bad_bound: object) -> None:
    budgets: dict[str, object] = {"max_depth": 0, "max_nodes": 1, "max_bytes": 1}
    budgets[bound] = bad_bound
    # A scalar payload with the other budgets valid: only the named validator can raise.
    with pytest.raises(LedgerContractError, match=bound):
        inspect_nested_payload("leaf", **budgets)  # type: ignore[arg-type]


def test_over_wide_caller_container_fails_closed_in_the_ledger_builder() -> None:
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        build_evidence_ledger(
            _EndlessSequence(), [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
        )
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        build_evidence_ledger(
            _baseline_claims(),
            [ROBERTS_2001],
            row_id_map=_EndlessMapping(),  # type: ignore[arg-type]
            frontmatter_text=VALID_FM,
        )


class _OneShotSequence(Sequence[object]):
    """Sequence over a stream: its members are yielded once, then the stream is spent."""

    def __init__(self, items: Sequence[object]) -> None:
        self._items = tuple(items)
        self.consumed = 0
        self.spent = False

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, index: int) -> object:
        return self._items[index]

    def __iter__(self) -> Iterator[object]:
        if self.spent:
            return iter(())
        self.spent = True
        for item in self._items:
            self.consumed += 1
            yield item


def test_one_shot_caller_sequence_is_read_exactly_once_and_the_ledger_uses_that_read() -> None:
    claims = _baseline_claims()
    stream = _OneShotSequence(claims)
    ledger = build_evidence_ledger(
        stream, [ROBERTS_2001], row_id_map={"C12-04": "C02-19"}, frontmatter_text=VALID_FM
    )
    # A second enumeration of the now-spent stream would have produced an empty ledger.
    assert sorted(ledger.claims_by_id) == ["C01-06", "C02-19", "C02-27", "C02-27F", "CG-03"]
    assert stream.consumed == len(claims)
    assert verify_evidence_ledger(ledger).passed is True


def test_shared_one_shot_sequence_is_read_once_per_identity_not_per_occurrence() -> None:
    shared = _OneShotSequence(("roberts2001contacttime",))
    snapshot = inspect_nested_payload(
        {"left": shared, "right": shared}, max_depth=MAX_PAYLOAD_DEPTH
    )
    assert shared.consumed == 1
    assert snapshot["left"] == ("roberts2001contacttime",)
    assert snapshot["right"] is snapshot["left"]


def test_text_name_collection_is_read_once_inside_the_same_snapshot() -> None:
    keys = _OneShotSequence(("roberts2001contacttime",))
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Supported",
        "falsification_label": "confirmed",
        "citation_keys": keys,
    }
    ledger = build_evidence_ledger(
        [claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
    )
    assert ledger.claims_by_id["C07-01"].citation_keys == ("roberts2001contacttime",)
    assert keys.consumed == 1


def test_set_arriving_where_a_sequence_is_required_is_refused_not_coerced() -> None:
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Supported",
        "falsification_label": "confirmed",
        "citation_keys": {"roberts2001contacttime"},
    }
    with pytest.raises(LedgerTypeError, match="citation_keys"):
        build_evidence_ledger([claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    code = evaluate_ledger_payload(
        [claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM
    )
    assert code == EXIT_CONTRACT_ERROR


def test_name_collection_consumption_is_bounded_by_the_node_budget() -> None:
    names = array.array("u", "n" * (MAX_PAYLOAD_NODES + 1))
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Supported",
        "falsification_label": "confirmed",
        "citation_keys": names,
    }
    started = time.process_time()
    # The freezer refuses the oversized array leaf at snapshot time (width budget) before
    # _require_names reaches its member bound; both stay inside PayloadWidthBudgetError.
    with pytest.raises(PayloadWidthBudgetError, match="width budget"):
        build_evidence_ledger([claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)
    assert time.process_time() - started < 0.5


def test_guard_returns_the_snapshot_it_validated_instead_of_the_live_payload() -> None:
    rows: list[object] = [{"cell": "leaf"}]
    source: dict[str, object] = {"rows": rows}
    snapshot = inspect_nested_payload(source, max_depth=MAX_PAYLOAD_DEPTH)
    rows.append("mutated")
    assert snapshot == {"rows": ({"cell": "leaf"},)}


def test_documented_contract_errors_fire_on_the_snapshot_not_after_a_spent_stream() -> None:
    claim: dict[str, object] = {
        "claim_id": "C07-01",
        "chapter_anchor": "ch07",
        "page_anchor": "6th-ed-p11",
        "verdict": "Supported",
        "falsification_label": "confirmed",
        "citation_keys": _OneShotSequence((7,)),
    }
    with pytest.raises(LedgerTypeError, match="citation_keys"):
        build_evidence_ledger([claim], [ROBERTS_2001], row_id_map={}, frontmatter_text=VALID_FM)


class _CursorMapping(Mapping[str, str]):
    """Mapping over a one-pass cursor: the first walk drains it, later walks see nothing."""

    def __init__(self, pairs: dict[str, str]) -> None:
        self._pairs = tuple(pairs.items())
        self.walks = 0
        self.spent = False

    def __len__(self) -> int:
        return len(self._pairs)

    def __getitem__(self, key: str) -> str:
        return dict(self._pairs)[key]

    def _walk(self, rows: object) -> Iterator[str]:
        self.walks += 1
        return iter(rows)  # type: ignore[call-overload]

    def __iter__(self) -> Iterator[str]:
        if self.spent:
            return iter(())
        self.spent = True
        return self._walk([key for key, _ in self._pairs])

    def items(self) -> Iterator[tuple[str, str]]:  # type: ignore[override]
        if self.spent:
            return iter(())
        self.spent = True
        return self._walk(self._pairs)


def test_one_shot_caller_mapping_is_read_exactly_once_and_the_ledger_keeps_its_rows() -> None:
    pairs = _CursorMapping({"C12-04": "C02-19"})
    ledger = build_evidence_ledger(
        _baseline_claims(), [ROBERTS_2001], row_id_map=pairs, frontmatter_text=VALID_FM
    )
    assert ledger.row_id_map["C12-04"] == "C02-19"
    assert pairs.walks == 1


def test_shared_one_shot_mapping_is_read_once_per_identity_not_per_occurrence() -> None:
    shared = _CursorMapping({"k": "v"})
    snapshot = inspect_nested_payload(
        {"left": shared, "right": shared}, max_depth=MAX_PAYLOAD_DEPTH
    )
    assert shared.walks == 1
    assert snapshot["left"] == {"k": "v"}
    assert snapshot["right"] is snapshot["left"]


def test_each_root_has_its_own_memo_so_twins_are_never_aliased_across_calls() -> None:
    shared = {"inner": {"leaf": "x"}}
    first = inspect_nested_payload(shared, max_depth=MAX_PAYLOAD_DEPTH)
    second = inspect_nested_payload(shared, max_depth=MAX_PAYLOAD_DEPTH)
    assert first == second
    assert first is not second
    assert first["inner"] is not second["inner"]


def test_a_one_shot_container_shared_between_two_roots_is_frozen_once_per_root() -> None:
    shared = _OneShotSequence(("roberts2001contacttime",))
    first = inspect_nested_payload(shared, max_depth=MAX_PAYLOAD_DEPTH)
    second = inspect_nested_payload(shared, max_depth=MAX_PAYLOAD_DEPTH)
    assert first == ("roberts2001contacttime",)
    # No memo crosses roots, so the second root re-enumerates the stream instead of reusing
    # the first root's twin.
    assert second == ()
    assert shared.consumed == 1


def test_builder_roots_do_not_share_a_memo() -> None:
    claims = _baseline_claims()
    stream = _OneShotSequence(claims)
    ledger = build_evidence_ledger(stream, stream, row_id_map={}, frontmatter_text=VALID_FM)
    assert stream.consumed == len(claims)
    # The citations root re-enumerated the spent stream instead of seeing the claims snapshot.
    assert dict(ledger.citations_by_key) == {}
    assert verify_evidence_ledger(ledger).passed is False


def _drive_ledger(payload: dict[str, object]) -> tuple[str, int]:
    """Return the error class the builder raised (or ``none``) and the CLI exit code."""
    raised = "none"
    try:
        build_evidence_ledger(
            payload["claims"],  # type: ignore[arg-type]
            payload["citations"],  # type: ignore[arg-type]
            row_id_map=payload["row_id_map"],  # type: ignore[arg-type]
            frontmatter_text=payload["frontmatter_text"],  # type: ignore[arg-type]
        )
    except (LedgerContractError, LedgerTypeError) as exc:
        raised = type(exc).__name__
    code = evaluate_ledger_payload(
        payload["claims"],  # type: ignore[arg-type]
        payload["citations"],  # type: ignore[arg-type]
        row_id_map=payload["row_id_map"],  # type: ignore[arg-type]
        frontmatter_text=payload["frontmatter_text"],  # type: ignore[arg-type]
    )
    return raised, code


def _valid_payload() -> dict[str, object]:
    return {
        "claims": _baseline_claims(),
        "citations": [ROBERTS_2001],
        "row_id_map": {"C12-04": "C02-19"},
        "frontmatter_text": VALID_FM,
    }


def _exit_code_cases() -> list[tuple[str, dict[str, object], str, int]]:
    """One payload per mapped branch: (label, payload, raised class name, exit code)."""
    nan_claims = _baseline_claims()
    nan_claims[0]["confidence_tol"] = float("nan")
    duplicate_claims = _baseline_claims()
    duplicate_claims.append(dict(duplicate_claims[0]))
    cyclic_claims = _baseline_claims()
    cyclic_claims[0]["metadata"] = _self_cycle()
    uncited_claims = _baseline_claims()
    uncited_claims[0]["citation_keys"] = ("missing_key",)
    return [
        ("pass", _valid_payload(), "none", EXIT_OK),
        (
            "audit-violation",
            _valid_payload() | {"claims": uncited_claims},
            "none",
            EXIT_AUDIT_FAILED,
        ),
        (
            "frontmatter",
            _valid_payload() | {"frontmatter_text": "---\ndraft: false\n---\n"},
            "FrontmatterContractError",
            EXIT_CONTRACT_ERROR,
        ),
        (
            "payload-type",
            _valid_payload() | {"claims": 123},
            "LedgerTypeError",
            EXIT_CONTRACT_ERROR,
        ),
        (
            "numeric-domain",
            _valid_payload() | {"claims": nan_claims},
            "NumericDomainError",
            EXIT_CONTRACT_ERROR,
        ),
        (
            "duplicate-id",
            _valid_payload() | {"claims": duplicate_claims},
            "DuplicateClaimIdError",
            EXIT_CONTRACT_ERROR,
        ),
        (
            "cycle",
            _valid_payload() | {"claims": cyclic_claims},
            "PayloadCycleOrDepthError",
            EXIT_CONTRACT_ERROR,
        ),
        (
            "width-budget",
            _valid_payload() | {"claims": _EndlessSequence()},
            "PayloadWidthBudgetError",
            EXIT_CONTRACT_ERROR,
        ),
    ]


EXIT_CODE_CASES = _exit_code_cases()


@pytest.mark.parametrize(
    ("payload", "expected_error", "expected_code"),
    [case[1:] for case in EXIT_CODE_CASES],
    ids=[case[0] for case in EXIT_CODE_CASES],
)
def test_each_error_class_maps_to_the_documented_exit_code(
    payload: dict[str, object], expected_error: str, expected_code: int
) -> None:
    raised, code = _drive_ledger(payload)
    assert raised == expected_error
    assert code == expected_code


CPU_TIME_GUARDS: tuple[Callable[[], None], ...] = (
    test_generous_array_leaf_is_refused_before_its_tuple_is_materialised,
    test_leaf_sequences_range_and_array_stay_scalar_without_materialising,
    test_over_wide_caller_sequence_is_refused_within_the_documented_node_budget,
    test_over_wide_caller_mapping_is_refused_within_the_documented_node_budget,
    test_name_collection_consumption_is_bounded_by_the_node_budget,
)


@pytest.mark.parametrize("guard", CPU_TIME_GUARDS, ids=lambda guard: guard.__name__)
def test_each_width_budget_guard_ignores_a_stalled_wall_clock(
    guard: Callable[[], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every wall-clock read jumps 30 s, so any 0.5 s block charged to it fails (#6268).
    stalled_clock = itertools.count(step=30.0)
    monkeypatch.setattr(time, "perf_counter", lambda: next(stalled_clock))
    guard()
