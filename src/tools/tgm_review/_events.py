"""Typed event functions for scipy's ``solve_ivp``.

``solve_ivp`` reads ``terminal`` and ``direction`` attributes from each event function. Setting
them on a plain function is untyped, so the review's models wrap event functions in ``Event``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class Event:
    """A ``solve_ivp`` event function with ``terminal`` and ``direction`` set."""

    def __init__(
        self, fn: Callable[..., Any], direction: float = 0.0, terminal: bool = True
    ) -> None:
        """Wrap *fn*; *direction* is the sign of crossing that triggers it (0 means either)."""
        self.fn = fn
        self.direction = direction
        self.terminal = terminal

    def __call__(self, t: float, y: Any, *args: Any) -> float:
        """Evaluate the wrapped event function at time *t* and state *y*."""
        return float(self.fn(t, y, *args))
