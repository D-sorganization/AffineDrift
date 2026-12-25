"""Deterministic RSS 2.0 + Apple Podcasts feed builder for the AffineDrift podcast (#6274).

Contracts:

* ``episodes.yaml`` is the single source of truth; ``feed.xml`` is generated from it and is
  byte-identical on every rebuild of an unchanged manifest (no wall-clock, no dict ordering).
* Only ``review_status: approved`` episodes render, and an approved episode must carry hosted
  audio (non-empty ``audio_url``, ``audio_bytes > 0``, ``duration_seconds > 0``).
* Every ``sources`` / ``show_notes_links`` URL must pass the fail-closed public allowlist,
  including for drafts, so an unpublished or private path fails the build early.
* ``guid`` is never recomputed: the manifest declares it and the builder refuses a value that
  is not ``urn:affinedrift:podcast:<lesson_id>``, so a title correction cannot move it.
* ``lesson_id`` is unique across the manifest; a repeated id would put two episodes behind the
  same guid and the same hosted-audio key, so the loader refuses it (#6275).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from email.utils import format_datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

import yaml

from src.tools.podcast.allowlist import SourceAllowlist

GUID_PREFIX = "urn:affinedrift:podcast:"
APPROVED = "approved"
DRAFT = "draft"
STATUSES = (DRAFT, APPROVED)
SERIES = ("affinedrift", "upstreamdrift")
REQUIRED_KEYS = (
    "lesson_id",
    "guid",
    "title",
    "description",
    "published",
    "source_rev",
    "recipe_version",
    "series",
    "learning_objective",
    "recall_question",
    "sources",
    "show_notes_links",
    "review_status",
)


class FeedError(ValueError):
    """Raised when the manifest or one episode breaks a feed contract."""


@dataclass(frozen=True)
class Channel:
    """Feed-level metadata that does not change per episode."""

    title: str
    link: str
    description: str
    author: str
    category: str
    image: str
    language: str = "en"
    explicit: bool = False


CHANNEL = Channel(
    title="AffineDrift Daily",
    link="https://affinedrift.com",
    description="Daily lessons in golf mechanics, multibody dynamics and drift control.",
    author="AffineDrift",
    category="Science",
    image="https://affinedrift.com/podcast/cover.png",
)


@dataclass(frozen=True)
class Enclosure:
    """The hosted-audio triple Apple Podcasts requires on every item."""

    url: str
    byte_length: int
    duration_seconds: int


def _require_enclosure(lesson_id: str, url: object, length: object, duration: object) -> Enclosure:
    """Return the enclosure or raise ``FeedError`` naming the offending field."""
    if not isinstance(url, str) or not url.strip():
        raise FeedError(f"{lesson_id}: audio_url must be a non-empty URL for an approved episode")
    if not isinstance(length, int) or isinstance(length, bool) or length <= 0:
        raise FeedError(f"{lesson_id}: audio_bytes must be a positive integer (got {length!r})")
    if not isinstance(duration, int) or isinstance(duration, bool) or duration <= 0:
        raise FeedError(
            f"{lesson_id}: duration_seconds must be a positive integer (got {duration!r})"
        )
    return Enclosure(url=url, byte_length=length, duration_seconds=duration)


@dataclass(frozen=True)
class Episode:
    """One permanent lesson, exactly as the manifest declares it."""

    lesson_id: str
    guid: str
    title: str
    description: str
    published: date
    source_rev: str
    recipe_version: str
    series: str
    learning_objective: str
    recall_question: str
    sources: tuple[str, ...]
    show_notes: tuple[tuple[str, str], ...]
    review_status: str
    audio_url: str | None = None
    audio_bytes: int | None = None
    duration_seconds: int | None = None

    def __post_init__(self) -> None:
        """Validate the episode fields, raising ``FeedError`` on any violation."""
        if not isinstance(self.published, date) or isinstance(self.published, datetime):
            raise FeedError(f"{self.lesson_id}: published must be a calendar date")
        if self.guid != GUID_PREFIX + self.lesson_id:
            raise FeedError(
                f"{self.lesson_id}: guid must be {GUID_PREFIX + self.lesson_id!r}, got {self.guid!r}"
            )
        if self.review_status not in STATUSES:
            raise FeedError(f"{self.lesson_id}: review_status must be one of {STATUSES}")
        if self.series not in SERIES:
            raise FeedError(f"{self.lesson_id}: series must be one of {SERIES}")
        for name in ("title", "description", "source_rev", "recipe_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise FeedError(f"{self.lesson_id}: {name} must be a non-empty string")
        if not self.sources:
            raise FeedError(f"{self.lesson_id}: sources must list at least one public source")
        if self.review_status == APPROVED:
            _require_enclosure(
                self.lesson_id, self.audio_url, self.audio_bytes, self.duration_seconds
            )


def _text(entry: dict[str, Any], key: str, where: str) -> str:
    """Return ``entry[key]`` as a non-empty string or raise ``FeedError``."""
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise FeedError(f"{where}: {key} must be a non-empty string")
    return value


def _text_tuple(entry: dict[str, Any], key: str, where: str) -> tuple[str, ...]:
    """Return a list of non-empty strings from ``entry[key]`` as a tuple."""
    value = entry.get(key)
    if not isinstance(value, list) or not value:
        raise FeedError(f"{where}: {key} must be a non-empty list")
    items = tuple(_text({key: item}, key, where) for item in value)
    return items


def _show_notes(entry: dict[str, Any], where: str) -> tuple[tuple[str, str], ...]:
    """Return ``show_notes_links`` as ``(title, url)`` pairs."""
    value = entry.get("show_notes_links")
    if not isinstance(value, list):
        raise FeedError(f"{where}: show_notes_links must be a list")
    links: list[tuple[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            raise FeedError(f"{where}: each show_notes_links entry must be a mapping")
        links.append((_text(item, "title", where), _text(item, "url", where)))
    return tuple(links)


def _published(entry: dict[str, Any], where: str) -> date:
    """Return ``published`` as a ``date``, accepting YAML dates and ISO strings."""
    value = entry.get("published")
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError as exc:
            raise FeedError(f"{where}: published must be an ISO date, got {value!r}") from exc
    if not isinstance(value, date):
        raise FeedError(f"{where}: published must be an ISO date, got {value!r}")
    return value


def _optional_int(entry: dict[str, Any], key: str, where: str) -> int | None:
    """Return ``entry[key]`` as an ``int`` or ``None``; ``bool`` is not an integer here."""
    value = entry.get(key)
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise FeedError(f"{where}: {key} must be an integer or null, got {value!r}")
    return value


def _parse_episode(entry: object, index: int) -> Episode:
    """Turn one manifest mapping into an ``Episode``."""
    if not isinstance(entry, dict):
        raise FeedError(f"episodes.yaml: episode {index} must be a mapping")
    missing = [key for key in REQUIRED_KEYS if key not in entry]
    if missing:
        raise FeedError(f"episodes.yaml: episode {index} is missing {missing}")
    lesson_id = _text(entry, "lesson_id", f"episodes.yaml: episode {index}")
    return Episode(
        lesson_id=lesson_id,
        guid=_text(entry, "guid", lesson_id),
        title=_text(entry, "title", lesson_id),
        description=_text(entry, "description", lesson_id),
        published=_published(entry, lesson_id),
        source_rev=_text(entry, "source_rev", lesson_id),
        recipe_version=_text(entry, "recipe_version", lesson_id),
        series=_text(entry, "series", lesson_id),
        learning_objective=_text(entry, "learning_objective", lesson_id),
        recall_question=_text(entry, "recall_question", lesson_id),
        sources=_text_tuple(entry, "sources", lesson_id),
        show_notes=_show_notes(entry, lesson_id),
        review_status=_text(entry, "review_status", lesson_id),
        audio_url=entry.get("audio_url"),
        audio_bytes=_optional_int(entry, "audio_bytes", lesson_id),
        duration_seconds=_optional_int(entry, "duration_seconds", lesson_id),
    )


def load_episodes(path: Path) -> tuple[Episode, ...]:
    """Load and validate the manifest, refusing anything the builder cannot render."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise FeedError(f"{path}: expected a non-empty list of episodes")
    episodes = tuple(_parse_episode(entry, index) for index, entry in enumerate(raw))
    _require_unique_lesson_ids(path, episodes)
    return episodes


