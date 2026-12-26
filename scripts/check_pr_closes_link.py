"""Thin CLI for the DbC closes-link evaluator (issue #6174).

Reads a GitHub event payload, emits canonical JSON (``allow_nan=False``)
on stdout, and returns 0 (pass/exempt/merge_group/report-only warning),
1 (enforced policy violation), or 2 (contract violation, fail-closed).
``--report-only`` never blocks: violations of either kind warn and exit 0.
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


def _fail_contract(error: str, report_only: bool) -> int:
    """Record a contract violation; report-only warns (0), otherwise fail closed (2)."""
    record = {"error": error, "passed": False}
    sys.stdout.write(json.dumps(record, allow_nan=False, sort_keys=True) + "\n")
    logger.error("closes-link contract violation: %s", error)
    if not report_only:
        return 2
    sys.stderr.write("::warning title=Closes-Link Check (Report-Only)::CONTRACT_VIOLATION\n")
    return 0


def _read_bounded_payload(path: Path, max_bytes: int) -> bytes:
    """Read at most ``max_bytes + 1`` bytes so oversize files never exhaust memory."""
    with path.open("rb") as handle:
        return handle.read(max_bytes + 1)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: 0 pass/report-only, 1 violation, 2 contract error (not report-only)."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _build_parser().parse_args(argv)
    evaluator = _load_evaluator()
    error_cls = cast("type[Exception]", evaluator.ClosesLinkContractError)
    evaluate = cast("object", evaluator.evaluate_pr_event_payload)
    max_bytes = cast("int", evaluator.MAX_PAYLOAD_BYTES)
    try:
        payload = _read_bounded_payload(Path(args.event_path), max_bytes)
        verdict = evaluate(payload, args.target_repo, args.event_name)  # type: ignore[operator]
        record = cast("dict[str, object]", verdict.to_dict())
    except error_cls as exc:
        return _fail_contract(str(exc), args.report_only)
    except OSError as exc:
        # Never echo the local event path back into the record.
        detail = getattr(exc, "strerror", None) or type(exc).__name__
        return _fail_contract(f"event payload unreadable: {detail}", args.report_only)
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
