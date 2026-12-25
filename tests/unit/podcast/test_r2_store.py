"""Hosted podcast audio on Cloudflare R2 is verified byte-for-byte before it publishes (#6275).

Every check here runs against a fake session: no unit test reaches the network, and a
refusal must happen before any request is sent.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
import requests
import yaml

from scripts.podcast import check_hosted_audio
from src.tools.podcast import r2_store
from src.tools.podcast.feed import APPROVED, DRAFT, Episode, FeedError, load_episodes
from src.tools.podcast.r2_store import (
    R2_ENV_VARS,
    AudioVerificationError,
    R2Config,
    R2StoreError,
    load_config,
    object_key,
    public_url,
    verify_episode_audio,
    verify_hosted_audio,
)

pytestmark = pytest.mark.unit

BASE_URL = "https://audio.affinedrift.test/podcast"
LESSON_ID = "ep001-upstreamdrift-putting-core"
URL = f"{BASE_URL}/episodes/{LESSON_ID}.mp3"
ACCESS_ID = "r2-test-access-key-id"
ACCESS_VALUE = "r2-test-secret-access-key-value"
HOSTED_BYTES = 4_200_000
GOOD_HEADERS = {"Content-Range": f"bytes 0-1/{HOSTED_BYTES}", "Content-Type": "audio/mpeg"}


class FakeSession(requests.Session):
    """Answer every GET with one canned response, recording what was requested."""

    def __init__(self, status: int = 206, headers: dict[str, str] | None = None) -> None:
        super().__init__()
        self.status = status
        self.reply_headers = GOOD_HEADERS if headers is None else headers
        self.calls: list[tuple[str, dict]] = []

    def get(self, url, **kwargs):  # type: ignore[no-untyped-def, override]
        self.calls.append((url, kwargs))
        response = requests.Response()
        response.status_code = self.status
        response.raw = BytesIO()
        response.headers.update(self.reply_headers)
        return response


class UnreachableSession(FakeSession):
    """Fail every request the way a dead host does."""

    def get(self, url, **kwargs):  # type: ignore[no-untyped-def, override]
        self.calls.append((url, kwargs))
        raise requests.ConnectionError("name or service not known")


def _env(**overrides: str | None) -> dict[str, str]:
    """Return a complete R2 environment; ``None`` removes a variable."""
    values = {
        "R2_ACCOUNT_ID": "abc123account",
        "R2_ACCESS_KEY_ID": ACCESS_ID,
        "R2_SECRET_ACCESS_KEY": ACCESS_VALUE,
        "R2_BUCKET": "affinedrift-podcast",
        "R2_PUBLIC_BASE_URL": BASE_URL,
    }
    for key, value in overrides.items():
        if value is None:
            values.pop(key)
        else:
            values[key] = value
    return values


def _config(**overrides: object) -> R2Config:
    base = R2Config(
        account_id="abc123account",
        access_key_id=ACCESS_ID,
        secret_access_key=ACCESS_VALUE,
        bucket="affinedrift-podcast",
        public_base_url=BASE_URL,
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def _episode(**overrides: object) -> Episode:
    base = Episode(
        lesson_id=LESSON_ID,
        guid=f"urn:affinedrift:podcast:{LESSON_ID}",
        title="Putting Roll Models",
        description="Why one shared putting core beats eleven private copies.",
        published=date(2026, 12, 22),
        source_rev="e407c4b0fa7b02fb3654ab62e4bb1ae4abad74f9",
        recipe_version="r1",
        series="affinedrift",
        learning_objective="Explain the shared putting core.",
        recall_question="What does one putting core replace?",
        sources=("https://affinedrift.com/articles/putting-roll-models.html",),
        show_notes=(("Hosted audio", URL),),
        review_status=APPROVED,
        audio_url=URL,
        audio_bytes=HOSTED_BYTES,
        duration_seconds=612,
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def _manifest(tmp_path: Path, *episodes: Episode) -> Path:
    """Write ``episodes`` as an episodes.yaml and return its path."""
    entries = []
    for episode in episodes:
        entry = asdict(episode)
        pairs = entry.pop("show_notes")
        entry["show_notes_links"] = [{"title": title, "url": url} for title, url in pairs]
        entries.append(entry)
    path = tmp_path / "episodes.yaml"
    path.write_text(yaml.safe_dump(entries, sort_keys=False), encoding="utf-8")
    return path


def test_object_key_is_deterministic_and_derived_from_the_lesson_id() -> None:
    assert object_key(LESSON_ID) == object_key(LESSON_ID) == f"episodes/{LESSON_ID}.mp3"


@pytest.mark.parametrize(
    "lesson_id",
    [
        "",
        "..",
        "../secret",
        "ep001/up/../../secret",
        "ep001\\..\\secrets",
        "ep001 two",
        "EP001-upstreamdrift",
        "ep01-upstreamdrift",
        "époquée",
        "ep001-upstreamdrift.",
    ],
)
def test_a_lesson_id_that_could_escape_the_bucket_is_refused(lesson_id: str) -> None:
    with pytest.raises(R2StoreError, match="lesson_id"):
        object_key(lesson_id)


@pytest.mark.parametrize("base", [BASE_URL, BASE_URL + "/", BASE_URL + "//"])
def test_public_url_joins_base_and_key_with_exactly_one_slash(base: str) -> None:
    assert public_url(_config(public_base_url=base), LESSON_ID) == URL


def test_public_url_refuses_a_base_that_is_not_https() -> None:
    with pytest.raises(R2StoreError, match="R2_PUBLIC_BASE_URL"):
        _config(public_base_url="http://audio.affinedrift.test")


@pytest.mark.parametrize("missing", R2_ENV_VARS)
def test_every_required_environment_variable_is_demanded_by_name(missing: str) -> None:
    with pytest.raises(R2StoreError, match=missing):
        load_config(_env(**{missing: None}))


def test_a_blank_environment_variable_is_treated_as_missing() -> None:
    with pytest.raises(R2StoreError, match="R2_BUCKET"):
        load_config(_env(R2_BUCKET="   "))


def test_config_refusals_never_echo_a_credential() -> None:
    for missing in R2_ENV_VARS:
        with pytest.raises(R2StoreError) as excinfo:
            load_config(_env(**{missing: ""}))
        assert ACCESS_VALUE not in str(excinfo.value)
        assert ACCESS_ID not in str(excinfo.value)


def test_a_loaded_config_hides_its_credentials_from_repr() -> None:
    config = load_config(_env())
    assert ACCESS_VALUE not in repr(config)
    assert ACCESS_VALUE not in str(config)
    assert ACCESS_ID not in repr(config)


@pytest.mark.parametrize(
    "base",
    ["https://", "https://user:pw@audio.affinedrift.test", "audio.affinedrift.test", "https://a b"],
)
def test_config_refuses_a_public_base_url_that_is_not_a_plain_https_origin(base: str) -> None:
    with pytest.raises(R2StoreError, match="R2_PUBLIC_BASE_URL"):
        load_config(_env(R2_PUBLIC_BASE_URL=base))


def test_verified_object_returns_the_declared_length_the_host_confirms() -> None:
    session = FakeSession()
    assert verify_hosted_audio(URL, HOSTED_BYTES, session) == HOSTED_BYTES
    [(url, kwargs)] = session.calls
    assert url == URL
    assert kwargs["headers"]["Range"] == "bytes=0-1"
    assert kwargs["allow_redirects"] is False


@pytest.mark.parametrize("expected_bytes", [0, -1, True, False, "4200000", None, 1.5])
def test_a_declared_length_that_is_not_a_positive_int_is_refused_without_a_request(
    expected_bytes: object,
) -> None:
    session = FakeSession()
    with pytest.raises(AudioVerificationError, match="zero-length|positive integer"):
        verify_hosted_audio(URL, expected_bytes, session)  # type: ignore[arg-type]
    assert session.calls == []


@pytest.mark.parametrize(
    "url",
    [
        "http://audio.affinedrift.test/a.mp3",
        "s3://affinedrift-podcast/ep001.mp3",
        "https://",
        "https://audio.affinedrift.test@evil.test/a.mp3",
        "https://áudio.affinedrift.test/a.mp3",
        "https://audio.affinedrift.test/a b.mp3",
        "https://audio.affinedrift.test/a\nb.mp3",
    ],
)
def test_an_unsafe_url_is_refused_before_requests_sees_it(url: str) -> None:
    session = FakeSession()
    with pytest.raises(AudioVerificationError):
        verify_hosted_audio(url, HOSTED_BYTES, session)
    assert session.calls == []


@pytest.mark.parametrize(
    ("status", "headers", "reason"),
    [
        (404, {}, "HTTP 404"),
        (302, {"Location": "https://elsewhere.test/a.mp3"}, "HTTP 302"),
        (200, {"Content-Type": "audio/mpeg", "Content-Length": str(HOSTED_BYTES)}, "HTTP 200"),
        (206, {"Content-Range": "bytes 0-1/999", "Content-Type": "audio/mpeg"}, "host serves"),
        (206, {**GOOD_HEADERS, "Content-Range": "bytes 0-1/*"}, "Content-Range"),
        (206, {"Content-Type": "audio/mpeg"}, "Content-Range"),
        (206, {**GOOD_HEADERS, "Content-Type": "text/html"}, "text/html"),
    ],
)
def test_a_host_that_disagrees_with_the_declared_length_refuses_publish(
    status: int, headers: dict[str, str], reason: str
) -> None:
    with pytest.raises(AudioVerificationError, match=reason):
        verify_hosted_audio(URL, HOSTED_BYTES, FakeSession(status, headers))


def test_a_network_failure_is_a_refusal_not_a_pass() -> None:
    with pytest.raises(AudioVerificationError, match="request failed"):
        verify_hosted_audio(URL, HOSTED_BYTES, UnreachableSession())


def test_byte_length_mismatch_names_both_numbers() -> None:
    session = FakeSession(206, {"Content-Range": "bytes 0-1/123", "Content-Type": "audio/mpeg"})
    with pytest.raises(AudioVerificationError, match=r"feed says .* bytes, host serves"):
        verify_hosted_audio(URL, 999, session)


def test_verification_delegates_to_the_single_shared_probe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, int]] = []

    def probe(url: str, length: int, session: requests.Session) -> str | None:
        seen.append((url, length))
        assert isinstance(session, FakeSession)
        return None

    monkeypatch.setattr(r2_store, "hosted_audio_error", probe)
    assert verify_hosted_audio(URL, 7, FakeSession()) == 7
    assert seen == [(URL, 7)]


def test_a_url_that_is_not_a_string_is_refused_without_a_request() -> None:
    session = FakeSession()
    with pytest.raises(AudioVerificationError, match="must be a string"):
        verify_hosted_audio(None, HOSTED_BYTES, session)  # type: ignore[arg-type]
    assert session.calls == []


def test_episode_verification_requires_the_manifest_url_to_be_the_bucket_object() -> None:
    session = FakeSession()
    foreign = _episode(audio_url="https://someone-elses-bucket.test/ep001.mp3")
    with pytest.raises(AudioVerificationError, match="not the configured host"):
        verify_episode_audio(foreign, _config(), session)
    assert session.calls == []


def test_episode_verification_refuses_a_forged_byte_length() -> None:
    with pytest.raises(AudioVerificationError, match="host serves"):
        verify_episode_audio(_episode(audio_bytes=1_000), _config(), FakeSession())


def test_episode_verification_accepts_the_verified_triple_and_is_idempotent() -> None:
    session = FakeSession()
    episode = _episode()
    assert verify_episode_audio(episode, _config(), session) == HOSTED_BYTES
    assert verify_episode_audio(episode, _config(), session) == HOSTED_BYTES
    assert len(session.calls) == 2


@pytest.mark.parametrize(
    "overrides",
    [
        {"review_status": DRAFT},
        {"review_status": DRAFT, "audio_url": None, "audio_bytes": None},
    ],
)
def test_episode_verification_refuses_an_unapproved_entry(overrides: dict[str, object]) -> None:
    with pytest.raises(R2StoreError, match="approved"):
        verify_episode_audio(_episode(**overrides), _config(), FakeSession())


def test_episode_verification_refuses_a_record_that_is_not_an_episode() -> None:
    session = FakeSession()
    with pytest.raises(R2StoreError, match="must be an Episode"):
        verify_episode_audio({"lesson_id": LESSON_ID}, _config(), session)  # type: ignore[arg-type]
    assert session.calls == []


def test_duplicate_lesson_ids_in_the_manifest_are_refused(tmp_path: Path) -> None:
    path = _manifest(tmp_path, _episode(), _episode())
    with pytest.raises(FeedError, match=f"duplicate lesson_id: {LESSON_ID}"):
        load_episodes(path)


def test_distinct_lesson_ids_still_load(tmp_path: Path) -> None:
    second = _episode(
        lesson_id="ep002-upstreamdrift-grf",
        guid="urn:affinedrift:podcast:ep002-upstreamdrift-grf",
        title="Ground Reaction Forces",
    )
    loaded = load_episodes(_manifest(tmp_path, _episode(), second))
    assert [episode.lesson_id for episode in loaded] == [LESSON_ID, "ep002-upstreamdrift-grf"]


@pytest.fixture
def r2_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point every R2 variable at fakes so the CLI never reads a real credential."""
    for name, value in _env().items():
        monkeypatch.setenv(name, value)


