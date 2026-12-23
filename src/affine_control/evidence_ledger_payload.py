"""ABC-based acyclic/bounded-depth guard for evidence-ledger payloads (#6210).

Containers are recognised only through ``collections.abc`` interfaces
(``Mapping``, ``Sequence`` excluding text/binary leaves, and ``Set``), never
through a concrete-type whitelist, so caller-supplied container subclasses
and ``MappingProxyType`` cannot bypass the cycle/depth checks. The walk is
iterative with an explicit stack and an identity set of ancestors on the
current path: a shared sub-object reachable by disjoint paths (a DAG) is
allowed, while an ancestor reached again is a cycle. Unknown non-container
objects are leaves. Mutating the payload during the walk is the caller's
responsibility.
"""

from __future__ import annotations

import math
import reprlib
from collections.abc import Mapping, Sequence, Set
from typing import Final

MIN_MAX_DEPTH: Final[int] = 1
MAX_MAX_DEPTH: Final[int] = 1024
_TEXT_LEAVES: Final = (str, bytes, bytearray)

Path = tuple[object, ...]


class PayloadGuardError(ValueError):
    """Payload guard violation; ``path`` locates the offending node from the root."""

    def __init__(self, message: str, path: Path) -> None:
        """Store the violation ``message`` and its root-relative ``path``."""
        super().__init__(message)
        self.path: Path = path


class PayloadCycleError(PayloadGuardError):
    """An ancestor container was reached again along the current path."""


class PayloadDepthError(PayloadGuardError):
    """A container was entered deeper than ``max_depth``."""


def _validate_max_depth(max_depth: object) -> int:
    """Return ``max_depth``, refusing bool, non-int and out-of-range values."""
    if (
        isinstance(max_depth, bool)
        or not isinstance(max_depth, int)
        or not MIN_MAX_DEPTH <= max_depth <= MAX_MAX_DEPTH
    ):
        raise PayloadGuardError(
            f"max_depth must be an int in [{MIN_MAX_DEPTH}, {MAX_MAX_DEPTH}], "
            f"got {reprlib.repr(max_depth)}",
            (),
        )
    return max_depth


def _check_hashable(key: object, path: Path) -> None:
    """Refuse an unhashable mapping key / set member at ``path``."""
    try:
        hash(key)
    except TypeError as exc:
        raise PayloadGuardError(f"unhashable key at {reprlib.repr(path)}", path) from exc


def _children(node: object, path: Path) -> list[tuple[object, Path]]:
    """Return ``(child, child_path)`` pairs for a container node.

    Mapping keys are traversed as well as values, so a cycle routed through
    a key-position container is detected just like one through a value.
    """
    children: list[tuple[object, Path]] = []
    if isinstance(node, Mapping):
        for key, value in list(node.items()):
            _check_hashable(key, path)
            children.append((key, path + (key,)))
            children.append((value, path + (key,)))
    elif isinstance(node, Set):
        for member in node:
            _check_hashable(member, path)
            children.append((member, path + (member,)))
    else:
        sequence: Sequence[object] = node  # type: ignore[assignment]
        for index, member in enumerate(sequence):
            children.append((member, path + (index,)))
    return children


def assert_acyclic_payload(root: object, *, max_depth: int = 32) -> None:
    """Assert ``root`` is acyclic within ``max_depth`` container levels.

    Precondition: ``max_depth`` is an ``int`` (not ``bool``) in
    ``[1, 1024]``. Postcondition: returns ``None`` only when the whole
    reachable graph is acyclic within that depth, with no ``RecursionError``
    regardless of input depth; on any violation a ``PayloadGuardError``
    subclass carrying the offending ``path`` is raised and no partial
    result is returned. ``bool`` is a leaf distinct from ``int``; float
    leaves must be finite.
    """
    limit = _validate_max_depth(max_depth)
    active: set[int] = set()
    # Stack entries: ("visit", node, path) or ("exit", node, ()).
    # Exit entries hold the node itself: containers built on demand by a custom
    # Mapping/Sequence must stay alive so their ids cannot be reused while active.
    stack: list[tuple[str, object, Path]] = [("visit", root, ())]
    while stack:
        action, node, path = stack.pop()
        if action == "exit":
            active.discard(id(node))
            continue
        if isinstance(node, bool) or node is None or isinstance(node, _TEXT_LEAVES):
            continue
        if isinstance(node, float):
            if not math.isfinite(node):
                raise PayloadGuardError(f"non-finite float at {reprlib.repr(path)}", path)
            continue
        if not isinstance(node, (Mapping, Set, Sequence)):
            continue
        if id(node) in active:
            raise PayloadCycleError(f"cycle at {reprlib.repr(path)}", path)
        if len(path) >= limit:
            raise PayloadDepthError(f"depth exceeded at {reprlib.repr(path)}", path)
        active.add(id(node))
        stack.append(("exit", node, ()))
        for child, child_path in reversed(_children(node, path)):
            stack.append(("visit", child, child_path))
