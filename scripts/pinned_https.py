"""Fetch from one named https host, and nothing else.

``urllib.request.urlopen`` also opens ``file:``, ``ftp:`` and plain ``http:`` URLs. A check
that builds its URL from repository data (a pinned commit, say) must not be steerable into
reading a local file or another host, so the scheme and the host are checked here, in one
place, before any request is made.

A rate limit or an upstream 5xx is a transient answer, not an absence: the read is retried
a bounded number of times, honouring ``Retry-After`` up to a cap, so a burst of CI checks
against raw.githubusercontent.com does not report a pinned path as missing.
"""

from __future__ import annotations

import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from src.tools.dbc_contracts import ContractError

GITHUB_RAW_HOST = "raw.githubusercontent.com"
DEFAULT_ATTEMPTS = 3
DEFAULT_RETRY_DELAY_S = 2.0
MAX_RETRY_DELAY_S = 10.0
RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})
# Live existence probes run inside CI's per-test ``--timeout`` (120 s), and one path's
# worst case is DEFAULT_ATTEMPTS * PROBE_TIMEOUT_S + (DEFAULT_ATTEMPTS - 1) *
# MAX_RETRY_DELAY_S = 65 s. The 60 s library default priced a single path at 200 s and
# lost the lane inside ``time.sleep`` (#6355), so probes bound the wait themselves.
PROBE_TIMEOUT_S = 15.0
_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


def require_commit_sha(commit: str) -> str:
    """Return ``commit`` when it is a full lowercase git SHA; raise ``ValueError`` otherwise."""
    if not isinstance(commit, str) or not _COMMIT_SHA.fullmatch(commit):
        raise ContractError(f"not a lowercase 40-character commit SHA: {commit!r}")
    return commit


def _retry_delay(error: urllib.error.HTTPError, attempt: int, base_delay: float) -> float:
    """Return the delay before retrying ``error``, clamped to ``MAX_RETRY_DELAY_S``."""
    header = error.headers.get("Retry-After") if error.headers is not None else None
    try:
        seconds = float(header) if header is not None else base_delay * attempt
    except (TypeError, ValueError):
        seconds = base_delay * attempt
    if not math.isfinite(seconds):
        seconds = base_delay * attempt
    return max(0.0, min(seconds, MAX_RETRY_DELAY_S))


def read_pinned_https(
    url: str,
    *,
    host: str,
    timeout: float = 60.0,
    attempts: int = DEFAULT_ATTEMPTS,
    retry_delay: float = DEFAULT_RETRY_DELAY_S,
) -> bytes:
    """Return the body of ``url``.

    Pre: ``url`` is ``https://<host>/...`` with no user, password or port; ``attempts`` is
    at least 1 and ``retry_delay`` is non-negative.
    Post: returns the body, or raises the ``HTTPError`` of the last attempt when a
    rate-limited or server-side answer never clears. A ``404`` is raised immediately.
    Raises ``ValueError`` before any request when the preconditions do not hold.
    """
    if (
        isinstance(attempts, bool)
        or attempts < 1
        or isinstance(retry_delay, bool)
        or not math.isfinite(retry_delay)
        or retry_delay < 0.0
    ):
        raise ValueError(f"invalid retry budget: attempts={attempts}, retry_delay={retry_delay}")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != host:
        raise ValueError(f"refusing to fetch {url!r}: only https://{host}/ is allowed")
    attempt = 0
    while True:
        attempt += 1
        try:
            # Scheme and host are pinned immediately above, so this is not an open-ended urlopen.
            with urllib.request.urlopen(url, timeout=timeout) as response:  # nosec B310
                body: bytes = response.read()
                return body
        except urllib.error.HTTPError as error:
            if error.code not in RETRYABLE_STATUS or attempt >= attempts:
                raise
            time.sleep(_retry_delay(error, attempt, retry_delay))
