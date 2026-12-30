"""CI ancestor check for the Directional Torque Authority Stage-1 record (#6401)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.affine_control.directional_torque_protocol import (
    RECORD_PATH,
    REPO_ROOT,
    AncestorPredicate,
    DigestPredicate,
    Stage1Protocol,
    load_stage1,
    stage2_blockers,
)


def _refuse(_earlier: str, _later: str) -> bool:
    """Fail closed when no UpstreamDrift clone is available to answer either question."""
    return False


def _git_succeeds(ud_root: Path, *args: str) -> bool:
    """Return whether one read-only git query succeeds in the UpstreamDrift clone."""
    probe = subprocess.run(
        ["git", "-C", str(ud_root), *args], capture_output=True, text=True, check=False
    )
    return probe.returncode == 0


def _git_ancestor(ud_root: Path) -> AncestorPredicate:
    """Return a predicate asking the UpstreamDrift clone about commit ancestry."""

    def is_ancestor(earlier: str, later: str) -> bool:
        return _git_succeeds(ud_root, "merge-base", "--is-ancestor", earlier, later)

    return is_ancestor


def _git_records(ud_root: Path) -> DigestPredicate:
    """Return a predicate asking whether a revision's tree names a pinned digest."""

    def records_digest(revision: str, sha256: str) -> bool:
        return _git_succeeds(ud_root, "grep", "-q", "--fixed-strings", "-e", sha256, revision)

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
    parser.add_argument("--record", type=Path, default=RECORD_PATH)
    parser.add_argument("--ud-root", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        protocol = load_stage1(args.record, args.root)
    except (OSError, ValueError) as error:
        write_stderr(str(error))
        return 1

    is_ancestor = _git_ancestor(args.ud_root) if args.ud_root else _refuse
    records_digest = _git_records(args.ud_root) if args.ud_root else _refuse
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
