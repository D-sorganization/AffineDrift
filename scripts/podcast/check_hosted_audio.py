"""Verify approved podcast episodes against their hosted R2 audio before publishing (#6275).

The feed builder is deliberately offline, so the manifest's audio triple is only an
assertion until this gate asks the bucket. Run it after uploading an MP3 and before
committing the manifest entry that approves it; ``check_podcast_enclosures`` re-runs the same
probe on the rendered feed at deploy time.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests
import yaml

from src.tools.check_podcast_enclosures import retrying_session
from src.tools.podcast.feed import APPROVED, Episode, FeedError, load_episodes
from src.tools.podcast.r2_store import R2StoreError, load_config, verify_episode_audio

MANIFEST = Path(__file__).resolve().parents[2] / "podcast" / "episodes.yaml"


def _approved(episodes: tuple[Episode, ...]) -> list[Episode]:
    """Return the episodes whose audio is public and therefore must verify."""
    return [episode for episode in episodes if episode.review_status == APPROVED]


def main(argv: list[str] | None = None, session: requests.Session | None = None) -> int:
    """Return 1 unless every approved episode's hosted MP3 confirms its manifest triple."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="episode manifest")
    args = parser.parse_args(argv)
    try:
        config = load_config()
        approved = _approved(load_episodes(args.manifest))
        if not approved:
            print(f"{args.manifest}: no approved episodes to verify", file=sys.stdout)
            return 0
        live = session if session is not None else retrying_session()
        for episode in approved:
            verify_episode_audio(episode, config, live)
    except (R2StoreError, FeedError, OSError, yaml.YAMLError) as error:
        print(f"{args.manifest}: {error}", file=sys.stderr)
        return 1
    print(f"{len(approved)} approved episodes match their hosted audio", file=sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
