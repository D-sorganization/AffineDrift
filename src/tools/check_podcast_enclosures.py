#!/usr/bin/env python3
"""Verify that every episode in a podcast feed points at playable hosted audio.

Each enclosure must be served directly over HTTPS as ``audio/mpeg``, honour byte
ranges (podcast players seek with them), and be exactly as long as the feed says.

Usage::

    python3 -m src.tools.check_podcast_enclosures --feed _site/podcast/feed.xml
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from pathlib import Path

import requests
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.tools.utils import setup_logging

logger = setup_logging(__name__)

AUDIO_TYPE = "audio/mpeg"
TIMEOUT_SECONDS = 30
_CONTENT_RANGE = re.compile(r"bytes 0-1/([0-9]+)")
_POSITIVE_INTEGER = re.compile(r"[1-9][0-9]*")


def hosted_audio_error(url: str, length: int, session: requests.Session) -> str | None:
    """Return why the hosted file does not match the feed, or ``None`` if it does.

    This is the repository's one podcast audio verifier: the deploy gate below and
    ``src.tools.podcast.r2_store`` both call it, so a bucket object is never judged by two
    implementations that could disagree about what "verified" means.
    """
    try:
        with session.get(
            url,
            headers={"Range": "bytes=0-1", "Accept-Encoding": "identity"},
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
            stream=True,
        ) as response:
            status, headers = response.status_code, response.headers
    except requests.RequestException as exc:
        return f"request failed: {exc}"
    if status != requests.codes.partial_content:
        return f"expected HTTP 206 for a byte-range request, got HTTP {status}"
    content_type = headers.get("Content-Type", "").partition(";")[0].strip().lower()
    if content_type != AUDIO_TYPE:
        return f"expected Content-Type {AUDIO_TYPE}, got {content_type!r}"
    content_range = headers.get("Content-Range", "")
    match = _CONTENT_RANGE.fullmatch(content_range)
    if match is None:
        return f"unusable Content-Range {content_range!r}"
    if int(match[1]) != length:
        return f"feed says {length} bytes, host serves {match[1]}"
    return None


def check_feed(xml: str, session: requests.Session) -> list[str]:
    """Return one error for each episode whose enclosure is malformed or not as hosted.

    Raises:
        ValueError: If ``xml`` is not an RSS document with a channel.
    """
    try:
        root = ElementTree.fromstring(xml)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise ValueError(f"not parseable XML: {exc}") from exc
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("not an RSS feed with a channel")

    errors = []
    for number, item in enumerate(root.findall("channel/item"), start=1):
        enclosures = item.findall("enclosure")
        if len(enclosures) != 1:
            errors.append(f"item {number}: expected one enclosure, found {len(enclosures)}")
            continue
        url, length, mime = (enclosures[0].get(key, "") for key in ("url", "length", "type"))
        error: str | None
        if not url.startswith("https://"):
            error = "enclosure URL must use https"
        elif not _POSITIVE_INTEGER.fullmatch(length):
            error = f"enclosure length must be a positive integer, got {length!r}"
        elif mime != AUDIO_TYPE:
            error = f"enclosure type must be {AUDIO_TYPE}, got {mime!r}"
        else:
            error = hosted_audio_error(url, int(length), session)
        if error:
            errors.append(f"item {number} ({url}): {error}")
    return errors


def retrying_session() -> requests.Session:
    """Return a session that rides out brief network and server failures."""
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def main(argv: Sequence[str] | None = None) -> int:
    """Return 1 if the feed is unreadable or any enclosure fails verification."""
    parser = argparse.ArgumentParser(description="Verify hosted podcast audio against its feed")
    parser.add_argument("--feed", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        with retrying_session() as session:
            errors = check_feed(args.feed.read_text(encoding="utf-8"), session)
    except (OSError, ValueError) as exc:
        logger.error("Cannot check podcast feed %s: %s", args.feed, exc)
        return 1
    for error in errors:
        logger.error("Podcast audio check failed: %s", error)
    if not errors:
        logger.info("Every podcast enclosure in %s matches its hosted audio.", args.feed)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
