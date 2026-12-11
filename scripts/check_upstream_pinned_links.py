"""Verify every pinned UpstreamDrift code permalink (#5601)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.tools.upstream_pinned_links import (
    load_contract,
    scan_links,
    verify_links,
    verify_remote_links,
)

ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = ROOT / "data/companion/upstream_pinned_links.json"


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--contract", type=Path, default=CONTRACT_PATH)
    parser.add_argument(
        "--skip-remote",
        action="store_true",
        help="Skip raw.githubusercontent.com existence checks for pinned links.",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=8,
        help="Parallel raw.githubusercontent.com fetches (default: 8).",
    )
    args = parser.parse_args(argv)

    try:
        document = load_contract(args.contract)
    except (OSError, ValueError) as error:
        write_stderr(str(error))
        return 1

    findings = verify_links(document, args.root)
    if not args.skip_remote:
        findings.extend(verify_remote_links(document, args.root, max_workers=args.jobs))
    if findings:
        for line in findings:
            write_stderr(line)
        return 1

    write_stdout(f"upstream pinned links verified: {len(scan_links(document, args.root))} links")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
