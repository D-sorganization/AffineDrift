"""Local taint marks for the Alpha War unpublished guard (#6212).

Answers, for one scope, which names may *be* the live list and which may *hold*
it. A name counts as a holder unless it is provably the live list itself, so an
unrecognised binding or an in-place fill keeps the taint instead of clearing it.

Marks are strings: ``name`` may be the live list, ``*name`` may contain it, and
``+name`` says a ``*args``/``**kwargs`` parameter may collect such a container.
Program-wide facts share the holder set: ``.attr`` for a filled attribute,
``Name()`` for a class whose instances keep their arguments, and ``*`` once the
live list has been put inside itself.
"""

from __future__ import annotations

import ast
from collections.abc import Collection, Iterator
from dataclasses import dataclass, field
from typing import Final, TypeGuard

from src.alpha_war.quarto_unpublished_names import _COPIERS, _rebound_names

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
_FUNCTIONS: Final = (ast.FunctionDef, ast.AsyncFunctionDef)
SELF_HELD: Final = "*"
# Builtins whose result still hands out whatever their argument contains.
_PASSTHROUGH: Final = _COPIERS | {"iter", "next", "reversed"}
# Builtins that store no argument in another; ``key=`` callbacks still could.
_NON_STORING: Final = _PASSTHROUGH | {
    "all", "any", "bool", "enumerate", "hash", "id", "isinstance", "len", "max", "min",
    "print", "range", "repr", "str", "sum", "type", "zip",
}  # fmt: skip
# Methods that add the elements of an argument rather than the argument.
_ELEMENT_METHODS: Final = frozenset({"extend", "update"})
_CONTAINER_TYPES: Final = frozenset({"dict", "list", "set"})
_DISPLAYS: Final = (ast.List, ast.Tuple, ast.Set)
_COMPREHENSIONS: Final = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


def _spreads(
    expr: ast.expr, live: Collection[str], holders: Collection[str], leakers: Collection[str]
) -> bool:
    """True when copying or iterating ``expr`` can hand out a live object.

    A shallow copy of the live list itself is safe; a copy of a container that
    holds it (``holders``) still contains it.
    """
    if isinstance(expr, ast.Name):
        return expr.id in holders or (SELF_HELD in holders and expr.id in live)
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
    if isinstance(expr, ast.Attribute):
        # A bound method such as ``d.append`` still reaches the object.
        return f".{expr.attr}" in holders or _exposes(expr.value, live, holders, leakers)
    if isinstance(expr, ast.Lambda):
        if _any(_default_values(expr.args)):
            return True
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
    func = call.func
    if isinstance(func, ast.Attribute) and f"{func.attr}()" not in holders:
        return func.attr in leakers or _spreads(func.value, live, holders, leakers)
    if isinstance(func, ast.Name) and f"{func.id}()" not in holders:
        return func.id in leakers or (
            func.id in _PASSTHROUGH
            and any(_spreads(arg, live, holders, leakers) for arg in call.args)
        )
    # A constructor keeps its arguments; a computed callee cannot be resolved.
    return any(_exposes(arg, live, holders, leakers) for arg in _operands(call))


def _operands(call: ast.Call) -> list[ast.expr]:
    """Return every argument expression of ``call``, starred ones included."""
    return [*call.args, *(keyword.value for keyword in call.keywords)]


def _default_values(args: ast.arguments) -> list[ast.expr]:
    """Return every default expression a signature evaluates."""
    return [*args.defaults, *(value for value in args.kw_defaults if value is not None)]


def _default_pairs(args: ast.arguments) -> list[tuple[str, ast.expr]]:
    """Pair each defaulted parameter with its default expression."""
    named = [arg.arg for arg in args.posonlyargs + args.args]
    pairs = list(zip(named[len(named) - len(args.defaults) :], args.defaults, strict=True))
    kwonly = zip(args.kwonlyargs, args.kw_defaults, strict=True)
    return pairs + [(arg.arg, value) for arg, value in kwonly if value is not None]


