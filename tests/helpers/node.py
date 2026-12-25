"""Locate ``node`` for tests that hold Python and browser JS to one contract."""

from __future__ import annotations

import os
import shutil

import pytest


def require_node(reason: str) -> str:
    """Return the path of ``node``; without it, fail on GitHub Actions, else skip.

    A skipped probe would leave CI green without enforcing the cross-language contract.
    """
    node = shutil.which("node")
    if node is not None:
        return node
    if os.environ.get("GITHUB_ACTIONS") == "true":
        pytest.fail(f"node is not on PATH, so CI cannot run this probe ({reason})")
    pytest.skip(reason)
