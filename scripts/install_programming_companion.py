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
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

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
from src.affine_control.programming_companion.models import COMMIT_PATTERN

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


def read_sidecar_digest(bundle: Path, name: str) -> str:
    """Return the digest declared by ``<name>.sha256`` after checking its target."""
    sidecar = bundle / f"{name}.sha256"
    if not sidecar.is_file():
        raise AcquisitionError(f"bundle is missing the {name}.sha256 sidecar")
    match = SIDE_CAR_PATTERN.match(sidecar.read_text(encoding="utf-8"))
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
        if path.is_file() and not path.name.endswith(".sha256")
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
    digest = read_sidecar_digest(bundle, source_name)
    payload = (bundle / source_name).read_bytes()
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


def fetch_artifact(name: str, destination: Path) -> tuple[int, int]:
    """Download and extract one named artifact with ``gh``; return (artifact_id, run_id)."""
    listing = subprocess.run(
        [
            "gh",
            "api",
            f"repos/D-sorganization/UpstreamDrift/actions/artifacts?name={name}&per_page=5",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    artifacts = [a for a in json.loads(listing.stdout)["artifacts"] if not a["expired"]]
    if not artifacts:
        raise AcquisitionError(f"no unexpired artifact named {name}")
    artifact = artifacts[0]
    archive = destination / "artifact.zip"
    with archive.open("wb") as stream:
        subprocess.run(
            [
                "gh",
                "api",
                f"repos/D-sorganization/UpstreamDrift/actions/artifacts/{artifact['id']}/zip",
            ],
            check=True,
            stdout=stream,
        )
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            if "/" in member.filename or member.filename.startswith(".."):
                raise AcquisitionError(f"artifact contains a nested path: {member.filename}")
        bundle.extractall(destination)
    archive.unlink()
    return int(artifact["id"]), int(artifact["workflow_run"]["id"])


def verify_attestation(bundle: Path, manifest_name: str) -> str:
    """Return the ``gh attestation verify`` outcome as a short evidence string.

    A missing ``gh`` returns an ``unverified:`` string. That string records why
    verification did not run; it is not authorization to install.
    """
    try:
        result = subprocess.run(
            [
                "gh",
                "attestation",
                "verify",
                str(bundle / manifest_name),
                "-R",
                "D-sorganization/UpstreamDrift",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return "unverified: gh unavailable"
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
    _verify_durable_receipt(store, lock.snapshot_id)


def _verify_durable_receipt(store: Path, snapshot_id: str) -> None:
    """Require the receipt to name the same committed snapshot as the lock."""
    receipt_path = store / ACQUISITION_NAME
    if not receipt_path.is_file():
        raise AcquisitionError("acquisition receipt is missing")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("source_kind") != DURABLE_SOURCE_KIND:
        raise AcquisitionError("acquisition receipt is not a committed snapshot")
    expected = f"data/companion/snapshots/{snapshot_id}"
    if receipt.get("durable_snapshot") != expected:
        raise AcquisitionError("acquisition receipt does not name the committed snapshot")
    if not str(receipt.get("attestation", "")).startswith("verified"):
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
    """Attest the original artifact manifest, or record an explicit skip."""
    if args.skip_attestation:
        return EXPLICIT_SKIP_ATTESTATION
    manifest_name = ConsumerPolicy.upstreamdrift_actions_artifact().manifest_path
    return verify_attestation(bundle, manifest_name)


def _attestation_authorizes_install(attestation: str, *, explicit_skip: bool) -> bool:
    """Allow a pin write only after verification, or an explicit operator skip.

    Preconditions:
        ``explicit_skip`` is true only when ``--skip-attestation`` was passed.
        ``attestation`` is the evidence string from that same invocation.
    Postcondition:
        True only for the literal explicit skip or a ``verified:`` outcome.
        An unavailable verifier (``unverified:``) is not authorization.
    """
    if explicit_skip:
        return attestation == EXPLICIT_SKIP_ATTESTATION
    return attestation.startswith(VERIFIED_ATTESTATION_PREFIX)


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
    if args.replace:
        lock = consumer.replace_pin(request, args.expected_active_lock_sha256)
    else:
        lock = consumer.install(request)
    receipt = acquisition_receipt(
        policy,
        bundle,
        commit,
        artifact_id=args.artifact_id,
        run_id=args.run_id,
        attestation=attestation,
        fetched_on=args.fetched_on,
    )
    (args.store / ACQUISITION_NAME).write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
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
