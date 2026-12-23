"""Write or check ``podcast/feed.xml``; the feed contracts live in ``src.tools.podcast.feed``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.feed import load_episodes, render_feed

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "podcast" / "episodes.yaml"
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"
FEED = ROOT / "podcast" / "feed.xml"


def main(argv: list[str] | None = None) -> int:
    """Write ``podcast/feed.xml``, or with ``--check`` fail unless it is already current."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify feed.xml is up to date")
    args = parser.parse_args(argv)
    text = render_feed(load_episodes(MANIFEST), load_allowlist(ALLOWLIST))
    if args.check:
        if FEED.read_text(encoding="utf-8") != text:
            print(f"{FEED} is stale; run {Path(__file__).name}", file=sys.stderr)
            return 1
        return 0
    FEED.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
