"""Computed callees and decorated helpers in the unpublished guard (#6212)."""

from __future__ import annotations

import ast

import pytest

from src.alpha_war.quarto_unpublished_flow import reject_uncopied_parameter_returns

_HEADER = 'SITEMAP_CONTENT_DIRS = ["pages"]\n'
_SCAN = "def scan(d):\n    d = [*d]\n    return d\n"
_WRAP = "def wrap(f):\n    def wrapped(*a):\n        return a[0]\n    return wrapped\n"


def _check(source: str) -> None:
    reject_uncopied_parameter_returns(
        ast.parse(_HEADER + source), frozenset({"SITEMAP_CONTENT_DIRS"}), "SITEMAP_CONTENT_DIRS"
    )


def _outer(body: str) -> str:
    return (
        f"{_SCAN}def outer(x):\n    {body}\n"
        "def main():\n    return outer(SITEMAP_CONTENT_DIRS)\n"
    )


@pytest.mark.parametrize(
    "body",
    [
        "[x.append][0](x)\n    return scan(x)",
        "(x.append if True else x.append)(x)\n    return scan(x)",
        'getattr(x, "append")(x)\n    return scan(x)',
        "(lambda: x.append)()(x)\n    return scan(x)",
        "(lambda: x)().append(x)\n    return scan(x)",
        "box = []\n    [box.append][0](x)\n    return scan(box)",
    ],
)
def test_computed_callee_fill_keeps_taint(body: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _check(_outer(body))


@pytest.mark.parametrize(
    "source",
    [
        f"{_WRAP}@wrap\n{_SCAN}def main():\n    return scan(SITEMAP_CONTENT_DIRS)\n",
        f"{_SCAN}{_WRAP}@wrap\ndef outer(x):\n    return scan(x)\n"
        "def main():\n    return outer(SITEMAP_CONTENT_DIRS)\n",
        f"{_WRAP}@wrap\ndef none():\n    pass\n"
        "def main():\n    return none(SITEMAP_CONTENT_DIRS)\n",
        f"{_WRAP}@wrap\n{_SCAN}def main():\n    return list(map(scan, [SITEMAP_CONTENT_DIRS]))\n",
        f"{_WRAP}staticmethod = wrap\nclass C:\n    @staticmethod\n    def scan(d):\n"
        "        d = [*d]\n        return d\n"
        "def main():\n    return C.scan(SITEMAP_CONTENT_DIRS)\n",
        f"{_WRAP}{_SCAN}scan = wrap(scan)\n" "def main():\n    return scan(SITEMAP_CONTENT_DIRS)\n",
    ],
)
def test_decorated_helper_receiving_live_list_is_rejected(source: str) -> None:
    with pytest.raises(ValueError, match="must not escape"):
        _check(source)


@pytest.mark.parametrize(
    "source",
    [
        _outer("return scan(x)"),
        _outer("box = []\n    [box.append][0](1)\n    return scan(x)"),
        "class C:\n    @staticmethod\n    def scan(d):\n        d = [*d]\n        return d\n"
        "def main():\n    return C.scan(SITEMAP_CONTENT_DIRS)\n",
        f'{_WRAP}@wrap\ndef other(d):\n    return d\n{_SCAN}def main():\n    other(["x"])\n'
        "    return scan(SITEMAP_CONTENT_DIRS)\n",
    ],
)
def test_honest_shapes_stay_accepted(source: str) -> None:
    _check(source)