def _bound_arguments(
    fn: FunctionNode, call: ast.Call, offset: int
) -> Iterator[tuple[str, ast.expr, str]]:
    """Yield ``(parameter, argument, mode)`` for one call of ``fn``.

    Modes: ``bind`` (the argument itself), ``each`` (one element of a ``*``/``**``
    argument), and for ``*args``/``**kwargs`` parameters ``into`` (collects the
    argument) or ``gather`` (collects its elements). ``offset`` skips an implicit
    ``self``/``cls``. Unpacking hides positions, so every parameter it
    could reach is reported.
    """
    args = fn.args
    signature = [arg.arg for arg in args.posonlyargs + args.args]
    vararg = [args.vararg.arg] if args.vararg else []
    kwarg = [args.kwarg.arg] if args.kwarg else []
    star: int | None = None
    for index, arg in enumerate(call.args, start=offset):
        if isinstance(arg, ast.Starred):
            star = index if star is None else star
            yield from ((name, arg.value, "each") for name in signature[star:])
            yield from ((name, arg.value, "gather") for name in vararg)
            continue
        reachable = signature[index : index + 1] if star is None else signature[star:]
        yield from ((name, arg, "bind") for name in reachable)
        if star is not None or not reachable:
            yield from ((name, arg, "into") for name in vararg)
    named = signature + [arg.arg for arg in args.kwonlyargs]
    for keyword in call.keywords:
        if keyword.arg is None:
            yield from ((name, keyword.value, "each") for name in named)
            yield from ((name, keyword.value, "gather") for name in kwarg)
            continue
        if keyword.arg in named:
            yield keyword.arg, keyword.value, "bind"
        # A positional-only name is still free for ``**kwargs`` to collect.
        if keyword.arg not in named[len(args.posonlyargs) :]:
            yield from ((name, keyword.value, "into") for name in kwarg)


def _may_be_live(
    expr: ast.expr, live: Collection[str], holders: Collection[str], leakers: Collection[str]
) -> bool:
    """True unless ``expr`` is clean or provably a container distinct from the live list."""
    if isinstance(expr, ast.Name):
        return expr.id in live
    if isinstance(expr, (ast.BoolOp, ast.IfExp, ast.NamedExpr)):
        return any(_may_be_live(part, live, holders, leakers) for part in _value_parts(expr))
    if isinstance(expr, (*_DISPLAYS, *_COMPREHENSIONS, ast.Dict)):
        return False
    return _exposes(expr, live, holders, leakers)


def _own_nodes(scope: ast.AST) -> list[ast.AST]:
    """Return the nodes ``scope`` evaluates; module scope stops at function bodies."""
    if not isinstance(scope, ast.Module):
        return list(ast.walk(scope))
    nodes: list[ast.AST] = []
    stack: list[ast.AST] = [scope]
    while stack:
        node = stack.pop()
        nodes.append(node)
        if isinstance(node, _FUNCTIONS):
            stack += [*node.decorator_list, *_default_values(node.args)]
        else:
            stack += ast.iter_child_nodes(node)
    return nodes


def _bindings(node: ast.AST) -> Iterator[tuple[ast.AST, ast.expr, str]]:
    """Yield ``(target, value, mode)`` for every value ``node`` binds or stores.

    Modes: ``bind`` (the value itself), ``each`` (its elements), ``fill`` (added
    in place) and ``opaque`` (any object the value loads).
    """
    if isinstance(node, ast.Assign):
        for target in node.targets:
            yield from _unpacked(target, node.value)
    elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
        yield node.target, node.value, "bind"
    elif isinstance(node, ast.AugAssign):
        yield node.target, node.value, "fill"
    elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
        yield node.target, node.iter, "each"
    elif isinstance(node, ast.withitem) and node.optional_vars is not None:
        yield node.optional_vars, node.context_expr, "opaque"
    elif isinstance(node, ast.Match):
        for case in node.cases:
            yield case.pattern, node.subject, "opaque"


def _inert_names(tree: ast.AST) -> frozenset[str]:
    """Return names no argument is stored in: imports, builtins, functions and classes.

    A name some assignment also binds is not inert. Attributes set on these are
    tracked by attribute name instead.
    """
    nodes = list(ast.walk(tree))
    definitions = (*_FUNCTIONS, ast.ClassDef, ast.alias)
    inert = {n for node in nodes if isinstance(node, definitions) for n in _rebound_names(node)}
    others = (node for node in nodes if not isinstance(node, definitions))
    return frozenset(inert | _NON_STORING) - {n for node in others for n in _rebound_names(node)}


