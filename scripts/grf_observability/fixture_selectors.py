"""Ground-reaction selectors of the UpstreamDrift lower-body fixture (stub, red phase)."""

from __future__ import annotations

FIXTURE_LAYOUT = "fixture"
PARALLEL_LAYOUT = "parallel"
FIXTURE_SELECTORS: tuple[str, ...] = ()
WRENCH_PER_FOOT = "wrench_per_foot"


def free_nullity(points_per_foot: int, layout: str = FIXTURE_LAYOUT) -> int:
    """Not yet implemented."""
    raise NotImplementedError


def removed(selector: str, points_per_foot: int, layout: str = FIXTURE_LAYOUT) -> int:
    """Not yet implemented."""
    raise NotImplementedError
