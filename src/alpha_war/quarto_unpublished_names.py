"""Name-binding scans for the Alpha War unpublished guard (#6212).

Answers two questions for ``quarto_unpublished_flow``: which names an AST node
binds, and which copier builtins the guarded source may have redirected.
"""

from __future__ import annotations

import ast
from typing import Final

_COPIERS: Final = frozenset({"list", "sorted", "tuple", "set"})


def _bound_names(node: ast.AST) -> set[str]:
    """Return every name ``node`` carries other than by loading it.

    Reading all string fields covers each binding form without listing them, plus
    names reached as an attribute, keyword or string key.
    """
    if isinstance(getattr(node, "ctx", None), ast.Load):
        return set()
    return {v.split(".")[0] for _, v in ast.iter_fields(node) if isinstance(v, str)}


def _rebound_names(node: ast.AST) -> set[str]:
    """Return the local names ``node`` binds.

    A keyword argument, attribute or string constant carries a name without
    binding it, so ``f(x=1)`` and ``o.x`` leave a local ``x`` alone.
    """
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return set(node.names)
    if isinstance(node, ast.alias):
        return {(node.asname or node.name).split(".")[0]}
    if isinstance(node, (ast.keyword, ast.Attribute, ast.Constant, ast.ImportFrom)):
        return set()
    return _bound_names(node)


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
        elif isinstance(target, ast.Name) and isinstance(value, ast.Attribute):
            links.append((target.id, value.attr))
        elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)):
            pairs.extend(zip(target.elts, value.elts, strict=False))
    return links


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


_KEEPING_DECORATORS: Final = frozenset({"classmethod", "staticmethod"})


def _replaceable(tree: ast.AST) -> set[int]:
    """Return ids of functions whose name may come to run other code.

    That is a decorator other than the unshadowed ``classmethod``/``staticmethod``
    builtins, or an assignment to the function's name (``scan = wrap(scan)``).
    """
    nodes = list(ast.walk(tree))
    trusted = _KEEPING_DECORATORS - {name for node in nodes for name in _rebound_names(node)}
    assigned = {
        node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    return {
        id(node)
        for node in nodes
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and (
            node.name in assigned
            or any(
                not (isinstance(item, ast.Name) and item.id in trusted)
                for item in node.decorator_list
            )
        )
    }
