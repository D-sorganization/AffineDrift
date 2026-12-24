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
    _COPIERS,
    _bound_names,
    _shadowed_copiers,
)
from src.alpha_war.quarto_unpublished_stores import _defaults, _stored_holders

__all__ = ["GuardTooDeepError", "find_self_returning_helpers", "reject_uncopied_parameter_returns"]

_DEFAULT_MAX_DEPTH: Final = 200
_MAX_DEPTH_LIMIT: Final = 10_000
# Builtins whose result still hands out whatever their argument contains.
_PASSTHROUGH: Final = _COPIERS | {"iter", "next", "reversed"}
_DISPLAYS: Final = (ast.List, ast.Tuple, ast.Set)
_COMPREHENSIONS: Final = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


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
    allowed: set[int] = set()
    for node in ast.walk(fn):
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
        for node in ast.walk(fn)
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


def _spreads(
    expr: ast.expr, live: Collection[str], holders: Collection[str], leakers: Collection[str]
) -> bool:
    """True when copying or iterating ``expr`` can hand out a live object.

    A shallow copy of the live list itself is safe; a copy of a container that
    holds it (``holders``) still contains it.
    """
    if isinstance(expr, ast.Name):
        return expr.id in holders
    parts: list[ast.expr] = []
    if isinstance(expr, ast.BoolOp):
        parts = expr.values
    elif isinstance(expr, ast.IfExp):
        parts = [expr.body, expr.orelse]
    elif isinstance(expr, ast.NamedExpr):
        parts = [expr.value]
    if parts:
        return any(_spreads(part, live, holders, leakers) for part in parts)
    return _exposes(expr, live, holders, leakers)


def _comprehension_exposes(
    expr: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
    live: Collection[str],
    holders: Collection[str],
    leakers: Collection[str],
) -> bool:
    """True when a comprehension's produced elements can include a live object."""
    targets = {
        n.id for gen in expr.generators for n in ast.walk(gen.target) if isinstance(n, ast.Name)
    }
    yields_live = any(_spreads(gen.iter, live, holders, leakers) for gen in expr.generators)
    inner = frozenset(live) | targets if yields_live else frozenset(live) - targets
    outer = frozenset(holders) - targets
    produced = [expr.key, expr.value] if isinstance(expr, ast.DictComp) else [expr.elt]
    return any(_exposes(part, inner, outer, leakers) for part in produced)


def _exposes(
    expr: ast.expr, live: Collection[str], holders: Collection[str], leakers: Collection[str]
) -> bool:
    """True when ``expr`` can evaluate to a live object or a container of one."""

    def _any(parts: list[ast.expr]) -> bool:
        """True when any of ``parts`` exposes a live object."""
        return any(_exposes(part, live, holders, leakers) for part in parts)

    if isinstance(expr, ast.Name):
        return expr.id in live or expr.id in holders
    if isinstance(expr, (ast.Starred, ast.Subscript)):
        return _spreads(expr.value, live, holders, leakers)
    if isinstance(expr, ast.Dict):
        unpacked = [v for k, v in zip(expr.keys, expr.values, strict=True) if k is None]
        paired = [v for k, v in zip(expr.keys, expr.values, strict=True) if k is not None]
        return _any([k for k in expr.keys if k is not None] + paired) or any(
            _spreads(value, live, holders, leakers) for value in unpacked
        )
    if isinstance(expr, ast.Lambda):
        params = {a.arg for a in ast.walk(expr.args) if isinstance(a, ast.arg)}
        return _exposes(expr.body, frozenset(live) - params, holders, leakers) or any(
            _exposes(default, live, holders, leakers) for _, default in _defaults(expr.args)
        )
    if isinstance(expr, _COMPREHENSIONS):
        return _comprehension_exposes(expr, live, holders, leakers)
    if isinstance(expr, ast.Attribute):
        return _spreads(expr.value, live, holders, leakers)
    if isinstance(expr, ast.Call):
        return _call_exposes(expr, live, holders, leakers)
    return _any(_value_parts(expr))


def _value_parts(expr: ast.expr) -> list[ast.expr]:
    """Return the sub-expressions ``expr`` can evaluate to or directly contain."""
    if isinstance(expr, _DISPLAYS):
        return expr.elts
    if isinstance(expr, ast.BoolOp):
        return expr.values
    if isinstance(expr, ast.IfExp):
        return [expr.body, expr.orelse]
    if isinstance(expr, (ast.NamedExpr, ast.Await)):
        return [expr.value]
    return []


