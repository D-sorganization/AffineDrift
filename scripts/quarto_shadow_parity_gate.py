"""Cohort pass, pause, and kill-switch evaluator for Quarto parity canary (#6408)."""

from __future__ import annotations

import argparse
import json
import logging
import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from scripts.quarto_shadow_parity import (
    CANARY_CAP,
    validate_canary_int,
    validate_nesting_depth,
    verify_parity_report,
)

logger = logging.getLogger(__name__)
MIN_MEDIAN_WALL_DROP_SECONDS, MAX_CACHE_SIZE_GIB = 900.0, 8.5
META_PAUSE_PCT, META_KILL_SWITCH_PCT, KILL_SWITCH_HOURS = 15.0, 20.0, 72.0
VERDICT_PASS = "PASS"  # noqa: S105 - verdict label, not a password
VERDICT_IN_PROGRESS, VERDICT_PAUSE, VERDICT_REVERT = "IN_PROGRESS", "PAUSE", "REVERT"


def _req_float(value: object, name: str, *, positive: bool = False) -> float:
    """Validate a finite non-bool real scalar (strictly positive when requested)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real number, got {value!r}")
    try:
        num = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float: {value!r}") from exc
    if not math.isfinite(num) or num < 0.0 or (positive and num == 0.0):
        raise ValueError(f"{name} out of valid range: {value!r}")
    return num


@dataclass(frozen=True)
class CanaryThresholds:
    """Threshold contract for the n=20 canary and th_b741319f947b kill switches."""

    min_median_wall_drop_seconds: float = MIN_MEDIAN_WALL_DROP_SECONDS
    max_cache_size_gib: float = MAX_CACHE_SIZE_GIB
    meta_pause_pct: float = META_PAUSE_PCT
    meta_kill_switch_pct: float = META_KILL_SWITCH_PCT
    kill_switch_hours: float = KILL_SWITCH_HOURS

    def __post_init__(self) -> None:
        for field in asdict(self):
            object.__setattr__(self, field, _req_float(getattr(self, field), field, positive=True))
        if self.meta_pause_pct >= self.meta_kill_switch_pct:
            raise ValueError(
                f"meta_pause_pct ({self.meta_pause_pct}) must be < "
                f"meta_kill_switch_pct ({self.meta_kill_switch_pct})"
            )


@dataclass(frozen=True)
class CohortGateResult:
    """Immutable verdict summarizing verified shadow-restore canary evidence."""

    verdict: str
    reason: str
    run_count: int
    parity_pass_count: int
    divergent_runs: tuple[int, ...]
    median_net_wall_drop_seconds: float
    cache_size_gib: float
    adjusted_meta_pct: float
    elapsed_hours: float

    def to_dict(self) -> dict[str, object]:
        """Serialize verdict into a JSON-compatible dictionary."""
        data = asdict(self)
        data["divergent_runs"] = list(self.divergent_runs)
        return data


def _verify_and_extract(reports: object) -> tuple[list[float], list[int]]:
    """Verify every parity report, reject duplicates, and return drops and divergences."""
    if not isinstance(reports, Sequence) or isinstance(reports, (str, bytes)):
        raise ValueError("reports must be a sequence of report mappings")
    if not reports:
        raise ValueError("reports must be non-empty")
    if len(reports) > CANARY_CAP:
        raise ValueError(f"reports count {len(reports)} exceeds canary cap {CANARY_CAP}")
    seen: set[int] = set()
    drops: list[float] = []
    divergent: list[int] = []
    for report in reports:
        if not isinstance(report, Mapping):
            raise ValueError(f"Each report must be a mapping, got {type(report).__name__}")
        parity_ok = verify_parity_report(report)
        idx = validate_canary_int(report.get("run_index"), "run_index", min_value=1)
        if idx in seen:
            raise ValueError(f"Duplicate run_index detected: {idx}")
        seen.add(idx)
        if not parity_ok:
            divergent.append(idx)
        timing = report.get("timing")
        if not isinstance(timing, Mapping):
            raise ValueError("Verified report timing must be a mapping")
        drops.append(float(str(timing["net_wall_drop_seconds"])))
    divergent.sort()
    return drops, divergent


def _classify(
    n: int,
    divergent: Sequence[int],
    drop: float,
    cache: float,
    meta: float,
    hours: float,
    t: CanaryThresholds,
) -> tuple[str, str]:
    if divergent:
        return VERDICT_REVERT, "parity_divergence"
    if meta >= t.meta_kill_switch_pct:
        return VERDICT_REVERT, "adjusted_meta_kill_switch"
    if hours >= t.kill_switch_hours:
        return VERDICT_REVERT, "elapsed_72h_kill_switch"
    if meta > t.meta_pause_pct:
        return VERDICT_PAUSE, "adjusted_meta_pause"
    if n == CANARY_CAP:
        if cache >= t.max_cache_size_gib:
            return VERDICT_REVERT, "cache_size_budget_exceeded"
        if drop < t.min_median_wall_drop_seconds:
            return VERDICT_REVERT, "median_wall_drop_below_threshold"
        return VERDICT_PASS, "canary_gate_passed"
    if cache >= t.max_cache_size_gib:
        return VERDICT_PAUSE, "cache_size_budget_exceeded"
    return VERDICT_IN_PROGRESS, "awaiting_canary_cohort"


def evaluate_canary_cohort(
    reports: Sequence[Mapping[str, object]],
    *,
    cache_size_gib: float,
    adjusted_meta_pct: float,
    elapsed_hours: float,
    thresholds: CanaryThresholds | None = None,
) -> CohortGateResult:
    """Evaluate verified canary parity reports against #6408 pass/pause/revert gates."""
    cache = _req_float(cache_size_gib, "cache_size_gib")
    meta = _req_float(adjusted_meta_pct, "adjusted_meta_pct")
    hours = _req_float(elapsed_hours, "elapsed_hours")
    active = CanaryThresholds() if thresholds is None else thresholds
    if not isinstance(active, CanaryThresholds):
        raise ValueError("thresholds must be a CanaryThresholds instance")
    drops, divergent = _verify_and_extract(reports)
    median_drop = round(float(statistics.median(drops)), 3)
    verdict, reason = _classify(len(drops), divergent, median_drop, cache, meta, hours, active)
    return CohortGateResult(
        verdict,
        reason,
        len(drops),
        len(drops) - len(divergent),
        tuple(divergent),
        median_drop,
        cache,
        meta,
        hours,
    )


