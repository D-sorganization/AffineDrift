"""Install the UpstreamDrift companion bundle as the active programming-companion pin.

The durable lock URL is the committed snapshot under ``data/companion/snapshots/``.
A GitHub Actions artifact is only an optional fetch transport: UpstreamDrift
retains that artifact for 30 days. This CLI takes an extracted bundle
(``--source``) or downloads a still-live artifact (``--fetch``), verifies the
sidecar ``.sha256`` digests, installs through the fail-closed consumer, and
records the committed snapshot as the pin. ``--verify`` checks that pin from
the checkout with no network access.

Usage:
    python -m scripts.install_programming_companion --source <dir> --commit <sha>
    python -m scripts.install_programming_companion --fetch upstreamdrift-companion-<sha>
    python -m scripts.install_programming_companion --verify
    ... --replace --expected-active-lock-sha256 <digest>   # explicit pin replacement
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PureWindowsPath

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.affine_control.programming_companion import (
    AcquisitionError,
    CompanionConsumer,
    ConsumerPolicy,
    DirectoryTransport,
    ImportRequest,
    SnapshotStore,
)
from src.affine_control.programming_companion.models import COMMIT_PATTERN, LockRecord

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STORE = ROOT / "data" / "companion"
ACQUISITION_NAME = "acquisition.json"
ACQUISITION_SCHEMA = "affinedrift/upstreamdrift-companion-acquisition/v1"
DURABLE_SOURCE_KIND = "committed-snapshot"
SNAPSHOT_MANIFEST = "manifest.json"
SNAPSHOT_SCHEMA = "schema.json"
ARTIFACT_NAME_PATTERN = re.compile(r"^upstreamdrift-companion-([0-9a-f]{40})$")
SIDE_CAR_PATTERN = re.compile(r"^([0-9a-f]{64})\s+(\S+)\s*$")
EXPLICIT_SKIP_ATTESTATION = "skipped"
VERIFIED_ATTESTATION_PREFIX = "verified:"
SUBPROCESS_TIMEOUT_SECONDS = 60


def _is_verified_attestation(value: object) -> bool:
    """Return whether ``value`` is a ``verified: <detail>`` attestation record."""
    return (
        isinstance(value, str)
        and value.startswith(VERIFIED_ATTESTATION_PREFIX)
        and bool(value[len(VERIFIED_ATTESTATION_PREFIX) :].strip())
    )


def read_sidecar_digest(bundle: Path, name: str) -> str:
    """Return the digest declared by ``<name>.sha256`` after checking its target."""
    sidecar = bundle / f"{name}.sha256"
    if sidecar.is_symlink() or not sidecar.is_file():
        raise AcquisitionError(f"bundle is missing the {name}.sha256 sidecar")
    try:
        content = sidecar.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise AcquisitionError(f"unable to read {name}.sha256 sidecar: {exc}") from exc
    match = SIDE_CAR_PATTERN.match(content)
    if match is None or match.group(2) != name:
        raise AcquisitionError(f"{name}.sha256 does not describe {name}")
    return match.group(1)


def build_request(policy: ConsumerPolicy, bundle: Path, commit: str) -> ImportRequest:
    """Build the exact import request from the bundle's sidecar digests."""
    if COMMIT_PATTERN.fullmatch(commit) is None:
        raise AcquisitionError("commit must be an exact 40-hex SHA")
    return ImportRequest(
        source_commit=commit,
        manifest_url=policy.object_url(commit, policy.manifest_path),
        manifest_sha256=read_sidecar_digest(bundle, policy.manifest_path),
        schema_url=policy.object_url(commit, policy.schema_path),
        schema_sha256=read_sidecar_digest(bundle, policy.schema_path),
    )


def acquisition_receipt(
    policy: ConsumerPolicy,
    bundle: Path,
    commit: str,
    *,
    artifact_id: int | None,
    run_id: int | None,
    attestation: str,
    fetched_on: str,
) -> dict[str, object]:
    """Describe where the installed bytes came from (the lock stays canonical)."""
    files = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(bundle.iterdir())
        if not path.is_symlink() and path.is_file() and not path.name.endswith(".sha256")
    }
    manifest_name = ConsumerPolicy.upstreamdrift_actions_artifact().manifest_path
    manifest_sha = files.get(manifest_name)
    if not isinstance(manifest_sha, str):
        raise AcquisitionError(f"bundle is missing {manifest_name}")
    snapshot_id = f"{commit}-{manifest_sha[:16]}"
    return {
        "schema_version": ACQUISITION_SCHEMA,
        "artifact_name": f"upstreamdrift-companion-{commit}",
        "provider": {"repository": policy.repository_url, "commit": commit},
        "source_kind": DURABLE_SOURCE_KIND,
        "durable_snapshot": f"data/companion/snapshots/{snapshot_id}",
        "artifact_id": artifact_id,
        "workflow_run_id": run_id,
        "attestation": attestation,
        "fetched_on": fetched_on,
        "bundle_files_sha256": files,
    }


