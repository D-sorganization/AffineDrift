"""Contracts for every pinned UpstreamDrift code permalink (#5601)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from scripts import check_upstream_pinned_links as links_cli
from src.tools import upstream_pinned_links as links

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "data/companion/upstream_pinned_links.json"
COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
COMMIT_C = "c" * 40


def _document(tmp_path: Path, text: str, name: str = "doc.qmd") -> dict:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return {"scan_roots": [name]}


@pytest.mark.unit
def test_contract_loads() -> None:
    document = links.load_contract(CONTRACT)
    assert document["schema_version"] == links.SCHEMA
    assert document["scan_roots"]


@pytest.mark.unit
def test_extract_links_reads_blob_tree_and_raw_without_anchor() -> None:
    text = (
        f"[a](https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A}"
        "/src/shared/python/x.py#L4) and "
        f"https://github.com/D-sorganization/UpstreamDrift/tree/{COMMIT_B}/src/shared and "
        f"https://raw.githubusercontent.com/D-sorganization/UpstreamDrift/{COMMIT_C}"
        "/docs/x.md."
    )

    found = links.extract_links(text)

    assert [(link.ref, link.commit, link.path) for link in found] == [
        ("blob", COMMIT_A, "src/shared/python/x.py"),
        ("tree", COMMIT_B, "src/shared"),
        ("raw", COMMIT_C, "docs/x.md"),
    ]


@pytest.mark.unit
def test_abbreviated_pin_is_reported(tmp_path: Path) -> None:
    document = _document(
        tmp_path,
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A[:8]}/src/x.py\n",
    )

    findings = links.verify_links(document, tmp_path)

    assert any("abbreviated UpstreamDrift pin" in finding for finding in findings)


@pytest.mark.unit
def test_missing_remote_path_is_reported(tmp_path: Path) -> None:
    document = _document(
        tmp_path,
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A}/src/gone.py\n",
    )

    def gone(_commit: str, _path: str) -> None:
        raise FileNotFoundError("missing")

    findings = links.verify_remote_links(document, tmp_path, fetch_path=gone)

    assert any("missing remote path src/gone.py" in finding for finding in findings)


@pytest.mark.unit
def test_duplicate_targets_are_fetched_once(tmp_path: Path) -> None:
    text = (
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A}/src/x.py\n"
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A}/src/x.py#L9\n"
    )
    document = _document(tmp_path, text)
    calls: list[tuple[str, str]] = []

    links.verify_remote_links(document, tmp_path, fetch_path=lambda c, p: calls.append((c, p)))

    assert calls == [(COMMIT_A, "src/x.py")]


@pytest.mark.unit
def test_parallel_fetch_reports_in_source_order(tmp_path: Path) -> None:
    text = "\n".join(
        f"https://github.com/D-sorganization/UpstreamDrift/blob/{COMMIT_A}/src/f{index}.py"
        for index in range(4)
    )
    document = _document(tmp_path, text)

    def gone(_commit: str, path: str) -> None:
        raise FileNotFoundError(path)

    findings = links.verify_remote_links(document, tmp_path, fetch_path=gone, max_workers=4)

    assert [finding.split("missing remote path ")[1].split(" at ")[0] for finding in findings] == [
        f"src/f{index}.py" for index in range(4)
    ]


@pytest.mark.unit
def test_zero_workers_is_rejected(tmp_path: Path) -> None:
    document = _document(tmp_path, "no links\n")

    with pytest.raises(ValueError, match="max_workers"):
        links.verify_remote_links(document, tmp_path, max_workers=0)


def _prose_sources(root: Path) -> list[Path]:
    """Return every shipped Markdown/Quarto source, skipping build and tool dirs."""
    sources: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not name.startswith(".") and name not in {"_site", "node_modules"}
        )
        for name in sorted(filenames):
            if Path(name).suffix in links.SCAN_SUFFIXES:
                sources.append(Path(dirpath) / name)
    return sources


@pytest.mark.unit
def test_repository_links_are_structurally_valid() -> None:
    document = links.load_contract(CONTRACT)

    findings = links.verify_links(document, ROOT)

    assert findings == [], "\n".join(findings)


@pytest.mark.unit
def test_every_prose_source_with_pinned_links_is_scanned() -> None:
    """No reader surface may carry pinned links outside the scan contract."""
    document = links.load_contract(CONTRACT)
    scanned = {link.source for link in links.scan_links(document, ROOT)}
    uncovered: list[str] = []
    for path in _prose_sources(ROOT):
        rel = path.relative_to(ROOT).as_posix()
        if rel in scanned:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if links.extract_links(text, rel):
            uncovered.append(rel)

    assert uncovered == [], "pinned UpstreamDrift links outside the scan contract: " + ", ".join(
        uncovered
    )


@pytest.mark.unit
def test_checker_cli_passes_skip_remote() -> None:
    assert links_cli.main(["--root", str(ROOT), "--contract", str(CONTRACT), "--skip-remote"]) == 0


@pytest.mark.requires_network
def test_every_pinned_blob_link_exists() -> None:
    document = links.load_contract(CONTRACT)

    findings = links.verify_remote_links(document, ROOT, max_workers=8)

    assert findings == [], "\n".join(findings)
