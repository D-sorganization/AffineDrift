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
    return defs


def _callable_aliases(
    tree: ast.AST, defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]
) -> dict[str, set[str]]:
    """Map simple ``alias = func`` assignments to the function names they target."""
    aliases: dict[str, set[str]] = {}
    changed = True
    links: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        targets: list[str] = []
        source_name: str | None = None
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            source_name = node.value.id
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, ast.Name)
        ):
            targets, source_name = [node.target.id], node.value.id
        if source_name is not None:
            links.extend((target, source_name) for target in targets)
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
        graph[name] = callees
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


def _is_new_object(
    value: ast.expr | None, leakers: Collection[str], source: str | None = None
) -> bool:
    """Return True only when ``value`` is provably not an existing object.

    This is an allowlist: a literal, a list of literals and starred names, or a
    trusted copier over at most one bare name. When ``source`` is given, that is
    the only name which may be copied, since any other may be a container that
    was filled with the live list.
    """

    def _is_source(part: ast.expr) -> bool:
        """True when ``part`` is a bare name that may be copied."""
        return isinstance(part, ast.Name) and source in (None, part.id)

    if isinstance(value, ast.Call):
        return (
            isinstance(value.func, ast.Name)
            and value.func.id in _COPIERS.difference(leakers)
            and not value.keywords
            and len(value.args) <= 1
            and all(_is_source(arg) for arg in value.args)
        )
    if isinstance(value, ast.List):
        return all(
            isinstance(elt, ast.Constant)
            or (isinstance(elt, ast.Starred) and _is_source(elt.value))
            for elt in value.elts
        )
    return isinstance(value, ast.Constant)


def _live_object_exposed(
    fn: ast.FunctionDef | ast.AsyncFunctionDef, live: Collection[str], leakers: Collection[str]
) -> bool:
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
                if all(_is_new_object(part, leakers, target.id) for part in rest):
                    rhs = first
            elif _is_new_object(rhs, leakers, target.id):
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
    leakers: Collection[str],
    live: Collection[str] = frozenset(),
) -> bool:
    """True unless every binding of ``name`` after ``cleared_at`` is a new object.

    A walrus counts wherever it is written: a generator can run it later.
    """
    nodes = list(ast.walk(fn))
    fresh: set[int] = set()
    for node in nodes:
        if isinstance(node, ast.Assign) and _is_new_object(node.value, leakers, name):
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
        elif isinstance(node, ast.AnnAssign) and _is_new_object(node.value, leakers, name):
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


def _effective_taint(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    node: ast.AST,
    base_tainted: Collection[str],
    tracked: frozenset[str],
    leakers: Collection[str],
) -> set[str]:
    """Taint at ``node`` after honouring rebindings that precede it in ``fn``.

    Any earlier binding may add taint; only an unconditional rebind to a new object
    in the function's own body clears it, and only when nothing can put an older
    object back: no later unproven binding, and no ``nonlocal``/``global`` sharing.
    """
    effective = set(base_tainted)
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
        leaks = _leaks(value, tracked, effective, leakers)
        live = frozenset(effective) | tracked
        unexposed = assign in fn.body and not _live_object_exposed(fn, live, leakers)
        position = (assign.lineno, assign.col_offset)
        targets = assign.targets if isinstance(assign, ast.Assign) else [assign.target]
        for target in targets:
            if isinstance(target, ast.Name):
                if leaks:
                    effective.add(target.id)
                elif (
                    unexposed
                    and target.id not in shared
                    and _is_new_object(value, leakers, target.id)
                ):
                    if not _may_be_restored(fn, target.id, position, leakers, live):
                        effective.discard(target.id)
    return effective


def _returns_leaking_call(
    value: ast.expr | None,
    name: str,
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    graph: dict[str, set[str]],
) -> bool:
    """Return True for a return that cycles a tainted argument through known helpers."""
    if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)):
        return False
    callee = value.func.id
    if callee not in graph or not (callee == name or _reaches(graph, callee, name)):
        return False
    owner_taint = _effective_taint(fn, value, tainted[name], tracked, frozenset())
    return any(_leaks(arg, tracked, owner_taint, frozenset()) for arg in value.args)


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


