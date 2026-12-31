"""Compute an exact Git-index fingerprint for the Quarto render cache."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

_RUNNER = Callable[..., subprocess.CompletedProcess[bytes]]
_KEY_PREFIX = "quarto-render-v3-"
_GIT_TIMEOUT_SECONDS = 15
_OBJECT_ID_RE = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_MODE_RE = re.compile(rb"[0-7]{6}\Z")
_EXCLUDED_PREFIXES = (
    b"tests/",
    b".github/",
    b"docs/development/",
    b"changes/",
)


class CacheKeyError(ValueError):
    """Raised when the index cannot produce a complete render fingerprint."""


def index_bytes_from_ls_tree(payload: bytes) -> bytes:
    """Turn ``git ls-tree -r -z`` bytes into stage-zero ``ls-files -s -z`` records.

    A clean checkout hashes those records. Converting the tree keeps the same
    key for a commit that is not the one currently checked out.
    """
    if not isinstance(payload, bytes) or not payload:
        raise CacheKeyError("Git tree output must be nonempty bytes")
    if not payload.endswith(b"\0"):
        raise CacheKeyError("Git tree output is incomplete")
    records = payload.split(b"\0")[:-1]
    if any(not record for record in records):
        raise CacheKeyError("Git tree output contains an empty record")
    return b"".join(_ls_tree_record_to_index(record) for record in records)


def _ls_tree_record_to_index(record: bytes) -> bytes:
    mode, separator, rest = record.partition(b" ")
    object_type, type_separator, rest = rest.partition(b" ")
    object_id, path_separator, path = rest.partition(b"\t")
    if not separator or not type_separator or not path_separator or not path:
        raise CacheKeyError("Git tree record is malformed")
    if object_type not in {b"blob", b"commit"}:
        raise CacheKeyError("Git tree record type is unsupported")
    if not _MODE_RE.fullmatch(mode) or not _OBJECT_ID_RE.fullmatch(object_id):
        raise CacheKeyError("Git tree record metadata is malformed")
    return b"%s %s 0\t%s\0" % (mode, object_id, path)


def _image_environment_component(environ: Mapping[str, object]) -> bytes:
    """Encode the runner image identity, or fail closed on malformed values.

    Quarto concatenates its bslib component SCSS files in unsorted
    ``Deno.readDirSync`` order, so compiled bootstrap CSS rule order (and
    therefore its content-hash filename) depends on the runner image
    filesystem's directory enumeration order. The image identity is thus a
    render input and must be part of the cache key; without it, a cache
    seeded on one image is silently served as the render for another
    (canary runs 52968222374/52998206670 vs 52930616815/52978097344).
    Environments without image variables (local development) keep the
    legacy index-only key.
    """
    fields: list[tuple[str, bytes]] = []
    for name in ("ImageOS", "ImageVersion"):
        raw = environ.get(name, "")
        if not isinstance(raw, str):
            raise CacheKeyError(f"{name} must be a string, got {type(raw).__name__}")
        value = raw.strip()
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise CacheKeyError(f"{name} contains control characters: {raw!r}")
        fields.append((name, value.encode("utf-8", "surrogateescape")))
    if not any(value for _name, value in fields):
        return b""
    component = bytearray(b"\0image\0")
    for name, encoded in fields:
        component += name.encode("ascii") + b"=" + encoded + b"\0"
    return bytes(component)


def cache_key_for_index(index_bytes: bytes, *, environ: Mapping[str, str] | None = None) -> str:
    """Return the versioned render cache key for stage-zero index bytes.

    When the environment carries runner image variables, they are hashed
    after the retained index records so entries are scoped to the image
    filesystem whose directory order shaped the render.
    """
    component = _image_environment_component(os.environ if environ is None else environ)
    retained = _retained_index_bytes(index_bytes)
    return f"{_KEY_PREFIX}{hashlib.sha256(retained + component).hexdigest()}"


def fingerprint_bytes(index_bytes: bytes) -> str:
    """Hash stage-zero Git index records, omitting only known non-render paths."""
    return hashlib.sha256(_retained_index_bytes(index_bytes)).hexdigest()


def _retained_index_bytes(index_bytes: bytes) -> bytes:
    """Validate stage-zero index bytes and return the non-excluded records."""
    if not isinstance(index_bytes, bytes) or not index_bytes:
        raise CacheKeyError("Git index output must be nonempty bytes")

    if not index_bytes.endswith(b"\0"):
        raise CacheKeyError("Git index output is incomplete")
    records = index_bytes.split(b"\0")[:-1]
    if any(not record for record in records):
        raise CacheKeyError("Git index output contains an empty record")
    retained = [record + b"\0" for record in records if not _excluded_record(record)]
    if not retained:
        raise CacheKeyError("Git index contains no render-relevant files")
    return b"".join(retained)


def _excluded_record(record: bytes) -> bool:
    path = _record_path(record)
    return path == b"SPEC.md" or path.startswith(_EXCLUDED_PREFIXES)


def _record_path(record: bytes) -> bytes:
    header, separator, path = record.partition(b"\t")
    fields = header.split(b" ")
    if not separator or not path or len(fields) != 3:
        raise CacheKeyError("Git index record is malformed")
    mode, object_id, stage = fields
    if not _MODE_RE.fullmatch(mode) or not _OBJECT_ID_RE.fullmatch(object_id):
        raise CacheKeyError("Git index record metadata is malformed")
    if stage != b"0":
        raise CacheKeyError("Git index has unmerged entries")
    return path


def compute_cache_key(
    repo_root: Path,
    *,
    run: _RUNNER = subprocess.run,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Read the local Git index and return a versioned render cache key."""
    if not repo_root.is_absolute() or not repo_root.is_dir():
        raise CacheKeyError("repository root must be an existing absolute directory")
    try:
        prefix = run(
            ["git", "rev-parse", "--show-prefix"],
            cwd=repo_root,
            capture_output=True,
            text=False,
            check=False,
            timeout=_GIT_TIMEOUT_SECONDS,
        )
        if not isinstance(prefix, subprocess.CompletedProcess) or prefix.returncode != 0:
            raise CacheKeyError("could not locate the repository root")
        if prefix.stdout.rstrip(b"\r\n") != b"":
            raise CacheKeyError("repository root must be the top-level Git directory")
        result = run(
            ["git", "ls-files", "-s", "-z", "--", "."],
            cwd=repo_root,
            capture_output=True,
            text=False,
            check=False,
            timeout=_GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CacheKeyError("could not read the local Git index") from exc
    if not isinstance(result, subprocess.CompletedProcess) or result.returncode != 0:
        raise CacheKeyError("could not read the local Git index")
    return cache_key_for_index(result.stdout, environ=environ)


def _absolute_directory(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError("must name an existing repository directory")
    return path


def main(argv: Sequence[str] | None = None, *, run: _RUNNER = subprocess.run) -> int:
    """Print the exact cache key or fail the workflow step closed."""
    parser = argparse.ArgumentParser(description="Compute the Quarto render cache key.")
    parser.add_argument("--repo-root", type=_absolute_directory, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        key = compute_cache_key(args.repo_root, run=run)
    except CacheKeyError:
        parser.exit(1, "error: could not compute a complete Quarto cache key\n")
    print(key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
