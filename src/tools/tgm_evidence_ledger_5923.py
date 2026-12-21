"""Immutable claim-to-citation evidence ledger and falsification verifier for #5923.

Pure stdlib, offline, ``python -O`` safe (zero ``assert``, zero ``print``). Adverse
rulings are anchored on ``roberts2001contacttime`` at ``references/affine-drift.bib:1369-1379``.

The payload guard is bounded on both axes an untrusted caller can inflate: nesting depth
(``MAX_PAYLOAD_DEPTH``) and traversal width (``MAX_PAYLOAD_NODES`` visited nodes). A container
that exceeds either budget is refused with a typed ``LedgerContractError`` subclass rather than
materialised, so a caller cannot convert the guard into an unbounded walk or a ``MemoryError``.
The node budget counts nodes, not bytes: a binary or array leaf is copied once in full, so its
byte volume is the caller's leaf size, not something ``MAX_PAYLOAD_NODES`` bounds.

Each caller container is consumed as a single snapshot. ``inspect_nested_payload`` freezes and
validates one payload in one pass, and ``build_evidence_ledger`` reads each caller container —
rows, row map and the nested text-name collections — exactly once, then builds from those
snapshots. The snapshots are independent: claims, citations and the row map are three separate
calls with their own memo and node budget, so an object shared between two of them is
enumerated once per call. A caller set is never validated against one enumeration and consumed
from another, so a lazily produced collection cannot pass the guard and then be read
differently, and a container that can only be iterated once is spent by the call rather than
silently emptied. Consume the snapshot; never re-derive the payload.

The snapshot keeps the caller's container kind: mappings become ``MappingProxyType``, sets
``frozenset`` and ordered containers ``tuple``, so an unordered set can never satisfy a
Sequence contract by being converted first. Exactly once is per identity: a container reached
through several edges is enumerated once and its frozen twin is shared, and the twin records
the deepest container below it so every reuse is still validated against the depth at the
reuse site. Caller-mutable leaves (``bytearray``, ``memoryview``, ``array.array``) are copied
instead of retained, and the text-name collections are consumed under the same
``MAX_PAYLOAD_NODES`` bound as the walk.

The memo is per root: each ``inspect_nested_payload`` call starts a fresh freezer with its own
memo, so two roots never share frozen twins, the same input reached through two roots is frozen
twice, and no cross-root aliasing is provided. ``build_evidence_ledger`` makes three such calls
(rows, row map and nested text names), so their snapshots are independent in the same way.

The payload is trusted in-process input. Freezing bounds copying, not malice: it defends
against accidental mutation of the frozen view, not against another thread or another module
that kept a reference to the original object. A frozen payload is not a security boundary.

Failures are typed. Bad budgets, cycles, over-depth or over-width payloads, and keys or members
that collide after freezing raise a ``LedgerContractError`` or ``LedgerTypeError`` subclass;
``build_evidence_ledger`` raises the same classes for malformed frontmatter, bad member types,
numeric-domain violations, unknown access tiers and duplicate ids. ``evaluate_ledger_payload``
converts those into the integer refusal ``EXIT_CONTRACT_ERROR`` (2) and reports audit findings
as ``EXIT_AUDIT_FAILED`` (1) instead of raising. Everything else propagates and is out of
scope: a caller container whose own ``__iter__``/``items()`` raises or lies, concurrent
mutation from another thread, and process-level exceptions such as ``KeyboardInterrupt``.
"""

from __future__ import annotations

import array
import math
import re
from collections.abc import Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final, TypeGuard, cast

SCHEMA_VERSION: Final[str] = "affinedrift.tgm-evidence-ledger/v1"
EXIT_OK: Final[int] = 0
EXIT_AUDIT_FAILED: Final[int] = 1
EXIT_CONTRACT_ERROR: Final[int] = 2
MAX_PAYLOAD_DEPTH: Final[int] = 16
MAX_PAYLOAD_NODES: Final[int] = 10_000
PRIMARY_ACCESS_TIERS: Final[frozenset[str]] = frozenset({"full-text", "textbook"})
VALID_ACCESS_TIERS: Final[frozenset[str]] = PRIMARY_ACCESS_TIERS | {"abstract-only", "secondary"}
ADVERSE_VERDICTS: Final[frozenset[str]] = frozenset({"Contradicted", "Misapplied physics"})
FALSIFIABLE_LABELS: Final[frozenset[str]] = frozenset({"confirmed", "qualified", "refuted"})
VERDICT_TO_LABEL: Final[Mapping[str, str]] = MappingProxyType(
    {
        "Supported": "confirmed",
        "Partly supported": "qualified",
        "Misapplied physics": "refuted",
        "Contradicted": "refuted",
        "Unfalsifiable": "unfalsifiable",
    }
)
PANEL_TOKEN: Final[re.Pattern[str]] = re.compile(r"th_[0-9a-f]{12}")
OCR_MARKERS: Final[tuple[str, ...]] = ("OCR", "page scan", "scanned page", "scan dump")
SAME_RPM_REF: Final[str] = "@sec-ch06-same-rpm"
C01_06_DIM: Final[int] = 3
_TEXT_TYPES: Final = (str, bytes, bytearray, memoryview)
_LEAF_SEQUENCE_TYPES: Final[tuple[type[object], ...]] = (range, array.array)
_EXHAUSTED: Final = object()
type _PayloadContainer = Mapping[Any, Any] | AbstractSet[Any] | Sequence[Any]


