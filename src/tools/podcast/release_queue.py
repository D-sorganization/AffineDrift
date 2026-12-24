"""Daily release contracts for the pre-reviewed podcast queue (#6275).

Approved episodes release one per day and alternate between the series. Dates come from
the caller, never from the wall clock, so every result is reproducible.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from itertools import pairwise

from src.tools.podcast.feed import APPROVED, SERIES, Episode, FeedError

__all__ = ["SERIES", "queued_days", "require_daily_schedule"]


def require_daily_schedule(episodes: Sequence[Episode]) -> None:
    """Raise ``FeedError`` unless approved episodes have distinct dates and alternate series."""
    approved = sorted(
        (episode for episode in episodes if episode.review_status == APPROVED),
        key=lambda episode: (episode.published, episode.lesson_id),
    )
    for earlier, later in pairwise(approved):
        pair = f"{earlier.lesson_id} and {later.lesson_id}"
        if earlier.published == later.published:
            raise FeedError(f"{pair} are both scheduled for {later.published}")
        if earlier.series == later.series:
            raise FeedError(f"{pair} must alternate series, but both are {later.series!r}")


def queued_days(episodes: Sequence[Episode], as_of: date) -> int:
    """Return how many consecutive days after ``as_of`` have an approved episode."""
    scheduled = {episode.published for episode in episodes if episode.review_status == APPROVED}
    days = 0
    while as_of + timedelta(days=days + 1) in scheduled:
        days += 1
    return days
