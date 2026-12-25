"""Regression guards for governed UpstreamDrift article permalinks (#5601)."""

from __future__ import annotations

import os
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

from scripts import check_upstream_article_ud_links as article_cli
from src.tools import upstream_article_ud_links as article_links

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "data/companion/upstream_article_link_pins.json"
PDE = ROOT / "articles/proximal-distal-energy-transfer.qmd"
SHOT_README = ROOT / "articles/shot_pattern_analysis/generators/README.md"
NULL_CHAPTER = ROOT / "articles/after-one-solution-null-space-exploration.qmd"
CANONICAL_PDE = "b700e58941205af6f673f13ebbffcd30f8cca9d8"
CANONICAL_SHOT = "d56e3709e65a01f70dbd1a8db86856a160a8559d"


@pytest.mark.unit
def test_contract_loads() -> None:
    document = article_links.load_contract(CONTRACT)
    assert document["schema_version"] == article_links.SCHEMA
    assert len(document["governed_sources"]) >= 2


@pytest.mark.unit
def test_contract_scans_every_reader_surface() -> None:
    document = article_links.load_contract(CONTRACT)
    scan_roots = set(document.get("unpinned_scan_roots") or [])
    assert {"articles", "models", "pages"} <= scan_roots


@pytest.mark.unit
def test_no_unpinned_upstream_refs_under_scan_roots() -> None:
    document = article_links.load_contract(CONTRACT)
    scan_roots = list(document.get("unpinned_scan_roots") or ["articles"])
    findings = article_links.find_unpinned_links(ROOT, scan_roots)
    assert findings == [], "\n".join(findings)


@pytest.mark.unit
def test_every_moving_ref_is_reported_and_fixed_refs_are_not(tmp_path: Path) -> None:
    page = tmp_path / "page.qmd"
    page.write_text(
        "https://github.com/D-sorganization/UpstreamDrift/tree/master/docs\n"
        "https://github.com/D-sorganization/UpstreamDrift/blob/v1.2.3/README.md\n"
        "https://github.com/D-sorganization/UpstreamDrift/commit/abc1234\n"
        "https://github.com/D-sorganization/UpstreamDrift/issues/9700\n"
        "https://github.com/D-sorganization/UpstreamDrift\n"
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{CANONICAL_PDE}/README.md#L4\n",
        encoding="utf-8",
    )

    findings = article_links.find_unpinned_links(tmp_path, ["."])

    assert len(findings) == 3
    assert "master" in findings[0]
    assert "v1.2.3" in findings[1]
    assert "abc1234" in findings[2]


@pytest.mark.unit
def test_proximal_distal_monograph_uses_governed_pin() -> None:
    text = PDE.read_text(encoding="utf-8")
    assert CANONICAL_PDE in text
    assert "UpstreamDrift/tree/main/" not in text
    assert "UpstreamDrift/blob/main/" not in text


@pytest.mark.unit
def test_shot_pattern_readme_pins_release_assets() -> None:
    text = SHOT_README.read_text(encoding="utf-8")
    assert CANONICAL_SHOT in text
    assert "RELEASE_ASSETS.json" in text
    assert "UpstreamDrift/blob/main/" not in text


@pytest.mark.unit
def test_null_space_article_includes_implementation_bridge() -> None:
    text = NULL_CHAPTER.read_text(encoding="utf-8")
    assert "upstream-implementation/null-space-after-one-solution" in text
    assert "ed446ef480147110cc2d3058b707525507f4cb86" in text


@pytest.mark.unit
def test_checker_cli_passes_skip_remote() -> None:
    assert (
        article_cli.main(["--root", str(ROOT), "--contract", str(CONTRACT), "--skip-remote"]) == 0
    )


def _remote_document(paths: list[str], commit: str = "a" * 40) -> dict[str, object]:
    return {
        "governed_sources": [
            {"id": "src", "remote_paths": [{"commit": commit, "path": p} for p in paths]}
        ]
    }


@pytest.mark.unit
def test_throttled_remote_paths_stop_after_bounded_streak() -> None:
    """Refs #6355: a throttled host costs a bounded streak, not every path.

    AD 6348 attempt 1 failed this check first (the single `F` before the
    120s timeout in the bridge ledger test): 503/429 findings for every
    governed path, with no breaker and a 60s fetch timeout each.
    """
    calls: list[str] = []

    def unavailable(_commit: str, path: str) -> None:
        calls.append(path)
        raise urllib.error.HTTPError(path, 503, "Service Unavailable", Message(), None)

    document = _remote_document([f"src/p{i}.py" for i in range(20)])
    findings = article_links.verify_remote_paths(document, fetch_path=unavailable)  # type: ignore[arg-type]

    assert len(calls) == article_links.REMOTE_TRANSIENT_LIMIT
    assert "stopped" in findings[-1]


@pytest.mark.unit
def test_duplicate_remote_paths_are_fetched_once() -> None:
    """The same (commit, path) listed twice costs one request, not two."""
    calls: list[str] = []
    document = _remote_document(["src/x.py", "src/x.py", "/src/x.py"])

    findings = article_links.verify_remote_paths(
        document,
        fetch_path=lambda _c, p: calls.append(p),  # type: ignore[arg-type]
    )

    assert calls == ["src/x.py"]
    assert findings == []


@pytest.mark.integration
@pytest.mark.requires_network
def test_governed_remote_paths_exist() -> None:
    # Live network by design; opt-in only (Refs #6355). The checker CLI
    # (scripts/check_upstream_article_ud_links.py) is the live gate.
    if os.environ.get("AFFINEDRIFT_LIVE_REMOTE_TESTS") != "1":
        pytest.skip("live remote check; set AFFINEDRIFT_LIVE_REMOTE_TESTS=1 to run")
    document = article_links.load_contract(CONTRACT)
    findings = article_links.verify_remote_paths(document)
    assert findings == [], "\n".join(findings)
