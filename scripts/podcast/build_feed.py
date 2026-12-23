#!/usr/bin/env python3
"""Build ``podcast/feed.xml`` (RSS 2.0 + Apple Podcasts) from the episode manifest.

Output depends only on the manifest: there is no build timestamp, so an
unchanged manifest rebuilds byte-identically.

Usage::

    python3 -m scripts.podcast.build_feed           # write podcast/feed.xml
    python3 -m scripts.podcast.build_feed --check   # fail if it is stale
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

import yaml
from jsonschema import Draft202012Validator

from scripts.generate_feed import BASE_URL, to_rfc822, validate_feed_xml
from scripts.podcast.allowlist import (
    REPO_BLOB_PREFIX,
    AllowlistError,
    SourceAllowlist,
    load_allowlist,
)
from src.tools.utils import setup_logging

logger = setup_logging(__name__)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "schemas/podcast-episode.schema.json"
GUID_PREFIX = "affinedrift.com:podcast:"
TITLE = "AffineDrift Daily"
AUTHOR = "AffineDrift"
DESCRIPTION = (
    "Short lessons on golf swing biomechanics, affine control theory, and the "
    "open UpstreamDrift models, grounded in public AffineDrift sources."
)

Episode = dict[str, Any]


class ManifestError(ValueError):
    """Raised when the episode manifest cannot produce a valid feed."""


def load_manifest(path: Path) -> Any:
    """Read the YAML manifest; ``build_feed`` validates its contents."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _published_at(episode: Episode) -> datetime:
    try:
        parsed = datetime.strptime(episode["published_at"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ManifestError(f"{episode['lesson_id']}: invalid published_at: {exc}") from exc
    return parsed.replace(tzinfo=UTC)


def _validate(manifest: Any, allowlist: SourceAllowlist) -> list[Episode]:
    """Return every episode after schema, identity, and allowlist checks."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    errors = [
        f"{error.json_path}: {error.message}"
        for error in Draft202012Validator(schema).iter_errors(manifest)
    ]
    if errors:
        raise ManifestError("invalid episode manifest:\n  " + "\n  ".join(sorted(errors)))

    episodes: list[Episode] = manifest["episodes"]
    seen: set[str] = set()
    for episode in episodes:
        lesson_id = episode["lesson_id"]
        if lesson_id in seen:
            raise ManifestError(f"duplicate lesson_id {lesson_id!r}")
        seen.add(lesson_id)
        # Deriving the GUID from the permanent ID makes an edited GUID an error.
        if episode["guid"] != f"{GUID_PREFIX}{lesson_id}":
            raise ManifestError(f"{lesson_id}: guid must be {GUID_PREFIX}{lesson_id}")
        for url in [*episode["sources"], *episode["show_notes_links"]]:
            allowlist.require(url)
            pinned = f"{REPO_BLOB_PREFIX}{episode['source_rev']}/"
            if url.startswith(REPO_BLOB_PREFIX) and not url.startswith(pinned):
                raise ManifestError(f"{lesson_id}: {url} is not pinned to source_rev")
    return episodes


def _render_item(episode: Episode) -> list[str]:
    links = episode["show_notes_links"]
    notes = "\n".join(
        [episode["learning_objective"], f"Recall: {episode['recall_question']}", *links]
    )
    return [
        "    <item>",
        f"      <title>{escape(episode['title'])}</title>",
        f"      <link>{escape(links[0])}</link>",
        f"      <description>{escape(notes)}</description>",
        f"      <pubDate>{to_rfc822(_published_at(episode))}</pubDate>",
        f'      <guid isPermaLink="false">{escape(episode["guid"])}</guid>',
        f"      <enclosure url={quoteattr(episode['audio_url'])}"
        f' length="{int(episode["audio_bytes"])}" type="audio/mpeg"/>',
        f"      <itunes:duration>{int(episode['duration_seconds'])}</itunes:duration>",
        "      <itunes:explicit>false</itunes:explicit>",
        "    </item>",
    ]


def build_feed(manifest: Any, allowlist: SourceAllowlist) -> str:
    """Return the feed XML for approved episodes, newest first.

    Raises:
        ManifestError: If any episode is invalid or the feed is not valid RSS.
        AllowlistError: If any episode, draft or approved, uses an unlisted source.
    """
    approved = [e for e in _validate(manifest, allowlist) if e["review_status"] == "approved"]
    approved.sort(key=lambda e: (_published_at(e), e["lesson_id"]), reverse=True)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"'
        ' xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">',
        "  <channel>",
        f"    <title>{escape(TITLE)}</title>",
        f"    <link>{BASE_URL}</link>",
        f"    <description>{escape(DESCRIPTION)}</description>",
        "    <language>en-us</language>",
        f'    <atom:link href="{BASE_URL}/podcast/feed.xml" rel="self"'
        ' type="application/rss+xml"/>',
        f"    <itunes:author>{escape(AUTHOR)}</itunes:author>",
        '    <itunes:category text="Science">',
        '      <itunes:category text="Physics"/>',
        "    </itunes:category>",
        "    <itunes:explicit>false</itunes:explicit>",
        f'    <itunes:image href="{BASE_URL}/podcast/cover.png"/>',
        *(line for episode in approved for line in _render_item(episode)),
        "  </channel>",
        "</rss>",
    ]
    xml = "\n".join(lines) + "\n"
    if errors := validate_feed_xml(xml):
        raise ManifestError("invalid podcast feed:\n  " + "\n  ".join(errors))
    return xml


def main(argv: Sequence[str] | None = None) -> int:
    """Write the feed, or with ``--check`` verify the committed copy."""
    parser = argparse.ArgumentParser(description="Build the podcast RSS feed")
    parser.add_argument("--manifest", type=Path, default=ROOT / "podcast/episodes.yaml")
    parser.add_argument("--allowlist", type=Path, default=ROOT / "podcast/allowlist.yaml")
    parser.add_argument("--output", type=Path, default=ROOT / "podcast/feed.xml")
    parser.add_argument("--check", action="store_true", help="fail if the output is stale")
    args = parser.parse_args(argv)

    try:
        xml = build_feed(load_manifest(args.manifest), load_allowlist(args.allowlist))
    except (AllowlistError, ManifestError) as exc:
        logger.error("Podcast feed not built: %s", exc)
        return 1
    if args.check:
        if args.output.is_file() and args.output.read_bytes() == xml.encode("utf-8"):
            return 0
        logger.error("%s is stale; run python3 -m scripts.podcast.build_feed", args.output)
        return 1
    args.output.write_bytes(xml.encode("utf-8"))
    logger.info("Wrote %s", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
