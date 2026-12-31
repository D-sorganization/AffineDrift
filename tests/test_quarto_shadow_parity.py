"""TDD contracts for main-only Quarto cache saves and n=20 shadow-restore parity (#6408)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import quarto_shadow_parity as qsp

ROOT = Path(__file__).resolve().parents[1]
CI_WF = ROOT / ".github" / "workflows" / "ci-standard.yml"
DEPLOY_WF = ROOT / ".github" / "workflows" / "deploy-website.yml"
SEED_WF = ROOT / ".github" / "workflows" / "seed-quarto-e2e-cache.yml"
_HTML = "<!doctype html><html><head><title>Home</title></head><body><h1>Home</h1></body></html>\n"


def _step(workflow: Path, job: str, name: str) -> dict[str, Any]:
    steps = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"][job]["steps"]
    return next(s for s in steps if isinstance(s, dict) and s.get("name") == name)


def _write_site(site_dir: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        (target := site_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8", newline="\n")
    return site_dir


def test_workflow_main_only_cache_shadow_parity_and_invariants() -> None:
    e2e = CI_WF.read_text(encoding="utf-8").split("  e2e-tests:", maxsplit=1)[1]
    save_if = str(_step(CI_WF, "e2e-tests", "Save Quarto render cache").get("if", ""))
    assert "github.ref == 'refs/heads/main'" in save_if
    assert "steps.e2e_changes.outputs.run == 'true'" in save_if
    assert "steps.quarto_cache.outputs.cache-hit != 'true'" in save_if
    gate = _step(CI_WF, "e2e-tests", "Gate shadow-restore parity canary")
    verify = _step(CI_WF, "e2e-tests", "Verify shadow-restore parity against clean render")
    upload = _step(CI_WF, "e2e-tests", "Upload shadow-restore parity canary evidence")
    assert "python3 -m scripts.quarto_shadow_parity gate" in str(gate.get("run", ""))
    assert "pull_request" in str(gate.get("if", "")) and "merge_group" in str(gate.get("if", ""))
    assert "steps.shadow_parity_gate.outputs.should_run == 'true'" in str(verify.get("if", ""))
    assert "quarto render --to html" in str(verify.get("run", ""))
    assert "python3 -m scripts.quarto_shadow_parity compare" in str(verify.get("run", ""))
    assert upload.get("with", {}).get("name") == "quarto-shadow-parity-canary"
    assert e2e.index("- name: Save Quarto render cache") < e2e.index("- name: Gate shadow-restore")
    assert e2e.index("- name: Verify shadow-restore") < e2e.index("- name: Sync Frontend Assets")
    deploy = DEPLOY_WF.read_text(encoding="utf-8")
    assert "actions/cache" not in deploy and "quarto-dev/quarto-actions/render@" in deploy
    axe = str(_step(CI_WF, "e2e-tests", "Run axe-core on every route").get("run", ""))
    assert "--axe fail" in axe and "--viewports desktop-small,mobile" in axe
    assert "--themes light,dark" in axe
    assert "Save seeded Quarto render cache" in SEED_WF.read_text(encoding="utf-8")


def test_decide_canary_run_and_timing_dbc_contracts() -> None:
    assert qsp.decide_canary_run("pull_request", True, 0).run_index == 1
    assert qsp.decide_canary_run("merge_group", True, qsp.CANARY_CAP - 1).run_index == 20
    capped = qsp.decide_canary_run("pull_request", True, qsp.CANARY_CAP)
    assert (capped.should_run, capped.reason, capped.remaining) == (False, "canary_cap_reached", 0)
    assert qsp.decide_canary_run("pull_request", False, 0).reason == "no_cache_restore"
    assert qsp.decide_canary_run("workflow_dispatch", True, 0).reason == "event_not_eligible"
    # Deliberately pass a non-boolean cache hit through the runtime contract.
    bad_args: tuple[tuple[str, Any, int], ...] = (
        ("", True, 0),
        ("x", 1, 0),
        ("x", True, True),
        ("x", True, -1),
    )
    for event, hit, done in bad_args:
        with pytest.raises(ValueError):
            qsp.decide_canary_run(event, hit, done)
    for cap in (0, qsp.CANARY_CAP + 1, True):
        with pytest.raises(ValueError):
            qsp.decide_canary_run("pull_request", True, 0, cap=cap)
    for bad in (True, False, -0.1, math.nan, math.inf, -math.inf, "1.0"):
        for vals in ((bad, 0.0, 10.0), (0.0, bad, 10.0), (0.0, 0.0, bad)):
            with pytest.raises(ValueError):
                qsp.TimingMetrics(*vals)


def test_compare_site_trees_and_cli_fail_closed(tmp_path: Path) -> None:
    src, gh_out, rep = tmp_path / "src", tmp_path / "gh.txt", tmp_path / "report.json"
    src.mkdir()
    clean = _write_site(tmp_path / "clean", {"index.html": _HTML, "a.js": "const x = 1;"})
    same = _write_site(tmp_path / "same", {"index.html": _HTML, "a.js": "const x = 1;"})
    drift = _write_site(tmp_path / "drift", {"index.html": "<h1>X</h1>", "extra.txt": "x"})
    ok = qsp.compare_site_trees(clean, same, source_root=src)
    bad = qsp.compare_site_trees(clean, drift, source_root=src)
    assert ok.is_exact_parity and not bad.is_exact_parity and not bad.manifest_parity
    assert bad.missing_in_candidate == ("a.js",) and bad.extra_in_candidate == ("extra.txt",)
    assert bad.byte_mismatches == ("index.html",)
    gate_cmd = [*"gate --event-name merge_group --restored-hit --prior-runs 19".split()]
    assert qsp.main([*gate_cmd, "--github-output", str(gh_out)]) == 0
    out = gh_out.read_text(encoding="utf-8")
    assert "should_run=true\n" in out and "run_index=20\n" in out
    cmp_cmd = "compare --restore-seconds 12.5 --incremental-seconds 7.5 --clean-render-seconds 980.0 --run-index 1".split()
    flags = ("--clean-dir", "--candidate-dir", "--source-root", "--report-out")
    for flag, val in zip(flags, (clean, same, src, rep), strict=True):
        cmp_cmd += [flag, str(val)]
    assert qsp.main(cmp_cmd) == 0
    payload = json.loads(rep.read_text(encoding="utf-8"))
    assert payload["parity_ok"] is True and payload["timing"]["restored_total_seconds"] == 20.0
    assert payload["timing"]["net_wall_drop_seconds"] == 960.0
    assert qsp.main(["compare", "--clean-dir", str(clean), "--candidate-dir", str(drift)]) == 1


def test_node_modules_spillover_not_counted_as_site_drift(tmp_path: Path) -> None:
    """Clean renders copy root ``node_modules/`` into ``_site``; restored trees never carry it.

    Runs 52930616815 and 52978097344 reported 0 byte mismatches and exact
    manifest parity (306 routes) yet failed parity solely on 960
    ``node_modules/**`` files missing in the restored candidate.
    """
    src = tmp_path / "src"
    src.mkdir()
    clean = _write_site(
        tmp_path / "clean",
        {
            "index.html": _HTML,
            "a.js": "const x = 1;",
            "node_modules/@babel/compat-data/data/plugins.json": "{}",
        },
    )
    restored = _write_site(tmp_path / "restored", {"index.html": _HTML, "a.js": "const x = 1;"})
    ok = qsp.compare_site_trees(clean, restored, source_root=src)
    assert ok.is_exact_parity and ok.missing_in_candidate == () and ok.extra_in_candidate == ()
    assert ok.clean_file_count == ok.candidate_file_count == 2
    assert "node_modules/@babel/compat-data/data/plugins.json" not in qsp.hash_site_tree(clean)
    with_tooling = _write_site(
        tmp_path / "with_tooling",
        {
            "index.html": _HTML,
            "a.js": "const x = 1;",
            "node_modules/@babel/compat-data/data/plugins.json": '{"drift": true}',
        },
    )
    assert qsp.compare_site_trees(clean, with_tooling, source_root=src).is_exact_parity
    real_drift = _write_site(
        tmp_path / "real_drift",
        {"index.html": _HTML, "a.js": "const x = 1;", "extra.txt": "x"},
    )
    assert not qsp.compare_site_trees(clean, real_drift, source_root=src).is_exact_parity


def test_sitemap_lastmod_only_normalized(tmp_path: Path) -> None:
    def site(n: str, ts: str = "t1", loc: str = "x", html: str = "t1") -> Path:
        h = f"<lastmod>{html}</lastmod>"  # lastmod-like text outside sitemap.xml
        sm = f"<loc>{loc}</loc><lastmod>{ts}</lastmod>"
        return _write_site(tmp_path / n, {"index.html": h, "sitemap.xml": sm})

    a = site("a")
    assert qsp.compare_site_trees(a, site("b", ts="t2")).is_exact_parity
    assert not qsp.compare_site_trees(a, site("c", loc="y")).is_exact_parity
    assert qsp.compare_site_trees(a, site("d", html="t2")).byte_mismatches == ("index.html",)


def test_html_attr_order_and_listing_mtime_normalized(tmp_path: Path) -> None:
    def site(n: str, body: str, js: str = "1") -> Path:
        page = f'<i data-listing-file-modified-sort="{js}"></i>{body}'
        return _write_site(tmp_path / n, {"index.html": page, "a.js": js})

    card = '<div role="region" aria-label="S">x</div>'
    swap = '<div aria-label="S" role="region">x</div>'
    fig = '<div aria-describedby="d" alt="A"></div>'
    fig_swap = '<div alt="A" aria-describedby="d"></div>'
    cmp, a = qsp.compare_site_trees, site("a", card + fig)
    assert cmp(a, site("b", swap + fig_swap, js="2")).byte_mismatches == ("a.js",)
    assert not cmp(a, site("c", swap.replace("S", "T") + fig_swap, js="2")).is_exact_parity
    assert not cmp(a, site("d", swap + fig_swap.replace("A", "B"), js="2")).is_exact_parity


def test_tag_attribute_order_normalized_with_other_attrs_present(tmp_path: Path) -> None:
    """Callout tags flip role/aria-label order after other attrs (real canary run 3)."""

    def site(n: str, body: str) -> Path:
        return _write_site(tmp_path / n, {"index.html": body})

    a = site(
        "a",
        '<div class="callout callout-note" role="note" aria-label="What This Means">x</div>'
        '<figure class="quarto-figure" aria-describedby="cap" alt="A">y</figure>',
    )
    b = site(
        "b",
        '<div class="callout callout-note" aria-label="What This Means" role="note">x</div>'
        '<figure class="quarto-figure" alt="A" aria-describedby="cap">y</figure>',
    )
    assert qsp.compare_site_trees(a, b).is_exact_parity
    changed = site(
        "c",
        '<div class="callout callout-note" aria-label="Different" role="note">x</div>'
        '<figure class="quarto-figure" alt="A" aria-describedby="cap">y</figure>',
    )
    assert qsp.compare_site_trees(a, changed).byte_mismatches == ("index.html",)


def test_query_completed_canary_runs_fails_closed() -> None:
    repo = "D-sorganization/AffineDrift"
    q = qsp.query_completed_canary_runs
    assert q(repo, fetch=lambda _u, _h: b'{"total_count": 7}') == 7
    assert q(repo, fetch=lambda _u, _h: b'{"total_count": true}') is None
    with pytest.raises(ValueError):
        qsp.query_completed_canary_runs("not-a-valid-repo")


def test_listings_json_item_order_normalized(tmp_path: Path) -> None:
    """Quarto listings.json item order is render-volatile across runners (canary runs 7-8)."""

    def site(n: str, items: list[str]) -> Path:
        payload = json.dumps([{"listing": "/resources/articles.html", "items": items}], indent=2)
        return _write_site(tmp_path / n, {"listings.json": payload})

    a = site("a", ["/articles/b.html", "/articles/a.html"])
    b = site("b", ["/articles/a.html", "/articles/b.html"])
    assert qsp.compare_site_trees(a, b).is_exact_parity
    missing = site("c", ["/articles/a.html"])
    assert qsp.compare_site_trees(a, missing).byte_mismatches == ("listings.json",)


def _listings_site(path: Path, payload: str) -> Path:
    return _write_site(path, {"index.html": _HTML, "listings.json": payload})


def test_listings_parity_preserves_membership_and_multiplicity(tmp_path: Path) -> None:
    first = {"listing": "/articles.html", "items": ["/a.html", "/b.html"]}
    second = {"listing": "/other.html", "items": []}
    clean = _listings_site(tmp_path / "clean", json.dumps([first, second], indent=2))
    reordered = {"items": ["/b.html", "/a.html"], "listing": "/articles.html"}
    candidate = _listings_site(tmp_path / "candidate", json.dumps([second, reordered]))
    assert qsp.compare_site_trees(clean, candidate).is_exact_parity

    for records in (
        [first],
        [first, second, second],
        [first, dict(second, listing="/changed.html")],
        [dict(first, items=["/a.html"]), dict(second, items=["/b.html"])],
        [dict(first, items=["/a.html", "/c.html"]), second],
        [dict(first, items=["/a.html", "/b.html", "/b.html"]), second],
    ):
        changed = _listings_site(tmp_path / "changed", json.dumps(records))
        assert qsp.compare_site_trees(clean, changed).byte_mismatches == ("listings.json",)


def test_listings_parity_rejects_indexes_quarto_does_not_emit(tmp_path: Path) -> None:
    """Quarto 1.8.26 writes one record per listing page and roots every href at ``/``."""

    record = {"listing": "/articles.html", "items": ["/a.html", "/b.html"]}
    clean = _listings_site(tmp_path / "clean", json.dumps([record], indent=2))
    root_stub = (ROOT / "listings.json").read_text(encoding="utf-8")
    assert json.loads(root_stub) == []
    drifts = {
        # A copied resource can replace the restored index with the empty stub (#6416).
        "root-stub": root_stub,
        "split": json.dumps([dict(record, items=["/a.html"]), dict(record, items=["/b.html"])]),
        "listing-slash": json.dumps([dict(record, listing="articles.html")]),
        "item-slash": json.dumps([dict(record, items=["a.html", "/b.html"])]),
    }
    for name, payload in drifts.items():
        diff = qsp.compare_site_trees(clean, _listings_site(tmp_path / name, payload))
        assert diff.byte_mismatches == ("listings.json",), name


def test_listings_mismatch_report_names_the_drift(tmp_path: Path) -> None:
    record = {"listing": "/a.html", "items": [f"/{n:02}.html" for n in range(30)]}
    clean = _listings_site(tmp_path / "clean", json.dumps([record]))
    stale = _listings_site(tmp_path / "stale", "[]")
    out = tmp_path / "report.json"
    argv = ["compare", "--clean-dir", str(clean), "--candidate-dir", str(stale)]
    assert qsp.main([*argv, "--report-out", str(out)]) == 1
    report = json.loads(out.read_text(encoding="utf-8"))
    drift = report["diff"]["listings_drift"]
    assert (drift["clean_records"], drift["candidate_records"]) == (1, 0)
    assert (drift["missing_count"], drift["extra_count"]) == (30, 0)
    assert len(drift["missing_in_candidate"]) == 20  # bounded sample
    assert drift["missing_in_candidate"][0] == ["/a.html", "/00.html"]
    assert qsp.verify_parity_report(report | {"event_name": "merge_group"}) is False


def test_listings_json_duplicate_keys_and_deep_nesting_fail_closed(tmp_path: Path) -> None:
    """Shadowed duplicate keys must not hash equal; deep nesting must not crash the gate."""

    def site(name: str, payload: bytes) -> Path:
        return _write_site(
            tmp_path / name, {"index.html": _HTML, "listings.json": payload.decode("utf-8")}
        )

    shadowed = site("shadowed", b'[{"listing": "a", "listing": "/a.html", "items": ["/x.html"]}]')
    plain = site("plain", b'[{"listing": "z", "listing": "/a.html", "items": ["/x.html"]}]')
    assert qsp.compare_site_trees(shadowed, plain).byte_mismatches == ("listings.json",)
    assert qsp.describe_listings_drift(
        b'[{"listing": "a", "listing": "/a.html", "items": ["/x.html"]}]',
        b'[{"listing": "/a.html", "items": ["/x.html"]}]',
    ) == {"comparable": False}

    deep = b"[" * 5000 + b"]" * 5000
    assert qsp._normalize_listings_json(deep) == deep
    deep_site = site("deep", deep)
    shallow = site("shallow", b"[]")
    assert qsp.compare_site_trees(deep_site, shallow).byte_mismatches == ("listings.json",)


def test_listings_json_same_listing_entry_order_normalized(tmp_path: Path) -> None:
    """Entries sharing a listing are still order-volatile; canonical sort covers ties."""

    one = {"listing": "/a.html", "items": ["/1.html"]}
    two = {"listing": "/a.html", "items": ["/2.html"]}
    forward = _listings_site(tmp_path / "fwd", json.dumps([one, two]))
    reverse = _listings_site(tmp_path / "rev", json.dumps([two, one]))
    assert qsp.compare_site_trees(forward, reverse).is_exact_parity


_UNRECOGNIZED_LISTINGS = (
    b"[",
    b"{}",
    b"[1]",
    b"\xff",
    b'[{"listing":"x","listing":"y","items":[]}]',
    b'[{"listing":"x"}]',
    b'[{"items":[]}]',
    b'[{"listing":1,"items":[]}]',
    b'[{"listing":"x","items":"y"}]',
    b'[{"listing":"x","items":["y",1]}]',
    b'[{"listing":"x","items":[],"extra":1}]',
    b'[{"listing":"x","items":["b","a"]},{"listing":"y"}]',
)


@pytest.mark.parametrize("data", _UNRECOGNIZED_LISTINGS)
def test_unrecognized_listings_remain_byte_sensitive(data: bytes) -> None:
    assert qsp._normalize_listings_json(data + b" ") == data + b" "
    assert qsp._normalized_hash("listings.json", data) != qsp._normalized_hash(
        "listings.json", data + b" "
    )


def test_only_root_listings_are_normalized() -> None:
    assert qsp._normalized_hash("sub/listings.json", b"[]") != qsp._normalized_hash(
        "sub/listings.json", b"[ ]"
    )


def test_listings_drift_fails_closed_on_unfamiliar_input() -> None:
    for bad in _UNRECOGNIZED_LISTINGS:
        assert qsp.describe_listings_drift(bad, b"[]") == {"comparable": False}
        assert qsp.describe_listings_drift(b"[]", bad) == {"comparable": False}
    for wrong in (None, "[]", True):
        with pytest.raises(ValueError):
            qsp.describe_listings_drift(wrong, b"[]")  # type: ignore[arg-type]