class LedgerTypeError(TypeError):
    """Payload type violated a DbC guard."""


class LedgerContractError(ValueError):
    """Domain or structural contract violated."""


class NumericDomainError(LedgerContractError):
    """NaN, Inf, negative, or overflow domain violation."""


class FrontmatterContractError(LedgerContractError):
    """Draft frontmatter malformed or unlocked."""


class DuplicateClaimIdError(LedgerContractError):
    """Duplicate ledger identifier."""


class PayloadCycleOrDepthError(LedgerContractError):
    """Cyclic or over-deep payload."""


class PayloadWidthBudgetError(LedgerContractError):
    """Payload exceeded the documented traversal width budget."""


def _require_text(value: object, name: str) -> str:
    """Return the text, failing closed on non-str or NUL-bearing input."""
    if not isinstance(value, str) or "\x00" in value:
        raise LedgerTypeError(f"{name} must be NUL-free str")
    return value


def _require_int(value: object, name: str) -> int:
    """Return the int, refusing bool and any float/string coercion."""
    if type(value) is not int:
        raise LedgerTypeError(f"{name} must be int (bool refused)")
    return value


def _require_bool(value: object, name: str) -> bool:
    """Return the flag, accepting only the exact ``bool`` type."""
    if type(value) is not bool:
        raise LedgerTypeError(f"{name} must be bool")
    return value


def _require_tol(value: object) -> float:
    """Return a finite non-negative tolerance; NaN/Inf/overflow fail closed."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LedgerTypeError("confidence_tol must be a real number")
    try:
        tol = float(value)
    except OverflowError as exc:
        raise NumericDomainError("confidence_tol overflows the float domain") from exc
    if not math.isfinite(tol) or tol < 0.0:
        raise NumericDomainError("confidence_tol must be finite and non-negative")
    return tol


def _require_sequence(value: object, name: str, item_kind: str) -> Sequence[object]:
    """Return a real ``Sequence``, failing closed on str/bytes or non-sequences."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise LedgerTypeError(f"{name} must be a Sequence of {item_kind}")
    return value


def _require_names(value: object, name: str) -> tuple[str, ...]:
    """Return the text members of a non-string ``Sequence`` already frozen by the entry pass.

    The collection is never read from the caller here: ``build_evidence_ledger`` snapshots it
    inside the same validated pass as the rows, so this only re-reads the snapshot. A member
    that is not NUL-free ``str`` raises ``LedgerTypeError`` naming the collection. Consumption
    is bounded by ``MAX_PAYLOAD_NODES`` members, so a leaf-only sequence the freezer
    deliberately does not walk (``range``, ``array.array``) cannot turn this into unbounded
    work; exceeding the bound raises ``PayloadWidthBudgetError``.
    """
    rows = _require_sequence(value, name, "str")
    names: list[str] = []
    members = iter(rows)
    for _ in range(MAX_PAYLOAD_NODES):
        item = next(members, _EXHAUSTED)
        if item is _EXHAUSTED:
            return tuple(names)
        names.append(_require_text(item, f"{name}[]"))
    if next(members, _EXHAUSTED) is not _EXHAUSTED:
        raise PayloadWidthBudgetError(f"{name} exceeds the {MAX_PAYLOAD_NODES}-member name budget")
    return tuple(names)


@dataclass(frozen=True)
class CitationSource:
    """A resolved BibTeX anchor with its WP-1 access tier."""

    bib_key: str
    bib_path: str
    line_start: int
    line_end: int
    access_tier: str