def _call_exposes(
    call: ast.Call, live: Collection[str], holders: Collection[str], leakers: Collection[str]
) -> bool:
    """True when a call's result can be a live object or a container of one."""
    if isinstance(call.func, ast.Attribute):
        return _spreads(call.func.value, live, holders, leakers)
    if not isinstance(call.func, ast.Name):
        return False
    return call.func.id in leakers or (
        call.func.id in _PASSTHROUGH
        and any(_spreads(arg, live, holders, leakers) for arg in call.args)
    )


def _effective_taint(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    node: ast.AST,
    base_tainted: Collection[str],
    tracked: frozenset[str],
    leakers: Collection[str],
) -> tuple[set[str], set[str]]:
    """Taint and holder names at ``node`` after honouring rebindings that precede it in ``fn``.

    Any earlier binding may add taint; only an unconditional rebind to a new object
    in the function's own body clears it, and only when nothing can put an older
    object back: no later unproven binding, and no ``nonlocal``/``global`` sharing.
    """
    effective = set(base_tainted)
    # ``*name`` marks a parameter that receives a container of the live list.
    holders = {name[1:] for name in effective if name.startswith("*")}
    node_pos = (getattr(node, "lineno", 0), getattr(node, "col_offset", 0))
    assigns = [
        child
        for child in ast.walk(fn)
        if isinstance(child, (ast.Assign, ast.AnnAssign))
        and (child.lineno, child.col_offset) < node_pos
    ]
    scoping = (ast.Nonlocal, ast.Global)
    shared = {n for node_ in ast.walk(fn) if isinstance(node_, scoping) for n in node_.names}
    for assign in sorted(assigns, key=lambda a: (a.lineno, a.col_offset)):
        value = assign.value
        if value is None:  # a bare annotation binds nothing
            continue
        live = frozenset(effective) | tracked
        leaks = _exposes(value, live, holders, leakers)
        holds = _spreads(value, live, holders, leakers)
        unexposed = assign in fn.body and not _live_object_exposed(fn, live)
        position = (assign.lineno, assign.col_offset)
        targets = assign.targets if isinstance(assign, ast.Assign) else [assign.target]
        for target in targets:
            if isinstance(target, ast.Name):
                if leaks:
                    effective.add(target.id)
                    if holds:
                        holders.add(target.id)
                elif unexposed and target.id not in shared and _is_new_object(value, target.id):
                    if not _may_be_restored(fn, target.id, position, live):
                        effective.discard(target.id)
                        holders.discard(target.id)
    return effective, holders


def _returns_leaking_call(
    value: ast.expr | None,
    name: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    graph: dict[str, set[str]],
    aliases: dict[str, set[str]],
) -> bool:
    """Return True for a return that cycles a tainted argument through known helpers."""
    if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)):
        return False
    callees = {value.func.id} | aliases.get(value.func.id, set())
    if not any(c in graph and (c == name or _reaches(graph, c, name)) for c in callees):
        return False
    owner_taint, _ = _effective_taint(fn, value, tainted[name], tracked, frozenset())
    args = [*value.args, *(keyword.value for keyword in value.keywords)]
    return any(_leaks(arg, tracked, owner_taint, frozenset()) for arg in args)


