"""Helper discovery and call-graph edges for the Alpha War unpublished guard."""

from __future__ import annotations

import ast

from src.alpha_war.quarto_unpublished_names import _name_links


def _function_defs(tree: ast.AST) -> dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Group top-level and nested function definitions by name."""
    defs: dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.setdefault(node.name, []).append(node)
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Lambda):
            if not any(isinstance(arg, ast.arg) for arg in ast.walk(node.value.args)):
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