@dataclass(frozen=True)
class ClaimLedgerEntry:
    """One immutable claim-to-citation ledger row with its falsification ruling."""

    claim_id: str
    chapter_anchor: str
    page_anchor: str
    verdict: str
    falsification_label: str
    citation_keys: tuple[str, ...] = ()
    simulation_refs: tuple[str, ...] = ()
    measurement_dim: int = 0
    feel_only_cue: bool = False
    inertial_impulse_anchored: bool = False
    legacy_row_id: str | None = None
    confidence_tol: float = 1e-12
    metadata: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        """Freeze a private copy so later caller mutation cannot leak into the ledger."""
        if not isinstance(self.metadata, Mapping):
            raise LedgerTypeError("metadata must be a Mapping")
        copied = {
            _require_text(key, "metadata key"): _require_text(value, "metadata value")
            for key, value in self.metadata.items()
        }
        object.__setattr__(self, "metadata", MappingProxyType(copied))


@dataclass(frozen=True)
class EvidenceLedger:
    """A fully frozen claim/citation/row-id ledger built from raw payloads."""

    schema_version: str
    manuscript_draft: bool
    claims_by_id: Mapping[str, ClaimLedgerEntry]
    citations_by_key: Mapping[str, CitationSource]
    row_id_map: Mapping[str, str]


@dataclass(frozen=True)
class LedgerAuditFinding:
    """One violated invariant attributed to a claim."""

    claim_id: str
    rule_id: str
    detail: str


@dataclass(frozen=True)
class LedgerVerificationReport:
    """Frozen verifier output carrying the deterministic CLI exit code."""

    passed: bool
    checked_claims: int
    findings: tuple[LedgerAuditFinding, ...]
    exit_code: int


def _is_container(value: object) -> TypeGuard[_PayloadContainer]:
    """Shared container predicate: classify a payload node by ``collections.abc`` interface.

    A concrete-type whitelist let custom ``Sequence`` and ``Set`` implementations escape the
    cycle/depth walk, so membership is decided on the abstract interfaces (``Mapping``,
    non-text ``Sequence``, ``Set``) and the built-in containers are accepted as before.
    Text, binary views, and leaf-only sequences (``range``, ``array.array``) stay scalar even
    though they are ``Sequence`` instances: they hold only primitive values, can never carry
    a cycle, and materialising a large ``range`` with ``list()`` would raise ``MemoryError``.
    """
    if isinstance(value, (_TEXT_TYPES, _LEAF_SEQUENCE_TYPES)):
        return False
    return isinstance(value, (Mapping, AbstractSet, Sequence))


def _child_nodes(node: _PayloadContainer) -> Iterator[object]:
    """Yield a container's direct children lazily, never materialising a wide view.

    A mapping yields each key immediately followed by its own value from one ``items()``
    enumeration, so a key and the value it indexes are always read from the same view and the
    frozen twin can rebuild the pairing without asking the caller container anything twice.
    """
    if isinstance(node, Mapping):
        for key, value in node.items():
            yield key
            yield value
        return
    yield from node


_FROZEN_MAPPING: Final[str] = "mapping"
_FROZEN_SET: Final[str] = "set"
_FROZEN_SEQUENCE: Final[str] = "sequence"


def _container_kind(node: _PayloadContainer) -> str:
    """Classify a container so its frozen twin keeps the caller's container kind.

    A node that is both a ``Set`` and a ``Sequence`` is frozen as a set: a set promises no
    order, so reading it as ordered would be the unsafe choice.
    """
    if isinstance(node, Mapping):
        return _FROZEN_MAPPING
    if isinstance(node, AbstractSet):
        return _FROZEN_SET
    return _FROZEN_SEQUENCE


@dataclass
class _FreezeFrame:
    """One open container while its immutable twin is being built bottom-up."""

    source: object
    depth: int
    kind: str
    children: Iterator[object]
    frozen: list[object]
    descendant_depth: int = 0


@dataclass(frozen=True)
class _FrozenTwin:
    """A completed immutable twin, returned when the same identity is reached again.

    ``descendant_depth`` is the greatest number of container edges from this twin's root to
    any container inside it (0 when no descendant is a container), so a reuse at depth ``d``
    can be validated as ``d + descendant_depth <= max_depth`` without re-walking the twin.
    """

    value: object
    descendant_depth: int


@dataclass(frozen=True)
class _MemoEntry:
    """A memoised twin plus its source, kept alive so the source ``id`` cannot be reused."""

    source: object
    twin: _FrozenTwin


