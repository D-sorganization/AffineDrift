#!/usr/bin/env python3
"""CLI wrapper for warning-only documentation sprawl checks (#6395)."""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def _load_checker() -> ModuleType:
    """Load src/tools/doc_sprawl_check.py directly without third-party imports."""
    path = ROOT / "src" / "tools" / "doc_sprawl_check.py"
    spec = importlib.util.spec_from_file_location("doc_sprawl_check_cli", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"checker module not loadable: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _added_paths(root: Path, base_ref: str) -> list[str]:
    """Return newly added paths between base_ref and HEAD."""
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
    mod = _load_checker()
    try:
        policy = mod.load_policy(args.policy)
        targets = (
            list(args.paths)
            if args.paths is not None
            else (_added_paths(args.repo_root, args.base_ref) if args.base_ref else [])
        )
        findings = mod.evaluate_paths(
            args.repo_root, targets, policy, today=datetime.now(UTC).date()
        )
    except (mod.DocSprawlContractError, subprocess.CalledProcessError) as exc:
        sys.stderr.write(f"DOC-SPRAWL CONTRACT ERROR: {exc}\n")
        return 2
    for item in findings:
        sys.stdout.write(f"::warning file={item.path}::[{item.rule}] {item.message}\n")
    if not findings:
        sys.stdout.write("Doc-sprawl check: no warnings.\n")
    return 1 if (findings and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
