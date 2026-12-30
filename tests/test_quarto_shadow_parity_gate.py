"""TDD suite for Quarto shadow-restore canary cohort gate and seed policy (#6408)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts import quarto_shadow_parity as qsp
from scripts import quarto_shadow_parity_gate as qgate

SEED_WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/seed-quarto-e2e-cache.yml"


def _report(
    idx: int,
    *,
    clean: float = 980.0,
    restore: float = 12.5,
    inc: float = 7.5,
    parity_ok: bool = True,
    bad: list[str] | None = None,
    event: str = "pull_request",
) -> dict[str, Any]:
    mismatches = list(bad or [])
    restored = round(restore + inc, 3)
    return {
        "schema_version": qsp.PARITY_SCHEMA_VERSION,
        "event_name": event,
        "render_mode": "reuse",
        "run_index": idx,
        "canary_cap": qsp.CANARY_CAP,
        "parity_ok": parity_ok,
        "diff": {
            "clean_file_count": 2,
            "candidate_file_count": 2,
            "missing_in_candidate": [],
            "extra_in_candidate": [],
            "byte_mismatches": mismatches,
            "manifest_parity": not mismatches,
            "manifest_diff_summary": "mismatch" if mismatches else "exact_match (1 public routes)",
        },
        "timing": {
            "restore_seconds": round(restore, 3),
            "incremental_seconds": round(inc, 3),
            "restored_total_seconds": restored,
            "clean_render_seconds": round(clean, 3),
            "net_wall_drop_seconds": round(clean - restored, 3),
        },
    }


def _cohort(drop: float = 900.0) -> list[dict[str, Any]]:
    return [
        _report(
            i,
            restore=10.0,
            inc=10.0,
            clean=20.0 + drop,
            event="pull_request" if i % 2 else "merge_group",
        )
        for i in range(1, qsp.CANARY_CAP + 1)
    ]


def _eval(
    reports: Any, cache: float = 5.0, meta: float = 0.0, hours: float = 1.0
) -> qgate.CohortGateResult:
    return qgate.evaluate_canary_cohort(
        reports, cache_size_gib=cache, adjusted_meta_pct=meta, elapsed_hours=hours
    )


def test_full_cohort_boundaries() -> None:
    ok = _eval(_cohort(900.0), cache=8.49, meta=15.0, hours=71.9)
    assert (ok.verdict, ok.reason, ok.run_count, ok.parity_pass_count) == (
        qgate.VERDICT_PASS,
        "canary_gate_passed",
        qsp.CANARY_CAP,
        qsp.CANARY_CAP,
    )
    assert ok.divergent_runs == ()
    assert ok.median_net_wall_drop_seconds == pytest.approx(900.0)
    assert ok.to_dict()["divergent_runs"] == []
    slow = _eval(_cohort(899.9), cache=7.0, meta=5.0, hours=24.0)
    assert (slow.verdict, slow.reason) == (qgate.VERDICT_REVERT, "median_wall_drop_below_threshold")
    big = _eval(_cohort(960.0), cache=8.5, meta=5.0, hours=24.0)
    assert (big.verdict, big.reason) == (qgate.VERDICT_REVERT, "cache_size_budget_exceeded")


def test_immediate_kill_switches_and_priority() -> None:
    div = _eval([_report(3, parity_ok=False, bad=["a.html"])], cache=9.9, meta=25.0, hours=80.0)
    assert (div.verdict, div.reason, div.divergent_runs, div.parity_pass_count) == (
        qgate.VERDICT_REVERT,
        "parity_divergence",
        (3,),
        0,
    )
    meta = _eval([_report(1)], meta=20.0)
    assert (meta.verdict, meta.reason) == (qgate.VERDICT_REVERT, "adjusted_meta_kill_switch")
    late = _eval([_report(1)], meta=5.0, hours=72.0)
    assert (late.verdict, late.reason) == (qgate.VERDICT_REVERT, "elapsed_72h_kill_switch")


def test_pause_and_in_progress_states() -> None:
    mp = _eval([_report(1)], meta=15.1, hours=10.0)
    assert (mp.verdict, mp.reason) == (qgate.VERDICT_PAUSE, "adjusted_meta_pause")
    cp = _eval([_report(1)], cache=8.5, meta=5.0, hours=10.0)
    assert (cp.verdict, cp.reason) == (qgate.VERDICT_PAUSE, "cache_size_budget_exceeded")
    ip = _eval([_report(1), _report(2)], cache=6.2, meta=10.0, hours=12.0)
    assert (ip.verdict, ip.reason, ip.run_count) == (
        qgate.VERDICT_IN_PROGRESS,
        "awaiting_canary_cohort",
        2,
    )


def test_rejects_invalid_cohorts_and_forged_reports() -> None:
    for bad, pat in (
        ([], "non-empty"),
        ([_report(min(i, 20)) for i in range(1, 22)], "exceeds"),
        ([_report(1), _report(1)], "Duplicate"),
        (["not-a-dict"], "mapping"),
        ([_report(1, parity_ok=True, bad=["index.html"])], "Forged"),
    ):
        with pytest.raises(ValueError, match=pat):
            _eval(bad)
    forged_timing = _report(1)
    forged_timing["timing"]["net_wall_drop_seconds"] = 9999.0
    with pytest.raises(ValueError):
        _eval([forged_timing])


@pytest.mark.parametrize(
    "bad_val", [True, False, -0.1, float("nan"), float("inf"), float("-inf"), "5.0", None]
)
def test_rejects_bad_numeric_metrics(bad_val: object) -> None:
    for kwargs in (
        {"cache_size_gib": bad_val, "adjusted_meta_pct": 0.0, "elapsed_hours": 1.0},
        {"cache_size_gib": 5.0, "adjusted_meta_pct": bad_val, "elapsed_hours": 1.0},
        {"cache_size_gib": 5.0, "adjusted_meta_pct": 0.0, "elapsed_hours": bad_val},
    ):
        with pytest.raises(ValueError):
            qgate.evaluate_canary_cohort([_report(1)], **kwargs)  # type: ignore[arg-type]


def test_thresholds_enforce_ordering_and_positivity() -> None:
    for kw in (
        {"meta_pause_pct": 20.0, "meta_kill_switch_pct": 20.0},
        {"min_median_wall_drop_seconds": 0.0},
        {"max_cache_size_gib": 0.0},
        {"kill_switch_hours": 0.0},
    ):
        with pytest.raises(ValueError):
            qgate.CanaryThresholds(**kw)


def test_cli_round_trip_and_exit_codes(tmp_path: Path) -> None:
    def _write_reports(name: str, items: list[Any]) -> Path:
        folder = tmp_path / name
        folder.mkdir()
        for idx, item in enumerate(items, 1):
            (folder / f"run_{idx:02d}.json").write_text(json.dumps(item), encoding="utf-8")
        return folder

    pass_dir = _write_reports("pass", _cohort(920.0))
    out = tmp_path / "verdict.json"
    base = ["--reports-dir", str(pass_dir), "--cache-size-gib", "7.2"]
    assert (
        qgate.main(
            [*base, "--adjusted-meta-pct", "4", "--elapsed-hours", "36", "--json-out", str(out)]
        )
        == 0
    )
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"] == qgate.VERDICT_PASS

    prog_dir = _write_reports("prog", [_report(1)])
    pbase = ["--reports-dir", str(prog_dir), "--cache-size-gib", "6.0", "--elapsed-hours", "2"]
    assert qgate.main([*pbase, "--adjusted-meta-pct", "2"]) == 0
    assert qgate.main([*pbase, "--adjusted-meta-pct", "16"]) == 1

    forged_dir = _write_reports("forged", [_report(1, parity_ok=True, bad=["x.html"])])
    assert (
        qgate.main(
            [
                "--reports-dir",
                str(forged_dir),
                "--cache-size-gib",
                "6",
                "--adjusted-meta-pct",
                "0",
                "--elapsed-hours",
                "1",
            ]
        )
        == 2
    )
    assert (
        qgate.main(
            [
                "--reports-dir",
                str(tmp_path / "missing"),
                "--cache-size-gib",
                "6",
                "--adjusted-meta-pct",
                "0",
                "--elapsed-hours",
                "1",
            ]
        )
        == 2
    )

    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="No JSON"):
        qgate.load_parity_reports(empty)
    with pytest.raises(ValueError, match="object"):
        qgate.load_parity_reports(_write_reports("arr", [[]]))


def test_seed_workflow_is_main_only_and_saves_cache() -> None:
    wf = qsp.load_bounded_yaml(SEED_WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(wf, dict)
    triggers = wf.get(True) or wf.get("on")  # PyYAML 1.1 parses unquoted `on:` as True.
    assert isinstance(triggers, dict) and set(triggers) == {"push"}
    assert triggers["push"].get("branches") == ["main"]
    steps = [
        s
        for j in (wf.get("jobs") or {}).values()
        if isinstance(j, dict)
        for s in (j.get("steps") or [])
        if isinstance(s, dict)
    ]
    assert len([s for s in steps if "actions/cache/save@" in str(s.get("uses", ""))]) == 1