class _PayloadFreezer:
    """Builds a payload snapshot in one pass, enforcing the depth, cycle and width budgets.

    One instance owns exactly one root and one memo; freezers are never shared between roots,
    so no frozen twin crosses a root boundary.

    Exactly once is per identity, not per occurrence: each distinct container object is
    enumerated at most once per freeze, and a container reachable through several edges is
    represented by one shared frozen twin. Every occurrence is still charged against the node
    budget, so a wide graph cannot convert repeated memo hits into unbounded work. The depth
    verdict is order-independent: a twin carries the deepest container below it and every
    reuse is checked at its own depth, so reaching a shared structure shallow-first cannot
    launder a deeper path.
    """

    def __init__(self, max_depth: int, max_nodes: int) -> None:
        """Record both budgets and start with an empty active path, memo and node count."""
        self._max_depth = max_depth
        self._max_nodes = max_nodes
        self._active_ids: set[int] = set()
        self._memo: dict[int, _MemoEntry] = {}
        self._visited = 0

    def freeze(self, payload: object) -> object:
        """Return the immutable snapshot of ``payload``, reading every identity once."""
        root = self._open(payload, 0)
        if root is None:
            return self._leaf(payload)
        if isinstance(root, _FrozenTwin):
            return root.value
        stack: list[_FreezeFrame] = [root]
        while True:
            frame = stack[-1]
            child = next(frame.children, _EXHAUSTED)
            if child is _EXHAUSTED:
                twin = self._close(stack.pop())
                if not stack:
                    return twin.value
                self._adopt(stack[-1], twin)
                continue
            opened = self._open(child, frame.depth + 1)
            if opened is None:
                frame.frozen.append(self._leaf(child))
            elif isinstance(opened, _FrozenTwin):
                self._adopt(frame, opened)
            else:
                stack.append(opened)

    @staticmethod
    def _adopt(parent: _FreezeFrame, twin: _FrozenTwin) -> None:
        """Append a frozen child and lift its deepest container into the parent's record."""
        parent.frozen.append(twin.value)
        parent.descendant_depth = max(parent.descendant_depth, 1 + twin.descendant_depth)

    def _open(self, node: object, depth: int) -> _FreezeFrame | _FrozenTwin | None:
        """Count one occurrence; return a frame, a memoised twin, or ``None`` for a leaf."""
        if self._visited == self._max_nodes:
            raise PayloadWidthBudgetError(
                f"payload exceeds the {self._max_nodes}-node width budget"
            )
        self._visited += 1
        if not _is_container(node):
            return None
        if id(node) in self._active_ids:
            raise PayloadCycleOrDepthError("payload contains a cyclic reference")
        if depth > self._max_depth:
            raise PayloadCycleOrDepthError(f"payload exceeds max_depth={self._max_depth}")
        entry = self._memo.get(id(node))
        if entry is not None:
            twin = entry.twin
            if depth + twin.descendant_depth > self._max_depth:
                raise PayloadCycleOrDepthError(
                    f"payload exceeds max_depth={self._max_depth} through a shared reference"
                )
            return twin
        self._active_ids.add(id(node))
        return _FreezeFrame(node, depth, _container_kind(node), _child_nodes(node), [])

    @staticmethod
    def _leaf(node: object) -> object:
        """Return a leaf, copying caller-mutable storage so later mutation cannot leak in.

        ``str``, ``bytes`` and ``range`` are immutable and returned as-is. A ``bytearray`` or
        ``memoryview`` is copied into immutable ``bytes``, and an ``array.array`` into a private
        array of the same typecode: the snapshot never aliases memory the caller can still write.
        The array copy is the snapshot's one mutable leaf -- it is private, so mutating it only
        changes the snapshot, and callers must treat it as read-only. The copy is proportional to
        the caller's leaf: the node budget counts nodes, not copied bytes.
        """
        if isinstance(node, memoryview):
            return node.tobytes()
        if isinstance(node, bytearray):
            return bytes(node)
        if isinstance(node, array.array):
            return array.array(node.typecode, node)
        return node

    def _close(self, frame: _FreezeFrame) -> _FrozenTwin:
        """Freeze a completed container, memoise it by identity, and release its active id."""
        self._active_ids.discard(id(frame.source))
        if frame.kind == _FROZEN_MAPPING:
            frozen: object = self._freeze_mapping(frame.frozen)
        elif frame.kind == _FROZEN_SET:
            frozen = self._freeze_set(frame.frozen)
        else:
            frozen = tuple(frame.frozen)
        twin = _FrozenTwin(frozen, frame.descendant_depth)
        self._memo[id(frame.source)] = _MemoEntry(frame.source, twin)
        return twin

    @staticmethod
    def _freeze_mapping(frozen: list[object]) -> Mapping[Any, Any]:
        """Pair frozen keys with their values, refusing unhashable or colliding keys."""
        keys = frozen[0::2]
        try:
            pairs = dict(zip(keys, frozen[1::2], strict=True))
        except TypeError as exc:
            raise LedgerTypeError("mapping key is not hashable after freezing") from exc
        if len(pairs) != len(keys):
            raise LedgerTypeError("mapping keys collide after freezing")
        return MappingProxyType(pairs)

    @staticmethod
    def _freeze_set(frozen: list[object]) -> frozenset[object]:
        """Freeze a set's members, refusing unhashable or colliding members after freezing."""
        try:
            members = frozenset(frozen)
        except TypeError as exc:
            raise LedgerTypeError("set member is not hashable after freezing") from exc
        if len(members) != len(frozen):
            raise LedgerTypeError("set members collide after freezing")
        return members


