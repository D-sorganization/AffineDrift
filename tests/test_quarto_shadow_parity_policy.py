"""Policy, DbC, and forged-record verifier tests for Quarto shadow-restore parity (#6408)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import quarto_shadow_parity as qsp

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_STANDARD = REPO_ROOT / ".github" / "workflows" / "ci-standard.yml"
DEPLOY_WEB = REPO_ROOT / ".github" / "workflows" / "deploy-website.yml"
_HTML = "<!doctype html><html><head><title>Home</title></head><body><h1>Home</h1></body></html>\n"


def _iter_steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    jobs = workflow.get("jobs") or {}
    steps: list[dict[str, Any]] = []
    for job in jobs.values():
        if isinstance(job, dict):
            steps.extend(s for s in (job.get("steps") or []) if isinstance(s, dict))
    return steps


def _valid_report(
    *, parity_ok: bool = True, byte_mismatches: list[str] | None = None
) -> dict[str, Any]:
    mismatches = list(byte_mismatches or [])
    return {
        "schema_version": qsp.PARITY_SCHEMA_VERSION,
        "event_name": "pull_request",
        "render_mode": "reuse",
        "run_index": 1,
        "canary_cap": qsp.CANARY_CAP,
        "parity_ok": parity_ok,
        "diff": {
            "clean_file_count": 2,
            "candidate_file_count": 2,
            "missing_in_candidate": [],
            "extra_in_candidate": [],
            "byte_mismatches": mismatches,
            "manifest_parity": not mismatches,
            "manifest_diff_summary": "exact_match (1 public routes)",
        },
        "timing": {
            "restore_seconds": 12.5,
            "incremental_seconds": 7.5,
            "restored_total_seconds": 20.0,
            "clean_render_seconds": 980.0,
            "net_wall_drop_seconds": 960.0,
        },
    }


_MAIN_REF_CONJUNCT_RE = re.compile(r"github\.ref\s*==\s*'refs/heads/main'")


def _split_top_level_and(expr: str) -> list[str]:
    """Split a GitHub Actions expression on top-level ``&&``; reject top-level ``||``."""
    parts: list[str] = []
    depth = 0
    in_quote = False
    start = 0
    idx = 0
    length = len(expr)
    while idx < length:
        ch = expr[idx]
        if ch == "'":
            if in_quote and idx + 1 < length and expr[idx + 1] == "'":
                idx += 2
                continue
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif depth == 0 and expr.startswith("||", idx):
                return []
            elif depth == 0 and expr.startswith("&&", idx):
                parts.append(expr[start:idx].strip())
                idx += 2
                start = idx
                continue
        idx += 1
    if depth != 0 or in_quote:
        return []
    parts.append(expr[start:].strip())
    return [part for part in parts if part]


def _requires_main_ref_conjunct(cond: str) -> bool:
    """Return True iff ``github.ref == 'refs/heads/main'`` is a top-level ``&&`` conjunct."""
    conjuncts = _split_top_level_and(cond)
    return any(_MAIN_REF_CONJUNCT_RE.fullmatch(part) for part in conjuncts)


def test_ci_standard_restricts_cache_save_to_main_and_keeps_canary_wired() -> None:
    wf = qsp.load_bounded_yaml(CI_STANDARD.read_text(encoding="utf-8"))
    assert isinstance(wf, dict)
    steps = _iter_steps(wf)
    save_steps = [
        s
        for s in steps
        if "cache/save" in str(s.get("uses", ""))
        or "Save Quarto render cache" in str(s.get("name", ""))
    ]
    assert save_steps, "Expected Quarto cache save step in ci-standard.yml"
    for step in save_steps:
        cond = str(step.get("if", ""))
        assert _requires_main_ref_conjunct(cond), f"Cache save condition must require main: {cond}"
        assert "pull_request" not in cond and "merge_group" not in cond

    step_ids = {s.get("id") for s in steps}
    assert {"shadow_parity_gate", "shadow_parity_verify"}.issubset(step_ids)
    upload = next(
        s for s in steps if s.get("name") == "Upload shadow-restore parity canary evidence"
    )
    upload_if = str(upload.get("if", ""))
    assert "always()" in upload_if
    assert "steps.shadow_parity_gate.outputs.should_run == 'true'" in upload_if
    assert upload.get("with", {}).get("path") == "artifacts/shadow-parity/report.json"

    axe = next(s for s in steps if s.get("name") == "Run axe-core on every route")
    assert "shadow_parity" not in str(axe.get("if", ""))
    assert "--axe fail" in str(axe.get("run", ""))


def test_divergent_canary_falls_back_to_clean_e2e_render() -> None:
    """After run 52930616815, neither PRs nor merge groups may consume a cached site."""
    wf = qsp.load_bounded_yaml(CI_STANDARD.read_text(encoding="utf-8"))
    assert isinstance(wf, dict)
    steps = wf["jobs"]["e2e-tests"]["steps"]
    by_id = {step["id"]: step for step in steps if "id" in step}
    restores = {step["id"] for step in steps if "actions/cache/restore@" in step.get("uses", "")}
    assert restores == {"quarto_cache", "quarto_base_cache"}
    for name in sorted(restores | {"quarto_cache_key", "render_scope"}):
        assert _requires_main_ref_conjunct(by_id[name]["if"]), name

    # Skipped restore steps have empty outputs. Neither hit can suppress the full render.
    full = by_id["full_render"]
    assert _split_top_level_and(" ".join(full["if"].split())) == [
        "steps.e2e_changes.outputs.run == 'true'",
        "steps.quarto_cache.outputs.cache-hit != 'true'",
        "(steps.render_scope.outputs.mode == 'full' || "
        "steps.quarto_base_cache.outputs.cache-hit != 'true')",
    ]
    assert full["run"] == "quarto render --to html"
    assert "steps.quarto_base_cache.outputs.cache-hit == 'true'" in _split_top_level_and(
        by_id["incremental_render"]["if"]
    )


def test_deploy_website_remains_clean_render_authoritative() -> None:
    wf = qsp.load_bounded_yaml(DEPLOY_WEB.read_text(encoding="utf-8"))
    assert isinstance(wf, dict)
    steps = _iter_steps(wf)
    assert not any("cache/save" in str(s.get("uses", "")) for s in steps)
    assert not any("cache/restore" in str(s.get("uses", "")) for s in steps)


@pytest.mark.parametrize("bad_val", [True, False, "20", -1, 21, 1.5, None])
def test_canary_cap_rejects_bool_and_out_of_range(bad_val: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        qsp.validate_canary_int(bad_val, "n_cap", max_value=20)


def test_canary_int_accepts_bounds_and_enforces_min() -> None:
    assert qsp.validate_canary_int(0, "n_cap", max_value=20) == 0
    assert qsp.validate_canary_int(20, "n_cap", max_value=20) == 20
    with pytest.raises(ValueError):
        qsp.validate_canary_int(0, "run_index", min_value=1, max_value=20)


@pytest.mark.parametrize(
    "bad_num", [True, False, float("nan"), float("inf"), float("-inf"), -0.1, "1.0", None, 10**400]
)
def test_timing_threshold_rejects_bool_and_non_finite(bad_num: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        qsp.validate_timing_seconds(bad_num, "seconds")


def test_timing_threshold_accepts_valid_finite_values() -> None:
    assert qsp.validate_timing_seconds(0, "seconds") == 0.0
    assert qsp.validate_timing_seconds(12.5, "seconds") == 12.5


@pytest.mark.parametrize(
    "bad_ref",
    [None, "", "   ", "refs/heads/feat/x", " refs/heads/main ", "refs/heads/main/sub", True],
)
def test_non_main_or_empty_ref_cannot_authorize_save(bad_ref: object) -> None:
    assert qsp.is_main_cache_save_ref(bad_ref) is False
    with pytest.raises(ValueError):
        qsp.require_main_cache_save_ref(bad_ref)


def test_main_ref_authorizes_cache_save() -> None:
    assert qsp.is_main_cache_save_ref("refs/heads/main") is True
    assert qsp.require_main_cache_save_ref("refs/heads/main") == "refs/heads/main"


def test_cyclic_yaml_deep_nesting_and_empty_site_fail_closed(tmp_path: Path) -> None:
    cyclic = "a: &x [*x]\n"
    with pytest.raises((yaml.YAMLError, RecursionError, ValueError)):
        qsp.load_bounded_yaml(cyclic)

    deep: dict[str, Any] = {}
    cursor = deep
    for _ in range(35):
        nxt: dict[str, Any] = {}
        cursor["child"] = nxt
        cursor = nxt
    with pytest.raises(ValueError):
        qsp.validate_nesting_depth(deep, max_depth=32)

    empty_site = tmp_path / "_site"
    empty_site.mkdir()
    with pytest.raises((ValueError, FileNotFoundError)):
        qsp.hash_site_tree(empty_site)
    with pytest.raises((ValueError, FileNotFoundError)):
        qsp.hash_site_tree(tmp_path / "does_not_exist")


def test_verify_parity_report_recomputes_verdict_and_rejects_forged_records() -> None:
    assert qsp.verify_parity_report(_valid_report(parity_ok=True)) is True
    assert (
        qsp.verify_parity_report(_valid_report(parity_ok=False, byte_mismatches=["index.html"]))
        is False
    )

    forged_mismatch = _valid_report(parity_ok=True, byte_mismatches=["index.html"])
    forged_manifest = _valid_report(parity_ok=True)
    forged_manifest["diff"]["manifest_parity"] = False
    forged_timing = _valid_report(parity_ok=True)
    forged_timing["timing"]["net_wall_drop_seconds"] = 999.0
    forged_index = _valid_report(parity_ok=True)
    forged_index["run_index"] = 21
    forged_count = _valid_report(parity_ok=True)
    forged_count["diff"]["candidate_file_count"] = 1

    for bad_report in (forged_mismatch, forged_manifest, forged_timing, forged_index, forged_count):
        with pytest.raises(ValueError):
            qsp.verify_parity_report(bad_report)


def test_cli_compare_rejects_bad_run_index_and_emits_verifiable_report(tmp_path: Path) -> None:
    clean, cand, rep = tmp_path / "clean", tmp_path / "cand", tmp_path / "report.json"
    for root in (clean, cand):
        root.mkdir()
        (root / "index.html").write_text(_HTML, encoding="utf-8")
    base = ["compare", "--clean-dir", str(clean), "--candidate-dir", str(cand)]
    assert qsp.main([*base, "--run-index", "21"]) == 2
    assert qsp.main([*base, "--run-index", "0"]) == 2
    timings = ["--restore-seconds", "10.0", "--incremental-seconds", "5.0"]
    timings += ["--clean-render-seconds", "915.0", "--run-index", "1", "--report-out", str(rep)]
    assert qsp.main([*base, *timings]) == 0
    assert qsp.verify_parity_report(json.loads(rep.read_text(encoding="utf-8"))) is True


@pytest.mark.parametrize(
    "mutated_cond",
    [
        "github.ref != 'refs/heads/main' && steps.e2e_changes.outputs.run == 'true'",
        "github.ref == 'refs/heads/main' || steps.e2e_changes.outputs.run == 'true'",
        "!(github.ref == 'refs/heads/main') && steps.e2e_changes.outputs.run == 'true'",
        "steps.e2e_changes.outputs.run == 'true' || github.ref == 'refs/heads/main'",
    ],
)
def test_cache_save_policy_rejects_inverted_or_disjunctive_mutations(mutated_cond: str) -> None:
    assert _requires_main_ref_conjunct(mutated_cond) is False


def test_cli_compare_fractional_timing_round_trip_verifies(tmp_path: Path) -> None:
    clean, cand, rep = tmp_path / "clean", tmp_path / "cand", tmp_path / "report.json"
    for root in (clean, cand):
        root.mkdir()
        (root / "index.html").write_text(_HTML, encoding="utf-8")
    args = [
        "compare",
        "--clean-dir",
        str(clean),
        "--candidate-dir",
        str(cand),
        "--restore-seconds",
        "7.2222",
        "--incremental-seconds",
        "23.7954",
        "--clean-render-seconds",
        "900.5",
        "--run-index",
        "1",
        "--report-out",
        str(rep),
    ]
    assert qsp.main(args) == 0
    payload = json.loads(rep.read_text(encoding="utf-8"))
    assert qsp.verify_parity_report(payload) is True


def test_load_bounded_yaml_handles_shared_aliases_in_linear_time() -> None:
    lines = ["n0: &n0 [1]"]
    for idx in range(1, 24):
        lines.append(f"n{idx}: &n{idx} [*n{idx - 1}, *n{idx - 1}]")
    lines.append("root: *n23")
    started = time.monotonic()
    parsed = qsp.load_bounded_yaml("\n".join(lines) + "\n", max_depth=32)
    elapsed = time.monotonic() - started
    assert isinstance(parsed, dict)
    assert elapsed < 0.5, f"Shared-alias YAML depth validation took too long: {elapsed:.2f}s"

    # Over-deep shared-alias DAG (depth 33) must still fail closed quickly.
    deep_lines = ["n0: &n0 [1]"]
    for idx in range(1, 34):
        deep_lines.append(f"n{idx}: &n{idx} [*n{idx - 1}, *n{idx - 1}]")
    deep_lines.append("root: *n33")
    started = time.monotonic()
    with pytest.raises(ValueError):
        qsp.load_bounded_yaml("\n".join(deep_lines) + "\n", max_depth=32)
    assert time.monotonic() - started < 0.5
