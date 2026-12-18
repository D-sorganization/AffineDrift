"""Read-only DbC closure-readiness audit gate for Epic #5248 and #5253 Math-SSR."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from src.tools.audit_5248_disposition_gate import (
    DispositionGateError,
    DispositionRow,
    parse_disposition_ledger,
    verify_adr0002_idea11_rejection,
)

CanonicalDisposition = Literal["implement", "defer", "reject"]
_KEYS: tuple[CanonicalDisposition, ...] = ("implement", "defer", "reject")
_DMAP: dict[str, CanonicalDisposition] = {
    "GO": "implement",
    "DEFERRED": "defer",
    "NO-GO": "reject",
    "implement": "implement",
    "defer": "defer",
    "reject": "reject",
}
_RMAP: dict[CanonicalDisposition, str] = {"implement": "GO", "defer": "DEFERRED", "reject": "NO-GO"}
_CLOSED_8 = frozenset({5093, 5249, 5250, 5251, 5252, 5254, 5255, 5256})
_HELD_EX = frozenset(
    {"_quarto.yml", "pages/upstreamdrift-engine-protocol.qmd", "js/cf-cp-explorer.js"}
)
_HELD_PFX = ("research/alpha-war", "articles/", "books/", "docs/preregistration/", "clusters/C3/")


class ClosureAuditContractError(ValueError):
    """Raised when an Epic #5248 closure precondition or invariant fails."""


class MathSsrThresholdMismatchError(ClosureAuditContractError):
    """Raised when Idea #6 ledger disposition contradicts #5486 threshold verdict."""


class QuartoOrHoldMutationError(ClosureAuditContractError):
    """Raised when _quarto.yml or a standing-hold / Alpha War path is touched."""


@dataclass(frozen=True)
class MathSsrVerdict:
    """Cost-benefit threshold verdict for Idea #6 (#5253 / PR #5486)."""

    baseline_pr: int
    route_count: int
    max_mathjax_tbt_ms: float
    max_mathjax_kb: float
    max_ssr_inflation_ratio: float
    recommended_disposition: CanonicalDisposition


@dataclass(frozen=True)
class Epic5248ClosureReport:
    """Immutable Epic #5248 closure-readiness audit report."""

    ledger_complete: bool
    epic_closure_ready: bool
    canonical_counts: Mapping[CanonicalDisposition, int]
    canonical_ratios: Mapping[CanonicalDisposition, float]
    math_ssr_verdict: MathSsrVerdict
    closure_blockers: tuple[str, ...]
    digest_sha256: str

    def to_json(self) -> str:
        """Return canonical deterministic JSON representation."""
        d = {
            "ledger_complete": self.ledger_complete,
            "epic_closure_ready": self.epic_closure_ready,
            "canonical_counts": dict(self.canonical_counts),
            "canonical_ratios": dict(self.canonical_ratios),
            "math_ssr_verdict": self.math_ssr_verdict.__dict__,
            "closure_blockers": list(self.closure_blockers),
            "digest_sha256": self.digest_sha256,
        }
        return json.dumps(d, sort_keys=True, allow_nan=False)


def _req(
    cond: bool, msg: str, exc: type[ClosureAuditContractError] = ClosureAuditContractError
) -> None:
    if not cond:
        raise exc(msg)


def _req_num(val: object, name: str, *, gt: bool = False) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ClosureAuditContractError(f"{name} must be real number, got {val!r}")
    num = float(val)
    _req(math.isfinite(num) and (num > 0.0 if gt else num >= 0.0), f"{name} invalid: {val!r}")
    return num