def inspect_nested_payload(
    payload: object,
    *,
    max_depth: int = MAX_PAYLOAD_DEPTH,
    max_nodes: int = MAX_PAYLOAD_NODES,
) -> object:
    """Snapshot ``payload`` once, rejecting cyclic, over-deep or over-wide payloads.

    Entry precondition: ``max_depth`` and ``max_nodes`` are non-negative ``int`` values (``bool``
    refused); anything else raises ``LedgerContractError``.

    Snapshot guarantee: the payload is read **exactly once per identity**. Children are pulled
    one at a time from live ``items()`` / ``__iter__`` views, nothing a caller reports as its
    width is ever materialised, and no view is enumerated a second time. A container reachable
    through several edges is enumerated once and its frozen twin is shared by every occurrence;
    occurrences are still charged against ``max_nodes``. The memo is per root: each
    ``inspect_nested_payload`` call starts a fresh freezer with its own memo, so two roots never
    share frozen twins, the same input reached through two roots is frozen twice, and no
    cross-root aliasing is provided. A container that can only be iterated once — a stream, or
    a sequence backed by a generator — is therefore safe to pass here, but this call spends it:
    keep using the returned snapshot and not the live object afterwards.

    Returns that snapshot: ``MappingProxyType`` for mappings, ``frozenset`` for sets and a
    ``tuple`` for other containers, so container kind is preserved and a set is never handed to
    a Sequence contract as an ordered value. Text and ``range`` leaves are returned as-is;
    ``range``/``array.array`` are counted as one node each and never walked. Caller-mutable
    leaves are copied instead of retained: ``bytearray``/``memoryview`` become immutable
    ``bytes`` and ``array.array`` becomes a private array of the same typecode -- the snapshot's
    one mutable leaf, private to the snapshot and to be treated as read-only -- so later
    mutation of the caller's object cannot change the snapshot. ``max_nodes`` counts nodes, not
    bytes: a binary or array leaf is copied in full and its byte volume is the caller's leaf
    size. Callers must consume the snapshot instead of re-deriving the payload.

    Depth is validated per occurrence, not per first visit: a memoised twin records the deepest
    container below it and every reuse re-checks ``depth + that depth`` against ``max_depth``,
    so the verdict cannot depend on which path reached a shared structure first. A repeated
    container on the active path is refused as a cycle before depth is considered. Depth beyond
    ``max_depth`` raises ``PayloadCycleOrDepthError``; more than ``max_nodes`` visited nodes,
    counted over containers *and* leaves, raises ``PayloadWidthBudgetError``. Frozen mapping
    keys that are unhashable or collide after freezing, and set members that collide after
    freezing, raise ``LedgerTypeError`` rather than being silently dropped.

    Trust boundary: the payload is trusted in-process input. Freezing bounds copying, not
    malice: it defends against accidental mutation of the frozen view, not against another
    thread or another module that kept a reference to the original object, so the snapshot is
    not a security boundary.

    Error boundary: the documented failures raise ``LedgerContractError`` or
    ``LedgerTypeError`` subclasses; ``evaluate_ledger_payload`` is the only place that turns
    them into an integer refusal. Out of scope and left to propagate: exceptions raised by the
    caller's own container protocol (``__iter__``, ``items``, ``__len__``), concurrent mutation
    from another thread, and process-level exceptions such as ``KeyboardInterrupt``.
    """
    if type(max_depth) is not int or max_depth < 0:
        raise LedgerContractError("max_depth must be a non-negative int")
    if type(max_nodes) is not int or max_nodes < 0:
        raise LedgerContractError("max_nodes must be a non-negative int")
    return _PayloadFreezer(max_depth, max_nodes).freeze(payload)


