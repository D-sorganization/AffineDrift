"""Write or check ``podcast/feed.xml``; the feed contracts live in ``src.tools.podcast.feed``."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.feed import load_episodes, render_feed
from src.tools.podcast.release_queue import require_daily_schedule

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "podcast" / "episodes.yaml"
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"
FEED = ROOT / "podcast" / "feed.xml"


def main(argv: list[str] | None = None) -> int:
    """Write the feed, or with ``--check`` fail unless it is already current."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify feed.xml is up to date")
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="withhold episodes published after this date",
    )
    parser.add_argument("--output", type=Path, default=FEED, help="feed file to write or check")
    args = parser.parse_args(argv)
    episodes = load_episodes(MANIFEST)
    require_daily_schedule(episodes)
    text = render_feed(episodes, load_allowlist(ALLOWLIST), as_of=args.as_of)
    if args.check:
        if args.output.read_text(encoding="utf-8") != text:
            print(f"{args.output} is stale; run {Path(__file__).name}", file=sys.stderr)
            return 1
        return 0
    args.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
