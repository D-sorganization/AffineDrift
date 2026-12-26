"""Check that the podcast queue holds enough approved episodes for daily release (#6275)."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from src.tools.podcast.feed import load_episodes
from src.tools.podcast.release_queue import queued_days, releases_started, require_daily_schedule

MANIFEST = Path(__file__).resolve().parents[2] / "podcast" / "episodes.yaml"
WEEK = 7


def _day_count(raw: str) -> int:
    """Return ``raw`` as a day count, rejecting anything that is not a non-negative integer."""
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"expected an integer number of days, got {raw!r}"
        ) from exc
    if value < 0:
        raise argparse.ArgumentTypeError(f"expected a non-negative number of days, got {value}")
    return value


def main(argv: list[str] | None = None) -> int:
    """Return 1 when the approved queue is shorter than ``--min-days`` consecutive days."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--as-of", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
    parser.add_argument("--min-days", type=_day_count, default=WEEK)
    args = parser.parse_args(argv)
    episodes = load_episodes(MANIFEST)
    require_daily_schedule(episodes)
    days = queued_days(episodes, args.as_of)
    if not releases_started(episodes):
        print(
            f"{MANIFEST.name}: no approved episode yet, so the podcast has not started "
            f"releasing and its {args.min_days}-day runway is not owed yet",
            file=sys.stdout,
        )
        return 0
    enough = days >= args.min_days
    print(
        f"{days} of {args.min_days} required days are queued after {args.as_of}",
        file=sys.stdout if enough else sys.stderr,
    )
    return 0 if enough else 1


if __name__ == "__main__":
    raise SystemExit(main())