def parse_draft_frontmatter(frontmatter_text: str) -> Mapping[str, object]:
    """Require closed ``---`` frontmatter carrying ``draft: true`` as a real bool."""
    if not isinstance(frontmatter_text, str) or "\x00" in frontmatter_text:
        raise FrontmatterContractError("frontmatter must be NUL-free text")
    lines = frontmatter_text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterContractError("frontmatter must open with a --- delimiter")
    closing = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if closing is None:
        raise FrontmatterContractError("frontmatter --- delimiters are not closed")
    parsed: dict[str, object] = {}
    for line in lines[1:closing]:
        if line[:1].isspace():
            continue  # indented lines are nested YAML values, never top-level keys
        key, sep, raw = line.partition(":")
        if not sep or not key.strip():
            continue
        name = key.strip()
        if name in parsed:
            raise FrontmatterContractError(f"duplicate frontmatter key {name!r}")
        scalar = raw.strip()
        parsed[name] = True if scalar == "true" else False if scalar == "false" else scalar
    if parsed.get("draft") is not True:
        raise FrontmatterContractError("frontmatter must carry draft: true as a bool")
    return MappingProxyType(parsed)


def _build_claim(raw: object, position: int) -> ClaimLedgerEntry:
    """Validate one raw claim mapping into a frozen ledger entry."""
    if not isinstance(raw, Mapping):
        raise LedgerTypeError(f"claim at index {position} must be a Mapping")
    legacy = raw.get("legacy_row_id")
    legacy_row_id = None if legacy is None else _require_text(legacy, "legacy_row_id")
    metadata = raw.get("metadata", {})
    if not isinstance(metadata, Mapping):
        raise LedgerTypeError("metadata must be a Mapping")
    return ClaimLedgerEntry(
        claim_id=_require_text(raw.get("claim_id", ""), "claim_id"),
        chapter_anchor=_require_text(raw.get("chapter_anchor", ""), "chapter_anchor"),
        page_anchor=_require_text(raw.get("page_anchor", ""), "page_anchor"),
        verdict=_require_text(raw.get("verdict", ""), "verdict"),
        falsification_label=_require_text(
            raw.get("falsification_label", ""), "falsification_label"
        ),
        citation_keys=_require_names(raw.get("citation_keys", ()), "citation_keys"),
        simulation_refs=_require_names(raw.get("simulation_refs", ()), "simulation_refs"),
        measurement_dim=_require_int(raw.get("measurement_dim", 0), "measurement_dim"),
        feel_only_cue=_require_bool(raw.get("feel_only_cue", False), "feel_only_cue"),
        inertial_impulse_anchored=_require_bool(
            raw.get("inertial_impulse_anchored", False), "inertial_impulse_anchored"
        ),
        legacy_row_id=legacy_row_id,
        confidence_tol=_require_tol(raw.get("confidence_tol", 1e-12)),
        metadata=metadata,
    )


def _build_citation(raw: object, position: int) -> CitationSource:
    """Validate one raw citation mapping into a frozen ledger source."""
    if not isinstance(raw, Mapping):
        raise LedgerTypeError(f"citation at index {position} must be a Mapping")
    line_start = _require_int(raw.get("line_start", 0), "line_start")
    line_end = _require_int(raw.get("line_end", 0), "line_end")
    if line_start < 1 or line_end < line_start:
        raise NumericDomainError("citation line range must satisfy 1 <= start <= end")
    access_tier = _require_text(raw.get("access_tier", ""), "access_tier")
    if access_tier not in VALID_ACCESS_TIERS:
        raise LedgerContractError(f"unknown access_tier {access_tier!r}")
    return CitationSource(
        bib_key=_require_text(raw.get("bib_key", ""), "bib_key"),
        bib_path=_require_text(raw.get("bib_path", ""), "bib_path"),
        line_start=line_start,
        line_end=line_end,
        access_tier=access_tier,
    )


def _hygiene_finding(entry: ClaimLedgerEntry) -> LedgerAuditFinding | None:
    """Flag leaked panel tokens or OCR/scan artifacts in any ledger text field."""
    surface = [entry.claim_id, entry.chapter_anchor, entry.page_anchor, entry.verdict]
    surface += [entry.falsification_label, *entry.citation_keys, *entry.simulation_refs]
    surface += [entry.legacy_row_id or "", *entry.metadata.keys(), *entry.metadata.values()]
    hit = any(PANEL_TOKEN.search(t) or any(m in t for m in OCR_MARKERS) for t in surface)
    if hit:
        return LedgerAuditFinding(entry.claim_id, "CLEAN_ROOM_HYGIENE", "leaked panel/OCR token")
    return None


