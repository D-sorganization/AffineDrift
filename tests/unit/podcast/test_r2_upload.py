"""Tests for immutable Cloudflare R2 MP3 upload and post-upload verification (#6275)."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
import requests
import yaml

from scripts.podcast import upload_episode
from src.tools.podcast import episode_render as er
from src.tools.podcast import r2_upload
from src.tools.podcast.allowlist import SourceAllowlist
from src.tools.podcast.episode_script import load_script, render_review
from src.tools.podcast.r2_store import AudioVerificationError, R2Config, R2StoreError
from src.tools.podcast.r2_upload import (
    IMMUTABLE_CACHE_CONTROL,
    UploadReceipt,
    UploadRequest,
    sign_r2_put,
    upload_endpoint_url,
    upload_episode_audio,
)
from src.tools.podcast.source_passages import bind_passages
from src.tools.podcast.tts_render import SynthesisOutcome

pytestmark = pytest.mark.unit

ACCOUNT = "abc123account"
BUCKET = "affinedrift-podcast"
BASE_URL = "https://audio.affinedrift.test/podcast"
LESSON_ID = "ep002-shaft-rebound"
ACCESS_ID = "r2-test-access-key-id"
ACCESS_VALUE = "r2-test-secret-access-key-value"
SITE = "/articles/putting-roll-models.html"
CLAIM = "Eleven private putting models collapsed into one core."
FIXED_TIME = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
AUDIO_BYTES = b"ID3-fake-mp3-payload-bytes"


class FakeR2Session(requests.Session):
    """Record PUT uploads and answer GET verification probes without network access."""

    def __init__(
        self,
        *,
        put_status: int = 200,
        get_status: int = 206,
        get_headers: dict[str, str] | None = None,
        put_error: Exception | None = None,
    ) -> None:
        super().__init__()
        self.put_status = put_status
        self.get_status = get_status
        self.get_headers = get_headers
        self.put_error = put_error
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.uploaded: bytes | None = None

    def put(self, url: str, data: Any = None, **kwargs: Any) -> requests.Response:  # type: ignore[override]
        self.calls.append(("PUT", url, {"data": data, **kwargs}))
        if self.put_error is not None:
            raise self.put_error
        if isinstance(data, bytes):
            self.uploaded = data
        response = requests.Response()
        response.status_code = self.put_status
        response.raw = BytesIO()
        return response

    def get(self, url: str, **kwargs: Any) -> requests.Response:  # type: ignore[override]
        self.calls.append(("GET", url, kwargs))
        response = requests.Response()
        response.status_code = self.get_status
        response.raw = BytesIO()
        size = len(self.uploaded) if self.uploaded is not None else len(AUDIO_BYTES)
        headers = (
            {"Content-Range": f"bytes 0-1/{size}", "Content-Type": "audio/mpeg"}
            if self.get_headers is None
            else self.get_headers
        )
        response.headers.update(headers)
        return response


def _config(**overrides: str) -> R2Config:
    values = {
        "account_id": ACCOUNT,
        "access_key_id": ACCESS_ID,
        "secret_access_key": ACCESS_VALUE,
        "bucket": BUCKET,
        "public_base_url": BASE_URL,
    }
    values.update(overrides)
    return R2Config(**values)


def _reference_sigv4(
    config: R2Config, key: str, payload_sha256: str, headers: dict[str, str], when: datetime
) -> str:
    """Compute an independent AWS Signature Version 4 header for verification."""
    amz_date = when.strftime("%Y%m%dT%H%M%SZ")
    datestamp = when.strftime("%Y%m%d")
    canonical_pairs = sorted((name.lower(), value.strip()) for name, value in headers.items())
    canonical_headers = "".join(f"{name}:{value}\n" for name, value in canonical_pairs)
    signed_headers = ";".join(name for name, _ in canonical_pairs)
    canonical_request = "\n".join(
        ["PUT", f"/{config.bucket}/{key}", "", canonical_headers, signed_headers, payload_sha256]
    )
    scope = f"{datestamp}/auto/s3/aws4_request"
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )
    k_date = hmac.new(
        f"AWS4{config.secret_access_key}".encode(), datestamp.encode(), hashlib.sha256
    )
    k_region = hmac.new(k_date.digest(), b"auto", hashlib.sha256)
    k_service = hmac.new(k_region.digest(), b"s3", hashlib.sha256)
    k_signing = hmac.new(k_service.digest(), b"aws4_request", hashlib.sha256)
    signature = hmac.new(k_signing.digest(), string_to_sign.encode(), hashlib.sha256).hexdigest()
    return (
        f"AWS4-HMAC-SHA256 Credential={config.access_key_id}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )


def test_upload_endpoint_url_builds_r2_s3_target() -> None:
    expected = f"https://{ACCOUNT}.r2.cloudflarestorage.com/{BUCKET}/episodes/{LESSON_ID}.mp3"
    assert upload_endpoint_url(_config(), LESSON_ID) == expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"account_id": "evil.com/path"},
        {"account_id": "acct space"},
        {"account_id": "acct\r\n"},
        {"bucket": "../other"},
        {"bucket": "UPPERCASE"},
        {"bucket": "ab"},
        {"bucket": "bad_bucket"},
        {"access_key_id": f"{ACCESS_ID}\nX-Evil: 1"},
        {"secret_access_key": f"{ACCESS_VALUE}\r\n"},
    ],
)
def test_unsafe_config_is_refused_without_leaking_secrets(overrides: dict[str, str]) -> None:
    with pytest.raises(R2StoreError) as excinfo:
        upload_endpoint_url(_config(**overrides), LESSON_ID)
    assert ACCESS_VALUE not in str(excinfo.value)
    assert ACCESS_ID not in str(excinfo.value)


@pytest.mark.parametrize("overwrite", [False, True])
def test_sign_r2_put_matches_aws_sigv4_reference(overwrite: bool, tmp_path: Path) -> None:
    config = _config()
    digest = hashlib.sha256(AUDIO_BYTES).hexdigest()
    req = UploadRequest(
        lesson_id=LESSON_ID,
        audio_path=tmp_path / "ep.mp3",
        overwrite=overwrite,
        timestamp=FIXED_TIME,
    )
    headers = sign_r2_put(config, req, digest)
    assert headers["Content-Type"] == "audio/mpeg"
    assert headers["Cache-Control"] == IMMUTABLE_CACHE_CONTROL
    assert headers["X-Amz-Content-Sha256"] == digest
    assert headers["X-Amz-Date"] == "20261225T120000Z"
    assert ("If-None-Match" in headers) is (not overwrite)
    signed_input = {k: v for k, v in headers.items() if k != "Authorization"}
    expected_auth = _reference_sigv4(
        config, f"episodes/{LESSON_ID}.mp3", digest, signed_input, FIXED_TIME
    )
    assert headers["Authorization"] == expected_auth


@pytest.mark.parametrize("bad_sha", ["", "xyz", "A" * 64, "0" * 63, 123])
def test_sign_r2_put_refuses_invalid_sha256(bad_sha: object, tmp_path: Path) -> None:
    req = UploadRequest(lesson_id=LESSON_ID, audio_path=tmp_path / "ep.mp3", timestamp=FIXED_TIME)
    with pytest.raises(R2StoreError, match="sha256"):
        sign_r2_put(_config(), req, bad_sha)  # type: ignore[arg-type]
    with pytest.raises(R2StoreError, match="UploadRequest"):
        sign_r2_put(_config(), "bad", hashlib.sha256(AUDIO_BYTES).hexdigest())  # type: ignore[arg-type]


def test_upload_episode_audio_puts_and_verifies_via_shared_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mp3 = tmp_path / f"{LESSON_ID}.mp3"
    mp3.write_bytes(AUDIO_BYTES)
    session = FakeR2Session()
    verified: list[tuple[str, int]] = []
    real_verify = r2_upload.verify_hosted_audio

    def spy_verify(url: str, expected_bytes: int, sess: requests.Session) -> int:
        verified.append((url, expected_bytes))
        return real_verify(url, expected_bytes, sess)

    monkeypatch.setattr(r2_upload, "verify_hosted_audio", spy_verify)
    req = UploadRequest(
        lesson_id=LESSON_ID,
        audio_path=mp3,
        expected_bytes=len(AUDIO_BYTES),
        timestamp=FIXED_TIME,
    )
    receipt = upload_episode_audio(req, _config(), session)
    expected_public = f"{BASE_URL}/episodes/{LESSON_ID}.mp3"
    assert receipt == UploadReceipt(
        lesson_id=LESSON_ID,
        object_key=f"episodes/{LESSON_ID}.mp3",
        public_url=expected_public,
        byte_length=len(AUDIO_BYTES),
        sha256=hashlib.sha256(AUDIO_BYTES).hexdigest(),
    )
    assert [method for method, _, _ in session.calls] == ["PUT", "GET"]
    assert session.calls[0][1] == upload_endpoint_url(_config(), LESSON_ID)
    assert session.calls[0][2]["allow_redirects"] is False
    assert session.calls[0][2]["data"] == AUDIO_BYTES
    assert verified == [(expected_public, len(AUDIO_BYTES))]


@pytest.mark.parametrize(
    ("status", "match"),
    [(412, "already exists"), (403, "HTTP 403"), (500, "HTTP 500"), (302, "HTTP 302")],
)
def test_upload_refuses_non_2xx_and_collision_without_verifying(
    tmp_path: Path, status: int, match: str
) -> None:
    mp3 = tmp_path / f"{LESSON_ID}.mp3"
    mp3.write_bytes(AUDIO_BYTES)
    session = FakeR2Session(put_status=status)
    req = UploadRequest(lesson_id=LESSON_ID, audio_path=mp3, timestamp=FIXED_TIME)
    with pytest.raises(R2StoreError, match=match):
        upload_episode_audio(req, _config(), session)
    assert [method for method, _, _ in session.calls] == ["PUT"]


def test_upload_wraps_network_errors_without_leaking_secrets(tmp_path: Path) -> None:
    mp3 = tmp_path / f"{LESSON_ID}.mp3"
    mp3.write_bytes(AUDIO_BYTES)
    session = FakeR2Session(put_error=requests.ConnectionError(f"failed {ACCESS_VALUE}"))
    req = UploadRequest(lesson_id=LESSON_ID, audio_path=mp3, timestamp=FIXED_TIME)
    with pytest.raises(R2StoreError, match="upload failed") as excinfo:
        upload_episode_audio(req, _config(), session)
    assert ACCESS_VALUE not in str(excinfo.value)


def test_upload_fails_closed_when_post_upload_verification_fails(tmp_path: Path) -> None:
    mp3 = tmp_path / f"{LESSON_ID}.mp3"
    mp3.write_bytes(AUDIO_BYTES)
    session = FakeR2Session(
        get_status=206,
        get_headers={"Content-Range": "bytes 0-1/999999", "Content-Type": "audio/mpeg"},
    )
    req = UploadRequest(lesson_id=LESSON_ID, audio_path=mp3, timestamp=FIXED_TIME)
    with pytest.raises(AudioVerificationError, match="host serves"):
        upload_episode_audio(req, _config(), session)


def test_request_and_local_audio_guards_fail_before_network(tmp_path: Path) -> None:
    mp3 = tmp_path / f"{LESSON_ID}.mp3"
    mp3.write_bytes(AUDIO_BYTES)
    empty = tmp_path / "empty.mp3"
    empty.write_bytes(b"")
    session = FakeR2Session()

    for bad_req_call in (
        lambda: UploadRequest("../bad", mp3),
        lambda: UploadRequest(LESSON_ID, "not-a-path"),  # type: ignore[arg-type]
        lambda: UploadRequest(LESSON_ID, mp3, expected_bytes=0),
        lambda: UploadRequest(LESSON_ID, mp3, expected_bytes=True),
        lambda: UploadRequest(LESSON_ID, mp3, overwrite="yes"),  # type: ignore[arg-type]
        lambda: UploadRequest(LESSON_ID, mp3, timestamp=datetime(2026, 12, 25, 12, 0)),
    ):
        with pytest.raises(R2StoreError):
            bad_req_call()

    for bad_upload in (
        lambda: upload_episode_audio(
            UploadRequest(LESSON_ID, tmp_path / "none.mp3"), _config(), session
        ),
        lambda: upload_episode_audio(UploadRequest(LESSON_ID, empty), _config(), session),
        lambda: upload_episode_audio(UploadRequest(LESSON_ID, tmp_path), _config(), session),
        lambda: upload_episode_audio(
            UploadRequest(LESSON_ID, mp3, expected_bytes=len(AUDIO_BYTES) + 1), _config(), session
        ),
        lambda: upload_episode_audio(UploadRequest(LESSON_ID, mp3), "bad", session),  # type: ignore[arg-type]
        lambda: upload_episode_audio("bad", _config(), session),  # type: ignore[arg-type]
        lambda: upload_episode_audio(UploadRequest(LESSON_ID, mp3), _config(), object()),  # type: ignore[arg-type]
    ):
        with pytest.raises(R2StoreError):
            bad_upload()
    assert session.calls == []


def test_upload_receipt_enforces_invariants() -> None:
    sha = hashlib.sha256(AUDIO_BYTES).hexdigest()
    good_url = f"{BASE_URL}/episodes/{LESSON_ID}.mp3"
    for bad in (
        lambda: UploadReceipt("../bad", f"episodes/{LESSON_ID}.mp3", good_url, 10, sha),
        lambda: UploadReceipt(LESSON_ID, "episodes/other.mp3", good_url, 10, sha),
        lambda: UploadReceipt(
            LESSON_ID, f"episodes/{LESSON_ID}.mp3", "http://x.test/a.mp3", 10, sha
        ),
        lambda: UploadReceipt(LESSON_ID, f"episodes/{LESSON_ID}.mp3", good_url, 0, sha),
        lambda: UploadReceipt(LESSON_ID, f"episodes/{LESSON_ID}.mp3", good_url, True, sha),
        lambda: UploadReceipt(LESSON_ID, f"episodes/{LESSON_ID}.mp3", good_url, 10, "bad"),
    ):
        with pytest.raises(R2StoreError):
            bad()


class _FakeSynth:
    def synthesize(self, *, voice_id: str, speaker: str, spoken_text: str) -> SynthesisOutcome:
        return SynthesisOutcome(audio=f"MP3:{voice_id}:{speaker}".encode(), cost_usd=0.1)


def _prepare_verified_episode(root: Path) -> tuple[Path, Path, er.RenderTargets]:
    (root / "articles").mkdir(parents=True, exist_ok=True)
    (root / "articles/putting-roll-models.qmd").write_text(f"{CLAIM}\n", encoding="utf-8")
    allow = root / "allowlist.yaml"
    allow.write_text(
        f"site_paths: [{SITE}]\nrepo_revisions: []\nrepo_files: []\nrepo_directories: []\n",
        encoding="utf-8",
    )
    script_path = root / f"{LESSON_ID}.yaml"
    script_path.write_text(
        yaml.safe_dump(
            {
                "lesson_id": LESSON_ID,
                "title": "When the Shaft Rebounds",
                "learning_objective": "Explain how a rebounding shaft changes loft.",
                "recall_question": "Which two quantities decide delivered loft?",
                "pronunciation_cues": [{"written": "ZTCF", "spoken": "zee tee see eff"}],
                "claims": [
                    {
                        "ref": "c1",
                        "text": CLAIM,
                        "source": f"https://affinedrift.com{SITE}",
                        "passage": CLAIM,
                    }
                ],
                "turns": [
                    {"speaker": "host_a", "text": "Welcome. Name ZTCF first.", "claims": ["c1"]},
                    {"speaker": "host_b", "text": "Speed loads the shaft.", "claims": []},
                ],
            }
        ),
        encoding="utf-8",
    )
    script = load_script(
        script_path, SourceAllowlist(frozenset({SITE}), frozenset(), frozenset(), ())
    )
    bound = er.BoundEpisode(script=script, bindings=bind_passages(script, root))
    targets = er.RenderTargets(
        root / "rev/ep002.md", root / "aud/ep002.mp3", root / "log/ep002.json"
    )
    targets.review_path.parent.mkdir(parents=True, exist_ok=True)
    targets.review_path.write_text(render_review(script, bound.bindings), encoding="utf-8")
    er.render_approved_episode(
        bound, _FakeSynth(), targets, er.RenderOptions({"host_a": "va", "host_b": "vb"})
    )
    return script_path, allow, targets


def test_cli_upload_episode_gates_on_verified_render_and_prints_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script_path, allow, targets = _prepare_verified_episode(tmp_path)
    monkeypatch.setattr(upload_episode, "ROOT", tmp_path)
    for key, val in {
        "R2_ACCOUNT_ID": ACCOUNT,
        "R2_ACCESS_KEY_ID": ACCESS_ID,
        "R2_SECRET_ACCESS_KEY": ACCESS_VALUE,
        "R2_BUCKET": BUCKET,
        "R2_PUBLIC_BASE_URL": BASE_URL,
    }.items():
        monkeypatch.setenv(key, val)
    argv = [
        str(script_path),
        f"--allowlist={allow}",
        f"--review={targets.review_path}",
        f"--audio={targets.audio_path}",
        f"--log={targets.log_path}",
        "--host-a-voice=va",
        "--host-b-voice=vb",
    ]
    session = FakeR2Session()
    assert upload_episode.main(argv, session=session) == 0
    out = capsys.readouterr()
    assert out.err == ""
    assert ACCESS_ID not in out.out and ACCESS_VALUE not in out.out
    receipt = json.loads(out.out)
    assert receipt["lesson_id"] == LESSON_ID
    assert receipt["object_key"] == f"episodes/{LESSON_ID}.mp3"
    assert receipt["byte_length"] == targets.audio_path.stat().st_size

    # Immutable 412 collision exits 1 without leaking credentials; --overwrite omits If-None-Match.
    collision = FakeR2Session(put_status=412)
    assert upload_episode.main(argv, session=collision) == 1
    err = capsys.readouterr().err
    assert "already exists" in err and ACCESS_VALUE not in err and ACCESS_ID not in err
    overwrite_session = FakeR2Session()
    assert upload_episode.main([*argv, "--overwrite"], session=overwrite_session) == 0
    assert "If-None-Match" not in overwrite_session.calls[0][2]["headers"]
    capsys.readouterr()

    # Tampering with the rendered MP3 refuses upload before any network call.
    targets.audio_path.write_bytes(targets.audio_path.read_bytes()[:-1])
    blocked = FakeR2Session()
    assert upload_episode.main(argv, session=blocked) == 1
    err = capsys.readouterr().err
    assert blocked.calls == []
    assert ACCESS_VALUE not in err and ACCESS_ID not in err

    # Missing R2 env var fails closed before reading anything.
    monkeypatch.delenv("R2_BUCKET")
    assert upload_episode.main(argv, session=blocked) == 1
    assert "R2_BUCKET" in capsys.readouterr().err