def _req_int(val: object, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ClosureAuditContractError(f"{name} must be int >= 0")
    return val


def _resolve(root: Path, cand: Path, label: str) -> Path:
    r = root.resolve()
    p = (cand if cand.is_absolute() else (r / cand)).resolve()
    _req(p.is_relative_to(r) and p.is_file(), f"invalid {label}: {cand}")
    return p


def _no_nan(tok: str) -> object:
    raise ClosureAuditContractError(f"non-finite JSON constant: {tok!r}")


def _load_json(path: Path, label: str) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"), parse_constant=_no_nan)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ClosureAuditContractError(f"failed to load {label}: {exc}") from exc
    if not isinstance(data, dict):
        raise ClosureAuditContractError(f"{label} must be JSON object")
    return {str(k): v for k, v in data.items()}


def _is_held(rel: str) -> bool:
    n = rel.strip().replace("\\", "/").lstrip("./")
    return (
        n in _HELD_EX
        or any(n == p.rstrip("/") or n.startswith(p) for p in _HELD_PFX)
        or "sidekick" in n.lower().split("/")
    )


def _check_holds(root: Path, changed: Iterable[str], check_git: bool) -> None:
    paths = list(changed)
    if check_git:
        for cmd in (["git", "status", "--porcelain"], ["git", "diff", "--name-only"]):
            res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
            _req(res.returncode == 0, f"git check failed: {' '.join(cmd)}")
            for ln in res.stdout.splitlines():
                e = ln[3:].strip() if cmd[1] == "status" and len(ln) > 3 else ln.strip()
                if e:
                    paths.append(e.split(" -> ")[-1])
    touched = sorted({p for p in paths if _is_held(p)})
    _req(not touched, f"held or _quarto.yml paths touched: {touched}", QuartoOrHoldMutationError)


def _parse_norm_ledger(text: str) -> tuple[DispositionRow, ...]:
    cols = ("idea_id", "title", "finding", "evidence_pr", "disposition", "rationale")
    rows: list[DispositionRow] = []
    in_tbl = False
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if tuple(cells) == cols:
            in_tbl = True
        elif in_tbl and line.lstrip().startswith("|"):
            if not set("".join(cells)) <= set("-: "):
                _req(len(cells) == 6, "ledger row needs 6 cells")
                iid, title, finding, ev, disp, _ = cells
                _req(
                    iid.isdigit() and 1 <= int(iid) <= 12 and bool(title) and bool(finding),
                    "bad row",
                )
                _req(disp in _DMAP, f"idea {iid} invalid disposition {disp!r}")
                rows.append(DispositionRow(int(iid), title, _RMAP[_DMAP[disp]], ev, finding))
        elif in_tbl:
            break
    _req(in_tbl and sorted(r.idea for r in rows) == list(range(1, 13)), "ledger needs ideas 1..12")
    return tuple(sorted(rows, key=lambda r: r.idea))


def _load_ledger(
    root: Path,
) -> tuple[
    dict[int, CanonicalDisposition],
    dict[CanonicalDisposition, int],
    dict[CanonicalDisposition, float],
]:
    text = _resolve(root, Path("docs/audits/5248-owner-disposition-ledger.md"), "ledger").read_text(
        "utf-8"
    )
    adr = (root / "docs" / "adr").resolve()
    _req(adr.is_relative_to(root.resolve()) and adr.is_dir(), "docs/adr missing")
    try:
        rows = parse_disposition_ledger(text)
    except DispositionGateError:
        rows = _parse_norm_ledger(text)
    try:
        verify_adr0002_idea11_rejection(rows, adr)
    except DispositionGateError as exc:
        raise ClosureAuditContractError(str(exc)) from exc
    by_id = {r.idea: _DMAP[r.disposition] for r in rows}
    counts: dict[CanonicalDisposition, int] = {
        k: sum(v == k for v in by_id.values()) for k in _KEYS
    }
    ratios: dict[CanonicalDisposition, float] = {k: counts[k] / 12.0 for k in _KEYS}
    _req(abs(math.fsum(ratios.values()) - 1.0) <= 1e-12, "canonical ratios do not sum to 1.0")
    return by_id, counts, ratios


def evaluate_math_ssr_baseline(
    payload: Mapping[str, object],
    *,
    tbt_threshold_ms: float = 200.0,
    transfer_threshold_kb: float = 150.0,
    max_html_inflation_ratio: float = 1.35,
) -> MathSsrVerdict:
    """Evaluate #5486 MathJax vs. SSR baseline metrics against cost-benefit thresholds."""
    _req(
        isinstance(payload, Mapping)
        and payload.get("schema_version") == "affinedrift/math-cost-baseline/v1",
        "invalid schema_version",
    )
    _req(_req_int(payload.get("baseline_pr"), "baseline_pr") == 5486, "baseline_pr must be 5486")
    _req(_req_int(payload.get("issue"), "issue") == 5253, "issue must be 5253")
    tbt_lim, kb_lim, inf_lim = (
        _req_num(tbt_threshold_ms, "tbt"),
        _req_num(transfer_threshold_kb, "kb"),
        _req_num(max_html_inflation_ratio, "inf", gt=True),
    )
    routes = payload.get("routes")
    if not isinstance(routes, Sequence) or isinstance(routes, (str, bytes)) or not routes:
        raise ClosureAuditContractError("routes must be non-empty")
    max_tbt, max_kb, max_inf = 0.0, 0.0, 0.0
    for idx, r in enumerate(routes):
        if not isinstance(r, Mapping):
            raise ClosureAuditContractError(f"route[{idx}] must be a mapping")
        _req_int(r.get("equation_count"), f"route[{idx}].equation_count")
        kb, tbt = (
            _req_num(r.get("mathjax_transfer_kb"), f"route[{idx}].kb"),
            _req_num(r.get("mathjax_TBT_ms"), f"route[{idx}].tbt"),
        )
        inf = _req_num(r.get("ssr_html_inflation_ratio"), f"route[{idx}].inf", gt=True)
        max_kb, max_tbt, max_inf = max(max_kb, kb), max(max_tbt, tbt), max(max_inf, inf)
    rec: CanonicalDisposition = (
        "reject"
        if max_inf > 2.0
        else (
            "implement"
            if (max_tbt >= tbt_lim or max_kb >= kb_lim) and max_inf <= inf_lim
            else "defer"
        )
    )
    return MathSsrVerdict(5486, len(routes), max_tbt, max_kb, max_inf, rec)


def audit_epic_5248_closure(
    repo_root: Path,
    *,
    math_baseline_path: Path,
    children_status_path: Path,
    changed_paths: Iterable[str] = (),
    check_git_worktree: bool = False,
) -> Epic5248ClosureReport:
    """Run read-only Epic #5248 closure-readiness & #5253 Math-SSR audit gate."""
    _req(isinstance(repo_root, Path) and repo_root.is_dir(), f"invalid repo_root: {repo_root}")
    _check_holds(repo_root, changed_paths, check_git_worktree)
    by_id, counts, ratios = _load_ledger(repo_root)
    base = _load_json(
        _resolve(repo_root, math_baseline_path, "math_baseline_path"), "math_baseline"
    )
    verdict = evaluate_math_ssr_baseline(base)
    ov = base.get("owner_override_rationale")
    if by_id[6] != verdict.recommended_disposition and not (isinstance(ov, str) and ov.strip()):
        raise MathSsrThresholdMismatchError(
            f"Idea #6 disposition {by_id[6]!r} contradicts #5486 verdict {verdict.recommended_disposition!r}"
        )
    kids_doc = _load_json(
        _resolve(repo_root, children_status_path, "children_status_path"), "children"
    )
    _req(
        kids_doc.get("epic") == 5248 and isinstance(kids_doc.get("children"), Mapping),
        "bad children JSON",
    )
    children: Mapping[str, object] = kids_doc["children"]  # type: ignore[assignment]
    for cid in _CLOSED_8:
        _req(children.get(str(cid)) == "closed", f"child #{cid} must be closed")
    s5253 = children.get("5253")
    _req(s5253 in ("open", "closed"), f"child #5253 invalid state: {s5253!r}")
    blockers: tuple[str, ...] = ("open_child:#5253",) if s5253 == "open" else ()
    ready = s5253 == "closed" and not blockers
    core = {
        "ledger_complete": True,
        "epic_closure_ready": ready,
        "canonical_counts": counts,
        "canonical_ratios": ratios,
        "math_ssr_verdict": verdict.__dict__,
        "closure_blockers": list(blockers),
    }
    digest = hashlib.sha256(
        json.dumps(core, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return Epic5248ClosureReport(True, ready, counts, ratios, verdict, blockers, digest)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; prints canonical JSON to stdout and returns 0/1."""
    p = argparse.ArgumentParser(description="Epic #5248 closure-readiness audit gate")
    p.add_argument("--repo-root", type=Path, default=Path("."))
    p.add_argument("--math-baseline", type=Path, required=True)
    p.add_argument("--children-status", type=Path, required=True)
    p.add_argument("--changed-path", action="append", default=[])
    p.add_argument("--check-git-worktree", action="store_true")
    p.add_argument("--require-closure-ready", action="store_true")
    args = p.parse_args(argv)
    try:
        rep = audit_epic_5248_closure(
            args.repo_root,
            math_baseline_path=args.math_baseline,
            children_status_path=args.children_status,
            changed_paths=args.changed_path,
            check_git_worktree=args.check_git_worktree,
        )
    except (ClosureAuditContractError, OSError) as exc:
        sys.stderr.write(f"epic_5248_closure_audit error: {exc}\n")
        return 1
    sys.stdout.write(rep.to_json() + "\n")
    return 1 if (args.require_closure_ready and not rep.epic_closure_ready) else 0


if __name__ == "__main__":
    raise SystemExit(main())