def _backing_rules(entry: ClaimLedgerEntry, ledger: EvidenceLedger) -> list[tuple[str, str]]:
    """INV-5923-EL-01: verdict/label bijection, evidence backing, and WP-1 access parity."""
    rules: list[tuple[str, str]] = []
    verdict, label = entry.verdict, entry.falsification_label
    sources = ledger.citations_by_key
    if VERDICT_TO_LABEL.get(verdict) != label:
        rules.append(("VERDICT_LABEL_MISMATCH", f"{label!r} breaks the {verdict!r} pairing"))
    resolved = [key for key in entry.citation_keys if key in sources]
    dangling = [key for key in entry.citation_keys if key not in sources]
    if dangling:
        rules.append(
            (
                "UNRESOLVED_CITATION_KEY",
                f"citation key(s) {sorted(dangling)!r} absent from the ledger",
            )
        )
    if label in FALSIFIABLE_LABELS and not resolved and not entry.simulation_refs:
        rules.append(("UNSUPPORTED_FALSIFICATION_LABEL", "no resolved citation key or sim anchor"))
    adverse = verdict in ADVERSE_VERDICTS or label == "refuted"
    backed = any(sources[key].access_tier in PRIMARY_ACCESS_TIERS for key in resolved)
    if adverse and resolved and not backed:
        rules.append(("WP1_ABSTRACT_ONLY_ADVERSE", "adverse claim lacks primary source"))
    return rules


def _audit_claim(entry: ClaimLedgerEntry, ledger: EvidenceLedger) -> list[LedgerAuditFinding]:
    """Recompute INV-EL-01/02 for one claim; stored labels are never trusted."""
    ident = entry.claim_id
    refs = entry.simulation_refs
    backing = _backing_rules(entry, ledger)
    findings = [LedgerAuditFinding(ident, rule, note) for rule, note in backing]

    def add(rule_id: str, detail: str) -> None:
        """Append one audit finding attributed to the claim under audit."""
        findings.append(LedgerAuditFinding(claim_id=ident, rule_id=rule_id, detail=detail))

    if ident == "C01-06" and (not entry.page_anchor or entry.measurement_dim != C01_06_DIM):
        add("C01_06_3D_MEASUREMENT_REQUIRED", "C01-06 needs a page anchor and dim-3 measurement")
    if (entry.feel_only_cue or ident == "C02-27F") and entry.verdict != "Unfalsifiable":
        add("FEEL_ONLY_MUST_BE_UNFALSIFIABLE", "feel-only cues cannot carry a factual verdict")
    if ident == "C02-27" and (entry.verdict != "Partly supported" or SAME_RPM_REF not in refs):
        add("C02_27_SAME_RPM_RULE", "C02-27 needs Partly supported plus the same-rpm anchor")
    if ident == "CG-03" and (not entry.inertial_impulse_anchored or not refs):
        add("CG03_INERTIAL_IMPULSE_REQUIRED", "CG-03 needs the impulse anchor flag and a sim ref")
    mapped = ledger.row_id_map.get(entry.legacy_row_id or "")
    if ident == "C02-19" and (entry.chapter_anchor != "ch08+ch12" or mapped != "C02-19"):
        add("CH08_CH12_ROW_MAP_MISMATCH", "C02-19 row mapping or chapter anchor is wrong")
    hygiene = _hygiene_finding(entry)
    if hygiene is not None:
        findings.append(hygiene)
    return findings


def verify_evidence_ledger(ledger: EvidenceLedger) -> LedgerVerificationReport:
    """Recompute all invariants into a frozen, deterministically sorted report."""
    findings: list[LedgerAuditFinding] = []
    for entry in ledger.claims_by_id.values():
        findings.extend(_audit_claim(entry, ledger))
    findings.sort(key=lambda finding: (finding.claim_id, finding.rule_id))
    passed = not findings
    return LedgerVerificationReport(
        passed=passed,
        checked_claims=len(ledger.claims_by_id),
        findings=tuple(findings),
        exit_code=EXIT_OK if passed else EXIT_AUDIT_FAILED,
    )


def _snapshot_sequence(value: object, name: str, item_kind: str) -> tuple[object, ...]:
    """Return the one immutable snapshot of a caller ``Sequence``, read exactly once."""
    return cast(
        tuple[object, ...], inspect_nested_payload(_require_sequence(value, name, item_kind))
    )