def _require_unique_lesson_ids(path: Path, episodes: Sequence[Episode]) -> None:
    """Refuse a manifest that names one lesson twice.

    A ``lesson_id`` fixes the guid, the bucket object key and the released date, so two
    entries sharing one would both claim a lesson the feed can only publish once.
    """
    seen: set[str] = set()
    for episode in episodes:
        if episode.lesson_id in seen:
            raise FeedError(f"{path}: duplicate lesson_id: {episode.lesson_id}")
        seen.add(episode.lesson_id)


def _require_public(episode: Episode, allowlist: SourceAllowlist) -> None:
    """Fail closed unless every source and show-note link is on the public allowlist."""
    for url in episode.sources:
        allowlist.require(url)
    for _, url in episode.show_notes:
        allowlist.require(url)


def _pubdate(day: date) -> str:
    """Render ``day`` as an RFC 2822 date in UTC, with no time-of-day variance."""
    return format_datetime(datetime.combine(day, time(), tzinfo=UTC))


def _duration(seconds: int) -> str:
    """Render ``seconds`` as ``MM:SS`` or ``H:MM:SS``."""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _item(episode: Episode) -> list[str]:
    """Render one ``<item>`` with the RSS 2.0 and Apple Podcasts fields Apple requires."""
    enclosure = _require_enclosure(
        episode.lesson_id, episode.audio_url, episode.audio_bytes, episode.duration_seconds
    )
    return [
        "    <item>",
        f"      <title>{escape(episode.title)}</title>",
        f"      <description>{escape(episode.description)}</description>",
        f"      <pubDate>{_pubdate(episode.published)}</pubDate>",
        f'      <guid isPermaLink="false">{escape(episode.guid)}</guid>',
        f"      <itunes:duration>{_duration(enclosure.duration_seconds)}</itunes:duration>",
        "      <enclosure"
        f" url={quoteattr(enclosure.url)}"
        f' length="{enclosure.byte_length}"'
        ' type="audio/mpeg"/>',
        "    </item>",
    ]


