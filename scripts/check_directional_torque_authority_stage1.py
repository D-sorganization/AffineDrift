"""CI ancestor check for the Directional Torque Authority Stage-1 record (#6401)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.affine_control.directional_torque_protocol import (
    RECORD_PATH,
    REPO_ROOT,
    AncestorPredicate,
    DigestPredicate,
    Stage1Protocol,
    is_revision,
    is_sha256,
    load_stage1,
    stage2_blockers,
)
from src.affine_control.research_readiness import load_library
from src.affine_control.research_readiness.files import (
    checked_file,
    load_json,
    reject_duplicate_keys,
)

UD_MANIFEST_PATH = "src/config/directional_torque_authority_preregistration.json"
UD_MANIFEST_SCHEMA = "affinedrift.directional-torque-authority-upstream-pins/v1"
_GIT_TIMEOUT_SECONDS = 15
_RECORD = RECORD_PATH.relative_to(REPO_ROOT)


def _check_readiness(root: Path, protocol: Stage1Protocol) -> None:
    """Bind the schema-validated concept to the frozen Stage-1 comparison.

    The readiness revision identifies the specification. The dictionary links it
    to the thresholds without changing the UpstreamDrift ancestry check.
    """
    library = load_library(
        root / _RECORD.with_name("readiness.json"),
        root / "schemas/research-protocol-readiness-v1.schema.json",
        root / "data/trust/claim_registry.json",
        root / "data/trust/claim_critique_ledger.json",
        root,
    )
    (entry,) = cast(list[dict[str, Any]], library["protocols"])
    if (
        entry["protocol_id"] != protocol.protocol_id
        or entry["companion_issue"] != 4041  # Readiness library, separate from track #6401.
        or entry["state"] != "concept"
        or entry["evidence_origin"] != "unavailable"
    ):
        raise ValueError("Expected the Directional Torque Authority Stage-1 concept")
    spec = entry["specification"]
    analysis = spec["analysis"]
    if analysis["workflow_path"] != Path(__file__).resolve().relative_to(REPO_ROOT).as_posix():
        raise ValueError("Stage-1 readiness entry must identify the ancestry check")
    if (
        spec["intervention_exposure"]["comparator"] != protocol.null_model.declaration
        or analysis["null_result_policy"] != protocol.null_model.null_result_policy
        or analysis["exclusion_rules"] != list(protocol.exclusions)
        or spec["population"]["exclusion"] != list(protocol.exclusions)
    ):
        raise ValueError("Stage-1 null model or exclusions differ from the readiness entry")
    path = checked_file(root, spec["data_dictionary"]["path"], "Stage-1 dictionary")
    dictionary = load_json(path)
    if (
        not isinstance(dictionary, dict)
        or dictionary.get("protocol_id") != protocol.protocol_id
        or type(dictionary.get("track_issue")) is not int
        or dictionary["track_issue"] != protocol.track_issue
        or dictionary.get("thresholds") != asdict(protocol.pinned_artifacts[0])
    ):
        raise ValueError("Stage-1 dictionary does not identify the registered thresholds")


def _refuse(_earlier: str, _later: str) -> bool:
    """Fail closed when no UpstreamDrift clone is available to answer either question."""
    return False


def _git_output(ud_root: Path, *args: str) -> bytes | None:
    """Return the output of one read-only git query, or None when it did not succeed."""
    try:
        if not ud_root.is_dir():
            return None
        probe = subprocess.run(
            ["git", "-C", str(ud_root), *args],
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=_GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return probe.stdout if probe.returncode == 0 else None


def _git_succeeds(ud_root: Path, *args: str) -> bool:
    """Return whether one read-only git query succeeds in the UpstreamDrift clone."""
    return _git_output(ud_root, *args) is not None


def _git_ancestor(ud_root: Path) -> AncestorPredicate:
    """Return a predicate asking the UpstreamDrift clone about commit ancestry."""

    def is_ancestor(earlier: str, later: str) -> bool:
        if not (is_revision(earlier) and is_revision(later)):
            return False
        return _git_succeeds(ud_root, "merge-base", "--is-ancestor", "--", earlier, later)

    return is_ancestor


def _git_records(ud_root: Path, protocol: Stage1Protocol) -> DigestPredicate:
    """Return a predicate asking whether a revision's manifest pins a digest.

    Only the parsed manifest at ``UD_MANIFEST_PATH`` counts, and it must equal the
    expected document field for field. A digest in prose or a comment records nothing.
    """
    expected = {
        "schema_version": UD_MANIFEST_SCHEMA,
        "protocol_id": protocol.protocol_id,
        "pinned_artifacts": [
            {"path": pin.path, "sha256": pin.sha256} for pin in protocol.pinned_artifacts
        ],
    }
    pinned = {pin.sha256 for pin in protocol.pinned_artifacts}

    def records_digest(revision: str, sha256: str) -> bool:
        if not (is_revision(revision) and is_sha256(sha256)) or sha256 not in pinned:
            return False
        blob = _git_output(ud_root, "show", f"{revision}:{UD_MANIFEST_PATH}", "--")
        if blob is None:
            return False
        try:
            manifest: object = json.loads(blob, object_pairs_hook=reject_duplicate_keys)
        except (ValueError, RecursionError):
            return False
        return manifest == expected

    return records_digest


def _verdict(protocol: Stage1Protocol, blockers: tuple[str, ...]) -> list[str]:
    """Report a claim that disagrees with the gate, in either direction."""
    cleared = not blockers
    if protocol.stage2_publication_allowed and not cleared:
        return [f"Stage-2 publication is claimed but blocked: {line}" for line in blockers]
    if cleared and not protocol.stage2_publication_allowed:
        return ["every Stage-2 gate is cleared but the record still withholds publication"]
    return []


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--record", type=Path)
    parser.add_argument("--ud-root", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        protocol = load_stage1(args.record or args.root / _RECORD, args.root)
        _check_readiness(args.root, protocol)
    except (OSError, ValueError, RecursionError, OverflowError) as error:
        write_stderr(str(error))
        return 1

    is_ancestor = _git_ancestor(args.ud_root) if args.ud_root else _refuse
    records_digest = _git_records(args.ud_root, protocol) if args.ud_root else _refuse
    blockers = stage2_blockers(protocol, is_ancestor, args.root, records_digest=records_digest)
    findings = _verdict(protocol, blockers)
    for line in findings:
        write_stderr(line)
    if findings:
        return 1

    write_stdout(
        f"directional torque authority stage {protocol.stage}: publication withheld as declared"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