def _snapshot_mapping(value: object, name: str) -> Mapping[Any, Any]:
    """Return the one immutable snapshot of a caller ``Mapping``, read exactly once."""
    if not isinstance(value, Mapping):
        raise LedgerTypeError(f"{name} must be a Mapping")
    return cast(Mapping[Any, Any], inspect_nested_payload(value))


def build_evidence_ledger(
    raw_claims: Sequence[Mapping[str, object]],
    raw_citations: Sequence[Mapping[str, object]],
    *,
    row_id_map: Mapping[str, str],
    frontmatter_text: str,
) -> EvidenceLedger:
    """Freeze raw payloads into an immutable ledger; duplicate ids fail closed.

    Entry precondition: ``frontmatter_text`` carries ``draft: true`` (``FrontmatterContractError``
    otherwise), ``raw_claims``/``raw_citations`` are non-text ``Sequence``s and ``row_id_map`` is a
    ``Mapping`` (``LedgerTypeError`` otherwise).

    Snapshot guarantee: each caller container — rows, row map, and the nested text-name
    collections such as ``citation_keys`` — is read exactly once, at entry, into the snapshot
    ``inspect_nested_payload`` validates; the ledger is then built from those snapshots alone, so
    a container cannot be validated against one view and consumed from another. The memo is per
    root: each caller container is its own ``inspect_nested_payload`` call with a fresh freezer
    and its own memo, so two roots never share frozen twins, the same input reached through two
    roots is frozen twice, and no cross-root aliasing is provided. A container that can only be
    iterated once (a stream or a generator-backed sequence) is accepted and consumed once, and
    is spent by this call: do not reuse it afterwards, read the ledger instead. Over-wide,
    over-deep or cyclic callers raise the ``LedgerContractError`` subclasses documented there.

    Error boundary: documented contract failures raise ``LedgerContractError`` or
    ``LedgerTypeError`` subclasses (frontmatter, member types, numeric domains, unknown access
    tiers, duplicate ids, cycles, depth and width); ``evaluate_ledger_payload`` is what turns
    them into an integer exit code. Exceptions from the caller's own container protocol,
    concurrent mutation and process-level exceptions propagate and are out of scope.
    """
    parse_draft_frontmatter(frontmatter_text)
    claim_rows = _snapshot_sequence(raw_claims, "raw_claims", "Mappings")
    citation_rows = _snapshot_sequence(raw_citations, "raw_citations", "Mappings")
    row_map = _snapshot_mapping(row_id_map, "row_id_map")
    claims: dict[str, ClaimLedgerEntry] = {}
    for position, raw in enumerate(claim_rows):
        entry = _build_claim(raw, position)
        if entry.claim_id in claims:
            raise DuplicateClaimIdError(f"duplicate claim_id {entry.claim_id!r}")
        claims[entry.claim_id] = entry
    citations: dict[str, CitationSource] = {}
    for position, raw in enumerate(citation_rows):
        source = _build_citation(raw, position)
        if source.bib_key in citations:
            raise DuplicateClaimIdError(f"duplicate bib_key {source.bib_key!r}")
        citations[source.bib_key] = source
    rows = {
        _require_text(key, "row_id_map key"): _require_text(value, "row_id_map value")
        for key, value in row_map.items()
    }
    return EvidenceLedger(
        schema_version=SCHEMA_VERSION,
        manuscript_draft=True,
        claims_by_id=MappingProxyType(claims),
        citations_by_key=MappingProxyType(citations),
        row_id_map=MappingProxyType(rows),
    )


def evaluate_ledger_payload(
    raw_claims: Sequence[Mapping[str, object]],
    raw_citations: Sequence[Mapping[str, object]],
    *,
    row_id_map: Mapping[str, str],
    frontmatter_text: str,
) -> int:
    """Return the deterministic CLI code: 0 pass, 1 audit violation, 2 contract error.

    Exit 2 covers every ``LedgerContractError`` and ``LedgerTypeError`` branch of the builder,
    including the cycle/depth guard and the ``MAX_PAYLOAD_NODES`` width budget.
    """
    try:
        ledger = build_evidence_ledger(
            raw_claims, raw_citations, row_id_map=row_id_map, frontmatter_text=frontmatter_text
        )
    except (LedgerContractError, LedgerTypeError):
        return EXIT_CONTRACT_ERROR
    return verify_evidence_ledger(ledger).exit_code
