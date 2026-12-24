"""Prepare the reviewable two-host script for a podcast episode (#6275, deliverable 1)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.episode_script import load_script, render_review
from src.tools.podcast.source_passages import bind_passages

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"
REVIEWS = ROOT / "podcast" / "reviews"


def main(argv: list[str] | None = None) -> int:
    """Write the review document, or with ``--check`` fail unless it is already current."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("script", type=Path, help="episode script YAML to gate and render")
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST, help="public source allowlist")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="review file (default podcast/reviews/<lesson>.md)",
    )
    parser.add_argument(
        "--check", action="store_true", help="verify the review document is current, write nothing"
    )
    args = parser.parse_args(argv)
    episode = load_script(args.script, load_allowlist(args.allowlist))
    text = render_review(episode, bind_passages(episode, ROOT))
    output = args.output or REVIEWS / f"{episode.lesson_id}.md"
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != text:
            print(f"{output} is stale; run {Path(__file__).name} {args.script}", file=sys.stderr)
            return 1
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