def _taint_callee(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    call: ast.Call,
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    owner_taint: Collection[str],
    leakers: Collection[str],
) -> bool:
    """Bind leaking call-site arguments to the parameters of one callee definition."""
    changed = False
    signature = _positional_parameters(fn)
    for arg, param in zip(call.args, signature, strict=False):
        if _leaks(arg, tracked, owner_taint, leakers) and param not in tainted[fn.name]:
            tainted[fn.name].add(param)
            changed = True
    bound = set(signature) | {a.arg for a in fn.args.kwonlyargs}
    for keyword in call.keywords:
        name = keyword.arg
        if name is None or name not in bound:
            continue
        if _leaks(keyword.value, tracked, owner_taint, leakers) and name not in tainted[fn.name]:
            tainted[fn.name].add(name)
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
        for node in ast.walk(scope):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
                continue
            if any(isinstance(arg, ast.Starred) for arg in node.args):
                continue
            callee_names = {node.func.id} | aliases.get(node.func.id, set())
            for callee in callee_names:
                for fn in defs.get(callee, ()):
                    changed |= _taint_callee(fn, node, tainted, tracked, owner_taint, leakers)
    return changed


def _element_holds_live(expr: ast.expr, live: Collection[str]) -> bool:
    """True when ``expr`` as a container element keeps a live object reachable.

    A starred live name spreads its elements, so it does not hold the live
    object itself; a bare live name as an element does.
    """
    if isinstance(expr, ast.Starred):
        return isinstance(expr.value, (ast.List, ast.Tuple, ast.Set)) and any(
            _element_holds_live(elt, live) for elt in expr.value.elts
        )
    if isinstance(expr, ast.Name):
        return expr.id in live
    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
        return any(_element_holds_live(elt, live) for elt in expr.elts)
    if isinstance(expr, ast.Dict):
        parts = [key for key in expr.keys if key is not None] + list(expr.values)
        return any(_element_holds_live(part, live) for part in parts)
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in _COPIERS:
        # A shallow copy of the live object itself is safe; copying a
        # container that holds it still contains it.
        return any(
            not (isinstance(arg, ast.Name) and arg.id in live) and _element_holds_live(arg, live)
            for arg in expr.args
        )
    if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
        targets = {
            n.id for gen in expr.generators for n in ast.walk(gen.target) if isinstance(n, ast.Name)
        }
        iterated = any(
            isinstance(gen.iter, (ast.List, ast.Tuple, ast.Set, ast.Dict))
            and _element_holds_live(gen.iter, live)
            for gen in expr.generators
        )
        return iterated or _element_holds_live(expr.elt, frozenset(live) - targets)
    if isinstance(expr, ast.DictComp):
        targets = {
            n.id for gen in expr.generators for n in ast.walk(gen.target) if isinstance(n, ast.Name)
        }
        return _element_holds_live(expr.key, frozenset(live) - targets) or _element_holds_live(
            expr.value, frozenset(live) - targets
        )
    return False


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
                effective = _effective_taint(fn, node, tainted[name], tracked, leakers)
                live = frozenset(effective) | tracked
                container_return = isinstance(
                    value,
                    (
                        ast.List,
                        ast.Tuple,
                        ast.Set,
                        ast.Dict,
                        ast.ListComp,
                        ast.SetComp,
                        ast.DictComp,
                        ast.GeneratorExp,
                    ),
                ) or (
                    isinstance(value, ast.Call)
                    and isinstance(value.func, ast.Name)
                    and value.func.id in _COPIERS.difference(leakers)
                )
                leaks = (
                    _leaks(value, tracked, effective, leakers)
                    or _returns_leaking_call(value, name, fn, tainted, tracked, graph)
                    or (container_return and _element_holds_live(value, live))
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
    graph = _call_graph(defs)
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
    read-only helpers, copy returns and rebinding to a copy stay accepted.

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
