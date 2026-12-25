"""Call-graph return tracking for the Alpha War unpublished guard (#6293).

The shared oracle reads ``SITEMAP_CONTENT_DIRS`` at import time only. This module
taints parameters from call sites and rejects helpers that ``return`` or ``yield``
the live list uncopied, since other code could mutate it later.
"""

from __future__ import annotations

import ast
import math
from collections.abc import Collection
from typing import Final

from src.alpha_war.quarto_unpublished_graph import (
    _call_graph,
    _callable_aliases,
    _function_defs,
    _reaches,
)
from src.alpha_war.quarto_unpublished_names import (
    _bound_names,
    _replaceable,
    _shadowed_copiers,
)
from src.alpha_war.quarto_unpublished_taint import (
    CallTargets,
    LocalMarks,
    TaintState,
    _exposes,
    _inert_names,
    _operands,
)

__all__ = ["GuardTooDeepError", "find_self_returning_helpers", "reject_uncopied_parameter_returns"]

_DEFAULT_MAX_DEPTH: Final = 200
_MAX_DEPTH_LIMIT: Final = 10_000


class GuardTooDeepError(ValueError):
    """Raised when a guarded source nests beyond the configured depth bound."""


def _validate_depth(max_depth: object) -> int:
    """Return ``max_depth`` as a bounded int, rejecting bool/NaN/inf/out-of-range."""
    if isinstance(max_depth, bool) or not isinstance(max_depth, int):
        if isinstance(max_depth, float) and not math.isfinite(max_depth):
            raise ValueError("max_depth must be finite")
        raise TypeError(f"max_depth must be an int, got {type(max_depth).__name__}")
    if not 1 <= max_depth <= _MAX_DEPTH_LIMIT:
        raise ValueError(f"max_depth must be within [1, {_MAX_DEPTH_LIMIT}], got {max_depth}")
    return max_depth


def _validate_tracked(tracked: object) -> frozenset[str]:
    """Return ``tracked`` as a non-empty frozenset of names."""
    if isinstance(tracked, (str, bytes)) or not isinstance(tracked, Collection):
        raise TypeError(f"tracked must be a collection of names, got {type(tracked).__name__}")
    names = frozenset(tracked)
    if not names:
        raise ValueError("tracked must name at least one tracked object")
    if any(not isinstance(name, str) or not name for name in names):
        raise TypeError("tracked names must be non-empty strings")
    return names


def _ast_depth(tree: ast.AST, max_depth: int) -> None:
    """Raise ``GuardTooDeepError`` when the tree nests deeper than ``max_depth``."""
    stack: list[tuple[ast.AST, int]] = [(tree, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            raise GuardTooDeepError(f"source nests deeper than max_depth={max_depth}")
        stack.extend((child, depth + 1) for child in ast.iter_child_nodes(node))


def _live_loads(node: ast.AST, live: Collection[str]) -> list[ast.Name]:
    """Return loaded references to ``live`` names anywhere inside ``node``."""
    return [
        child
        for child in ast.walk(node)
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load) and child.id in live
    ]


def _is_new_object(value: ast.expr | None, source: str | None = None) -> bool:
    """Return True only when ``value`` is provably not an existing object.

    This is an allowlist of syntax no source can rebind: a literal, or a list of
    literals and starred names. A copier call such as ``list(d)`` is a name
    lookup, which arbitrary code can redirect, so it never clears taint. When
    ``source`` is given, that is the only name which may be copied, since any
    other may be a container that was filled with the live list.
    """

    def _is_source(part: ast.expr) -> bool:
        """True when ``part`` is a bare name that may be copied."""
        return isinstance(part, ast.Name) and source in (None, part.id)

    if isinstance(value, ast.List):
        return all(
            isinstance(elt, ast.Constant)
            or (isinstance(elt, ast.Starred) and _is_source(elt.value))
            for elt in value.elts
        )
    return isinstance(value, ast.Constant)


def _live_object_exposed(fn: ast.FunctionDef | ast.AsyncFunctionDef, live: Collection[str]) -> bool:
    """True when ``fn`` uses a live name other than to return or self-rebind it.

    Any other load (``w.append(d)``, ``w[0] = d``, ``d.append(d)``, ``o = d``)
    can store the live list somewhere a later copy still reaches.
    """
    # Defaults run in the enclosing scope, which binds them like any argument.
    nodes = [node for statement in fn.body for node in ast.walk(statement)]
    allowed: set[int] = set()
    for node in nodes:
        value: ast.expr | None = None
        if isinstance(node, (ast.Return, ast.Yield)):
            value = node.value
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            target = targets[0]
            if len(targets) != 1 or not isinstance(target, ast.Name):
                continue
            rhs = node.value
            if isinstance(rhs, ast.BoolOp) and isinstance(rhs.op, ast.Or):
                # ``d = d or []`` rebinds the same object or a new one.
                first, *rest = rhs.values
                if all(_is_new_object(part, target.id) for part in rest):
                    rhs = first
            elif _is_new_object(rhs, target.id):
                allowed.update(map(id, ast.walk(rhs)))
                continue
            if isinstance(rhs, ast.Name) and rhs.id == target.id:
                value = rhs
        if isinstance(value, ast.Name):
            allowed.add(id(value))
    return any(
        isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Load)
        and node.id in live
        and id(node) not in allowed
        for node in nodes
    )


