#!/usr/bin/env python3
"""Export the gated #5911 Instantaneous-Ledger view of the teaching bundle.

Run from the repository root with:
python -m scripts.generate_counterfactual_ledger_view --out path/to/view.json

The view is written only after the teaching bundle and its ledger-only projection
have passed every gate. A contract failure exits non-zero and leaves the output
path as it was; the write itself is atomic.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

from scripts.generate_counterfactual_teaching_bundle import CONTRACT_ERRORS
from src.affine_control.counterfactual_ledger_view import project_ledger_view
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)


def _write_atomically(path: Path, text: str) -> None:
    """Replace *path* with UTF-8 *text* via a temporary file in the same directory."""
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    """Build, gate, project and write the ledger view; return a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=TEACHING_BUNDLE_SETTINGS_PATH)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        settings = load_teaching_bundle_settings(args.settings)
        view = project_ledger_view(build_teaching_bundle(settings), plant=settings.plant)
        text = json.dumps(view, sort_keys=True, allow_nan=False) + "\n"
    except CONTRACT_ERRORS as error:
        print(f"ledger view rejected: {error}", file=sys.stderr)
        return 1
    _write_atomically(args.out, text)
    print(f"wrote {args.out} ({len(view['time_s'])} frames)")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
