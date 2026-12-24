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

__all__ = ["GuardTooDeepError", "find_self_returning_helpers", "reject_uncopied_parameter_returns"]

_DEFAULT_MAX_DEPTH: Final = 200
_MAX_DEPTH_LIMIT: Final = 10_000
_COPIERS: Final = frozenset({"list", "sorted", "tuple", "set"})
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


def _function_defs(tree: ast.AST) -> dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Group top-level and nested function definitions by name."""
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.setdefault(node.name, []).append(node)
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Lambda):
            if not (node.value.args.posonlyargs or node.value.args.args):
                continue  # nothing can be bound; the oracle answers these directly
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defs.setdefault(target.id, []).append(_lambda_def(target.id, node.value))
    return defs


def _lambda_def(name: str, value: ast.Lambda) -> ast.FunctionDef:
    """Return ``name = lambda ...`` as an equivalent one-return function."""
    returned = ast.copy_location(ast.Return(value=value.body), value.body)
    fn = ast.FunctionDef(
        name=name, args=value.args, body=[returned], decorator_list=[], type_params=[]
    )
    ast.copy_location(fn, value)
    return fn


def _name_links(node: ast.AST) -> list[tuple[str, str]]:
    """Return ``(alias, source)`` pairs bound by one assignment-like node."""
    if isinstance(node, ast.Assign):
        pairs = [(target, node.value) for target in node.targets]
    elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
        pairs = [(node.target, node.value)]
    else:
        return []
    links: list[tuple[str, str]] = []
    while pairs:
        target, value = pairs.pop()
        if isinstance(target, ast.Name) and isinstance(value, ast.Name):
            links.append((target.id, value.id))
        elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)):
            pairs.extend(zip(target.elts, value.elts, strict=False))
    return links


def _callable_aliases(
    tree: ast.AST, defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]
) -> dict[str, set[str]]:
    """Map simple ``alias = func`` bindings to the function names they target."""
    aliases: dict[str, set[str]] = {}
    changed = True
    links = [link for node in ast.walk(tree) for link in _name_links(node)]
    while changed:
        changed = False
        for alias, source in links:
            resolved = {source} if source in defs else aliases.get(source, set())
            if resolved and not resolved <= aliases.get(alias, set()):
                aliases.setdefault(alias, set()).update(resolved)
                changed = True
    return aliases


def _call_graph(
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]],
    aliases: dict[str, set[str]],
) -> dict[str, set[str]]:
    """Return name-to-callee edges for every defined helper."""
    graph: dict[str, set[str]] = {}
    for name, fns in defs.items():
        callees: set[str] = set()
        for fn in fns:
            callees.update(
                node.func.id
                for node in ast.walk(fn)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            )
        graph[name] = callees.union(*(aliases.get(callee, set()) for callee in callees))
    return graph


def _reaches(graph: dict[str, set[str]], start: str, target: str) -> bool:
    """Return True when ``target`` is reachable from ``start`` (cycle-safe)."""
    seen: set[str] = set()
    stack = list(graph.get(start, ()))
    while stack:
        current = stack.pop()
        if current == target:
            return True
        if current not in seen:
            seen.add(current)
            stack.extend(graph.get(current, ()))
    return False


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


def _bound_names(node: ast.AST) -> set[str]:
    """Return every name ``node`` carries other than by loading it.

    Reading all string fields covers each binding form without listing them, plus
    names reached as an attribute, keyword or string key.
    """
    if isinstance(getattr(node, "ctx", None), ast.Load):
        return set()
    return {v.split(".")[0] for _, v in ast.iter_fields(node) if isinstance(v, str)}


_DYNAMIC_NAMESPACE_NAMES = frozenset(
    {
        "globals",
        "locals",
        "vars",
        "exec",
        "eval",
        "setattr",
        "__import__",
        "builtins",
        "__builtins__",
        "getattr",
        "importlib",
        "import_module",
        "attrgetter",
        "methodcaller",
        "get_referrers",
        "_getframe",
        "f_builtins",
        "pydoc",
    }
)
_DYNAMIC_NAMESPACE_ATTRS = frozenset(
    {
        "__dict__",
        "__builtins__",
        "modules",
        "__setattr__",
        "_getframe",
        "currentframe",
        "import_module",
        "attrgetter",
        "methodcaller",
        "get_referrers",
    }
)
_DYNAMIC_NAMESPACE_IMPORTS = frozenset({"gc", "operator", "inspect", "importlib", "pydoc"})


def _dynamic_namespace_shadow(nodes: list[ast.AST]) -> bool:
    """True when any dynamic-namespace access may rebind a copier.

    Enumerating rebinding syntax cannot close this class (aliases, ``update``,
    ``__setitem__``, ``sys.modules`` dicts and ``exec`` all reach the same
    namespace), so fail closed on any reference to a namespace primitive.
    """
    for node in nodes:
        if isinstance(node, ast.Name) and node.id in _DYNAMIC_NAMESPACE_NAMES:
            return True
        if isinstance(node, ast.Attribute) and (
            node.attr.startswith("_")
            or "globals" in node.attr
            or "frame" in node.attr
            or "builtins" in node.attr
            or node.attr in _DYNAMIC_NAMESPACE_ATTRS
        ):
            return True
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.ctx, ast.Store)
            and not isinstance(node.value, ast.Name)
        ):
            # ``obj[k] = ...`` where ``obj`` is reached through an attribute
            # or a call (``f().f_builtins[k]``, ``locate(...)[k]``) may write
            # into a namespace dict rather than a local container.
            return True
        if isinstance(node, ast.alias) and node.name.split(".")[0] in (
            _DYNAMIC_NAMESPACE_NAMES | _DYNAMIC_NAMESPACE_IMPORTS
        ):
            return True
    return False


def _shadowed_copiers(tree: ast.AST) -> set[str]:
    """Return copier builtins the source may rebind; their calls may not copy."""
    nodes = list(ast.walk(tree))
    if any(isinstance(node, ast.alias) and node.name == "*" for node in nodes):
        return set(_COPIERS)
    if _dynamic_namespace_shadow(nodes):
        return set(_COPIERS)
    return {name for node in nodes for name in _bound_names(node) if name in _COPIERS}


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
        return _exposes(expr.body, frozenset(live) - params, holders, leakers)
    if isinstance(expr, _COMPREHENSIONS):
        return _comprehension_exposes(expr, live, holders, leakers)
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
        else:
            hit = _leaks(arg, tracked, owner_taint, leakers)
            spread = hit or _spreads(arg, live, holders, leakers)
            holds = spread and not (
                isinstance(arg, ast.Name) and arg.id in direct and arg.id not in holders
            )
            params = signature[index : index + 1] if spread else []
        if holds:
            params += [f"*{param}" for param in params]
        if not tainted[fn.name].issuperset(params):
            tainted[fn.name].update(params)
            changed = True
    bound = set(signature) | {a.arg for a in fn.args.kwonlyargs}
    for keyword in call.keywords:
        name = keyword.arg
        if name is None or name not in bound:
            continue
        value = keyword.value
        hit = _leaks(value, tracked, owner_taint, leakers)
        spread = hit or _spreads(value, live, holders, leakers)
        holds = spread and not (
            isinstance(value, ast.Name) and value.id in direct and value.id not in holders
        )
        marks = {name, f"*{name}"} if holds else {name} if spread else set()
        if not tainted[fn.name].issuperset(marks):
            tainted[fn.name].update(marks)
            changed = True
    return changed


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
    for owner, scope in scopes:
        empty: set[str] = set()
        owner_taint: Collection[str] = empty if owner is None else tainted.get(owner, empty)
        direct = _direct_names(scope, tracked)
        for node in ast.walk(scope):
            if not isinstance(node, ast.Call):
                continue
            # Every name in the callee expression: ``(a := f)(x)``, ``[f][0](x)``.
            holders: set[str] = set()
            if owner is not None and isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # At the call, and at the end in case a loop rebinds after it.
                end = ast.Pass(lineno=(scope.end_lineno or node.lineno) + 1, col_offset=0)
                for point in (node, end):
                    holders |= _effective_taint(scope, point, owner_taint, tracked, leakers)[1]
            names = {n.id for n in ast.walk(node.func) if isinstance(n, ast.Name)}
            for callee in names.union(*(aliases.get(n, set()) for n in names)):
                for fn in defs.get(callee, ()):
                    changed |= _taint_callee(
                        fn, node, tainted, tracked, owner_taint, holders, leakers, direct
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
) -> bool:
    """Mark functions returning a live tracked object uncopied; return True when new ones."""
    changed = False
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
        changed |= _collect_leakers(defs, tainted, tracked, leakers, leak_site, aliases, graph)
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
