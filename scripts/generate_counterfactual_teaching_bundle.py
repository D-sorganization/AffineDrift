#!/usr/bin/env python3
"""Write the gated #5911 v2 teaching bundle built from the committed settings.

Run from the repository root with:
python -m scripts.generate_counterfactual_teaching_bundle --out path/to/bundle.json

The bundle is written only after it has passed the v2 JSON Schema gate and the
rollout ledger conservation verifier; any contract failure exits non-zero.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.affine_control.counterfactual_bundle_v2 import CounterfactualBundleSchemaError
from src.affine_control.counterfactual_teaching_bundle import (
    TEACHING_BUNDLE_SETTINGS_PATH,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import RolloutLedgerError

_CONTRACT_ERRORS = (ValueError, CounterfactualBundleSchemaError, RolloutLedgerError)


def main(argv: list[str] | None = None) -> int:
    """Build, gate and write the teaching bundle; return a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=TEACHING_BUNDLE_SETTINGS_PATH)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        bundle = build_teaching_bundle(load_teaching_bundle_settings(args.settings))
    except _CONTRACT_ERRORS as error:
        print(f"teaching bundle rejected: {error}", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(bundle, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({len(bundle['t'])} samples)")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