def _stage_named_payload(
    bundle: Path, destination: Path, source_name: str, target_name: str
) -> None:
    """Copy one attested payload and its digest to a snapshot file name."""
    source_path = bundle / source_name
    if source_path.is_symlink() or not source_path.is_file():
        raise AcquisitionError(f"bundle payload {source_name} is missing or not a regular file")
    digest = read_sidecar_digest(bundle, source_name)
    try:
        payload = source_path.read_bytes()
    except OSError as exc:
        raise AcquisitionError(f"unable to read bundle payload {source_name}: {exc}") from exc
    if hashlib.sha256(payload).hexdigest() != digest:
        raise AcquisitionError(f"{source_name} bytes do not match its sidecar")
    (destination / target_name).write_bytes(payload)
    sidecar = f"{digest}  {target_name}\n"
    (destination / f"{target_name}.sha256").write_text(sidecar, encoding="utf-8")


def stage_durable_bundle(bundle: Path, destination: Path) -> None:
    """Copy the artifact manifest and schema to flat snapshot filenames."""
    artifact = ConsumerPolicy.upstreamdrift_actions_artifact()
    _stage_named_payload(bundle, destination, artifact.manifest_path, SNAPSHOT_MANIFEST)
    _stage_named_payload(bundle, destination, artifact.schema_path, SNAPSHOT_SCHEMA)


def _validate_zip_member(member: zipfile.ZipInfo) -> None:
    """Reject traversal, absolute paths, backslashes, or symlinks inside an artifact zip."""
    filename = member.filename
    win_path = PureWindowsPath(filename)
    if (
        not filename
        or "/" in filename
        or "\\" in filename
        or filename in {".", ".."}
        or filename.startswith("..")
        or Path(filename).is_absolute()
        or win_path.is_absolute()
        or bool(win_path.drive)
    ):
        raise AcquisitionError(f"artifact contains an unsafe path: {filename}")
    if stat.S_ISLNK(member.external_attr >> 16):
        raise AcquisitionError(f"artifact contains a symlink entry: {filename}")


def _download_artifact_archive(artifact_id: int, archive: Path) -> None:
    """Download one GitHub Actions artifact zip to ``archive``."""
    with archive.open("wb") as stream:
        subprocess.run(
            [
                "gh",
                "api",
                f"repos/D-sorganization/UpstreamDrift/actions/artifacts/{artifact_id}/zip",
            ],
            check=True,
            stdout=stream,
            timeout=SUBPROCESS_TIMEOUT_SECONDS,
        )


def _extract_artifact_archive(archive: Path, destination: Path) -> None:
    """Validate every zip member fail-closed before extracting into ``destination``."""
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            _validate_zip_member(member)
        bundle.extractall(destination)


