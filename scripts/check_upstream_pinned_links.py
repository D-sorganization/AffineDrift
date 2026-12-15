"""Verify every pinned UpstreamDrift code permalink (#5601)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.tools.dbc_contracts import ContractError
from src.tools.upstream_pinned_links import (
    load_contract,
    scan_links,
    verify_links,
    verify_remote_links,
)

ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = ROOT / "data/companion/upstream_pinned_links.json"


def _positive_int(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("--jobs must be at least 1")
    return value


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
        type=_positive_int,
        default=8,
        help="Parallel raw.githubusercontent.com fetches (default: 8).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a deterministic JSON report instead of plain text.",
    )
    args = parser.parse_args(argv)

    try:
        document = load_contract(args.contract)
        findings = verify_links(document, args.root)
        if not args.skip_remote:
            findings.extend(
                str(item)
                for item in verify_remote_links(document, args.root, max_workers=args.jobs)
            )
        scanned = len(scan_links(document, args.root))
    except ContractError as error:
        write_stderr(str(error))
        return 2
    except (OSError, ValueError) as error:
        write_stderr(str(error))
        return 1

    if args.json:
        report = {"findings": findings, "links_scanned": scanned, "passed": not findings}
        write_stdout(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    elif findings:
        for line in findings:
            write_stderr(line)
    else:
        write_stdout(f"upstream pinned links verified: {scanned} links")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
