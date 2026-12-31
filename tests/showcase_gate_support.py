"""Made-up sites and records shared by the showcase publish gate tests (#6428).

No value here describes a real swing.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
RECORDS_DIR = "evidence/showcase_records"
ORIGIN = "https://affinedrift.com"
VIDEO = "static/explainers/demo.mp4"
LABEL = "Synthetic model output: demo"
TODAY = date(2026, 12, 30)
QUARTO: dict[str, Any] = {
    "project": {
        "type": "website",
        "output-dir": "_site",
        "render": ["articles/**/*.qmd"],
        "resources": ["static/", "media/"],
    },
    "website": {"title": "Test Site", "site-url": ORIGIN},
}
SYNTHETIC: dict[str, Any] = {
    "schema": "affinedrift/showcase-publish-record/v1",
    "id": "demo",
    "origin": "synthetic",
    "assets": [],
    "label": LABEL,
    "sources": ["scripts/demo.py"],
}
SWING: dict[str, Any] = {
    "schema": "affinedrift/showcase-publish-record/v1",
    "id": "demo",
    "origin": "swing_derived",
    "assets": [],
    "source_rights": {
        "confirmed_in_writing": True,
        "basis": "Made-up test clearance",
        "recorded_on": "2026-12-01",
    },
    "energy_closure": {
        "method": "Made-up work-energy check",
        "relative_residual": -0.001,
        "tolerance": 0.01,
    },
    "conventions": {"grip": "One combined boundary", "shaft": "Rigid shaft"},
    "inertia_status": {"status": "qualified", "note": "Made-up test statement"},
    "owner_sign_off": {
        "approved": True,
        "role": "owner",
        "signed_on": "2026-12-02",
        "reference": "https://github.com/D-sorganization/AffineDrift/issues/1#issuecomment-1",
    },
}


def write(root: Path, relative: str, data: bytes = b"made-up bytes") -> dict[str, str]:
    """Write one file and return its record entry."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"path": relative, "sha256": hashlib.sha256(data).hexdigest()}


def publish(root: Path, relative: str, data: bytes = b"made-up bytes") -> dict[str, str]:
    """Write one file to the source tree and to the built site."""
    write(root / "_site", relative, data)
    return write(root, relative, data)


def write_record(root: Path, template: dict[str, Any], name: str = "demo", **changes: Any) -> None:
    """Write a publish record made from ``template``."""
    record = copy.deepcopy(template)
    record.update(changes)
    write(root, f"{RECORDS_DIR}/{name}.json", json.dumps(record).encode())


def write_config(root: Path, config: dict[str, Any] | None = None) -> None:
    """Write the site configuration."""
    write(root, "_quarto.yml", yaml.safe_dump(config or QUARTO).encode())


def built_page(root: Path, body: str, name: str = "page", head: str = "") -> None:
    """Write one page straight to the built site, with its source beside it."""
    write(root, f"articles/{name}.qmd", b"---\ntitle: Page\n---\n")
    html = f"<!DOCTYPE html><html><head><title>P</title>{head}</head><body>{body}</body></html>"
    write(root / "_site", f"articles/{name}.html", html.encode())
