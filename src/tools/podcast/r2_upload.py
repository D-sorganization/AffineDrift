"""Immutable Cloudflare R2 MP3 upload and post-upload verification (#6275, deliverable 2).

Uploads an already-verified podcast MP3 to the configured Cloudflare R2 bucket via the
S3-compatible REST API with AWS Signature Version 4 (``AWS4-HMAC-SHA256``, region ``auto``,
service ``s3``), immutable ``Cache-Control`` headers, and ``If-None-Match: *`` by default so
a published lesson cannot be silently overwritten. Immediately after a successful ``PUT``,
:func:`upload_episode_audio` delegates to :func:`src.tools.podcast.r2_store.verify_hosted_audio`
so every returned :class:`UploadReceipt` is backed by the repository's single byte-range
verifier. Credentials never enter logs, receipts, or error messages.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import stat
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import requests

from src.tools.check_podcast_enclosures import AUDIO_TYPE, TIMEOUT_SECONDS
from src.tools.podcast.r2_store import (
    R2Config,
    R2StoreError,
    _url_problem,
    object_key,
    public_url,
    verify_hosted_audio,
)

R2_REGION = "auto"
R2_SERVICE = "s3"
R2_ENDPOINT_SUFFIX = "r2.cloudflarestorage.com"
IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"
AWS4_ALGORITHM = "AWS4-HMAC-SHA256"

_SAFE_ACCOUNT_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$")
_SAFE_BUCKET = re.compile(r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")


def _has_control_chars(value: str) -> bool:
    """Return whether ``value`` contains ASCII control characters."""
    return any(ord(char) < 0x20 or ord(char) == 0x7F for char in value)


def _require_positive_int(value: object, name: str) -> int:
    """Return ``value`` as a positive int (rejecting bool) or raise ``R2StoreError``."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise R2StoreError(f"{name} must be a positive integer, got {value!r}")
    return value


def _require_sha256(value: object) -> str:
    """Return ``value`` as a 64-character lowercase hex SHA-256 digest."""
    if not isinstance(value, str) or _SHA256_HEX.fullmatch(value) is None:
        raise R2StoreError(f"sha256 must be a 64-char lowercase hex digest, got {value!r}")
    return value


def _validate_endpoint_config(config: R2Config) -> str:
    """Validate ``config`` for S3 upload safety and return the R2 endpoint host."""
    if not isinstance(config, R2Config):
        raise R2StoreError(f"config must be an R2Config, got {config!r}")
    if _SAFE_ACCOUNT_ID.fullmatch(config.account_id) is None:
        raise R2StoreError("R2 config: R2_ACCOUNT_ID contains unsafe endpoint characters")
    if _SAFE_BUCKET.fullmatch(config.bucket) is None:
        raise R2StoreError("R2 config: R2_BUCKET must be a valid lowercase bucket name")
    if _has_control_chars(config.access_key_id):
        raise R2StoreError("R2 config: R2_ACCESS_KEY_ID contains control characters")
    if _has_control_chars(config.secret_access_key):
        raise R2StoreError("R2 config: R2_SECRET_ACCESS_KEY contains control characters")
    return f"{config.account_id}.{R2_ENDPOINT_SUFFIX}"


@dataclass(frozen=True)
class UploadRequest:
    """Validated parameters for uploading one episode MP3 to Cloudflare R2."""

    lesson_id: str
    audio_path: Path
    expected_bytes: int | None = None
    overwrite: bool = False
    timestamp: datetime | None = None

    def __post_init__(self) -> None:
        """Refuse malformed ids, paths, lengths, flags, or naive timestamps."""
        object_key(self.lesson_id)
        if not isinstance(self.audio_path, Path):
            raise R2StoreError(f"audio_path must be a Path, got {self.audio_path!r}")
        if self.expected_bytes is not None:
            _require_positive_int(self.expected_bytes, "expected_bytes")
        if not isinstance(self.overwrite, bool):
            raise R2StoreError(f"overwrite must be a bool, got {self.overwrite!r}")
        if self.timestamp is not None:
            if not isinstance(self.timestamp, datetime) or self.timestamp.tzinfo is None:
                raise R2StoreError("timestamp must be a timezone-aware datetime")


@dataclass(frozen=True)
class UploadReceipt:
    """Verified outcome of one immutable R2 episode upload."""

    lesson_id: str
    object_key: str
    public_url: str
    byte_length: int
    sha256: str

    def __post_init__(self) -> None:
        """Enforce receipt invariants so callers never receive unverified metadata."""
        expected_key = object_key(self.lesson_id)
        if self.object_key != expected_key:
            raise R2StoreError(
                f"object_key {self.object_key!r} does not match lesson_id {self.lesson_id!r}"
            )
        problem = _url_problem(self.public_url)
        if problem is not None:
            raise R2StoreError(f"public_url {problem}: {self.public_url!r}")
        _require_positive_int(self.byte_length, "byte_length")
        _require_sha256(self.sha256)

    def to_dict(self) -> dict[str, str | int]:
        """Return a JSON-serialisable mapping of this receipt."""
        return {
            "lesson_id": self.lesson_id,
            "object_key": self.object_key,
            "public_url": self.public_url,
            "byte_length": self.byte_length,
            "sha256": self.sha256,
        }