def _may_be_restored(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    name: str,
    cleared_at: tuple[int, int],
    live: Collection[str] = frozenset(),
) -> bool:
    """True unless every binding of ``name`` after ``cleared_at`` is a new object.

    A walrus counts wherever it is written: a generator can run it later.
    """
    nodes = list(ast.walk(fn))
    fresh: set[int] = set()
    for node in nodes:
        if isinstance(node, ast.Assign) and _is_new_object(node.value, name):
            fresh.update(map(id, node.targets))
        elif isinstance(node, ast.AugAssign):
            # Reflected operators can return an aliased object; only a literal
            # list RHS with + provably yields a new/extended own list.
            if (
                isinstance(node.op, ast.Add)
                and isinstance(node.value, (ast.List, ast.ListComp))
                and not _live_loads(node.value, [n for n in live if n != name])
            ):
                fresh.add(id(node.target))
        elif isinstance(node, ast.AnnAssign) and _is_new_object(node.value, name):
            fresh.add(id(node.target))
    lazy = {id(node.target) for node in nodes if isinstance(node, ast.NamedExpr)}
    not_binding = (ast.arg, ast.keyword, ast.Constant, ast.Attribute)
    return any(
        id(node) in lazy
        or (getattr(node, "lineno", 0), getattr(node, "col_offset", 0)) > cleared_at
        for node in nodes
        if not isinstance(node, not_binding)
        and id(node) not in fresh
        and name in _bound_names(node)
    )


def _marks_at(
    fn: ast.FunctionDef | ast.AsyncFunctionDef, node: ast.AST, marks: LocalMarks
) -> tuple[set[str], set[str]]:
    """Return live and holder names at ``node`` after the rebindings that clear them.

    Only an unconditional rebind to a new object in the function's own body clears
    a name, and only when nothing can put an older object back: no later unproven
    binding, and no ``nonlocal``/``global`` sharing. A holder is never cleared,
    because a copy of it still contains the live list.
    """
    live, holders = set(marks.live), set(marks.holders)
    node_pos = (getattr(node, "lineno", 0), getattr(node, "col_offset", 0))
    for assign in fn.body:
        if not isinstance(assign, (ast.Assign, ast.AnnAssign)):
            continue
        position = (assign.lineno, assign.col_offset)
        if assign.value is None or position >= node_pos:
            continue
        reachable = live | holders
        if _exposes(assign.value, live, holders, marks.state.leakers):
            continue
        if _live_object_exposed(fn, reachable):
            continue
        targets = assign.targets if isinstance(assign, ast.Assign) else [assign.target]
        for target in targets:
            if (
                isinstance(target, ast.Name)
                and target.id not in marks.shared | holders
                and _is_new_object(assign.value, target.id)
                and not _may_be_restored(fn, target.id, position, reachable)
            ):
                live.discard(target.id)
    return live, holders


def _returns_leaking_call(
    value: ast.expr,
    name: str,
    exposed: bool,
    graph: dict[str, set[str]],
    aliases: dict[str, set[str]],
) -> bool:
    """Return True for a return that cycles an ``exposed`` argument through known helpers."""
    if not (exposed and isinstance(value, ast.Call) and isinstance(value.func, ast.Name)):
        return False
    callees = {value.func.id} | aliases.get(value.func.id, set())
    return any(c in graph and (c == name or _reaches(graph, c, name)) for c in callees)


def _collect_leakers(
    name: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    marks: LocalMarks,
    leak_site: dict[str, ast.AST],
    graph: dict[str, set[str]],
) -> None:
    """Record ``name`` as a leaker when ``fn`` returns a live tracked object uncopied."""
    leakers = marks.state.leakers
    aliases = marks.state.calls.aliases
    for node in ast.walk(fn):
        if name in leak_site:
            return
        if not isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)) or node.value is None:
            continue
        value = node.value
        live, holders = _marks_at(fn, node, marks)
        operands = _operands(value) if isinstance(value, ast.Call) else []
        exposed = any(_exposes(arg, live, holders, leakers) for arg in operands)
        if _exposes(value, live, holders, leakers) or _returns_leaking_call(
            value, name, exposed, graph, aliases
        ):
            leakers.add(name)
            leakers.update(a for a, targets in aliases.items() if name in targets)
            leak_site[name] = node


