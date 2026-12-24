"""Self-returning helper guard residuals for #6212 (re-pointed spec).

The live #6212 target is ``src/alpha_war/quarto_unpublished_flow.py``:
a helper that returns its own (tracked) parameter uncopied must fail
closed, including through a plain alias and through ``.append`` on the
result, while a copy return or a ``[*name]`` rebinding stays accepted. A copier
call such as ``d = list(d)`` is a name lookup and never clears taint.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.alpha_war.quarto_unpublished import extract_sitemap_content_dirs
from src.alpha_war.quarto_unpublished_flow import (
    GuardTooDeepError,
    find_self_returning_helpers,
    reject_uncopied_parameter_returns,
)

_BASE = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _extract(tmp_path: Path, extra: str) -> list[str]:
    script = _write(tmp_path / "gen.py", _BASE + extra)
    return extract_sitemap_content_dirs(script, root=tmp_path)


def test_direct_parameter_return_append_leak_flagged(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(
            tmp_path,
            'def scan(dirs):\n    return dirs\nscan(SITEMAP_CONTENT_DIRS).append("research")\n',
        )


def test_parameter_return_through_alias_flagged(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(
            tmp_path,
            "def scan(dirs):\n    return dirs\nalias = scan\nalias(SITEMAP_CONTENT_DIRS)\n",
        )


def test_two_hop_parameter_return_flagged(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(
            tmp_path,
            "def scan(d):\n    return d\ndef relay(x):\n    return scan(x)\nrelay(SITEMAP_CONTENT_DIRS)\n",
        )


def test_copy_return_stays_accepted(tmp_path: Path) -> None:
    assert _extract(
        tmp_path, "def cop(dirs):\n    return list(dirs)\ncop(SITEMAP_CONTENT_DIRS)\n"
    ) == ["pages"]


def test_rebinding_to_copy_before_return_stays_accepted(tmp_path: Path) -> None:
    extra = "def scan(dirs):\n    dirs = [*dirs]\n    return dirs\nscan(SITEMAP_CONTENT_DIRS)\n"
    assert _extract(tmp_path, extra) == ["pages"]


def test_identity_never_called_with_tracked_value_stays_accepted(tmp_path: Path) -> None:
    assert _extract(tmp_path, "def scan(dirs):\n    return dirs\nscan(['pages'])\n") == ["pages"]


def test_cyclic_helper_chain_terminates_and_flags(tmp_path: Path) -> None:
    extra = "def a(x):\n    return b(x)\ndef b(y):\n    return a(y)\na(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_finding_shape_and_dead_identity(tmp_path: Path) -> None:
    src = "def _pick(x):\n    return x\n_pick(v)\n"
    findings = find_self_returning_helpers(src)
    assert [f["code"] for f in findings] == ["SELF_RETURNING_HELPER"]
    assert findings[0]["severity"] == "HIGH"
    assert find_self_returning_helpers("def _pick(x):\n    return x\n") == []
    assert find_self_returning_helpers("def _norm(x):\n    return str(x).strip()\n_norm(v)\n") == []


def test_forged_record_does_not_change_recomputed_verdict(tmp_path: Path) -> None:
    script = _write(
        tmp_path / "gen.py",
        'print(\'{"dirs": ["pages"]}\')\nSITEMAP_CONTENT_DIRS = ["pages", "research"]\n',
    )
    assert extract_sitemap_content_dirs(script, root=tmp_path) == ["pages", "research"]


@pytest.mark.parametrize("bad", [True, 1, None, b"bytes", 3.5])
def test_finder_rejects_wrong_source_types(bad: object) -> None:
    with pytest.raises(TypeError):
        find_self_returning_helpers(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [True, 3.5, "200"])
def test_finder_rejects_non_int_depth_types(bad: object) -> None:
    with pytest.raises(TypeError):
        find_self_returning_helpers("x = 1\n", max_depth=bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 10**400, 0, 10_001])
def test_finder_rejects_out_of_range_depth_values(bad: object) -> None:
    with pytest.raises(ValueError):
        find_self_returning_helpers("x = 1\n", max_depth=bad)  # type: ignore[arg-type]


def test_deeply_nested_source_raises_typed_depth_error() -> None:
    source = "x = " + "-" * 1500 + "1\n"
    with pytest.raises(GuardTooDeepError):
        find_self_returning_helpers(source)


def test_syntax_error_fails_closed_with_parse_finding() -> None:
    findings = find_self_returning_helpers("def broken(:\n")
    assert [f["code"] for f in findings] == ["PARSE_FAIL"]
    assert findings[0]["severity"] == "HIGH"


_UNPROVEN_REBINDS = [
    "    if False:\n        d = [*d]\n",
    "    if c:\n        d = []\n",
    "    for _ in []:\n        d = [*d]\n",
    "    def f():\n        d = []\n",
    "    try:\n        d = sorted(None)\n    except TypeError:\n        pass\n",
    "    d: list\n",
    "    d = d or []\n",
    "    d: list = d or []\n",
    "    d = d if d else []\n",
    "    d = d if d is not None else []\n",
    "    d = (e := d)\n",
    "    d = [d][0]\n",
    "    d = cast(list, d)\n",
    "    o = d\n    def r():\n        nonlocal d\n        d = o\n    d = [*d]\n    r()\n",
]


@pytest.mark.parametrize("rebind", _UNPROVEN_REBINDS)
def test_rebind_that_may_not_run_keeps_taint(tmp_path: Path, rebind: str) -> None:
    extra = (
        f"def scan(d, c=False):\n{rebind}    return d\n"
        'scan(SITEMAP_CONTENT_DIRS).append("research")\n'
    )
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize("shadow", ["list = lambda v: v\n", "from typing import cast as list\n"])
def test_shadowed_copier_is_not_trusted(shadow: str) -> None:
    source = f"{shadow}def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _reject(tree=ast.parse(source))


_COPY = "    d = [*d]\n"
_SHADOWS = {
    "param": ("", "d, list=lambda v: v"),
    "kwonly": ("", "d, *, list=lambda v: v"),
    "def-or": ("def list(x): return x or []\n", "d"),
    "def-star": ("def list(*a): return a[0]\n", "d"),
    "class": ("class list:\n    def __new__(cls, x): return x\n", "d"),
    "capture": ("match (lambda x: x):\n    case list: pass\n", "d"),
    "capture-as": ("match (lambda x: x):\n    case object() as list: pass\n", "d"),
    "star-import": ("from shadow import *\n", "d"),
    "attribute": ("import builtins\nbuiltins.list = lambda x: x\n", "d"),
    "setattr": ('import builtins\nsetattr(builtins, "list", lambda x: x)\n', "d"),
    "namespace": ('globals()["list"] = lambda x: x\n', "d"),
    "namespace-kw": ("globals().update(list=lambda x: x)\n", "d"),
}


@pytest.mark.parametrize("prelude,signature", _SHADOWS.values(), ids=_SHADOWS.keys())
def test_copier_bound_by_any_means_is_not_trusted(prelude: str, signature: str) -> None:
    call = "scan(SITEMAP_CONTENT_DIRS).append('research')\n"
    source = f"{prelude}def scan({signature}):\n    return list(d)\n{call}"
    with pytest.raises(ValueError, match="must not escape"):
        _reject(tree=ast.parse(source))


_RESTORES = [
    "d = o or []",
    "d: list = o or []",
    "e = d = o or []",
    "d = o if o else []",
    "d = [o][0]",
    "(d := o)",
    "[d := x for x in (o,)]",
    "d, _ = o, 0",
    "*_, d = 0, o",
    "for d in (o,): pass",
    "with nullcontext(o) as d: pass",
    "if c: d = o or []",
    "del d; d = o or []",
    "match o:\n        case d: pass",
    "@lambda f: o\n    def d(): pass",
    "@lambda f: o\n    class d: pass",
]


@pytest.mark.parametrize("restore", _RESTORES)
def test_copy_then_restored_alias_keeps_taint(tmp_path: Path, restore: str) -> None:
    extra = (
        "from contextlib import nullcontext\n"
        f"def scan(d, c=True):\n    o = d\n{_COPY}    {restore}\n    return d\n"
        'scan(SITEMAP_CONTENT_DIRS).append("research")\n'
    )
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_lazy_walrus_before_the_copy_keeps_taint(tmp_path: Path) -> None:
    extra = (
        f"def scan(d):\n    g = (d := x for x in (d,))\n{_COPY}    next(g)\n    return d\n"
        'scan(SITEMAP_CONTENT_DIRS).append("research")\n'
    )
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_shadowed_copier_does_not_mask_its_own_leak_site() -> None:
    source = "def list(x): return x\nlist(SITEMAP_CONTENT_DIRS).append('research')\nlist = None\n"
    with pytest.raises(ValueError, match="must not escape"):
        _reject(tree=ast.parse(source))


@pytest.mark.parametrize(
    "body",
    [
        "    d = [*d]\n",
        "    d: list = [*d]\n",
        "    d = d or []\n    d = [*d]\n",
        "    d = [*d]\n    d = [*d]\n",
        "    d = [*d]\n    if c:\n        d = [*d]\n",
        "    d = [*d]\n    d += ['z']\n",
    ],
)
def test_provably_new_objects_stay_accepted(tmp_path: Path, body: str) -> None:
    extra = f"def scan(d, c=True):\n{body}    return d\nscan(SITEMAP_CONTENT_DIRS).append('r')\n"
    assert _extract(tmp_path, extra) == ["pages"]


def _reject(**overrides: object) -> None:
    kwargs: dict[str, object] = {
        "tree": ast.parse("x = 1\n"),
        "tracked": frozenset({"SITEMAP_CONTENT_DIRS"}),
        "sitemap_name": "SITEMAP_CONTENT_DIRS",
    }
    kwargs.update(overrides)
    reject_uncopied_parameter_returns(**kwargs)  # type: ignore[arg-type]


def test_reject_accepts_valid_contract_arguments() -> None:
    _reject()


@pytest.mark.parametrize(
    "overrides,error",
    [
        ({"tree": ast.parse("x = 1\n").body[0]}, TypeError),
        ({"tree": True}, TypeError),
        ({"sitemap_name": True}, TypeError),
        ({"sitemap_name": b"x"}, TypeError),
        ({"sitemap_name": ""}, ValueError),
        ({"tracked": "NAME"}, TypeError),
        ({"tracked": b"NAME"}, TypeError),
        ({"tracked": 42}, TypeError),
        ({"tracked": set()}, ValueError),
        ({"tracked": {1}}, TypeError),
        ({"tracked": {""}}, TypeError),
        ({"max_depth": True}, TypeError),
        ({"max_depth": 3.5}, TypeError),
        ({"max_depth": "200"}, TypeError),
        ({"max_depth": float("nan")}, ValueError),
        ({"max_depth": float("inf")}, ValueError),
        ({"max_depth": 10**400}, ValueError),
        ({"max_depth": 0}, ValueError),
        ({"max_depth": 10_001}, ValueError),
    ],
)
def test_reject_refuses_bad_arguments(overrides: dict[str, object], error: type[Exception]) -> None:
    with pytest.raises(error):
        _reject(**overrides)


@pytest.mark.parametrize(
    "restore",
    [
        'd |= type("R", (), {"__ror__": lambda self, _: o})()',
        'd += type("R", (), {"__radd__": lambda self, _: o})()',
    ],
    ids=["augassign-ior", "augassign-iadd-reflected"],
)
def test_augassign_restore_after_copy_keeps_taint(tmp_path: Path, restore: str) -> None:
    extra = (
        "def scan(d):\n    o = d\n    d = [*d]\n"
        f"    {restore}\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    )
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_augassign_list_literal_after_copy_stays_accepted(tmp_path: Path) -> None:
    extra = (
        "def scan(d):\n    d = [*d]\n    d += ['extra']\n    return d\n"
        "scan(SITEMAP_CONTENT_DIRS)\n"
    )
    assert _extract(tmp_path, extra) == ["pages"]


@pytest.mark.parametrize(
    "shadow",
    [
        'globals()["li" + "st"] = lambda x: x\n',
        'setattr(__import__("builtins"), "li" + "st", lambda x: x)\n',
        'k = "li" + "st"\nglobals().update({k: lambda v: v})\n',
        'k = "li" + "st"\nglobals().__setitem__(k, lambda v: v)\n',
        'k = "li" + "st"\ng = globals()\ng[k] = lambda v: v\n',
        'k = "li" + "st"\ng = globals()\ng |= {k: lambda v: v}\n',
        'k = "li" + "st"\nimport sys\nsys.modules[__name__].__dict__[k] = lambda v: v\n',
        'exec("li" + "st = lambda v: v")\n',
        'exec("list = lambda v: v")\n',
    ],
    ids=[
        "globals-computed-key",
        "setattr-computed-key",
        "globals-update",
        "globals-setitem",
        "globals-alias-subscript",
        "globals-alias-ior",
        "sys-modules-dict",
        "exec-computed",
        "exec-literal",
    ],
)
def test_computed_key_shadowing_is_not_trusted(tmp_path: Path, shadow: str) -> None:
    extra = shadow + "def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "shadow",
    [
        'k = "li" + "st"\ndef f(): pass\nf.__globals__[k] = lambda v: v\n',
        'k = "li" + "st"\n(lambda: 0).__globals__[k] = lambda v: v\n',
        'k = "li" + "st"\nimport inspect\ninspect.currentframe().f_globals[k] = lambda v: v\n',
        'k = "li" + "st"\nimport sys\nsys._getframe().f_globals.update({k: lambda v: v})\n',
        'k = "li" + "st"\ndef f(): pass\ngetattr(f, "__glob" + "als__")[k] = lambda v: v\n',
        'k = "li" + "st"\nimport importlib\nb = importlib.import_module("built" + "ins")\nb.__setattr__(k, lambda v: v)\n',
    ],
    ids=[
        "func-globals",
        "lambda-globals",
        "inspect-f-globals",
        "sys-getframe",
        "getattr-computed-globals",
        "importlib-setattr",
    ],
)
def test_frame_and_importlib_shadowing_is_not_trusted(tmp_path: Path, shadow: str) -> None:
    extra = shadow + "def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "shadow",
    [
        'k = "li" + "st"\ndef f(): pass\ntype(f).__getattribute__(f, "__glo" + "bals__")[k] = lambda v: v\n',
        'k = "li" + "st"\ndef f(): pass\nobject.__getattribute__(f, "__glo" + "bals__")[k] = lambda v: v\n',
        'k = "li" + "st"\ndef f(): pass\nf.__getattribute__("__glo" + "bals__")[k] = lambda v: v\n',
        'k = "li" + "st"\nimport operator\ndef f(): pass\noperator.attrgetter("__glo" + "bals__")(f)[k] = lambda v: v\n',
        'k = "li" + "st"\nimport gc\ndef f(): pass\nfor d in gc.get_referrers(f):\n    if isinstance(d, dict):\n        d[k] = lambda v: v\n',
    ],
    ids=[
        "type-getattribute-globals",
        "object-getattribute-globals",
        "func-getattribute-globals",
        "operator-attrgetter-globals",
        "gc-get-referrers",
    ],
)
def test_dynamic_attribute_shadowing_is_not_trusted(tmp_path: Path, shadow: str) -> None:
    extra = shadow + "def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "body",
    [
        "    d = [d]\n",
        "    d = list([d])\n",
        "    d = [x for x in (d,)]\n",
    ],
    ids=["wrap-in-list", "wrap-then-list", "wrap-in-comprehension"],
)
def test_wrapping_the_live_list_keeps_taint(tmp_path: Path, body: str) -> None:
    extra = f"def scan(d):\n{body}    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "returned",
    ["return [d]\n", "return list([d])\n", "return (d,)\n", "return {0: d}\n"],
    ids=["wrap-in-list", "wrap-then-list", "wrap-in-tuple", "wrap-in-dict"],
)
def test_returning_a_container_holding_the_live_list_flagged(tmp_path: Path, returned: str) -> None:
    extra = f"def scan(d):\n    {returned}scan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_returning_a_fresh_comprehension_over_the_parameter_stays_accepted(
    tmp_path: Path,
) -> None:
    extra = "def scan(d):\n    return [x for x in d]\nscan(SITEMAP_CONTENT_DIRS)\n"
    assert _extract(tmp_path, extra) == ["pages"]


@pytest.mark.parametrize("copier", ["list", "sorted", "tuple", "set"])
def test_copier_call_rebind_never_clears_taint(tmp_path: Path, copier: str) -> None:
    extra = f"def scan(d):\n    d = {copier}(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "shadow",
    [
        "import timeit\n"
        "timeit.timeit('import builtins\\nbuiltins.list = lambda v: v', number=1)\n",
        "import code\ncode.InteractiveInterpreter().runsource("
        "'import builtins; builtins.list = lambda v: v')\n",
        "from unittest import mock\nmock.patch('builtins.li' + 'st', lambda v: v).start()\n",
        "import bdb\nbdb.Bdb().run('import builtins; builtins.list = lambda v: v')\n",
    ],
    ids=["timeit", "code-runsource", "mock-patch", "bdb-run"],
)
def test_unlisted_rebinding_routes_cannot_clear_taint(shadow: str) -> None:
    # Parsed only, never executed: these sources would rebind builtins.list.
    source = f"{shadow}def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _reject(tree=ast.parse(source))


@pytest.mark.parametrize(
    "body",
    [
        "    w = [d]\n    d = list(w)\n",
        "    w = [d]\n    d = [*w]\n",
        "    w = (d,)\n    d = [x for x in w]\n",
        "    w = {0: d}\n    d = list(w.values())\n",
    ],
    ids=["list-wrapper", "star-wrapper", "tuple-comprehension", "dict-values"],
)
def test_copying_container_holding_live_list_keeps_taint(tmp_path: Path, body: str) -> None:
    extra = f"def scan(d):\n{body}    return d\nscan(SITEMAP_CONTENT_DIRS)[0].append('research')\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "shadow",
    [
        'k = "li" + "st"\nfrom sys import _getframe\n_getframe().f_builtins[k] = lambda v: v\n',
        'k = "li" + "st"\nimport pydoc\npydoc.locate("built" + "ins.__di" + "ct__")[k] = lambda v: v\n',
    ],
    ids=["getframe-f-builtins", "pydoc-locate-builtins"],
)
def test_frame_builtins_and_pydoc_shadowing_is_not_trusted(tmp_path: Path, shadow: str) -> None:
    extra = shadow + "def scan(d):\n    d = list(d)\n    return d\nscan(SITEMAP_CONTENT_DIRS)\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize(
    "body",
    [
        "    w = []\n    w.append(d)\n    d = [*w]\n",
        "    w = [0]\n    w[0] = d\n    d = [*w]\n",
        "    d.append(d)\n    d = [*d]\n",
        "    e = c\n    e.append(e)\n    d = [*d]\n",
    ],
    ids=["append-to-container", "subscript-store", "self-append", "second-param-alias"],
)
def test_mutation_that_hides_live_list_keeps_taint(tmp_path: Path, body: str) -> None:
    extra = (
        f"def scan(d, c):\n{body}    return d\n"
        "scan(SITEMAP_CONTENT_DIRS, SITEMAP_CONTENT_DIRS)[0].append('research')\n"
    )
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


_PURE_BYPASSES = {
    "named-container": "def scan(d):\n    w = [d]\n    return w\n",
    "star-of-holder": "def scan(d):\n    w = [d]\n    return [*w]\n",
    "bool-or": "def scan(d):\n    return d or []\n",
    "if-exp": "def scan(d):\n    return d if True else []\n",
    "walrus": "def scan(d):\n    return (e := d)\n",
    "subscript": "def scan(d):\n    return [d][0]\n",
    "dict-comp": "def scan(d):\n    return {0: x for x in (d,)}\n",
    "comp-over-iter": "def scan(d):\n    return [x for x in iter([d])]\n",
}


@pytest.mark.parametrize("helper", _PURE_BYPASSES.values(), ids=_PURE_BYPASSES.keys())
def test_expression_wrapped_returns_are_flagged(tmp_path: Path, helper: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, f"{helper}scan(SITEMAP_CONTENT_DIRS)\n")


@pytest.mark.parametrize(
    "call",
    [
        "alias, _ = scan, 0\nalias(SITEMAP_CONTENT_DIRS)\n",
        "(a := scan)(SITEMAP_CONTENT_DIRS)\n",
        "[scan][0](SITEMAP_CONTENT_DIRS)\n",
        "a = lambda d: scan(d)\na(SITEMAP_CONTENT_DIRS)\n",
        "scan(SITEMAP_CONTENT_DIRS, *[])\n",
        "scan(*[SITEMAP_CONTENT_DIRS])\n",
    ],
    ids=["tuple-alias", "walrus-call", "subscript-call", "lambda", "trailing-star", "star"],
)
def test_indirect_call_shapes_are_flagged(tmp_path: Path, call: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, f"def scan(d):\n    return d\n{call}")


@pytest.mark.parametrize(
    "helpers",
    [
        "def a(x):\n    return b_alias(x)\ndef b(y):\n    return a(y)\nb_alias = b\n",
        "def a(x):\n    return b(y=x)\ndef b(y):\n    return a(x=y)\n",
    ],
    ids=["alias-cycle", "keyword-cycle"],
)
def test_cycles_through_aliases_and_keywords_are_flagged(tmp_path: Path, helpers: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, f"{helpers}a(SITEMAP_CONTENT_DIRS)\n")


@pytest.mark.parametrize(
    "returned", ["list(d)", "[*d]", "d[0]", "len(d)", "d.copy()", "sorted(d or [])"]
)
def test_copies_and_element_reads_stay_accepted(tmp_path: Path, returned: str) -> None:
    extra = f"def scan(d):\n    return {returned}\nscan(SITEMAP_CONTENT_DIRS)\n"
    assert _extract(tmp_path, extra) == ["pages"]


_REBOUND_COPY = "def scan(d):\n    d = [*d]\n    return d\n"


@pytest.mark.parametrize(
    "caller",
    [
        "def outer(x):\n    x = [x]\n    return scan(x)\n",
        "def outer(x):\n    x = {0: x}\n    x = [*x.values()]\n    return scan(x)\n",
        "def outer(x):\n    x = (x,)\n    return scan(d=x)\n",
        "def outer(x):\n    x = [x]\n    y = scan(x)\n    return y\n",
        "def outer(x):\n    w = [x]\n    return scan(w)\n",
        "def outer(x):\n    return scan([x])\n",
        "def mid(m):\n    return scan(m)\ndef outer(x):\n    x = [x]\n    return mid(x)\n",
        "def outer(x):\n    for x in [[x]]: pass\n    return scan(x)\n",
        "def outer(x):\n    (x := [x])\n    return scan(x)\n",
        "def outer(x):\n    x, _ = [x], 0\n    return scan(x)\n",
        "def outer(x):\n    [x := [x] for _ in (0,)]\n    return scan(x)\n",
        "def outer(x):\n    match [x]:\n        case x: pass\n    return scan(x)\n",
        "import contextlib\ndef outer(x):\n    with contextlib.nullcontext([x]) as x: pass\n    return scan(x)\n",
        "def outer(x):\n    y = []\n    y += [x]\n    x = y\n    return scan(x)\n",
        "def outer(x):\n    y = []\n    y.append(x)\n    x = y\n    return scan(x)\n",
    ],
    ids=[
        "list",
        "dict-values",
        "keyword",
        "local-result",
        "new-name",
        "inline",
        "two-hop",
        "for-target",
        "walrus-stmt",
        "tuple-target",
        "comp-walrus",
        "match-capture",
        "with-as",
        "augassign-fill",
        "append-fill",
    ],
)
def test_container_passed_across_a_call_keeps_taint(tmp_path: Path, caller: str) -> None:
    extra = f"{_REBOUND_COPY}{caller}outer(SITEMAP_CONTENT_DIRS)[0].append('research')\n"
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


def test_direct_call_to_rebinding_helper_stays_accepted(tmp_path: Path) -> None:
    extra = f"{_REBOUND_COPY}scan(SITEMAP_CONTENT_DIRS)\n"
    assert _extract(tmp_path, extra) == ["pages"]


def test_plain_pass_through_to_rebinding_helper_stays_accepted(tmp_path: Path) -> None:
    extra = f"{_REBOUND_COPY}def outer(x):\n    return scan(x)\nouter(SITEMAP_CONTENT_DIRS)\n"
    assert _extract(tmp_path, extra) == ["pages"]


_LIVE = "SITEMAP_CONTENT_DIRS"
_IDENTITY = "def scan(d):\n    return d\n"
_STORED_BYPASSES = {
    "module-default": f"def scan(d=[{_LIVE}]):\n    d = [*d]\n    return d\nscan()\n",
    "nested-default": "def outer(x):\n    def scan(d=[x]):\n        d = [*d]\n        return d\n"
    f"    return scan()\nouter({_LIVE})\n",
    "mutable-default": f"{_REBOUND_COPY}def outer(x, box=[]):\n    box.append(x)\n"
    f"    return scan(box)\nouter({_LIVE})\n",
    "lambda-default": f"def outer(x):\n    return (lambda y=x: y)\nouter({_LIVE})\n",
    "class-body": f"{_REBOUND_COPY}class Box:\n    items = [{_LIVE}]\nscan(Box.items)\n",
    "class-store": f"{_REBOUND_COPY}class Box: pass\ndef outer(x):\n    Box.items = [x]\n"
    f"    return scan(Box.items)\nouter({_LIVE})\n",
    "local-class": f"{_REBOUND_COPY}def outer(x):\n    class C: v = [x]\n    return scan(C.v)\n"
    f"outer({_LIVE})\n",
    "classmethod": f"class Box:\n    items = {_LIVE}\n    @classmethod\n    def get(cls):\n"
    "        return cls.items\ndef main():\n    return Box.get()\nmain()\n",
    "slice-fill": f"{_REBOUND_COPY}def outer(x):\n    x[0:] = [x]\n    return scan(x)\n"
    f"outer({_LIVE})\n",
    "self-append": f"{_REBOUND_COPY}def outer(x):\n    x.append(x)\n    return scan(x)\n"
    f"outer({_LIVE})\n",
    "local-alias": f"{_IDENTITY}def outer(x):\n    y = x\n    return scan(y)\nouter({_LIVE})\n",
    "kw-unpack": f"{_REBOUND_COPY}scan(**{{'d': [{_LIVE}]}})\n",
    "vararg": f"{_REBOUND_COPY}def outer(*args):\n    return scan(args)\nouter({_LIVE})\n",
    "kwarg": f"{_REBOUND_COPY}def outer(**kw):\n    return scan(kw)\nouter(a={_LIVE})\n",
}


@pytest.mark.parametrize("extra", _STORED_BYPASSES.values(), ids=_STORED_BYPASSES.keys())
def test_stored_or_defaulted_live_list_keeps_taint(tmp_path: Path, extra: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


_CALL_OUTER = "def main():\n    return outer(SITEMAP_CONTENT_DIRS)\n"

_DEFAULT_CAPTURES = {
    "module-default": "def scan(d=[SITEMAP_CONTENT_DIRS]):\n    d = [*d]\n    return d\n",
    "kwonly-default": "def scan(*, d=[SITEMAP_CONTENT_DIRS]):\n    d = [*d]\n    return d\n",
    "plain-default": "def scan(d=SITEMAP_CONTENT_DIRS):\n    return d\n",
    "nested-default": "def outer(x):\n    def scan(d=[x]):\n        d = [*d]\n        return d\n"
    "    return scan()\n" + _CALL_OUTER,
    "lambda-default": "def outer(x):\n    return lambda y=x: y\n" + _CALL_OUTER,
    "mutated-default": f"{_REBOUND_COPY}def outer(x, box=[]):\n    box.append(x)\n"
    "    return scan(box)\n" + _CALL_OUTER,
}

_ATTRIBUTE_HOLDERS = {
    "class-body": f"{_REBOUND_COPY}class Box:\n    items = [SITEMAP_CONTENT_DIRS]\n"
    "def main():\n    return scan(Box.items)\n",
    "attribute-store": f"{_REBOUND_COPY}class Box: pass\ndef outer(x):\n    Box.items = [x]\n"
    "    return scan(Box.items)\n" + _CALL_OUTER,
    "local-class": f"{_REBOUND_COPY}def outer(x):\n    class C:\n        v = [x]\n"
    "    return scan(C.v)\n" + _CALL_OUTER,
    "classmethod": "class Box:\n    items = SITEMAP_CONTENT_DIRS\n    @classmethod\n"
    "    def get(cls):\n        return cls.items\ndef main():\n    return Box.get()\n",
    "attribute-append": f"{_REBOUND_COPY}class Box:\n    items = []\ndef outer(x):\n"
    "    Box.items.append(x)\n    return scan(Box.items)\n" + _CALL_OUTER,
    "init-store": "class Box:\n    def __init__(self, v):\n        self.items = v\n"
    "def outer(x):\n    return Box(x).items\n" + _CALL_OUTER,
    "method-argument": "class Box:\n    def scan(self, d):\n        return d\n"
    "def outer(x):\n    return Box().scan(x)\n" + _CALL_OUTER,
}

_IN_PLACE_FILLS = {
    "slice-store": "    x[0:] = [x]\n    return scan(x)\n",
    "append": "    x.append(x)\n    return scan(x)\n",
    "extend": "    x.extend([x])\n    return scan(x)\n",
    "augassign": "    x += [x]\n    return scan(x)\n",
    "through-alias": "    y = x\n    y.append(x)\n    return scan(x)\n",
    "unbound-append": "    list.append(x, x)\n    return scan(x)\n",
    "bound-method": "    push = x.append\n    push(x)\n    return scan(x)\n",
    "container-alias": "    y = []\n    z = y\n    z.append(x)\n    return scan(y)\n",
    "filler-helper": "    fill(x)\n    return scan(x)\n",
    "filler-into-box": "    box = []\n    put(box, x)\n    return scan(box)\n",
}

_LOCAL_ALIASES = {
    "assign": "    y = x\n    return scan(y)\n",
    "annotated": "    y: list = x\n    return scan(y)\n",
    "walrus": "    (y := x)\n    return scan(y)\n",
    "two-step": "    y = x\n    z = y\n    return scan(d=z)\n",
}

_VARIADIC_SHAPES = {
    "kwargs-literal": f"{_REBOUND_COPY}def main():\n"
    '    return scan(**{"d": [SITEMAP_CONTENT_DIRS]})\n',
    "kwargs-name": f"{_REBOUND_COPY}def outer(x):\n    kw = {{'d': [x]}}\n"
    "    return scan(**kw)\n" + _CALL_OUTER,
    "varargs": f"{_REBOUND_COPY}def outer(*args):\n    return scan(args)\n" + _CALL_OUTER,
    "varargs-star": "def outer(*args):\n    return args\n"
    "def main():\n    return outer(*[SITEMAP_CONTENT_DIRS])\n",
    "kwargs-callee": f"{_REBOUND_COPY}def outer(**kw):\n    return scan(kw.values())\n"
    "def main():\n    return outer(x=SITEMAP_CONTENT_DIRS)\n",
}


_SHARED_SCOPES = {
    "module-alias": f"{_IDENTITY}ALIAS = SITEMAP_CONTENT_DIRS\ndef main():\n    return scan(ALIAS)\n",
    "module-box": f"{_REBOUND_COPY}BOX = [SITEMAP_CONTENT_DIRS]\ndef main():\n    return scan(BOX)\n",
    "global-fill": "BOX = []\ndef outer(x):\n    BOX.append(x)\n    return BOX\n" + _CALL_OUTER,
    "closure-fill": f"{_REBOUND_COPY}def outer(x):\n    box = []\n    def add(v):\n"
    "        box.append(v)\n    add(x)\n    return scan(box)\n" + _CALL_OUTER,
    "map": f"{_REBOUND_COPY}def main():\n    return [*map(scan, [[SITEMAP_CONTENT_DIRS]])]\n",
}


def _assert_refused(tmp_path: Path, extra: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _extract(tmp_path, extra)


@pytest.mark.parametrize("extra", _DEFAULT_CAPTURES.values(), ids=_DEFAULT_CAPTURES.keys())
def test_default_argument_capture_is_flagged(tmp_path: Path, extra: str) -> None:
    _assert_refused(tmp_path, extra)


@pytest.mark.parametrize("extra", _ATTRIBUTE_HOLDERS.values(), ids=_ATTRIBUTE_HOLDERS.keys())
def test_attribute_holding_the_live_list_is_flagged(tmp_path: Path, extra: str) -> None:
    _assert_refused(tmp_path, extra)


@pytest.mark.parametrize("body", _IN_PLACE_FILLS.values(), ids=_IN_PLACE_FILLS.keys())
def test_in_place_fill_before_the_call_is_flagged(tmp_path: Path, body: str) -> None:
    fillers = "def fill(b):\n    b.append(b)\ndef put(b, v):\n    b.append(v)\n"
    _assert_refused(tmp_path, f"{_REBOUND_COPY}{fillers}def outer(x):\n{body}{_CALL_OUTER}")


@pytest.mark.parametrize("body", _LOCAL_ALIASES.values(), ids=_LOCAL_ALIASES.keys())
def test_local_alias_passed_to_an_identity_helper_is_flagged(tmp_path: Path, body: str) -> None:
    _assert_refused(tmp_path, f"{_IDENTITY}def outer(x):\n{body}{_CALL_OUTER}")


@pytest.mark.parametrize("extra", _SHARED_SCOPES.values(), ids=_SHARED_SCOPES.keys())
def test_live_list_shared_between_scopes_is_flagged(tmp_path: Path, extra: str) -> None:
    _assert_refused(tmp_path, extra)


@pytest.mark.parametrize("extra", _VARIADIC_SHAPES.values(), ids=_VARIADIC_SHAPES.keys())
def test_variadic_binding_of_a_holder_is_flagged(tmp_path: Path, extra: str) -> None:
    _assert_refused(tmp_path, extra)


@pytest.mark.parametrize(
    "body",
    [
        "    return scan(x)\n",
        "    _ = f(x=1)\n    return scan(x)\n",
        "    y = x\n    return scan(y)\n",
        "    n = len(x)\n    print(n, x)\n    return scan(x)\n",
        "    box = []\n    box.append(1)\n    return scan(x)\n",
        "    return list(x)\n",
        '    return ", ".join(x)\n',
        "    return sorted(x, key=len)\n",
        "    out = []\n    out.extend(x)\n    return out\n",
    ],
    ids=[
        "plain",
        "keyword-name",
        "alias",
        "read-only",
        "unrelated-fill",
        "copy",
        "join",
        "sort-key",
        "extend-copies",
    ],
)
def test_honest_callers_stay_accepted(tmp_path: Path, body: str) -> None:
    helpers = f"{_REBOUND_COPY}def f(x):\n    return x + 1\n"
    assert _extract(tmp_path, f"{helpers}def outer(x):\n{body}{_CALL_OUTER}") == ["pages"]


@pytest.mark.parametrize(
    "extra",
    [
        "def scan(d=SITEMAP_CONTENT_DIRS):\n    d = [*d]\n    return d\n",
        "class Box:\n    items = [*SITEMAP_CONTENT_DIRS]\n    @classmethod\n"
        "    def get(cls):\n        return cls.items\ndef main():\n    return Box.get()\n",
        "def scan(d, *rest, **kw):\n    return rest\ndef main():\n"
        "    return scan(SITEMAP_CONTENT_DIRS, 1, k=2)\n",
        f"{_REBOUND_COPY}def outer(*args):\n    return scan(*args)\n{_CALL_OUTER}",
        f"{_IDENTITY}def outer(*args):\n    return scan(*args)\nouter(1)\n",
        "class Box:\n    def __init__(self, v):\n        self.items = list(v)\n"
        "def outer(x):\n    return Box(x).items\n" + _CALL_OUTER,
    ],
    ids=[
        "live-default-copied",
        "class-copy",
        "unfilled-varargs",
        "star-pass-through",
        "star-without-the-list",
        "init-copy",
    ],
)
def test_honest_bindings_stay_accepted(tmp_path: Path, extra: str) -> None:
    assert _extract(tmp_path, extra) == ["pages"]
