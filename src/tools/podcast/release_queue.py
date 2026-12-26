"""Daily release contracts for the pre-reviewed podcast queue (#6275).

Approved episodes release one per day and alternate between the series. Dates come from
the caller, never from the wall clock, so every result is reproducible.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from itertools import pairwise

from src.tools.podcast.feed import APPROVED, SERIES, Episode, FeedError

__all__ = ["SERIES", "queued_days", "releases_started", "require_daily_schedule"]


def _require_episodes(episodes: object) -> Sequence[Episode]:
    """Return ``episodes`` once it is proven to be a sequence of ``Episode``.

    Every contract below reads ``review_status``, ``published`` and ``series``; a list of
    ids or a generator would raise ``AttributeError`` partway through a release decision,
    so the shape is checked at the boundary instead.
    """
    if isinstance(episodes, (str, bytes, bytearray)) or not isinstance(episodes, Sequence):
        raise TypeError(f"episodes must be a sequence, got {type(episodes).__name__}")
    for entry in episodes:
        if not isinstance(entry, Episode):
            raise TypeError(f"episodes must hold Episode values, got {type(entry).__name__}")
    return episodes


def releases_started(episodes: object) -> bool:
    """Return whether the queue has committed to a daily cadence.

    The first approval is the commitment: a manifest of nothing but drafts publishes an
    empty feed, so a short runway is not yet a broken promise. Once any episode is
    approved the show owes a released episode every day, including the days before its
    first date, which is what "a 1-week pre-reviewed queue" is for (#6275).
    """
    checked = _require_episodes(episodes)
    return any(episode.review_status == APPROVED for episode in checked)


def require_daily_schedule(episodes: object) -> None:
    """Raise ``FeedError`` unless approved episodes have distinct dates and alternate series."""
    checked = _require_episodes(episodes)
    approved = sorted(
        (episode for episode in checked if episode.review_status == APPROVED),
        key=lambda episode: (episode.published, episode.lesson_id),
    )
    for earlier, later in pairwise(approved):
        pair = f"{earlier.lesson_id} and {later.lesson_id}"
        if earlier.published == later.published:
            raise FeedError(f"{pair} are both scheduled for {later.published}")
        if earlier.series == later.series:
            raise FeedError(f"{pair} must alternate series, but both are {later.series!r}")


def queued_days(episodes: object, as_of: date) -> int:
    """Return how many consecutive days after ``as_of`` have an approved episode."""
    checked = _require_episodes(episodes)
    scheduled = {episode.published for episode in checked if episode.review_status == APPROVED}
    days = 0
    while as_of + timedelta(days=days + 1) in scheduled:
        days += 1
    return days
