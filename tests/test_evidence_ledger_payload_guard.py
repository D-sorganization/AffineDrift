"""Tests for the ABC-based evidence-ledger payload cycle/depth guard (#6210)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType

import pytest

from src.affine_control.evidence_ledger_payload import (
    PayloadCycleError,
    PayloadDepthError,
    PayloadGuardError,
    assert_acyclic_payload,
)


class MyMap(Mapping):
    """Custom Mapping implementation that is not a dict subclass."""

    def __init__(self, data: dict) -> None:
        self._d = data

    def __getitem__(self, key: object) -> object:
        return self._d[key]

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self._d)

    def __len__(self) -> int:
        return len(self._d)


class Box(Sequence):
    """Hashable custom Sequence wrapping one inner object (#6210 repro)."""

    def __init__(self, inner: object) -> None:
        self._inner = [inner]

    def __getitem__(self, index: int) -> object:
        return self._inner[index]

    def __len__(self) -> int:
        return 1

    def __hash__(self) -> int:
        return 7

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Box)


def test_custom_mapping_and_proxy_pass() -> None:
    assert_acyclic_payload(MyMap({"a": [1, 2]}))
    assert_acyclic_payload(MappingProxyType({"a": {"b": 1}}))


def test_self_cycle_path() -> None:
    data: dict = {}
    data["self"] = data
    with pytest.raises(PayloadCycleError) as excinfo:
        assert_acyclic_payload(data)
    assert excinfo.value.path == ("self",)
    assert "('self',)" in str(excinfo.value)


def test_mutual_cycle() -> None:
    a: dict = {}
    b: dict = {}
    a["b"] = b
    b["a"] = a
    with pytest.raises(PayloadCycleError) as excinfo:
        assert_acyclic_payload(a)
    assert excinfo.value.path == ("b", "a")


def test_shared_dag_node_allowed() -> None:
    shared = {"x": 1}
    assert_acyclic_payload({"p": shared, "q": shared})


def test_depth_and_no_recursionerror() -> None:
    deep: dict = {}
    cur = deep
    for _ in range(2000):
        nxt: dict = {}
        cur["n"] = nxt
        cur = nxt
    with pytest.raises(PayloadDepthError) as excinfo:
        assert_acyclic_payload(deep, max_depth=32)
    assert excinfo.value.path == ("n",) * 32


def test_depth_boundary() -> None:
    assert_acyclic_payload({"a": {"b": 1}}, max_depth=2)
    with pytest.raises(PayloadDepthError):
        assert_acyclic_payload({"a": {"b": 1}}, max_depth=1)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_rejected(bad: float) -> None:
    with pytest.raises(PayloadGuardError) as excinfo:
        assert_acyclic_payload({"v": bad})
    assert excinfo.value.path == ("v",)


def test_bool_leaf_not_int_container() -> None:
    assert_acyclic_payload({"flag": True, "n": 1})


@pytest.mark.parametrize("bad_depth", [True, False, 0, -1, 1025, 1.5, "32", None])
def test_bad_max_depth(bad_depth: object) -> None:
    with pytest.raises(PayloadGuardError) as excinfo:
        assert_acyclic_payload({}, max_depth=bad_depth)  # type: ignore[arg-type]
    assert excinfo.value.path == ()


def test_max_depth_bounds_accepted() -> None:
    assert_acyclic_payload({}, max_depth=1)
    assert_acyclic_payload({}, max_depth=1024)


def test_custom_sequence_cycle_in_value_detected() -> None:
    payload: dict = {}
    payload["deep"] = Box(payload)
    with pytest.raises(PayloadCycleError):
        assert_acyclic_payload(payload)


def test_custom_sequence_cycle_in_key_detected() -> None:
    payload: dict = {}
    payload[Box(payload)] = "x"  # type: ignore[assignment]
    with pytest.raises(PayloadCycleError):
        assert_acyclic_payload(payload)


def test_scalar_tuple_key_accepted() -> None:
    assert_acyclic_payload({(1, 2): "x"})


def test_custom_sequence_depth_detected() -> None:
    inner: object = {}
    for _ in range(40):
        inner = Box(inner)
    with pytest.raises(PayloadDepthError):
        assert_acyclic_payload(inner, max_depth=16)


def test_text_and_bytes_are_leaves() -> None:
    assert_acyclic_payload({"s": "abc", "b": b"abc", "ba": bytearray(b"abc")})


def test_error_types_subclass_value_error() -> None:
    assert issubclass(PayloadCycleError, PayloadGuardError)
    assert issubclass(PayloadDepthError, PayloadGuardError)
    assert issubclass(PayloadGuardError, ValueError)


class UnhashableKeyMap(Mapping):
    """Custom Mapping yielding an unhashable key (impossible for dict)."""

    def __getitem__(self, key: object) -> object:
        return 1

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter([["unhashable"]])

    def __len__(self) -> int:
        return 1


def test_unhashable_mapping_key_rejected() -> None:
    with pytest.raises(PayloadGuardError) as excinfo:
        assert_acyclic_payload({"wrap": UnhashableKeyMap()})
    assert excinfo.value.path == ("wrap",)


def test_nonfinite_at_root_rejected() -> None:
    with pytest.raises(PayloadGuardError) as excinfo:
        assert_acyclic_payload(float("nan"))
    assert excinfo.value.path == ()


class LazySequence(Sequence):
    """Acyclic Sequence building a fresh child on every access."""

    def __init__(self, depth: int) -> None:
        self._depth = depth

    def __getitem__(self, index: int) -> object:
        if index >= 1:
            raise IndexError(index)
        return LazySequence(self._depth - 1) if self._depth else 0

    def __len__(self) -> int:
        return 1


class LazyMapping(Mapping):
    """Acyclic Mapping building a fresh child view on every access."""

    def __init__(self, depth: int) -> None:
        self._depth = depth

    def __getitem__(self, key: object) -> object:
        return LazyMapping(self._depth - 1) if self._depth else 0

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(("n",))

    def __len__(self) -> int:
        return 1


@pytest.mark.parametrize("factory", [LazySequence, LazyMapping])
def test_lazily_built_acyclic_containers_pass(factory: type) -> None:
    assert_acyclic_payload(factory(8))


def test_deep_mapping_key_raises_depth_error_not_recursionerror() -> None:
    key: tuple = ()
    for _ in range(20000):
        key = (key,)
    with pytest.raises(PayloadDepthError):
        assert_acyclic_payload({key: 1})