def render_feed(
    episodes: Sequence[Episode],
    allowlist: SourceAllowlist,
    channel: Channel = CHANNEL,
    *,
    as_of: date | None = None,
) -> str:
    """Render approved episodes, ordered by date then lesson id.

    With ``as_of``, episodes published after that date are validated but withheld.
    """
    if not episodes:
        raise FeedError("cannot render a feed from an empty manifest")
    for episode in episodes:
        _require_public(episode, allowlist)
    visible = [episode for episode in episodes if as_of is None or episode.published <= as_of]
    approved = sorted(
        (episode for episode in visible if episode.review_status == APPROVED),
        key=lambda episode: (episode.published, episode.lesson_id),
    )
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">',
        "  <channel>",
        f"    <title>{escape(channel.title)}</title>",
        f"    <link>{escape(channel.link)}</link>",
        f"    <language>{escape(channel.language)}</language>",
        f"    <description>{escape(channel.description)}</description>",
        f"    <itunes:author>{escape(channel.author)}</itunes:author>",
        f"    <itunes:category text={quoteattr(channel.category)}/>",
        f"    <itunes:explicit>{'true' if channel.explicit else 'false'}</itunes:explicit>",
        f"    <itunes:image href={quoteattr(channel.image)}/>",
    ]
    if visible:  # A queue that has not started yet publishes an empty, undated channel.
        latest = max(episode.published for episode in visible)
        lines.append(f"    <lastBuildDate>{_pubdate(latest)}</lastBuildDate>")
    for episode in approved:
        lines.extend(_item(episode))
    lines.extend(["  </channel>", "</rss>", ""])
    return "\n".join(lines)