def fetch_artifact(name: str, destination: Path) -> tuple[int, int]:
    """Download and extract one named artifact with ``gh``; return (artifact_id, run_id)."""
    archive = destination / "artifact.zip"
    try:
        listing = subprocess.run(
            [
                "gh",
                "api",
                f"repos/D-sorganization/UpstreamDrift/actions/artifacts?name={name}&per_page=5",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=SUBPROCESS_TIMEOUT_SECONDS,
        )
        artifacts = [a for a in json.loads(listing.stdout)["artifacts"] if not a["expired"]]
        if not artifacts:
            raise AcquisitionError(f"no unexpired artifact named {name}")
        artifact = artifacts[0]
        artifact_id = int(artifact["id"])
        run_id = int(artifact["workflow_run"]["id"])
        _download_artifact_archive(artifact_id, archive)
        _extract_artifact_archive(archive, destination)
        return artifact_id, run_id
    except (
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        OSError,
        zipfile.BadZipFile,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        raise AcquisitionError(f"failed to fetch artifact {name}: {exc}") from exc
    finally:
        archive.unlink(missing_ok=True)


def verify_attestation(bundle: Path, filename: str) -> str:
    """Return the ``gh attestation verify`` outcome as a short evidence string.

    An unavailable, unreadable, or timed-out ``gh`` returns an ``unverified:``
    string. That string records why verification did not run; it is not
    authorization to install.
    """
    try:
        result = subprocess.run(
            [
                "gh",
                "attestation",
                "verify",
                str(bundle / filename),
                "-R",
                "D-sorganization/UpstreamDrift",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return "unverified: gh unavailable"
    except OSError as exc:
        return f"unverified: gh execution failed ({exc})"
    except subprocess.TimeoutExpired:
        return "unverified: gh attestation verify timed out"
    if result.returncode == 0:
        return "verified: gh attestation verify (actions/attest-build-provenance)"
    return f"failed: gh attestation verify exit {result.returncode}"


def verify_durable_lock(store: Path) -> None:
    """Require the active lock to name the committed snapshot and match its bytes.

    Preconditions:
        ``store`` contains a canonical lock, receipt, and snapshot files.
    Postconditions:
        The lock URLs are the committed snapshot, digests match, and no URL
        cites an Actions artifact. No network access is performed.
    """
    snapshot_store = SnapshotStore(store)
    lock = snapshot_store.active_lock()
    if lock is None:
        raise AcquisitionError("no active companion lock")
    policy = ConsumerPolicy.committed_snapshot(lock.snapshot_id)
    policy.validate_url(lock.manifest_url, lock.source_commit, policy.manifest_path)
    policy.validate_url(lock.schema_url, lock.source_commit, policy.schema_path)
    if "actions/artifacts" in lock.manifest_url or "actions/artifacts" in lock.schema_url:
        raise AcquisitionError("active lock cites an expiring Actions artifact")
    snapshot_store.snapshot_bytes(lock)
    _verify_durable_receipt(store, lock)


def _reject_duplicate_receipt_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Build a receipt mapping while rejecting ambiguous duplicate JSON keys."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise AcquisitionError(f"duplicate JSON key in acquisition receipt: {key}")
        result[key] = value
    return result


def _load_durable_receipt(receipt_path: Path) -> dict[str, object]:
    """Load and parse ``acquisition.json`` fail-closed without following symlinks."""
    if receipt_path.is_symlink():
        raise AcquisitionError("acquisition receipt must not be a symlink")
    if not receipt_path.is_file():
        raise AcquisitionError("acquisition receipt is missing")
    try:
        raw = receipt_path.read_text(encoding="utf-8")
        parsed = json.loads(raw, object_pairs_hook=_reject_duplicate_receipt_keys)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AcquisitionError(f"acquisition receipt is invalid: {exc}") from exc
    if not isinstance(parsed, dict):
        raise AcquisitionError("acquisition receipt must be a JSON object")
    return parsed


def _verify_receipt_binding(receipt: dict[str, object], lock: LockRecord) -> None:
    """Require provider, artifact name, and bundle digests to match the active lock."""
    provider = receipt.get("provider")
    if (
        not isinstance(provider, dict)
        or provider.get("commit") != lock.source_commit
        or provider.get("repository") != lock.repository
    ):
        raise AcquisitionError("acquisition receipt provider does not match the active lock")
    if receipt.get("artifact_name") != f"upstreamdrift-companion-{lock.source_commit}":
        raise AcquisitionError("acquisition receipt artifact name does not match the active lock")
    bundle_files = receipt.get("bundle_files_sha256")
    artifact_policy = ConsumerPolicy.upstreamdrift_actions_artifact()
    if (
        not isinstance(bundle_files, dict)
        or bundle_files.get(artifact_policy.manifest_path) != lock.manifest_sha256
        or bundle_files.get(artifact_policy.schema_path) != lock.schema_sha256
    ):
        raise AcquisitionError("acquisition receipt bundle digests do not match the active lock")


def _verify_durable_receipt(store: Path, lock: LockRecord) -> None:
    """Require the receipt to bind tightly to the active lock and verified attestation."""
    receipt = _load_durable_receipt(store / ACQUISITION_NAME)
    if receipt.get("schema_version") != ACQUISITION_SCHEMA:
        raise AcquisitionError("acquisition receipt schema version is unsupported")
    if receipt.get("source_kind") != DURABLE_SOURCE_KIND:
        raise AcquisitionError("acquisition receipt is not a committed snapshot")
    expected = f"data/companion/snapshots/{lock.snapshot_id}"
    if receipt.get("durable_snapshot") != expected:
        raise AcquisitionError("acquisition receipt does not name the committed snapshot")
    _verify_receipt_binding(receipt, lock)
    if not _is_verified_attestation(receipt.get("attestation")):
        raise AcquisitionError("committed pin is missing a verified attestation record")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n", maxsplit=1)[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path, help="extracted artifact directory")
    source.add_argument("--fetch", help="artifact name upstreamdrift-companion-<sha> to download")
    source.add_argument(
        "--verify",
        action="store_true",
        help="verify the committed snapshot pin with no network access",
    )
    parser.add_argument("--commit", help="exact 40-hex provider commit (required with --source)")
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE)
    parser.add_argument("--replace", action="store_true", help="replace the active pin")
    parser.add_argument("--expected-active-lock-sha256", default=None)
    parser.add_argument("--artifact-id", type=int, default=None)
    parser.add_argument("--run-id", type=int, default=None)
    parser.add_argument("--skip-attestation", action="store_true")
    parser.add_argument("--fetched-on", default=dt.datetime.now(dt.UTC).date().isoformat())
    args = parser.parse_args(argv)
    if args.source is not None and not args.commit:
        parser.error("--commit is required with --source")
    if args.replace and not args.expected_active_lock_sha256:
        parser.error("--replace requires --expected-active-lock-sha256")
    return args


def _attest_source_bundle(args: argparse.Namespace, bundle: Path) -> str:
    """Attest both artifact manifest and schema, or record an explicit skip."""
    if args.skip_attestation:
        return EXPLICIT_SKIP_ATTESTATION
    artifact = ConsumerPolicy.upstreamdrift_actions_artifact()
    last_outcome = ""
    for filename in (artifact.manifest_path, artifact.schema_path):
        outcome = verify_attestation(bundle, filename)
        if not _is_verified_attestation(outcome):
            return outcome
        last_outcome = outcome
    return last_outcome


def _attestation_authorizes_install(attestation: str, *, explicit_skip: bool) -> bool:
    """Allow a pin write only after verification, or an explicit operator skip.

    Preconditions:
        ``explicit_skip`` is true only when ``--skip-attestation`` was passed.
        ``attestation`` is the evidence string from that same invocation.
    Postcondition:
        True only for the literal explicit skip or a ``verified: <detail>`` outcome.
        An unavailable verifier (``unverified:``) is not authorization.
    """
    if explicit_skip:
        return attestation == EXPLICIT_SKIP_ATTESTATION
    return _is_verified_attestation(attestation)


def _write_json_atomic(path: Path, payload: dict[str, object]) -> None:
    """Write canonical JSON atomically via temp file + ``os.replace``."""
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    descriptor, raw_path = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    temporary = Path(raw_path)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _install_staged(args: argparse.Namespace, bundle: Path, staged: Path, commit: str) -> int:
    """Install the staged snapshot and record a committed-snapshot receipt."""
    attestation = _attest_source_bundle(args, bundle)
    if not _attestation_authorizes_install(attestation, explicit_skip=args.skip_attestation):
        write_stderr(f"refusing to install: {attestation}")
        return 1
    digest = hashlib.sha256((staged / SNAPSHOT_MANIFEST).read_bytes()).hexdigest()
    policy = ConsumerPolicy.committed_snapshot(f"{commit}-{digest[:16]}")
    prefix = policy.object_url(commit, policy.manifest_path)[: -len(policy.manifest_path)]
    consumer = CompanionConsumer(
        policy, DirectoryTransport(staged, prefix), SnapshotStore(args.store)
    )
    request = build_request(policy, staged, commit)
    receipt = acquisition_receipt(
        policy,
        bundle,
        commit,
        artifact_id=args.artifact_id,
        run_id=args.run_id,
        attestation=attestation,
        fetched_on=args.fetched_on,
    )
    if args.replace:
        lock = consumer.replace_pin(request, args.expected_active_lock_sha256)
    else:
        lock = consumer.install(request)
    _write_json_atomic(args.store / ACQUISITION_NAME, receipt)
    write_stdout(
        f"installed {lock.snapshot_id} ({lock.publication_state}) "
        f"manifest sha256 {lock.manifest_sha256} -> {args.store / 'active-lock.json'}"
    )
    return 0


def install(args: argparse.Namespace, bundle: Path, commit: str) -> int:
    """Validate, install (or replace), and write the acquisition receipt."""
    staged = Path(tempfile.mkdtemp(prefix="companion-durable-"))
    try:
        stage_durable_bundle(bundle, staged)
        return _install_staged(args, bundle, staged, commit)
    finally:
        shutil.rmtree(staged, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    try:
        if args.verify:
            verify_durable_lock(args.store)
            write_stdout(f"verified durable companion pin -> {args.store / 'active-lock.json'}")
            return 0
        if args.source is not None:
            return install(args, args.source, args.commit)
        match = ARTIFACT_NAME_PATTERN.match(args.fetch)
        if match is None:
            raise AcquisitionError("artifact name must be upstreamdrift-companion-<40-hex sha>")
        commit = match.group(1)
        workdir = Path(tempfile.mkdtemp(prefix="companion-"))
        try:
            args.artifact_id, args.run_id = fetch_artifact(args.fetch, workdir)
            return install(args, workdir, commit)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    except AcquisitionError as exc:
        write_stderr(f"companion install failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
