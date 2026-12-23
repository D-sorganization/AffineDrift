"""Call-graph return tracking for the Alpha War unpublished render guard (#5370).

Split out of ``src/alpha_war/quarto_unpublished.py`` to keep that module inside
the 750-line budget (issue #6212). The parent's alias checks track bindings only;
a helper called with the live ``SITEMAP_CONTENT_DIRS`` list that ``return``s its
own parameter is invisible to them, so the guard could report an exclusive sitemap
while the script publishes ``research/`` at runtime. This module propagates taint
from call sites into parameters and rejects functions that hand the live list
back uncopied.
"""

from __future__ import annotations

import ast
from collections.abc import Collection


def _function_defs(tree: ast.AST) -> dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Group top-level and nested function definitions by name."""
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.setdefault(node.name, []).append(node)
    return defs


def _positional_parameters(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Return the parameters a positional call site can bind, in order."""
    return [arg.arg for arg in fn.args.posonlyargs + fn.args.args]


def _leaks(
    expr: ast.expr, tracked: frozenset[str], tainted: Collection[str], leakers: Collection[str]
) -> bool:
    """Return True when ``expr`` evaluates to the live tracked list itself.

    A copy call (``list(dirs)``), a spread (``[*dirs]``), or any other new object
    is not a leak; only a tracked/tainted name or a call into a known leaker is.
    """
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
            for fn in defs.get(node.func.id, ()):
                changed |= _taint_callee(fn, node, tainted, tracked, owner_taint, leakers)
    return changed


def _collect_leakers(
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]],
    tainted: dict[str, set[str]],
    tracked: frozenset[str],
    leakers: set[str],
    leak_site: dict[str, ast.AST],
) -> bool:
    """Mark functions returning a live tracked object uncopied; return True when new ones."""
    changed = False
    for name, fns in defs.items():
        for fn in fns:
            for node in ast.walk(fn):
                if not isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)):
                    continue
                value = node.value
                if value is None or not _leaks(value, tracked, tainted[name], leakers):
                    continue
                if name not in leakers:
                    leakers.add(name)
                    leak_site[name] = node
                    changed = True
    return changed


def reject_uncopied_parameter_returns(
    tree: ast.Module, tracked: frozenset[str], sitemap_name: str
) -> None:
    """Raise when a helper receives the live sitemap list and returns it uncopied.

    Taint flows from each call site into the bound parameter of the callee,
    transitively through results of known leaker functions, to fixpoint. A
    ``return``/``yield``/``yield from`` of a tainted name marks that function a
    leaker; parameters that are never handed the tracked object stay invisible,
    so read-only helpers (``return len(dirs)``) and copy returns remain accepted.
    """
    defs = _function_defs(tree)
    tainted: dict[str, set[str]] = {name: set() for name in defs}
    leakers: set[str] = set()
    leak_site: dict[str, ast.AST] = {}
    scopes: list[tuple[str | None, ast.AST]] = [(None, tree)]
    scopes += [(name, fn) for name, fns in defs.items() for fn in fns]
    changed = True
    while changed:
        changed = _taint_call_sites(scopes, defs, tainted, tracked, leakers)
        changed |= _collect_leakers(defs, tainted, tracked, leakers, leak_site)
    if leak_site:
        line = getattr(next(iter(leak_site.values())), "lineno", "?")
        raise ValueError(
            f"{sitemap_name} must not escape through a return, namespace, or "
            f"dynamic lookup (generate_sitemap.py line {line})"
        )
