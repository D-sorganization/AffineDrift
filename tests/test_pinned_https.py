"""Tests for scripts/pinned_https.py and the two checks that fetch through it."""

from __future__ import annotations

import io
import urllib.error
from email.message import Message

import pytest

from scripts import (
    check_companion_launcher_freshness,
    check_upstreamdrift_readme_parity,
    pinned_https,
)
from scripts.pinned_https import GITHUB_RAW_HOST, read_pinned_https

COMMIT = "a" * 40


class _Response(io.BytesIO):
    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """URLs that reached ``urlopen``; no test touches the network."""
    urls: list[str] = []

    def fake_urlopen(url: str, timeout: float) -> _Response:
        urls.append(url)
        return _Response(b'{"tiles": [{"id": "golf"}]}')

    monkeypatch.setattr(pinned_https.urllib.request, "urlopen", fake_urlopen)
    return urls


@pytest.mark.unit
def test_an_https_url_on_the_pinned_host_is_fetched(opened: list[str]) -> None:
    url = f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{COMMIT}/README.md"

    assert read_pinned_https(url, host=GITHUB_RAW_HOST) == b'{"tiles": [{"id": "golf"}]}'
    assert opened == [url]


@pytest.mark.unit
@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        f"http://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/x/README.md",
        f"ftp://{GITHUB_RAW_HOST}/x",
        "https://example.invalid/README.md",
        f"https://{GITHUB_RAW_HOST}.example.invalid/README.md",
        f"https://user@{GITHUB_RAW_HOST}/README.md",
        f"https://{GITHUB_RAW_HOST}:8443/README.md",
        f"HTTPS://{GITHUB_RAW_HOST.upper()}@example.invalid/x",
        "",
    ],
)
def test_any_other_scheme_or_host_is_refused_before_a_request(url: str, opened: list[str]) -> None:
    with pytest.raises(ValueError, match="refusing to fetch"):
        read_pinned_https(url, host=GITHUB_RAW_HOST)

    assert opened == []


@pytest.mark.unit
def test_both_checks_fetch_only_from_the_pinned_host(opened: list[str]) -> None:
    assert check_companion_launcher_freshness.launcher_tile_ids(COMMIT) == {"golf"}
    assert check_upstreamdrift_readme_parity.fetch_readme(COMMIT).startswith("{")

    assert len(opened) == 2
    assert all(
        url.startswith(f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{COMMIT}/")
        for url in opened
    )


@pytest.mark.unit
@pytest.mark.parametrize("commit", ["../../../evil", "x@example.invalid/", "main"])
def test_a_commit_that_is_not_a_sha_never_reaches_the_network(
    commit: str, opened: list[str]
) -> None:
    with pytest.raises(ValueError):
        check_companion_launcher_freshness.launcher_tile_ids(commit)
    with pytest.raises(ValueError):
        check_upstreamdrift_readme_parity.fetch_readme(commit)

    assert opened == []


URL = f"https://{GITHUB_RAW_HOST}/D-sorganization/UpstreamDrift/{COMMIT}/README.md"


def _http_error(url: str, status: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    """Build an ``HTTPError`` carrying an optional ``Retry-After`` header."""
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(url, status, "error", headers, None)


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Delays the retry loop asked for; no test waits."""
    recorded: list[float] = []
    monkeypatch.setattr(pinned_https.time, "sleep", recorded.append)
    return recorded


def _sequence_urlopen(
    monkeypatch: pytest.MonkeyPatch, failures: list[urllib.error.HTTPError]
) -> list[str]:
    """Answer ``failures`` in order, then one successful body; return the requested URLs."""
    calls: list[str] = []
    pending = list(failures)

    def fake_urlopen(url: str, timeout: float) -> _Response:
        calls.append(url)
        if pending:
            raise pending.pop(0)
        return _Response(b"body")

    monkeypatch.setattr(pinned_https.urllib.request, "urlopen", fake_urlopen)
    return calls


@pytest.mark.unit
def test_a_rate_limited_fetch_is_retried_after_its_retry_after_delay(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float]
) -> None:
    """A 429 is transient, so the fetch waits the advertised delay and succeeds."""
    calls = _sequence_urlopen(monkeypatch, [_http_error(URL, 429, retry_after="3")])

    assert read_pinned_https(URL, host=GITHUB_RAW_HOST) == b"body"
    assert calls == [URL, URL]
    assert sleeps == [3.0]


@pytest.mark.unit
def test_a_retry_after_beyond_the_cap_is_clamped(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float]
) -> None:
    """An hour-long ``Retry-After`` may not stall the check."""
    _sequence_urlopen(monkeypatch, [_http_error(URL, 429, retry_after="3600")])

    assert read_pinned_https(URL, host=GITHUB_RAW_HOST) == b"body"
    assert sleeps == [pinned_https.MAX_RETRY_DELAY_S]


@pytest.mark.unit
def test_a_persistent_rate_limit_raises_after_bounded_attempts(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float]
) -> None:
    """Three 429s in a row fail the fetch instead of looping forever."""
    throttled = [_http_error(URL, 429, retry_after="0") for _ in range(3)]
    calls = _sequence_urlopen(monkeypatch, throttled)

    with pytest.raises(urllib.error.HTTPError) as excinfo:
        read_pinned_https(URL, host=GITHUB_RAW_HOST, retry_delay=0.0)

    assert excinfo.value.code == 429
    assert calls == [URL, URL, URL]
    assert len(sleeps) == pinned_https.DEFAULT_ATTEMPTS - 1


@pytest.mark.unit
def test_a_not_found_response_is_never_retried(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float]
) -> None:
    """A 404 is a real absence, so it fails the fetch on the first answer."""
    calls = _sequence_urlopen(monkeypatch, [_http_error(URL, 404)])

    with pytest.raises(urllib.error.HTTPError) as excinfo:
        read_pinned_https(URL, host=GITHUB_RAW_HOST)

    assert excinfo.value.code == 404
    assert calls == [URL]
    assert sleeps == []


@pytest.mark.unit
@pytest.mark.parametrize(
    "kwargs",
    [
        {"attempts": 0},
        {"attempts": True},
        {"retry_delay": -1.0},
        {"retry_delay": False},
        {"retry_delay": float("nan")},
        {"retry_delay": float("inf")},
    ],
)
def test_an_impossible_retry_budget_is_refused_before_a_request(
    kwargs: dict[str, float], opened: list[str]
) -> None:
    with pytest.raises(ValueError):
        read_pinned_https(URL, host=GITHUB_RAW_HOST, **kwargs)  # type: ignore[arg-type]

    assert opened == []


@pytest.mark.unit
@pytest.mark.parametrize("retry_after", ["nan", "inf", "-inf"])
def test_a_non_finite_retry_after_falls_back_to_the_base_delay(
    monkeypatch: pytest.MonkeyPatch, sleeps: list[float], retry_after: str
) -> None:
    """A non-finite header must not turn the retry into a zero-delay loop."""
    _sequence_urlopen(monkeypatch, [_http_error(URL, 429, retry_after=retry_after)])

    assert read_pinned_https(URL, host=GITHUB_RAW_HOST) == b"body"
    assert sleeps == [pinned_https.DEFAULT_RETRY_DELAY_S]