def _unpacked(target: ast.expr, value: ast.expr) -> Iterator[tuple[ast.AST, ast.expr, str]]:
    """Yield the bindings of one assignment target, pairing matching displays."""
    pairs = [(target, value)]
    while pairs:
        target, value = pairs.pop()
        if not isinstance(target, (ast.Tuple, ast.List)):
            yield target, value, "bind"
        elif isinstance(value, (ast.Tuple, ast.List)) and _pairs_up(target, value):
            pairs += zip(target.elts, value.elts, strict=True)
        else:
            yield target, value, "each"


def _pairs_up(target: ast.Tuple | ast.List, value: ast.Tuple | ast.List) -> bool:
    """True when an unpacking assigns element by element."""
    starred = any(isinstance(elt, ast.Starred) for elt in (*target.elts, *value.elts))
    return not starred and len(target.elts) == len(value.elts)


def _roots(expr: ast.AST) -> set[str]:
    """Return the names and ``.attr`` marks through which ``expr`` reaches its object."""
    if isinstance(expr, ast.Name):
        return {expr.id}
    if isinstance(expr, ast.Attribute):
        return {f".{expr.attr}"} | _roots(expr.value)
    if isinstance(expr, (ast.Subscript, ast.Starred)):
        return _roots(expr.value)
    if isinstance(expr, ast.Call):
        return _roots(expr.func).union(*map(_roots, _operands(expr)))
    if isinstance(expr, ast.expr):
        return set().union(*map(_roots, _value_parts(expr)))
    return set()


def _mentions(expr: ast.AST) -> set[str]:
    """Return every name and ``.attr`` mark written anywhere inside ``expr``."""
    nodes = list(ast.walk(expr))
    names = {node.id for node in nodes if isinstance(node, ast.Name)}
    return names | {f".{node.attr}" for node in nodes if isinstance(node, ast.Attribute)}


def _variadic(scope: ast.AST) -> list[ast.arg]:
    """Return the ``*args``/``**kwargs`` parameters of ``scope``."""
    if not isinstance(scope, _FUNCTIONS):
        return []
    return [arg for arg in (scope.args.vararg, scope.args.kwarg) if arg is not None]


def _signature(scope: ast.AST) -> list[ast.arg]:
    """Return every parameter of ``scope``, variadic ones included."""
    if not isinstance(scope, _FUNCTIONS):
        return []
    args = scope.args
    return [*args.posonlyargs, *args.args, *args.kwonlyargs, *_variadic(scope)]


def _direct_names(scope: ast.AST, tracked: frozenset[str]) -> frozenset[str]:
    """Return the names that can only be the live list itself inside ``scope``.

    That is a tracked name, a parameter the scope never binds again in any form,
    or a name only ever bound to one of those. ``*args``/``**kwargs`` are
    containers from the start, and any other name may be one.
    """
    parameters = _signature(scope)
    signature = {id(arg) for arg in parameters}
    direct = tracked | {arg.arg for arg in parameters}
    direct -= {arg.arg for arg in _variadic(scope)}
    nodes = [node for node in _own_nodes(scope) if node is not scope and id(node) not in signature]
    rebound = {name for node in nodes for name in _rebound_names(node)}
    if isinstance(scope, _FUNCTIONS):
        direct -= rebound
    links: dict[int, str] = {
        id(target): value.id
        for node in nodes
        for target, value, mode in _bindings(node)
        if mode == "bind" and isinstance(target, ast.Name) and isinstance(value, ast.Name)
    }
    while True:
        unproven = {
            name
            for node in nodes
            if links.get(id(node)) not in direct
            for name in _rebound_names(node)
        }
        aliases = rebound - unproven - direct
        if not aliases:
            return direct
        direct |= aliases


