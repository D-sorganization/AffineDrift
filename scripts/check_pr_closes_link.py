"""Thin CLI for the DbC closes-link evaluator (issue #6174).

Reads a GitHub event payload, emits canonical JSON (``allow_nan=False``)
on stdout, and returns 0 (pass/exempt/merge_group/report-only warning),
1 (enforced policy violation), or 2 (contract violation, fail-closed).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import sys
from pathlib import Path
from types import ModuleType
from typing import cast

logger = logging.getLogger(__name__)


def _load_evaluator() -> ModuleType:
    """Load ``src/tools/pr_closes_link_check.py`` by path (no sys.path edits)."""
    path = Path(__file__).resolve().parents[1] / "src" / "tools" / "pr_closes_link_check.py"
    spec = importlib.util.spec_from_file_location("pr_closes_link_check_cli", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"evaluator module not loadable: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-path", required=True, help="path to the GitHub event JSON")
    parser.add_argument("--target-repo", default="D-sorganization/AffineDrift")
    parser.add_argument("--event-name", default="pull_request")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--report-only", action="store_true", help="warn instead of failing")
    group.add_argument("--enforce", action="store_true", help="fail on policy violations")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: 0 pass/report-only, 1 enforced violation, 2 contract error."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _build_parser().parse_args(argv)
    evaluator = _load_evaluator()
    error_cls = cast("type[Exception]", evaluator.ClosesLinkContractError)
    evaluate = cast("object", evaluator.evaluate_pr_event_payload)
    try:
        verdict = evaluate(Path(args.event_path).read_text(encoding="utf-8"), args.target_repo, args.event_name)  # type: ignore[operator]
        record = cast("dict[str, object]", verdict.to_dict())
    except error_cls as exc:
        record = {"error": str(exc), "passed": False}
        sys.stdout.write(json.dumps(record, allow_nan=False, sort_keys=True) + "\n")
        logger.error("closes-link contract violation: %s", exc)
        return 2
    except OSError as exc:
        record = {"error": str(exc), "passed": False}
        sys.stdout.write(json.dumps(record, allow_nan=False, sort_keys=True) + "\n")
        logger.error("closes-link event payload unreadable: %s", exc)
        return 2
    sys.stdout.write(json.dumps(record, allow_nan=False, sort_keys=True) + "\n")
    if bool(verdict.passed):
        return 0
    reason = str(verdict.reason)
    if args.report_only:
        sys.stderr.write(f"::warning title=Closes-Link Check (Report-Only)::{reason}\n")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
