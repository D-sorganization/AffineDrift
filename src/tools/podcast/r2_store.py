"""Cloudflare R2 hosting contracts for approved podcast episodes (#6275, deliverable 2).

The manifest declares what an episode claims about its hosted MP3; this module is the place
that asks the host. :func:`verify_hosted_audio` delegates the wire check to
:func:`src.tools.check_podcast_enclosures.hosted_audio_error`, the same probe the deploy gate
already runs, so one object is verified by exactly one implementation instead of a second
verifier that could disagree with the first. Every doubt raises: a refused verification never
returns a best-effort pass, and no request leaves for a URL this module will not vouch for.

Bucket keys derive from ``lesson_id`` alone, so re-rendering a lesson lands on the same
immutable object rather than a new one. Credentials come from the environment only, are
never written to a file, log, manifest or feed, and are hidden from ``repr`` so an accidental
traceback cannot publish one.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import requests

from src.tools.check_podcast_enclosures import hosted_audio_error
from src.tools.podcast.feed import APPROVED, Episode

CONFIG_FIELDS = {
    "R2_ACCOUNT_ID": "account_id",
    "R2_ACCESS_KEY_ID": "access_key_id",
    "R2_SECRET_ACCESS_KEY": "secret_access_key",
    "R2_BUCKET": "bucket",
    "R2_PUBLIC_BASE_URL": "public_base_url",
}
R2_ENV_VARS = tuple(CONFIG_FIELDS)
_VARIABLE_BY_FIELD = {member: variable for variable, member in CONFIG_FIELDS.items()}
OBJECT_PREFIX = "episodes"
_SAFE_LESSON_ID = re.compile(r"^ep[0-9]{3}-[a-z0-9]+(?:-[a-z0-9]+)*$")


class R2StoreError(ValueError):
    """Raised when R2 configuration, an object key, or a publish request breaks its contract."""


class AudioVerificationError(R2StoreError):
    """Raised when the host does not confirm the audio the manifest says is there."""


@dataclass(frozen=True)
class R2Config:
    """One bucket and its public origin; the two credentials are hidden from ``repr``."""

    account_id: str
    access_key_id: str = field(repr=False)
    secret_access_key: str = field(repr=False)
    bucket: str
    public_base_url: str

    def __post_init__(self) -> None:
        """Refuse a missing piece or a public origin that is not plain HTTPS."""
        for member in ("account_id", "access_key_id", "secret_access_key", "bucket"):
            value = getattr(self, member)
            if not isinstance(value, str) or not value.strip():
                raise R2StoreError(
                    f"R2 config: {_VARIABLE_BY_FIELD[member]} must be a non-empty string"
                )
        problem = _url_problem(self.public_base_url)
        if problem is not None:
            raise R2StoreError(f"R2 config: R2_PUBLIC_BASE_URL {problem}: {self.public_base_url!r}")


def load_config(env: Mapping[str, str] | None = None) -> R2Config:
    """Return the bucket config from ``env`` (default ``os.environ``), naming any gap.

    This is the startup gate: it runs before any upload or request, and a refusal names the
    variable only, never its value.
    """
    source = os.environ if env is None else env
    values: dict[str, str] = {}
    for variable, member in CONFIG_FIELDS.items():
        try:
            values[member] = source[variable]
        except KeyError:
            raise R2StoreError(
                f"{variable} is not set; R2 hosting needs {', '.join(R2_ENV_VARS)}"
            ) from None
    return R2Config(**values)


def object_key(lesson_id: str) -> str:
    """Return the immutable bucket key for ``lesson_id``, which is its only input."""
    if not isinstance(lesson_id, str) or _SAFE_LESSON_ID.fullmatch(lesson_id) is None:
        raise R2StoreError(f"lesson_id {lesson_id!r} is not a safe object key")
    return f"{OBJECT_PREFIX}/{lesson_id}.mp3"


def public_url(config: R2Config, lesson_id: str) -> str:
    """Return the public HTTPS URL that serves ``lesson_id`` from ``config``'s bucket."""
    return f"{config.public_base_url.rstrip('/')}/{object_key(lesson_id)}"


def _url_problem(url: object) -> str | None:
    """Return why this URL must not be handed to ``requests``, or ``None`` if it may be.

    ``requests`` silently drops tab and newline characters from a URL and will idna-encode a
    non-ASCII host, so a name that reads as one bucket can be fetched from another. Those
    rewrites are refused here instead of being discovered by the response.
    """
    if not isinstance(url, str):
        return f"must be a string, got {url!r}"
    if any(ord(char) <= 0x20 or ord(char) == 0x7F for char in url):
        return "contains whitespace or a control character"
    parts = urlsplit(url)
    if parts.scheme != "https":
        return f"must use https, got {parts.scheme!r}"
    if "@" in parts.netloc:
        return "must not carry userinfo"
    host = parts.hostname
    if not host or not host.isascii() or "." not in host:
        return f"must name an ASCII host, got {host!r}"
    return None


def verify_hosted_audio(url: str, expected_bytes: object, session: requests.Session) -> int:
    """Return ``expected_bytes`` once the host has confirmed exactly that object.

    The host must honour a two-byte range request with HTTP 206, serve ``audio/mpeg``, and
    report a total length equal to ``expected_bytes``; anything else raises.
    """
    if (
        isinstance(expected_bytes, bool)
        or not isinstance(expected_bytes, int)
        or expected_bytes <= 0
    ):
        raise AudioVerificationError(
            f"{url}: audio byte length must be a positive integer (got {expected_bytes!r}); "
            "a zero-length MP3 never publishes"
        )
    problem = _url_problem(url)
    if problem is not None:
        raise AudioVerificationError(f"refusing to request {url!r}: {problem}")
    reason = hosted_audio_error(url, expected_bytes, session)
    if reason is not None:
        raise AudioVerificationError(f"{url}: {reason}")
    return expected_bytes


def verify_episode_audio(episode: Episode, config: R2Config, session: requests.Session) -> int:
    """Return the verified byte length of ``episode``'s audio, refusing a disagreeing host.

    The manifest is treated as an assertion, never as proof: the URL must be the one this
    bucket serves for the lesson id and the length must be what the host reports.
    """
    if not isinstance(episode, Episode):
        raise R2StoreError(f"episode must be an Episode, got {episode!r}")
    if episode.review_status != APPROVED:
        raise R2StoreError(
            f"{episode.lesson_id}: only approved episodes have hosted audio to verify"
        )
    expected_url = public_url(config, episode.lesson_id)
    if episode.audio_url != expected_url:
        raise AudioVerificationError(
            f"{episode.lesson_id}: audio_url {episode.audio_url!r} is not the configured host "
            f"{expected_url!r}"
        )
    return verify_hosted_audio(expected_url, episode.audio_bytes, session)
