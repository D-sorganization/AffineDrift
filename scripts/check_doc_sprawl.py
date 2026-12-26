#!/usr/bin/env python3
"""CLI wrapper for warning-only documentation sprawl checks (#6395)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.cli_output import write_stderr, write_stdout
from src.tools.doc_sprawl_check import DocSprawlContractError, evaluate_paths, load_policy

ROOT = Path(__file__).resolve().parents[1]


def _added_paths(root: Path, base_ref: str) -> list[str]:
    cmd = ["git", "diff", "--name-only", "--diff-filter=A", f"{base_ref}...HEAD"]
    res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=True)
    return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]


def main(argv: list[str] | None = None) -> int:
    """Run doc-sprawl checks and emit GitHub Actions warning annotations."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo-root", type=Path, default=ROOT)
    p.add_argument("--policy", type=Path, default=ROOT / "config" / "doc_sprawl_policy.json")
    p.add_argument("--base-ref", type=str, default=None)
    p.add_argument("--paths", nargs="*", default=None)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--warn-only", action="store_true", default=False)
    mode.add_argument("--strict", action="store_true", default=False)
    args = p.parse_args(argv)
    try:
        policy = load_policy(args.policy)
        if args.paths is not None:
            targets = list(args.paths)
        else:
            targets = _added_paths(args.repo_root, args.base_ref) if args.base_ref else []
        findings = evaluate_paths(args.repo_root, targets, policy, today=datetime.now(UTC).date())
    except (DocSprawlContractError, subprocess.CalledProcessError) as exc:
        write_stderr(f"DOC-SPRAWL CONTRACT ERROR: {exc}")
        return 2
    for item in findings:
        write_stdout(f"::warning file={item.path}::[{item.rule}] {item.message}")
    if not findings:
        write_stdout("Doc-sprawl check: no warnings.")
    return 1 if (findings and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