def load_parity_reports(reports_dir: Path) -> tuple[dict[str, object], ...]:
    """Load sorted JSON parity reports from ``reports_dir`` with bounded depth checks."""
    if not reports_dir.is_dir():
        raise ValueError(f"reports_dir does not exist or is not a directory: {reports_dir}")
    paths = sorted(reports_dir.glob("*.json"))
    if not paths:
        raise ValueError(f"No JSON parity reports found in {reports_dir}")
    loaded: list[dict[str, object]] = []
    for path in paths:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        validate_nesting_depth(raw)
        if not isinstance(raw, dict):
            raise ValueError(f"Report {path.name} must contain a JSON object")
        loaded.append(raw)
    return tuple(loaded)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint evaluating canary reports against pass/pause/kill-switch gates."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    p = argparse.ArgumentParser(description="Evaluate Quarto parity canary cohort gates.")
    p.add_argument("--reports-dir", type=Path, required=True)
    for flag in ("--cache-size-gib", "--adjusted-meta-pct", "--elapsed-hours"):
        p.add_argument(flag, type=float, required=True)
    p.add_argument("--json-out", type=Path)
    args = p.parse_args(argv)
    try:
        reports = load_parity_reports(args.reports_dir)
        result = evaluate_canary_cohort(
            reports,
            cache_size_gib=args.cache_size_gib,
            adjusted_meta_pct=args.adjusted_meta_pct,
            elapsed_hours=args.elapsed_hours,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        logger.error("Canary cohort gate error: %s", exc)
        return 2
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n")
    logger.info("verdict=%s reason=%s runs=%d", result.verdict, result.reason, result.run_count)
    return 0 if result.verdict in {VERDICT_PASS, VERDICT_IN_PROGRESS} else 1


if __name__ == "__main__":
    raise SystemExit(main())