class CallTargets:
    """Resolves a call expression to the helper definitions it may run."""

    def __init__(
        self, tree: ast.AST, defs: dict[str, list[FunctionNode]], aliases: dict[str, set[str]]
    ) -> None:
        """Index methods and constructors of every class in ``tree``."""
        self.defs = defs
        self.aliases = aliases
        self.methods: set[int] = set()
        self.constructors: dict[str, list[FunctionNode]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                own = [child for child in node.body if isinstance(child, _FUNCTIONS)]
                self.methods.update(map(id, own))
                self.constructors.setdefault(node.name, []).extend(
                    fn for fn in own if fn.name in ("__init__", "__new__")
                )

    def named(self, expr: ast.AST) -> list[FunctionNode]:
        """Return every definition a name or attribute inside ``expr`` may denote."""
        names = {n.id for n in ast.walk(expr) if isinstance(n, ast.Name)}
        names |= {n.attr for n in ast.walk(expr) if isinstance(n, ast.Attribute)}
        names = names.union(*(self.aliases.get(name, ()) for name in names))
        built = [fn for name in names for fn in self.constructors.get(name, ())]
        return built + [fn for name in names for fn in self.defs.get(name, ())]

    def bound(self, call: ast.Call) -> Iterator[tuple[FunctionNode, str, ast.expr, str]]:
        """Yield every parameter ``call`` may bind, with its argument and mode."""
        targets = self.named(call.func) + self.defs.get("__call__", [])
        for fn in targets:
            # ``Box.scan(b, x)`` and ``b.scan(x)`` look alike: bind both ways.
            for offset in (0, 1) if id(fn) in self.methods else (0,):
                for name, value, mode in _bound_arguments(fn, call, offset):
                    yield fn, name, value, mode


@dataclass
class TaintState:
    """Program-wide facts shared by every scope; they only ever grow."""

    tracked: frozenset[str]
    leakers: set[str]
    calls: CallTargets
    inert: frozenset[str]
    escaped: set[str]
    filled: dict[str, set[str]]
    tainted: dict[str, set[str]]
    module: set[str] = field(default_factory=set)

    def size(self) -> tuple[int, ...]:
        """Return the sizes that must stop changing at the fixpoint."""
        per_helper = (*self.filled.values(), *self.tainted.values())
        return (len(self.leakers), len(self.escaped), len(self.module), sum(map(len, per_helper)))


class LocalMarks:
    """Flow-insensitive marks of one scope; ``grow`` extends them to a fixpoint."""

    def __init__(self, name: str | None, scope: ast.AST, state: TaintState) -> None:
        """Collect the bindings and calls of ``scope``, which never change."""
        self.state = state
        self.scope = scope
        self.direct = _direct_names(scope, state.tracked)
        self.nodes = _own_nodes(scope)
        self.bound = {n for node in self.nodes for n in _rebound_names(node)}
        self.shared = {
            n
            for node in self.nodes
            if isinstance(node, (ast.Global, ast.Nonlocal))
            for n in node.names
        }
        self.is_module = name is None
        self.name = name
        self.base: set[str] = set()
        self.live = set(state.tracked)
        self.holders: set[str] = set()
        self.filled: set[str] = set()
        self.edges = [edge for node in self.nodes for edge in _bindings(node)]
        self.calls = [
            (node, list(state.calls.bound(node)))
            for node in self.nodes
            if isinstance(node, ast.Call)
        ]
        self.class_names = {
            n
            for node in self.nodes
            if isinstance(node, ast.ClassDef)
            for child in _own_nodes(ast.Module(body=node.body, type_ignores=[]))
            for n in _rebound_names(child)
        }

    def _size(self) -> tuple[int, ...]:
        """Return the sizes that must stop changing at the fixpoint."""
        groups = (self.live, self.holders, self.filled, self.state.escaped)
        return tuple(map(len, groups))

    def grow(self) -> None:
        """Take in the callers' and module's marks, then propagate until none is added."""
        state = self.state
        self.base = {m for m in state.module if m.lstrip("*") not in self.bound - self.shared}
        if self.name is not None:
            self.base |= state.tainted[self.name]
        self.live |= {mark for mark in self.base if mark[0] not in "*+"}
        self.holders |= {mark[1:] for mark in self.base if mark.startswith("*")}
        before: tuple[int, ...] = ()
        while before != self._size():
            before = self._size()
            self.holders |= self.state.escaped
            for target, value, mode in self.edges:
                self._bind(target, value, mode)
            for call, bound in self.calls:
                self._store_arguments(call)
                for fn, param, value, _ in bound:
                    if param in self.state.filled[fn.name]:
                        self._fill(_roots(value))
            marked = self.live | self.holders
            self.state.escaped |= {f".{name}" for name in marked & self.class_names}
            # A shared name is read by other scopes under the same spelling.
            self.state.escaped |= marked & self.shared

    def exposes(self, expr: ast.expr) -> bool:
        """True when ``expr`` can be or contain a live object."""
        return _exposes(expr, self.live, self.holders, self.state.leakers)

    def spreads(self, expr: ast.expr) -> bool:
        """True when the elements of ``expr`` can be live objects."""
        return _spreads(expr, self.live, self.holders, self.state.leakers)

    def may_be_live(self, expr: ast.expr) -> bool:
        """True when ``expr`` can be the live list rather than a container of it."""
        return _may_be_live(expr, self.live, self.holders, self.state.leakers)

    def _bind(self, target: ast.AST, value: ast.expr, mode: str) -> None:
        """Mark whatever ``target`` names according to what ``value`` hands over."""
        if mode == "opaque":
            marked = self.live | self.holders
            loads = {n.id for n in ast.walk(value) if isinstance(n, ast.Name)}
            is_live = holds = bool(loads & marked)
        elif mode == "bind":
            is_live, holds = self.may_be_live(value), self.spreads(value)
        else:
            is_live = holds = self.spreads(value)
        if not (is_live or holds):
            return
        if isinstance(target, (ast.Attribute, ast.Subscript)):
            sliced = isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Slice)
            if holds or not sliced:  # ``y[:] = d`` only copies the elements of ``d``
                self._fill(_roots(target))
        elif mode == "fill":
            self._fill(_roots(target))
        else:
            names = {n for node in ast.walk(target) for n in _rebound_names(node)}
            self.live |= names if is_live else set()
            self.holders |= names if holds else set()
            for node in ast.walk(target):
                if isinstance(node, (ast.Attribute, ast.Subscript)):
                    self._fill(_roots(node))

    def _fill(self, names: set[str]) -> None:
        """Record that a live object was put inside each of ``names`` in place."""
        names = {n for n in names if n not in self.state.inert}
        changed = True
        while changed:  # every alias of a filled object is the same object
            size = len(names)
            for target, value, mode in self.edges:
                pair = (target, value)
                if mode == "bind" and all(isinstance(part, ast.Name) for part in pair):
                    linked = _roots(target) | _roots(value)
                    names |= linked if linked & names else set()
            changed = len(names) != size
        if names & self.live:
            self.state.escaped.add(SELF_HELD)
        self.filled |= names
        self.holders |= names
        self.state.escaped |= {n for n in names if n.startswith(".")}
        self.state.escaped |= names - self.bound if not self.is_module else set()

    def _store_arguments(self, call: ast.Call) -> None:
        """Fill whatever ``call`` may put a live argument into."""
        func = call.func
        operands = _operands(call)
        by_element = isinstance(func, ast.Attribute) and func.attr in _ELEMENT_METHODS
        hits = [self.spreads(arg) if by_element else self.exposes(arg) for arg in call.args]
        hits += [self.exposes(keyword.value) for keyword in call.keywords]
        if not any(hits):
            return
        if isinstance(func, ast.Name) and (
            func.id in self.state.filled  # a known helper reports what it fills
            or (func.id in _NON_STORING and not call.keywords)
        ):
            return
        if self._fill_receiver(func):
            return
        for index, operand in enumerate(operands):
            if any(hits[:index] + hits[index + 1 :]):
                self._fill(_roots(operand))

    def _fill_receiver(self, func: ast.expr) -> bool:
        """Fill the object ``func`` is a method of; False when it may be a plain function."""
        if isinstance(func, ast.Name):
            for target, value, _ in self.edges:  # ``push = box.append; push(d)``
                if isinstance(target, ast.Name) and target.id == func.id:
                    self._fill(_roots(value))
            return False
        if not isinstance(func, ast.Attribute):
            # A computed callee may be a method of anything it mentions.
            self._fill(_mentions(func))
            return False
        roots = _mentions(func.value) - self.state.inert
        if not roots - _CONTAINER_TYPES:  # ``list.append(box, d)``, ``heapq.heappush(box, d)``
            return False
        self._fill(roots)
        return True

    def exported(self) -> set[str]:
        """Return this scope's marks in the string form callees and callers share."""
        return (self.live - self.state.tracked) | {f"*{name}" for name in self.holders}

    def argument_marks(self, param: str, value: ast.expr, mode: str) -> set[str]:
        """Return the marks ``param`` receives from ``value``.

        A parameter becomes a holder unless its argument is provably the live
        list itself, since only then does ``d = [*d]`` yield a clean copy.
        """
        everything = {param, f"*{param}", f"+{param}"}
        if mode in ("each", "gather"):
            if isinstance(value, ast.Name) and value.id in self._collected():
                return {param} if mode == "each" else {f"*{param}"}
            marks = everything if mode == "each" else {f"*{param}", f"+{param}"}
            return marks if self.spreads(value) else set()
        if not self.exposes(value):
            return set()
        proven = isinstance(value, ast.Name) and value.id in self.direct and not self.spreads(value)
        if mode == "into":
            return {f"*{param}"} if proven else {f"*{param}", f"+{param}"}
        if proven:
            return {param}
        return everything if self.may_be_live(value) else {f"*{param}"}

    def _collected(self) -> set[str]:
        """Return ``*args``/``**kwargs`` whose every live element is the live list itself.

        Forwarding one hands on the live list, not a container of it.
        """
        if self.is_module or SELF_HELD in self.state.escaped:
            return set()
        variadic = {arg.arg for arg in _variadic(self.scope)}
        signature = {id(arg) for arg in _signature(self.scope)}
        unsure = self.filled | {mark[1:] for mark in self.base if mark.startswith("+")}
        for node in self.nodes:
            if node is not self.scope and id(node) not in signature:
                unsure |= _rebound_names(node)
        return (variadic & self.holders) - unsure

    def flow_out(self) -> None:
        """Pass this scope's marks to the helpers it defines, calls or hands over."""
        tainted = self.state.tainted
        targets = self.state.calls
        inner = {id(node.args) for node in self.nodes if self._is_inner_function(node)}
        for fn in (fn for fns in targets.defs.values() for fn in fns if id(fn.args) in inner):
            for param, value in _default_pairs(fn.args):
                tainted[fn.name] |= self.argument_marks(param, value, "bind")
        for call, bound in self.calls:
            for fn, param, value, mode in bound:
                tainted[fn.name] |= self.argument_marks(param, value, mode)
            for fn in self._handed_over(call):
                names = {arg.arg for arg in _signature(fn)}
                tainted[fn.name] |= names
                if any(map(self.spreads, _operands(call))):
                    tainted[fn.name] |= {f"{kind}{name}" for name in names for kind in "*+"}

    def replaced_calls(self, untrusted: Collection[int]) -> Iterator[tuple[str, ast.Call]]:
        """Yield calls handing a live object to a helper that may be replaced."""
        for call, _ in self.calls:
            if any(map(self.exposes, _operands(call))):
                for fn in self.state.calls.named(call.func) + self._handed_over(call):
                    if id(fn) in untrusted:
                        yield fn.name, call

    def _handed_over(self, call: ast.Call) -> list[FunctionNode]:
        """Return helpers passed next to a live argument, as ``map(scan, [d])`` does.

        Whatever calls such a helper may bind any of its parameters.
        """
        operands = _operands(call)
        if not any(map(self.exposes, operands)):
            return []
        plain = [arg for arg in operands if isinstance(arg, (ast.Name, ast.Attribute))]
        return [fn for arg in plain for fn in self.state.calls.named(arg)]

    def _is_inner_function(self, node: ast.AST) -> TypeGuard[FunctionNode | ast.Lambda]:
        """True for a function whose defaults this scope evaluates."""
        return isinstance(node, (*_FUNCTIONS, ast.Lambda)) and node is not self.scope