def _collect_leak_sites(
    tree: ast.Module, tracked: frozenset[str], max_depth: int
) -> dict[str, ast.AST]:
    """Run taint to fixpoint (cycle-safe) and return one leak site per helper."""
    _ast_depth(tree, max_depth)
    defs = _function_defs(tree)
    aliases = _callable_aliases(tree, defs)
    graph = _call_graph(defs, aliases)
    targets = CallTargets(tree, defs, aliases)
    state = TaintState(
        tracked=tracked,
        leakers=_shadowed_copiers(tree),
        calls=targets,
        inert=_inert_names(tree),
        escaped={f"{name}()" for name, fns in targets.constructors.items() if not fns},
        filled={name: set() for name in defs},
        tainted={name: set() for name in defs},
    )
    leak_site: dict[str, ast.AST] = {}
    module = LocalMarks(None, tree, state)
    helpers = [(name, fn, LocalMarks(name, fn, state)) for name, fns in defs.items() for fn in fns]
    untrusted = _replaceable(tree)
    before: tuple[int, ...] = ()
    while before != state.size():
        before = state.size()
        module.grow()
        module.flow_out()
        state.module |= module.exported()
        for name, fn, marks in helpers:
            marks.grow()
            marks.flow_out()
            state.filled[name] |= marks.filled
            _collect_leakers(name, fn, marks, leak_site, graph)
        # A replaced helper runs code the taint never read: fail closed.
        for marks in (module, *(marks for _, _, marks in helpers)):
            for name, call in marks.replaced_calls(untrusted):
                state.leakers.add(name)
                leak_site.setdefault(name, call)
        # An instance that stored a constructor argument holds it.
        for class_name, fns in targets.constructors.items():
            if any(state.filled[fn.name] & {arg.arg for arg in fn.args.args[:1]} for fn in fns):
                state.escaped.add(f"{class_name}()")
    return leak_site


def reject_uncopied_parameter_returns(
    tree: ast.Module,
    tracked: frozenset[str],
    sitemap_name: str,
    *,
    max_depth: int = _DEFAULT_MAX_DEPTH,
) -> None:
    """Raise when a helper receives the live sitemap list and returns it uncopied.

    Taint flows from call sites into parameters, through known leakers, to fixpoint.
    A ``return``/``yield`` of a tainted name marks a leaker (as do its aliases);
    read-only helpers, copy returns and rebinding to a ``[*name]`` copy stay accepted.

    Raises:
        TypeError: ``tree`` is not a module, ``tracked``/``sitemap_name`` or
            ``max_depth`` has the wrong type (bool included).
        ValueError: ``tracked`` is empty, ``max_depth`` is out of range, or a
            helper returns the tracked object uncopied.
        GuardTooDeepError: the tree nests deeper than ``max_depth``.
    """
    if not isinstance(tree, ast.Module):
        raise TypeError(f"tree must be an ast.Module, got {type(tree).__name__}")
    if not isinstance(sitemap_name, str):
        raise TypeError(f"sitemap_name must be a str, got {type(sitemap_name).__name__}")
    if not sitemap_name:
        raise ValueError("sitemap_name must be non-empty")
    leak_site = _collect_leak_sites(tree, _validate_tracked(tracked), _validate_depth(max_depth))
    if leak_site:
        line = getattr(next(iter(leak_site.values())), "lineno", "?")
        raise ValueError(
            f"{sitemap_name} must not escape through a return, namespace, or "
            f"dynamic lookup (generate_sitemap.py line {line})"
        )


def find_self_returning_helpers(
    source: str, *, max_depth: int = _DEFAULT_MAX_DEPTH
) -> list[dict[str, object]]:
    """Report helpers that return a call-site argument unchanged (#6212 shell).

    Checked values are the names handed to any call in ``source``. Unparseable
    source fails closed with a single ``PARSE_FAIL`` finding instead of raising.

    Raises:
        TypeError: ``source`` is not a str, or ``max_depth`` is not an int
            (bool included).
        ValueError: ``max_depth`` is non-finite or out of range.
        GuardTooDeepError: the source nests deeper than ``max_depth``.
    """
    if not isinstance(source, str):
        raise TypeError(f"source must be a str, got {type(source).__name__}")
    depth = _validate_depth(max_depth)
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [{"code": "PARSE_FAIL", "severity": "HIGH", "helper": None, "line": None}]
    except RecursionError as exc:
        raise GuardTooDeepError(f"source nests deeper than max_depth={depth}") from exc
    _ast_depth(tree, depth)
    checked = frozenset(
        arg.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for arg in (*node.args, *(kw.value for kw in node.keywords))
        if isinstance(arg, ast.Name)
    )
    if not checked:
        return []
    leak_site = _collect_leak_sites(tree, checked, depth)
    findings: list[dict[str, object]] = [
        {
            "code": "SELF_RETURNING_HELPER",
            "severity": "HIGH",
            "helper": name,
            "line": getattr(site, "lineno", None),
        }
        for name, site in leak_site.items()
    ]
    findings.sort(key=lambda f: (f["line"] is None, f["line"]))
    return findings