def _positional_parameters(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Return the parameters a positional call site can bind, in order."""
    return [arg.arg for arg in fn.args.posonlyargs + fn.args.args]


def _leaks(
    expr: ast.expr, tracked: frozenset[str], tainted: Collection[str], leakers: Collection[str]
) -> bool:
    """True when ``expr`` is the live list: a tainted name or a known-leaker call."""
    if isinstance(expr, ast.Name):
        return expr.id in tracked or expr.id in tainted
    return (
        isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in leakers
    )


def _direct_names(scope: ast.AST, tracked: frozenset[str]) -> frozenset[str]:
    """Return the names that can only be the live list itself inside ``scope``.

    That is a tracked name or a parameter the scope never binds again in any
    form. Any other argument may be a container of the list.
    """
    if not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return tracked
    args = scope.args
    own = [*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg]
    signature = {id(arg) for arg in own if arg is not None}
    rebound = {
        name
        for node in ast.walk(scope)
        if node is not scope and id(node) not in signature
        for name in _bound_names(node)
    }
    # ``*args``/``**kwargs`` are containers from the start.
    return (
        tracked | frozenset(_positional_parameters(scope)) | {a.arg for a in args.kwonlyargs}
    ) - (rebound)


def _taint_callee(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    call: ast.Call,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    owner_taint: Collection[str],
    holders: Collection[str],
    leakers: Collection[str],
    direct: Collection[str],
) -> bool:
    """Bind leaking call-site arguments to the parameters of one callee definition."""
    changed = False
    signature = _positional_parameters(fn)
    live = frozenset(owner_taint) | tracked
    for index, arg in enumerate(call.args):
        if isinstance(arg, ast.Starred):
            # Unpacking hides positions: any later parameter may receive it.
            hit = _spreads(arg.value, live, holders, leakers)
            holds = hit
            params = signature[index:] if hit else []
            if hit and fn.args.vararg:
                params.append(fn.args.vararg.arg)
        else:
            hit = _leaks(arg, tracked, owner_taint, leakers)
            spread = hit or _spreads(arg, live, holders, leakers)
            holds = spread and not (
                isinstance(arg, ast.Name) and arg.id in direct and arg.id not in holders
            )
            params = signature[index : index + 1] if spread else []
            if spread and index >= len(signature) and fn.args.vararg:
                params, holds = [fn.args.vararg.arg], True  # ``*args`` is a container
        if holds:
            params += [f"*{param}" for param in params]
        if not tainted[fn.name].issuperset(params):
            tainted[fn.name].update(params)
            changed = True
    return (
        _taint_keywords(fn, call, tainted, tracked, owner_taint, holders, leakers, direct)
        or changed
    )


def _taint_keywords(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    call: ast.Call,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    owner_taint: Collection[str],
    holders: Collection[str],
    leakers: Collection[str],
    direct: Collection[str],
) -> bool:
    """Bind leaking keyword and ``**mapping`` arguments to one callee definition."""
    changed = False
    live = frozenset(owner_taint) | tracked
    signature = _positional_parameters(fn)
    bound = set(signature) | {a.arg for a in fn.args.kwonlyargs}
    for keyword in call.keywords:
        name, value = keyword.arg, keyword.value
        if name is None:  # ``**mapping`` may bind any parameter
            if _spreads(value, live, holders, leakers) or _exposes(value, live, holders, leakers):
                every = bound | {a.arg for a in (fn.args.vararg, fn.args.kwarg) if a}
                marks = every | {f"*{param}" for param in every}
                changed |= _mark(tainted[fn.name], marks)
            continue
        if name not in bound:
            if fn.args.kwarg and _exposes(value, live, holders, leakers):
                changed |= _mark(tainted[fn.name], {fn.args.kwarg.arg, f"*{fn.args.kwarg.arg}"})
            continue
        hit = _leaks(value, tracked, owner_taint, leakers)
        spread = hit or _spreads(value, live, holders, leakers)
        holds = spread and not (
            isinstance(value, ast.Name) and value.id in direct and value.id not in holders
        )
        marks = {name, f"*{name}"} if holds else {name} if spread else set()
        changed |= _mark(tainted[fn.name], marks)
    return changed


def _mark(tainted: set[str], marks: Collection[str]) -> bool:
    """Add ``marks`` to ``tainted``; return True when any was new."""
    new = not tainted.issuperset(marks)
    tainted.update(marks)
    return new


def _taint_defaults(
    scope: ast.AST,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    live: Collection[str],
    holders: Collection[str],
    leakers: Collection[str],
) -> bool:
    """Taint parameters whose default, evaluated in ``scope``, carries the live list."""
    changed = False
    for fn in ast.walk(scope):
        if fn is scope or not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for name, default in _defaults(fn.args):
            if not _exposes(default, live, holders, leakers):
                continue
            is_list = isinstance(default, ast.Name) and default.id in tracked
            marks = {name} if is_list else {name, f"*{name}"}
            changed |= _mark(tainted[fn.name], marks)
    return changed


def _local_state(
    scope: ast.AST,
    node: ast.AST | None,
    owner_taint: Collection[str],
    tracked: frozenset[str],
    leakers: Collection[str],
    stored: set[str],
) -> tuple[set[str], set[str]]:
    """Return the names that may be live, and holders, at ``node`` within ``scope``."""
    live, holders = set(owner_taint), set(stored)
    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)) and node is not None:
        # At the call, and at the end in case a loop rebinds after it.
        line = (scope.end_lineno or scope.lineno) + 1
        for point in (node, ast.Pass(lineno=line, col_offset=0)):
            effective, held = _effective_taint(scope, point, owner_taint, tracked, leakers)
            live |= effective
            holders |= held

    def _carries(value: ast.expr, known: set[str]) -> bool:
        """True when ``value`` can carry a live object given ``known`` holders."""
        return _exposes(value, live | tracked, known, leakers)

    return live, _stored_holders(scope, _carries, holders)


def _taint_call_sites(
    scopes: list[tuple[str | None, ast.AST]],
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]],
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    leakers: Collection[str],
    aliases: dict[str, set[str]],
) -> bool:
    """Flow tracked arguments into callee parameters; return True when anything changed."""
    changed = False
    module = scopes[0][1]
    # Module-level stores (class bodies, containers) are visible to every scope.
    shared = _local_state(module, None, set(), tracked, leakers, set())[1]
    for owner, scope in scopes:
        empty: set[str] = set()
        owner_taint: Collection[str] = empty if owner is None else tainted.get(owner, empty)
        direct = _direct_names(scope, tracked)
        calls = [node for node in ast.walk(scope) if isinstance(node, ast.Call)]
        state = _local_state(scope, None, owner_taint, tracked, leakers, shared)
        changed |= _taint_defaults(scope, tainted, tracked, state[0] | tracked, state[1], leakers)
        for node in calls:
            local, holders = _local_state(scope, node, owner_taint, tracked, leakers, shared)
            # Every name in the callee expression: ``(a := f)(x)``, ``[f][0](x)``.
            names = {n.id for n in ast.walk(node.func) if isinstance(n, ast.Name)}
            for callee in names.union(*(aliases.get(n, set()) for n in names)):
                for fn in defs.get(callee, ()):
                    changed |= _taint_callee(
                        fn, node, tainted, tracked, local, holders, leakers, direct
                    )
    return changed


def _collect_leakers(
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]],
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    leakers: set[str],
    leak_site: dict[str, ast.AST],
    aliases: dict[str, set[str]],
    graph: dict[str, set[str]],
    module: ast.Module,
) -> bool:
    """Mark functions returning a live tracked object uncopied; return True when new ones."""
    changed = False
    shared = _local_state(module, None, set(), tracked, leakers, set())[1]
    for name, fns in defs.items():
        for fn in fns:
            for node in ast.walk(fn):
                if not isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)):
                    continue
                value = node.value
                if value is None:
                    continue
                effective, holders = _effective_taint(fn, node, tainted[name], tracked, leakers)
                live = frozenset(effective) | tracked
                holders = _local_state(fn, None, live, tracked, leakers, holders | shared)[1]
                leaks = _exposes(value, live, holders, leakers) or _returns_leaking_call(
                    value, name, fn, tainted, tracked, graph, aliases
                )
                if not leaks:
                    continue
                if name not in leak_site:
                    leakers.add(name)
                    leakers.update(a for a, targets in aliases.items() if name in targets)
                    leak_site[name] = node
                    changed = True
    return changed


def _collect_leak_sites(
    tree: ast.Module, tracked: frozenset[str], max_depth: int
) -> dict[str, ast.AST]:
    """Run taint to fixpoint (cycle-safe) and return one leak site per helper."""
    _ast_depth(tree, max_depth)
    defs = _function_defs(tree)
    aliases = _callable_aliases(tree, defs)
    graph = _call_graph(defs, aliases)
    tainted: dict[str, set[str]] = {name: set() for name in defs}
    leakers = _shadowed_copiers(tree)
    leak_site: dict[str, ast.AST] = {}
    scopes: list[tuple[str | None, ast.AST]] = [(None, tree)]
    scopes += [(name, fn) for name, fns in defs.items() for fn in fns]
    changed = True
    while changed:
        changed = _taint_call_sites(scopes, defs, tainted, tracked, leakers, aliases)
        changed |= _collect_leakers(
            defs, tainted, tracked, leakers, leak_site, aliases, graph, tree
        )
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