def test_cli_reports_a_host_that_disagrees_and_exits_one(
    tmp_path: Path,
    r2_environment: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    session = FakeSession(206, {"Content-Range": "bytes 0-1/999", "Content-Type": "audio/mpeg"})
    code = check_hosted_audio.main(["--manifest", str(_manifest(tmp_path, _episode()))], session)
    assert code == 1
    err = capsys.readouterr().err
    assert LESSON_ID in err and "host serves" in err
    assert ACCESS_VALUE not in err and ACCESS_ID not in err


def test_cli_passes_when_the_host_matches_the_manifest(
    tmp_path: Path, r2_environment: None, capsys: pytest.CaptureFixture[str]
) -> None:
    path = str(_manifest(tmp_path, _episode()))
    assert check_hosted_audio.main(["--manifest", path], FakeSession()) == 0
    assert capsys.readouterr().err == ""


def test_cli_skips_unapproved_episodes_without_a_request(
    tmp_path: Path, r2_environment: None
) -> None:
    session = FakeSession()
    draft = _episode(review_status=DRAFT, audio_url=None, audio_bytes=None, duration_seconds=None)
    assert check_hosted_audio.main(["--manifest", str(_manifest(tmp_path, draft))], session) == 0
    assert session.calls == []


def test_cli_exits_one_on_an_unreadable_manifest(tmp_path: Path, r2_environment: None) -> None:
    assert check_hosted_audio.main(["--manifest", str(tmp_path / "missing.yaml")]) == 1