def upload_endpoint_url(config: R2Config, lesson_id: str) -> str:
    """Return the path-style R2 S3 upload URL for ``lesson_id``."""
    host = _validate_endpoint_config(config)
    return f"https://{host}/{config.bucket}/{object_key(lesson_id)}"


def _hmac_sha256(key: bytes, message: str) -> bytes:
    """Return raw HMAC-SHA256 digest of UTF-8 ``message`` using ``key``."""
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_access_key: str, datestamp: str) -> bytes:
    """Derive the AWS SigV4 signing key for Cloudflare R2 S3 requests."""
    k_date = _hmac_sha256(f"AWS4{secret_access_key}".encode(), datestamp)
    k_region = _hmac_sha256(k_date, R2_REGION)
    k_service = _hmac_sha256(k_region, R2_SERVICE)
    return _hmac_sha256(k_service, "aws4_request")


def sign_r2_put(config: R2Config, request: UploadRequest, payload_sha256: str) -> dict[str, str]:
    """Build and sign immutable MP3 ``PUT`` headers with AWS Signature Version 4."""
    host = _validate_endpoint_config(config)
    if not isinstance(request, UploadRequest):
        raise R2StoreError(f"request must be an UploadRequest, got {request!r}")
    digest = _require_sha256(payload_sha256)
    key = object_key(request.lesson_id)
    when = (request.timestamp or datetime.now(UTC)).astimezone(UTC)
    amz_date = when.strftime("%Y%m%dT%H%M%SZ")
    datestamp = when.strftime("%Y%m%d")
    headers: dict[str, str] = {
        "Cache-Control": IMMUTABLE_CACHE_CONTROL,
        "Content-Type": AUDIO_TYPE,
        "Host": host,
        "X-Amz-Content-Sha256": digest,
        "X-Amz-Date": amz_date,
    }
    if not request.overwrite:
        headers["If-None-Match"] = "*"
    canonical_pairs = sorted((name.lower(), value.strip()) for name, value in headers.items())
    canonical_headers = "".join(f"{name}:{value}\n" for name, value in canonical_pairs)
    signed_headers = ";".join(name for name, _ in canonical_pairs)
    canonical_request = "\n".join(
        ["PUT", f"/{config.bucket}/{key}", "", canonical_headers, signed_headers, digest]
    )
    scope = f"{datestamp}/{R2_REGION}/{R2_SERVICE}/aws4_request"
    request_hash = hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
    string_to_sign = "\n".join([AWS4_ALGORITHM, amz_date, scope, request_hash])
    signature = hmac.new(
        _signing_key(config.secret_access_key, datestamp),
        string_to_sign.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    headers["Authorization"] = (
        f"{AWS4_ALGORITHM} Credential={config.access_key_id}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return headers


def _read_audio_bytes(audio_path: Path, expected_bytes: int | None) -> tuple[bytes, str]:
    """Read a non-empty regular MP3 file and verify its byte length before upload."""
    try:
        info = audio_path.stat()
    except OSError as error:
        raise R2StoreError(f"audio file {audio_path} is unreadable: {error}") from error
    if not stat.S_ISREG(info.st_mode):
        raise R2StoreError(f"audio path {audio_path} is not a regular file")
    if info.st_size <= 0:
        raise R2StoreError(f"audio file {audio_path} is empty; refusing zero-length upload")
    if expected_bytes is not None and info.st_size != expected_bytes:
        raise R2StoreError(
            f"audio file {audio_path} has {info.st_size} bytes, expected {expected_bytes}"
        )
    try:
        data = audio_path.read_bytes()
    except OSError as error:
        raise R2StoreError(f"audio file {audio_path} cannot be read: {error}") from error
    if len(data) != info.st_size:
        raise R2StoreError(f"audio file {audio_path} changed size during read")
    return data, hashlib.sha256(data).hexdigest()


def upload_episode_audio(
    request: UploadRequest, config: R2Config, session: requests.Session
) -> UploadReceipt:
    """Upload one verified episode MP3 to R2 and confirm public byte-range serving."""
    if not isinstance(request, UploadRequest):
        raise R2StoreError(f"request must be an UploadRequest, got {request!r}")
    _validate_endpoint_config(config)
    if not isinstance(session, requests.Session):
        raise R2StoreError(f"session must be a requests.Session, got {session!r}")
    data, digest = _read_audio_bytes(request.audio_path, request.expected_bytes)
    endpoint = upload_endpoint_url(config, request.lesson_id)
    headers = sign_r2_put(config, request, digest)
    key = object_key(request.lesson_id)
    try:
        with session.put(
            endpoint,
            data=data,
            headers=headers,
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,
        ) as response:
            status = response.status_code
    except requests.RequestException as error:
        raise R2StoreError(
            f"{request.lesson_id}: R2 upload failed ({type(error).__name__})"
        ) from None
    if status == 412:
        raise R2StoreError(
            f"{request.lesson_id}: immutable object {key} already exists in bucket {config.bucket}"
        )
    if status not in (200, 201):
        raise R2StoreError(f"{request.lesson_id}: R2 upload failed with HTTP {status}")
    hosted_url = public_url(config, request.lesson_id)
    verify_hosted_audio(hosted_url, len(data), session)
    return UploadReceipt(
        lesson_id=request.lesson_id,
        object_key=key,
        public_url=hosted_url,
        byte_length=len(data),
        sha256=digest,
    )
