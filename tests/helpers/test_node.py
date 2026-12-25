"""Tests for :mod:`tests.helpers.node`."""

from __future__ import annotations

import shutil

import pytest

from tests.helpers.node import require_node

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]


def _without_node(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)


def test_missing_node_fails_under_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    _without_node(monkeypatch)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    with pytest.raises(pytest.fail.Exception, match="node is not on PATH"):
        require_node("why")


@pytest.mark.parametrize("value", [None, "false", ""])
def test_missing_node_skips_elsewhere(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    _without_node(monkeypatch)
    if value is None:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    else:
        monkeypatch.setenv("GITHUB_ACTIONS", value)
    with pytest.raises(pytest.skip.Exception, match="why"):
        require_node("why")


@pytest.mark.parametrize("value", ["true", None])
def test_present_node_is_returned(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/opt/bin/{name}")
    if value is None:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    else:
        monkeypatch.setenv("GITHUB_ACTIONS", value)
    assert require_node("why") == "/opt/bin/node"
