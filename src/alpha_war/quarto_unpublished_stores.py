"""Store and default-argument scans for the Alpha War unpublished guard (#6212).

Finds the places that keep the live list reachable without rebinding a name: a
method call, item or attribute store, class body, or parameter default.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterator
from typing import Final

_FUNCTIONS: Final = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _root_name(expr: ast.expr) -> str | None:
    """Return the name at the base of ``a.b[0].c()``-style chains, if any."""
    while isinstance(expr, (ast.Attribute, ast.Subscript, ast.Call)):
        expr = expr.func if isinstance(expr, ast.Call) else expr.value
    return expr.id if isinstance(expr, ast.Name) else None


def _class_values(node: ast.ClassDef) -> Iterator[ast.expr]:
    """Yield the values a class body binds, excluding method bodies."""
    stack: list[ast.AST] = list(node.body)
    while stack:
        child = stack.pop()
        if isinstance(child, _FUNCTIONS):
            continue
        value = getattr(child, "value", None)
        if isinstance(value, ast.expr):
            yield value
        stack.extend(ast.iter_child_nodes(child))


def _stores(node: ast.AST) -> Iterator[tuple[ast.expr | str, ast.expr]]:
    """Yield ``(receiver, stored value)`` pairs written by one node."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        for arg in (*node.args, *(keyword.value for keyword in node.keywords)):
            yield node.func.value, arg
    elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and node.value:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            if isinstance(target, (ast.Subscript, ast.Attribute)) or isinstance(
                node, ast.AugAssign
            ):
                yield target, node.value
    elif isinstance(node, ast.ClassDef):
        for value in _class_values(node):
            yield node.name, value


def _stored_holders(
    scope: ast.AST, exposes: Callable[[ast.expr, set[str]], bool], seed: set[str]
) -> set[str]:
    """Return ``seed`` plus every name in ``scope`` that stores a live object.

    ``exposes(value, holders)`` answers whether ``value`` can carry one. Runs to
    fixpoint so ``b.append(x); c.append(b)`` marks both.
    """
    holders = set(seed)
    pairs = [pair for node in ast.walk(scope) for pair in _stores(node)]
    changed = True
    while changed:
        changed = False
        for receiver, value in pairs:
            name = receiver if isinstance(receiver, str) else _root_name(receiver)
            if name is not None and name not in holders and exposes(value, holders):
                holders.add(name)
                changed = True
    return holders


def _defaults(args: ast.arguments) -> Iterator[tuple[str, ast.expr]]:
    """Yield ``(parameter, default)`` for every parameter that has a default."""
    positional = [*args.posonlyargs, *args.args]
    for arg, default in zip(reversed(positional), reversed(args.defaults), strict=False):
        yield arg.arg, default
    for arg, kw_default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        if kw_default is not None:
            yield arg.arg, kw_default
