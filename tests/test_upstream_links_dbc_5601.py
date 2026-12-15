"""Failing-first TDD & Design-by-Contract suite for D-sorganization/AffineDrift#5601."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import jsonschema
import numpy as np
import pytest

from src.tools.dbc_contracts import ContractError, ensure, require
from src.tools.upstream_article_ud_links import find_bare_issue_refs, find_unpinned_links
from src.tools.upstream_pinned_links import load_contract, verify_links, verify_remote_links

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles/The_Physics_of_Golf/quarto"
SHA = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
BASE = "https://github.com/D-sorganization/UpstreamDrift"
RAW_MD_LINK_RE = re.compile(r"\]\(\.\./[^\s)\]]*\.md(?:#[^\s)\]]*)?\)")
BARE_ISSUE_RE = re.compile(r"(?<![/\w])(?:UpstreamDrift|Tools|AffineDrift)\s*#\d+")


def _write_contract(root: Path, **overrides: object) -> Path:
    payload: dict[str, object] = {
        "schema_version": "affinedrift/upstream-pinned-links/v1",
        "provider": BASE,
        "scan_roots": ["articles"],
        "exclude_paths": [],
    }
    payload.update(overrides)
    path = root / "upstream_pinned_links.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _read_json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


@pytest.mark.unit
def test_dbc_contracts_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(ContractError, match="precondition"):
        require(False, "bad")
    with pytest.raises(ContractError, match="postcondition"):
        ensure(False, "bad")
    with pytest.raises(ContractError, match="provider"):
        load_contract(_write_contract(tmp_path, provider="http://github.com/x/y"))
    with pytest.raises(ContractError, match="exclude_paths"):
        load_contract(_write_contract(tmp_path, exclude_paths="articles/draft.qmd"))
    contract = load_contract(_write_contract(tmp_path, scan_roots=["missing_surface"]))
    with pytest.raises(ContractError, match="missing_surface"):
        verify_links(tmp_path, contract)


@pytest.mark.unit
def test_validator_probe_and_cli_hardening(tmp_path: Path) -> None:
    (tmp_path / "articles").mkdir()
    (tmp_path / "articles" / "sample.qmd").write_text(
        "\n".join(
            [
                f"{BASE}/blob/main/a.py",
                "https://github.com/D-Sorganization/UpstreamDrift/blob/master/a.py",
                "https://raw.githubusercontent.com/D-sorganization/UpstreamDrift/main/a.py",
                f"{BASE}/blob/f3e83ea8/a.py",
                f"http://github.com/D-sorganization/UpstreamDrift/blob/{SHA}/a.py",
                f"(see {BASE}/blob/{SHA}/src/a.py#L12).",
                f"Valid tree: {BASE}/tree/{SHA}/src",
                f"Missing tree: {BASE}/tree/{SHA}/src/missing_dir",
                f"Limited: {BASE}/blob/{SHA}/src/rate_limited.py",
                "Bare: Tools#5072",
            ]
        ),
        encoding="utf-8",
    )
    contract_path = _write_contract(tmp_path)
    contract = load_contract(contract_path)
    assert len(verify_links(tmp_path, contract)) >= 5
    assert len(find_unpinned_links(tmp_path, ["articles"])) >= 4
    bare = find_bare_issue_refs(tmp_path, ["articles"])
    assert len(bare) == 1 and "Tools#5072" in bare[0]

    def probe(url: str) -> tuple[int, str]:
        if url.endswith("/src/missing_dir"):
            return 404, "Not Found"
        if url.endswith("/src/rate_limited.py"):
            return 429, "Too Many Requests"
        return 200, "OK"

    issues = verify_remote_links(tmp_path, contract, probe=probe)
    assert len(issues) == 2 and {issue.status for issue in issues} == {404, 429}
    details = " | ".join(issue.detail for issue in issues)
    assert "404" in details and "429" in details
    checker, tmp, cp = (
        ROOT / "scripts/check_upstream_pinned_links.py",
        str(tmp_path),
        str(contract_path),
    )
    args = ["--root", tmp, "--contract", cp, "--skip-remote", "--jobs", "0"]
    proc = subprocess.run([sys.executable, str(checker), *args], capture_output=True, text=True)
    assert proc.returncode != 0


@pytest.mark.unit
def test_ch06_ztcf_v2_and_ch07_rne_crosscheck() -> None:
    ch06 = (POG / "ch06_zero_torque_counterfactual.qmd").read_text(encoding="utf-8")
    assert RAW_MD_LINK_RE.search(ch06) is None
    assert "pages/notation.html" in ch06 and "affinedrift.ztcf-intervention/v1" in ch06
    schema = _read_json("data/ztcf/ztcf_intervention_v1.schema.json")
    fixture = _read_json("data/ztcf/planar_golf_forward_fixture_v2.json")
    jsonschema.validate(instance=fixture, schema=schema)
    assert fixture["model"]["version"] == "2.0"
    assert len(fixture["model"]["parameters"]["masses"]) == 3
    assert any("three-link" in item for item in fixture["retained"]["constraints"])
    assert "no flexible" in fixture["retained"]["internal_states"][0]
    for key in ("q", "qd"):
        values = np.asarray(fixture["state"][key], dtype=np.float64)
        assert values.shape == (3,) and np.all(np.isfinite(values))

    ch07 = (POG / "ch07_constraint_forces.qmd").read_text(encoding="utf-8")
    assert RAW_MD_LINK_RE.search(ch07) is None and "pages/notation.html" in ch07
    assert "rnea.py" in ch07 and "aba.py" in ch07 and "SCRIPT_ZVCF_GENERATOR.m" in ch07
    assert re.search(r"UpstreamDrift/(?:blob|tree)/[0-9a-f]{7,39}/", ch07) is None


@pytest.mark.unit
def test_chapter_code_boxes_schema_and_bare_issue_hygiene() -> None:
    manifest = _read_json("data/companion/upstream_implementation_links.json")
    schema = _read_json("schemas/upstream-implementation-links.schema.json")
    include = (ROOT / "_includes/upstreamdrift-code-box.qmd").read_text(encoding="utf-8")
    jsonschema.validate(instance=manifest, schema=schema)
    for bridge in manifest.get("bridges", []):
        if bridge.get("scope") == "upstream_bridged":
            assert re.fullmatch(r"[0-9a-f]{40}", bridge["ud_commit_sha"])
            assert bridge["module_paths"] and bridge["entry_points"]
    bad = {"schema_version": manifest["schema_version"], "bridges": [{"scope": "upstream_bridged"}]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=bad, schema=schema)
    assert "ANGULAR_FIRST_6D" in include and "Z_UP_NEGATED_BASE_ACCEL" in include
    for name in ("ch07_constraint_forces.qmd", "ch29_joint_damping_friction.qmd"):
        text = (POG / name).read_text(encoding="utf-8")
        assert BARE_ISSUE_RE.search(text) is None
        assert "upstreamdrift-code-box.qmd" in text
    assert "Tools/issues/5072" in (POG / "ch29_joint_damping_friction.qmd").read_text("utf-8")
